"""Durable preparation, resumable local drafts and human review endpoints."""
from copy import deepcopy
from pathlib import Path
import sqlite3
import threading
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import invoice_workflow as flow
from .invoice_workflow_store import Store, Conflict, Missing

RecordID = Annotated[str, Field(min_length=1, max_length=128)]


class Prepare(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    title: str = Field(default='Canlı fatura incelemesi', min_length=1, max_length=180)
    record_ids: list[RecordID] = Field(default_factory=list, max_length=1000)


class Drafts(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    record_ids: list[RecordID] | None = Field(default=None, max_length=5000)
    max_items: int = Field(default=10, ge=1, le=5000)
    retry_failed: bool = False


class Review(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)
    record_id: RecordID
    expected_revision: int = Field(ge=1)
    expected_basis_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    reviewer: str = Field(max_length=120)
    notes: str = Field(max_length=4000)
    answers: dict[Literal['observation','numbers','law','limits','verdict'], Literal['pending','supported','contradicted','not_assessable']]


class Pipeline:
    def __init__(self, runs, store, model_lock, client_factory):
        self.runs, self.store, self.model_lock, self.client_factory = runs, store, model_lock, client_factory
        self.lock = threading.Lock(); self.preparing = None; self.prepare_error = None; self.active = None; self.cancel = threading.Event()
        self.evaluation_busy = None
        self.runs.archive_loader = self.store.archive
        saved = self.store.runs()
        if saved and self.runs.job is None:
            try: self.runs.job = self.store.archive(saved[0]['id'])
            except (OSError, ValueError, KeyError, Missing): pass

    def prepare(self, identity, body):
        identity = str(identity)
        try: job = self.runs.get(identity, completed=True)
        except HTTPException as exc:
            if exc.status_code != 404: raise
            job = self.store.archive(identity)
        if set(body.record_ids)-set(job['index']): raise HTTPException(422, 'Seçilen kayıt bu taramada bulunmuyor.')
        with self.lock:
            if self.evaluation_busy or self.active: raise HTTPException(429, 'Gerekçe veya araştırmacı kontrolü tamamlanmayı bekliyor.')
            if self.preparing: raise HTTPException(429, 'Bir inceleme paketi hazırlanıyor. Tamamlanmasını bekleyin.')
            self.preparing = identity
            self.prepare_error = None
        threading.Thread(target=self._prepare, args=(job, body), daemon=True, name='invoice-dossiers').start()
        return {'run_id': identity, 'state': 'preparing'}

    def _prepare(self, job, body):
        identity = job['state']['run_id']
        try:
            self.store.save_run(job, body.title)
            targets = [r['transaction_id'] for i, r in enumerate(job['records']) if job['predicted'][i]]
            targets = list(dict.fromkeys([*targets, *body.record_ids]))
            existing = set(self.store.identities(identity)); all_ids = set(targets) | existing
            self.store.set_run(identity, state='preparing', total=len(all_ids), processed=len(existing), error=None)
            for record in targets:
                if record not in existing:
                    packet = flow.build(self.runs.detail(job, record))
                    self.store.put(packet); existing.add(record)
                    self.store.set_run(identity, processed=len(existing))
            self.store.set_run(identity, state='completed', processed=len(existing))
        except Exception:
            self.prepare_error = {'run_id': identity, 'message': 'İnceleme paketi saklanamadı. Disk alanını ve veri klasörünü kontrol edip yeniden deneyin.'}
            try: self.store.set_run(identity, state='failed', error='İnceleme paketi tamamlanamadı. Saklanan parçalar korunur; aynı taramada yeniden deneyin.')
            except Exception: pass
        finally:
            with self.lock: self.preparing = None

    def start_drafts(self, identity, body):
        identity = str(identity)
        summary = self.store.summary(identity)
        if summary['state'] != 'completed': raise HTTPException(409, 'Önce inceleme paketinin hazırlanmasını tamamlayın.')
        allowed = self.store.identities(identity)
        if body.record_ids is not None and (not body.record_ids or len(set(body.record_ids)) != len(body.record_ids) or set(body.record_ids)-set(allowed)):
            raise HTTPException(422, 'Gerekçe için benzersiz ve hazırlanmış kayıtlar seçin.')
        requested = body.record_ids if body.record_ids is not None else allowed
        targets = []
        for record in requested:
            value = self.store.get(identity, record)
            if len(value['attempts']) >= 3: continue
            if value['attempts'] and (value['attempts'][-1]['state'] == 'accepted' or not body.retry_failed): continue
            targets.append(record)
            if len(targets) >= body.max_items: break
        if not targets: raise HTTPException(422, 'Seçimde açıklanmayı bekleyen kayıt yok. Başarısız denemeleri yeniden denemeyi seçebilirsiniz.')
        with self.lock:
            if self.evaluation_busy or self.preparing: raise HTTPException(429, 'Paket hazırlama veya araştırmacı kontrolü sürüyor.')
            if self.active: raise HTTPException(429, 'Bir fatura gerekçe sırası çalışıyor.')
            self.cancel.clear()
            state = {'id': str(uuid4()), 'run_id': identity, 'status': 'running', 'stage': 'Yerel model bekleniyor',
                     'record_ids': targets, 'total': len(targets), 'processed': 0, 'accepted': 0, 'failed': 0,
                     'active_record': None, 'started_at': flow.now(), 'error': None}
            self.active = state; self.store.save_job(state)
        threading.Thread(target=self._drafts, args=(state,), daemon=True, name='invoice-local-drafts').start()
        return deepcopy(state)

    def _drafts(self, state):
        try:
            for record in state['record_ids']:
                if self.cancel.is_set(): break
                while not self.model_lock.acquire(blocking=False):
                    state['stage'] = 'Yerel model başka bir işlemde; sıra bekleniyor'; self.store.save_job(state)
                    if self.cancel.wait(.5): break
                else:
                    try:
                        if self.cancel.is_set(): break
                        state.update(active_record=record, stage='Kaynak kayıttan yazılı gerekçe üretiliyor'); self.store.save_job(state)
                        value = self.store.get(state['run_id'], record)
                        receipt = flow.generate(value['packet'], self.client_factory)
                        self.store.append_attempt(state['run_id'], record, receipt)
                        state['accepted' if receipt['state'] == 'accepted' else 'failed'] += 1
                        state['processed'] += 1; self.store.save_job(state)
                    finally: self.model_lock.release()
                    continue
                break
            state.update(status='cancelled' if self.cancel.is_set() else 'completed', active_record=None,
                         stage='Sıra durduruldu' if self.cancel.is_set() else 'Sıra işlendi', finished_at=flow.now())
        except Exception:
            state.update(status='failed', active_record=None, error='Gerekçe sırası tamamlanamadı. Saklanan yanıtlar korunur; bekleyen kayıtlarla sürdürebilirsiniz.')
        finally:
            with self.lock:
                if state['status'] == 'cancelling':
                    state.update(status='cancelled', active_record=None, stage='Sıra durduruldu', finished_at=flow.now())
                self.store.save_job(state)
                self.active = None

    def stop(self, identity):
        with self.lock:
            if not self.active or self.active['id'] != str(identity) or self.active['status'] not in ('running','cancelling'):
                raise HTTPException(409, 'Bu gerekçe sırası çalışmıyor.')
            self.cancel.set(); self.active['status'] = 'cancelling'
            self.active['stage'] = 'Geçerli model isteği bitince duracak'; self.store.save_job(self.active)
            return deepcopy(self.active)


def register(app, runs, storage, model_lock, client_factory):
    router = APIRouter(prefix='/api/operator/invoice-dossiers'); store = None
    if storage is not None:
        try: store = Store(storage)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error): pass
    pipeline = Pipeline(runs, store, model_lock or threading.Lock(), client_factory) if store else None
    app.state.invoice_pipeline = pipeline

    def ready():
        if pipeline is None: raise HTTPException(503, 'Fatura incelemelerinin saklama alanı kullanılamıyor.')
        return pipeline

    @router.get('')
    def index():
        return {'available': pipeline is not None, 'runs': store.runs() if store else [],
                'preparation_error': pipeline.prepare_error if pipeline else None,
                'preparing_run_id': pipeline.preparing if pipeline else None}

    @router.post('/runs/{identity}/prepare')
    def prepare(identity: UUID, body: Prepare):
        try: return ready().prepare(identity, body)
        except Missing: raise HTTPException(404, 'Bu tarama saklanmamış veya açık değil.') from None
        except (OSError, ValueError, KeyError): raise HTTPException(503, 'Tarama arşivi doğrulanamadı.') from None

    @router.get('/runs/{identity}')
    def summary(identity: UUID):
        try:
            p = ready()
            return {**p.store.summary(str(identity)), 'scan': p.store.archive(str(identity))['state']['summary'],
                    'jobs': [{k:v for k,v in j.items() if k != 'record_ids'} for j in p.store.jobs(str(identity))]}
        except Missing: raise HTTPException(404, 'İnceleme paketi henüz saklanmadı.') from None
        except (OSError, ValueError, KeyError): raise HTTPException(503, 'İnceleme paketi doğrulanamadı.') from None

    @router.get('/runs/{identity}/records')
    def records(identity: UUID, offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
        try: return ready().store.page(str(identity), offset, limit)
        except (OSError, ValueError, KeyError): raise HTTPException(503, 'İnceleme durumları doğrulanamadı.') from None

    def dossier(identity, record_id):
        try: return ready().store.get(str(identity), record_id)
        except Missing: raise HTTPException(404, 'Bu işlem için henüz inceleme dosyası hazırlanmadı.') from None
        except (OSError, ValueError, KeyError): raise HTTPException(503, 'İnceleme dosyasının bütünlüğü doğrulanamadı.') from None

    @router.get('/runs/{identity}/record')
    def record(identity: UUID, record_id: RecordID = Query(...)): return dossier(identity, record_id)

    @router.post('/runs/{identity}/drafts')
    def drafts(identity: UUID, body: Drafts):
        try: return ready().start_drafts(identity, body)
        except Missing: raise HTTPException(404, 'İnceleme dosyası bulunamadı.') from None
        except (OSError, ValueError, KeyError): raise HTTPException(503, 'İnceleme kanıtları doğrulanamadı.') from None

    @router.post('/jobs/{identity}/cancel')
    def cancel(identity: UUID): return ready().stop(identity)

    @router.post('/runs/{identity}/review')
    def review(identity: UUID, body: Review):
        try: return ready().store.review(str(identity), body.record_id, body.expected_revision, body.expected_basis_sha256,
                                        {k: getattr(body, k) for k in ('reviewer','notes','answers')})
        except Conflict: raise HTTPException(409, 'Dosya veya açıklama değişti. Güncel kaydı açıp incelemeyi yeniden kaydedin.') from None
        except Missing: raise HTTPException(404, 'İnceleme dosyası bulunamadı.') from None
        except (OSError, ValueError, KeyError): raise HTTPException(422, 'İnsan inceleme alanları veya dosya bütünlüğü doğrulanamadı.') from None

    @router.get('/runs/{identity}/report')
    def report(identity: UUID, record_id: RecordID = Query(...)):
        from .invoice_workflow_report import printable
        html, csp = printable(dossier(identity, record_id))
        return HTMLResponse(html, headers={'Content-Security-Policy': csp})

    @router.get('/runs/{identity}/export')
    def export(identity: UUID):
        p = ready(); run = str(identity)
        try:
            value = {'version': flow.VERSION, 'summary': p.store.summary(run), 'scan': p.store.archive(run)['state'],
                     'scan_records': p.store.archive(run)['records'], 'scan_scores': p.store.archive(run)['values'].tolist(),
                     'evaluation_labels': p.store.archive(run)['labels'],
                     'records': [p.store.get(run, r) for r in p.store.identities(run)], 'jobs': p.store.jobs(run),
                     'legal_accuracy': None, 'semantic_accuracy': None, 'expert_identity_verified': False}
            return JSONResponse(value, headers={'Content-Disposition': 'attachment; filename="fatura-inceleme-dosyalari.json"'})
        except (OSError, ValueError, Missing, KeyError): raise HTTPException(503, 'Dışa aktarılacak incelemeler doğrulanamadı.') from None

    app.include_router(router)
    from .invoice_evaluation_api import register as register_evaluation
    register_evaluation(app, pipeline)
