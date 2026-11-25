"""Explicit diagnostic actions, immutable snapshots and separate researcher forms."""
from collections import Counter
from copy import deepcopy
from io import BytesIO, StringIO
import csv
import threading
from typing import Literal
from uuid import UUID, uuid4
import zipfile

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from . import invoice_evaluation as evaluation, invoice_workflow as flow, live_invoice_model as engine
from .invoice_workflow_store import Missing, Conflict


class ResearchReview(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    record_id: str = Field(min_length=1, max_length=128)
    expected_basis_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    expected_review_id: str | None = None
    reviewer: str = Field(max_length=120)
    notes: str = Field(max_length=4000)
    answers: dict[Literal['observation','numbers','law','limits','verdict'], Literal['pending','supported','contradicted','not_assessable']]


class Evaluation:
    def __init__(self, pipeline):
        self.p = pipeline; self.store = pipeline.store; self.state = None

    def manifest(self, run):
        values = self.store.artifacts(run, 'sample')
        if not values: raise Missing('researcher_sample_missing')
        value = values[-1]['manifest']
        evaluation.protocol()
        if flow.digest({k:v for k,v in value.items() if k != 'manifest_sha256'}) != value['manifest_sha256']:
            raise ValueError('researcher_manifest_changed')
        return value

    def revealed(self, run, sample):
        return next((r for r in self.store.artifacts(run, 'reveal') if r['sample_id'] == sample), None)

    def review(self, run, sample, record, basis):
        old = next((r for r in self.store.artifacts(run, 'research_review') if r['sample_id'] == sample and r['record_id'] == record), None)
        if old and old['basis_sha256'] == basis: return old
        return {**flow.empty_review(), 'id': old['id'] if old else None, 'status': 'stale' if old else 'pending',
                'previous_review': old, 'basis_sha256': basis, 'role': 'project_researcher', 'rubric': evaluation.RUBRIC,
                'expert_identity_verified': False, 'semantic_accuracy': None, 'legal_accuracy': None}

    def record(self, run, record):
        manifest = self.manifest(run)
        entry = next((r for r in manifest['entries'] if r['record_id'] == record), None)
        if not entry: raise Missing('researcher_record_missing')
        value = self.store.get(run, record); review = self.review(run, manifest['id'], record, self.store.basis(value))
        view = evaluation.masked_dossier(value, review, entry['ordinal'], bool(self.revealed(run, manifest['id'])), entry['outcome'])
        audit, stale = self.audit(run)
        view['automatic_checks'] = next((r for r in audit['records'] if r['record_id'] == record), None) if audit and not stale else None
        view['audit_stale'] = stale
        # This is a new presentation object, never a redacted original packet.
        view.pop('view_sha256'); view['view_sha256'] = flow.digest(view)
        return view

    def audit(self, run):
        values = self.store.artifacts(run, 'audit')
        if not values: return None, False
        value = values[0]
        return value, (value['basis_sha256'] != self.store.evaluation_basis(run) or value.get('checker_sha256') != evaluation.checker_identity())

    def status(self, run):
        with self.p.lock: job_state = deepcopy(self.state) if self.state and self.state['run_id'] == run else None
        try: manifest = self.manifest(run)
        except Missing: manifest = None
        audit, stale = self.audit(run)
        value = {'sample': None, 'audit': {k:v for k,v in audit.items() if k != 'records'} if audit else None,
                 'audit_stale': stale, 'job': job_state,
                 'semantic_accuracy': None, 'legal_accuracy': None, 'expert_identity_verified': False}
        if manifest:
            reveal = self.revealed(run, manifest['id']); entries = []
            audit_records = {r['record_id']:r for r in audit['records']} if audit and not stale else {}
            for entry in manifest['entries']:
                try: dossier = self.store.get(run, entry['record_id'])
                except Missing:
                    entries.append({**{k:entry[k] for k in ('ordinal','record_id')}, 'has_draft':False, 'review_status':'Dosya hazırlanıyor'})
                    continue
                review = self.review(run, manifest['id'], entry['record_id'], self.store.basis(dossier))
                item = {k:entry[k] for k in ('ordinal','record_id')}
                item.update(has_draft=bool(dossier['attempts'] and dossier['attempts'][-1]['state']=='accepted'), review_status=review['status'])
                if entry['record_id'] in audit_records:
                    item['check_attention'] = any(c['status'] in ('flagged','needs_review','unavailable') for c in audit_records[entry['record_id']]['checks'])
                if reveal: item['outcome'] = entry['outcome']
                entries.append(item)
            value['sample'] = {k:v for k,v in manifest.items() if k not in ('entries','population','selected_counts')}
            value['sample'].update(entries=entries, target_labels_hidden=not bool(reveal), reveal=reveal)
            if reveal: value['sample'].update(population=manifest['population'], selected_counts=manifest['selected_counts'])
        return value

    def start(self, run, kind):
        self.store.summary(run)
        if kind == 'prepare' and self.store.archive(run)['labels'] is None:
            raise HTTPException(422, 'Dört sonuç grubunu seçmek için ayrı kaynak etiketleri gerekir. Etiketsiz taramada bütün dosyaların otomatik kontrolünü kullanabilirsiniz.')
        with self.p.lock:
            if self.p.evaluation_busy or self.p.active or self.p.preparing:
                raise HTTPException(429, 'Önce çalışan paket veya gerekçe sırasının tamamlanmasını bekleyin.')
            self.p.evaluation_busy = run
            self.state = {'id': str(uuid4()), 'run_id': run, 'kind': kind, 'state': 'running', 'processed': 0, 'total': 0, 'error': None}
        threading.Thread(target=self.work, args=(run,kind), daemon=True, name='researcher-evaluation').start()
        return dict(self.state)

    def work(self, run, kind):
        try:
            job = self.store.archive(run)
            if kind == 'prepare':
                try: manifest = self.manifest(run); evaluation.validate_selection(manifest, job)
                except Missing:
                    manifest = evaluation.select(job)
                    self.store.artifact({'id': manifest['id'], 'run_id': run, 'kind': 'sample', 'created_at': manifest['created_at'], 'manifest': manifest})
                self.state['total'] = manifest['actual_size']
                # The immutable selection is stored before any sampled packet is added.
                for entry in manifest['entries']:
                    if entry['record_id'] not in self.store.identities(run):
                        self.store.put(flow.build(self.p.runs.detail(job, entry['record_id'])))
                    self.state['processed'] += 1
                count = len(self.store.identities(run)); self.store.set_run(run, state='completed', total=count, processed=count)
            else:
                ids = self.store.identities(run); self.state['total'] = len(ids)
                replay = engine.scores(job['features']); results = []
                basis = self.store.evaluation_basis(run)
                for record in ids:
                    try:
                        dossier = self.store.get(run, record)
                        for reference in dossier['packet']['inference']['references']:
                            if reference != job['records'][job['index'][reference['transaction_id']]]:
                                raise ValueError('researcher_reference_changed')
                        result = evaluation.audit_dossier(dossier, replay[job['index'][record]])
                    except (ValueError, KeyError, OSError, Missing):
                        result = {'record_id': record, 'model_text_available': False, 'integrity_unavailable': True,
                                  'checks': [{'id': 'integrity', 'label': 'Kanıt bütünlüğü', 'status': 'unavailable', 'detail': 'Dosya doğrulanamadı; diğer kontroller başarılı sayılmadı.'}]}
                    results.append(result); self.state['processed'] += 1
                if basis != self.store.evaluation_basis(run): raise Conflict('researcher_audit_moving_basis')
                statuses = Counter(c['status'] for r in results for c in r['checks'])
                text_count = sum(r['model_text_available'] for r in results)
                self.store.artifact({'id': str(uuid4()), 'run_id': run, 'kind': 'audit', 'created_at': flow.now(),
                    'protocol_sha256': evaluation.protocol(), 'basis_sha256': basis, 'dossiers_checked': len(results),
                    'checker_sha256': evaluation.checker_identity(),
                    'actual_model_texts_checked': text_count, 'without_accepted_model_text': len(results)-text_count,
                    'unavailable_dossiers': sum(r.get('integrity_unavailable',False) for r in results),
                    'check_status_counts': dict(statuses), 'records_with_flags': sum(any(c['status'] in ('flagged','needs_review','unavailable') for c in r['checks']) for r in results),
                    'semantic_accuracy': None, 'legal_accuracy': None, 'expert_identity_verified': False, 'records': results})
            self.state.update(state='completed', finished_at=flow.now())
        except Exception as exc:
            self.state.update(state='failed', error='Kontrol tamamlanamadı. Girdi etiketlerini, protokolü ve kayıt bütünlüğünü kontrol edin.', failure_type=type(exc).__name__)
        finally:
            with self.p.lock: self.p.evaluation_busy = None


def register(app, pipeline):
    router = APIRouter(prefix='/api/operator/invoice-dossiers/runs/{identity}/evaluation')
    controller = Evaluation(pipeline) if pipeline else None
    app.state.invoice_evaluation = controller

    def ready():
        if not controller: raise HTTPException(503, 'Araştırmacı kontrolünün kayıt alanı kullanılamıyor.')
        return controller

    def checked(call):
        try: return call()
        except Missing: raise HTTPException(404, 'Önce bu taramanın araştırmacı örneklerini hazırlayın.') from None
        except Conflict: raise HTTPException(409, 'Gerekçe veya değerlendirme değişti. Güncel kaydı yeniden açın.') from None
        except (ValueError, KeyError, OSError): raise HTTPException(503, 'Araştırmacı kanıtları doğrulanamadı.') from None

    @router.get('')
    def status(identity: UUID): return checked(lambda: ready().status(str(identity)))

    @router.post('/prepare')
    def prepare(identity: UUID): return checked(lambda: ready().start(str(identity), 'prepare'))

    @router.post('/audit')
    def audit(identity: UUID): return checked(lambda: ready().start(str(identity), 'audit'))

    @router.post('/drafts')
    def drafts(identity: UUID):
        from .invoice_workflow_api import Drafts
        def action():
            c = ready(); manifest = c.manifest(str(identity))
            return c.p.start_drafts(str(identity), Drafts(record_ids=[r['record_id'] for r in manifest['entries']], max_items=40))
        return checked(action)

    @router.get('/record')
    def record(identity: UUID, record_id: str = Query(min_length=1, max_length=128)):
        return checked(lambda: ready().record(str(identity), record_id))

    @router.post('/reveal')
    def reveal(identity: UUID):
        def action():
            c = ready(); run = str(identity); manifest = c.manifest(run)
            old = c.revealed(run, manifest['id'])
            return old or c.store.artifact({'id': str(uuid4()), 'run_id': run, 'kind': 'reveal', 'created_at': flow.now(),
                'sample_id': manifest['id'], 'target_labels_revealed': True, 'scientifically_blinded': False})
        return checked(action)

    @router.get('/receipt')
    def receipt(identity: UUID, record_id: str = Query(min_length=1, max_length=128)):
        def action():
            c = ready(); run = str(identity)
            if record_id not in {r['record_id'] for r in c.manifest(run)['entries']}: raise Missing('researcher_record_missing')
            value = c.store.get(run,record_id)
            if not value['attempts']: raise Missing('researcher_receipt_missing')
            return JSONResponse(value['attempts'][-1], headers={'Content-Disposition':'attachment; filename="gercek-model-cagrisi.json"'})
        return checked(action)

    @router.post('/review')
    def review(identity: UUID, body: ResearchReview):
        def action():
            c = ready(); run = str(identity)
            with c.p.lock, c.store.connection():
                if c.p.active or c.p.evaluation_busy: raise HTTPException(429, 'Çalışan gerekçe veya kontrol işlemini bekleyin.')
                current = c.record(run, body.record_id); old = current['researcher_review']
                if current['basis_sha256'] != body.expected_basis_sha256 or old['id'] != body.expected_review_id:
                    raise Conflict('researcher_review_changed')
                value = flow.review_export({'reviewer': body.reviewer.strip(), 'notes': body.notes.strip(), 'answers': body.answers}, current['basis_sha256'])
                value.update(id=str(uuid4()), run_id=run, kind='research_review', created_at=flow.now(), record_id=body.record_id,
                    sample_id=c.manifest(run)['id'], basis_sha256=current['basis_sha256'], role='project_researcher', rubric=evaluation.RUBRIC,
                    status='researcher_form_complete' if value['status']=='self_reported_form_complete' else 'pending',
                    target_labels_revealed=bool(c.revealed(run,c.manifest(run)['id'])), previous_review_id=old['id'])
                c.store.artifact(value)
            return c.record(run,body.record_id)
        return checked(action)

    @router.get('/audit-export')
    def export_audit(identity: UUID):
        def action():
            value, stale = ready().audit(str(identity))
            if value is None: raise Missing('researcher_audit_missing')
            return JSONResponse({'snapshot': value, 'stale': stale}, headers={'Content-Disposition':'attachment; filename="otomatik-tutarlilik.json"'})
        return checked(action)

    @router.get('/bundle')
    def bundle(identity: UUID):
        def action():
            c = ready(); run = str(identity); manifest = c.manifest(run); revealed = bool(c.revealed(run,manifest['id']))
            status = c.status(run); status.pop('audit'); records = [c.record(run,r['record_id']) for r in manifest['entries']]
            rubric = StringIO(newline=''); writer = csv.writer(rubric)
            writer.writerow(['ordinal','record_id','role','rubric','basis_sha256','reviewer',*flow.CRITERIA,'notes'])
            for value in records: writer.writerow([value['ordinal'],value['record_id'],'project_researcher',evaluation.RUBRIC,value['basis_sha256'],'',*['pending']*5,''])
            buffer = BytesIO()
            with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as archive:
                archive.writestr('diagnostic-view.json', flow.canonical({'status':status,'records':records,'target_labels_revealed':revealed}))
                archive.writestr('researcher-rubric.csv', '\ufeff'+rubric.getvalue())
                archive.writestr('PROTOCOL.md', evaluation.PROTOCOL_PATH.read_bytes())
                archive.writestr('README.txt', 'Bu paket sonradan seçilmiş tanısal 40 örnektir; yeni bağımsız test veya genel doğruluk tahmini değildir.\n'
                    'Araştırmacı formu uzman değerlendirmesi değildir. Hukuki/anlamsal doğruluk yüzdesi hesaplanmaz.\n'
                    'Etiketler varsayılan olarak gizlenir. Açıldıktan sonra bu durum kayda geçer ve sonraki pakette görünür.\n'
                    'diagnostic-view.json ayrı bir sunum nesnesidir. source_packet_sha256 kaynak pakete aittir; view_sha256 kendi sunumunu doğrular.\n'
                    'CSV boş değerlendirme şablonudur; otomatik olarak doldurulmaz.\n')
                audit, stale = c.audit(run)
                if audit: archive.writestr('automatic-checks.json',flow.canonical({'snapshot':audit,'stale':stale}))
            return Response(buffer.getvalue(), media_type='application/zip', headers={'Content-Disposition':'attachment; filename="arastirmaci-kontrol-paketi.zip"'})
        return checked(action)

    app.include_router(router)
