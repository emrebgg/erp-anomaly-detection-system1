from datetime import datetime, timezone
from hashlib import file_digest, sha256
from pathlib import Path
import threading
from uuid import UUID, uuid4
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from . import analysis, native, registry, explanations, performance, trial, research_desk


class Selection(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    dataset_ids:list[str]=Field(min_length=1,max_length=30)


class ExplanationRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    case_id:str=Field(min_length=1,max_length=512)
    analysis_sha256:str=Field(pattern=r'^[a-f0-9]{64}$')


class Runs:
    def __init__(self,storage=None):
        self.lock=threading.Lock(); self.job=None; self.reports={}; self.cancelled=threading.Event(); self.attempts={}
        self.previous_completed = None
        self.archive = None
        self.archive_lock = threading.Lock()
        self.cache=None
        self.storage_requested=storage is not None
        self.persistence={'state':'not_saved','reason':'Henüz saklanmış tamamlanmış analiz yok.'}
        if storage is not None:
            from .storage import Cache
            try:
                root=Path(storage).resolve();folder=root/'dataset-library'
                if not folder.resolve().is_relative_to(root):raise ValueError('Invalid cache location')
                self.cache=Cache(folder)
                payload=self.cache.read()
                if payload is not None:
                    self.job,self.reports,self.attempts=validate_snapshot(payload)
                    self.persistence={'state':'restored','reason':'Son saklanan analiz ve gerçek model yanıtları yeniden açıldı. Yeni model çağrısı yapılmadı.'}
            except (OSError,ValueError,KeyError,TypeError,RuntimeError):
                self.persistence={'state':'unavailable','reason':'Saklanan analiz bu kaynak ve motorla doğrulanamadı. Kaynakları yeniden analiz edin; önceki dosya korunur.'}

    def save_locked(self):
        if not self.job or self.job['status']!='completed':return
        if self.cache is None:
            if self.storage_requested:self.persistence={'state':'failed','reason':'Analiz saklama konumu kullanılamıyor. Kapatmadan analizi kanıtlarıyla indirin.'}
            return
        payload={'schema_version':1,'job':self.job,'reports':self.reports,
            'attempts':{dataset:list(values) for (identity,dataset),values in self.attempts.items() if identity==self.job['run_id']}}
        try:
            self.cache.write(payload)
            self.persistence={'state':'saved','reason':'Tamamlanan analiz ve model yanıtları bu bilgisayarda saklandı; uygulama yeniden açıldığında geri gelir.'}
        except (OSError,ValueError,TypeError):
            self.persistence={'state':'failed','reason':'Sonuç bu açılışta kullanılabilir; kalıcı dosyaya yazılamadı. Kapatmadan analizi kanıtlarıyla indirin.'}

    def start(self, ids):
        entries=[registry.spec(i) for i in ids]
        if len(set(ids))!=len(ids) or any(e is None or 'input_file' not in e or registry.path_for(e) is None for e in entries):
            raise HTTPException(422,'Seçilen kaynaklardan biri yok, tekrarlanıyor veya ayrı tam tarama ekranına ait.')
        if any(e.get('labels_available') and registry.path_for(e,'labels_file') is None for e in entries):
            raise HTTPException(422,'Etiketli kaynağın ayrı değerlendirme dosyası kurulumda yok.')
        with self.lock:
            if self.job and self.job['status']=='running':
                if self.job['dataset_ids']!=ids: raise HTTPException(409,'Başka bir çoklu analiz sürüyor. Bitmesini bekleyin veya durdurun.')
                return dict(self.job)
            if self.job and self.job['status']=='completed':
                self.previous_completed = (self.job, self.reports, self.attempts, self.persistence)
            self.cancelled=threading.Event(); self.reports={}; self.attempts={}
            self.persistence={'state':'not_saved','reason':'Yeni çalışma tamamlanınca saklanır; önceki tamamlanmış dosya korunur.'}
            self.job={'run_id':str(uuid4()),'status':'running','stage':'preparing','dataset_ids':ids,'active_dataset':None,
                      'processed':0,'total':sum(e['cases'] for e in entries),'datasets':[],
                      'started_at':datetime.now(timezone.utc).isoformat(),'engine_sha256':analysis.identity()}
            threading.Thread(target=self.work,args=(entries,),daemon=True,name='dataset-library').start()
            return dict(self.job)

    def work(self,entries):
        completed=0
        try:
            for entry in entries:
                if self.cancelled.is_set(): raise InterruptedError()
                with self.lock: self.job.update(active_dataset=entry['id'],stage='loading')
                def progress(stage,count):
                    with self.lock:
                        if self.cancelled.is_set(): raise InterruptedError()
                        self.job.update(stage=stage,processed=completed+count)
                report=analysis.run(entry,progress,self.cancelled)
                if report['engine_sha256']!=self.job['engine_sha256']: raise ValueError('Analiz motoru çalışma sırasında değişti.')
                completed+=entry['cases']
                with self.lock:
                    self.reports[entry['id']]=report
                    self.job['datasets'].append({k:v for k,v in report.items() if k not in ('rows',)})
                    self.job['processed']=completed
            with self.lock:
                if self.cancelled.is_set(): raise InterruptedError()
                self.job.update(status='completed',stage='completed',active_dataset=None)
                self.save_locked()
                self.previous_completed = None
        except InterruptedError:
            with self.lock: self.job.update(status='cancelled',stage='cancelled',datasets=[]); self.reports={}
        except Exception as exc:
            with self.lock: self.job.update(status='failed',stage='failed',error=str(exc)[:180],datasets=[]); self.reports={}

    def get(self,identity):
        with self.lock:
            job,_,receipts,persistence = self._view_locked(identity)
            archived = job is not self.job
            datasets=[]
            for report in job['datasets']:
                attempts=receipts.get((str(identity),report['dataset_id']),[])
                coverage=dict(report['coverage'])
                if attempts:
                    accepted=sum(a['state']=='accepted' for a in attempts)
                    calls=sum(a.get('attempt_count',1) for a in attempts)
                    coverage['llm']={'state':'executed_for_selected_case' if accepted else 'failed',
                                     'calls':calls,'accepted':accepted,
                                     'reason':f'{calls} gerçek model çağrısı; {accepted} kaynağa bağlı yazılı taslak. Bütün veri setinin LLM değerlendirmesi değildir.'}
                datasets.append({**report,'coverage':coverage})
            previous_id = self.previous_completed[0]['run_id'] if self.previous_completed and not archived else None
            return {**job,'datasets':datasets,'persistence':dict(persistence),
                    'previous_completed_run_id':previous_id,'archived':archived}

    def _view_locked(self, identity):
        if self.job and self.job['run_id'] == str(identity):
            return self.job, self.reports, self.attempts, self.persistence
        if self.archive and self.archive[0]['run_id'] == str(identity):
            return self.archive
        raise HTTPException(404, 'Bu çalışma bulunamadı. Kayıtlı analizlerden yeniden açabilirsiniz.')

    def open_archive(self, identity):
        if self.cache is None:
            raise HTTPException(404, 'Kayıtlı analiz bulunamadı.')
        # Only one archived run is held in memory, independently of the live job.
        with self.archive_lock:
            try:
                payload = self.cache.read(str(identity))
                if payload is None:
                    raise HTTPException(404, 'Kayıtlı analiz bulunamadı.')
                job, reports, attempts = validate_snapshot(payload)
            except (OSError, ValueError, KeyError, TypeError, RuntimeError):
                raise HTTPException(422, 'Kayıtlı analiz mevcut kaynaklar ve motorla doğrulanamadı.') from None
            with self.lock:
                if self.job and self.job['run_id'] == job['run_id']:
                    raise HTTPException(409, 'Bu çalışma güncel analiz olarak açık.')
                self.archive = (job, reports, attempts, {'state':'archived',
                    'reason':'Kaydedilmiş bulgular ve yanıtlar görüntüleniyor. Güncel çalışma ayrı olarak korunur.'})
        return {'run_id': job['run_id']}

    def restore_previous(self, identity):
        with self.lock:
            if not self.job or self.job['run_id'] != str(identity):
                raise HTTPException(404, 'Bu çalışma bulunamadı.')
            if self.job['status'] not in ('cancelled', 'failed') or self.previous_completed is None:
                raise HTTPException(409, 'Açılabilecek önceki tamamlanmış analiz yok.')
            self.job, self.reports, self.attempts, self.persistence = self.previous_completed
            self.previous_completed = None
            return {'run_id': self.job['run_id']}

    def dataset_snapshot(self,identity,dataset,*,active_only=False):
        with self.lock:
            job,reports,receipts,_ = self._view_locked(identity)
            if active_only and job is not self.job:
                raise HTTPException(409, 'Arşivdeki bir analizde yeni model açıklaması yazılamaz.')
            if job['status']!='completed': raise HTTPException(409,'Çalışmanın tamamı bitmeden kısmi sonuç kullanılmaz.')
            expected_engine=job['engine_sha256']; report=reports.get(dataset)
            attempts = list(receipts.get((str(identity),dataset),[]))
        if analysis.identity()!=expected_engine: raise HTTPException(409,'Analiz motoru değişti. Kaynakları yeniden analiz edin.')
        if report is None: raise HTTPException(404,'Bu veri seti çalışmada yok.')
        return report, attempts


def validate_snapshot(payload):
    """Admit only an authenticated completed snapshot of the same inputs/engine.

    Cache.read verifies the private local signature first. This gate checks
    the report/receipt relationships and current source identities; it never
    reruns a model or rewrites a historical response.
    """
    if not isinstance(payload,dict) or set(payload)!={'schema_version','job','reports','attempts'} or type(payload['schema_version']) is not int or payload['schema_version']!=1:
        raise ValueError('Invalid saved analysis')
    job,reports,attempts=payload['job'],payload['reports'],payload['attempts']
    if not isinstance(job,dict) or not isinstance(reports,dict) or not isinstance(attempts,dict):raise ValueError('Invalid saved analysis')
    identity=str(UUID(job['run_id']));ids=job['dataset_ids']
    if identity!=job['run_id'] or job['status']!='completed' or job['stage']!='completed' or job['engine_sha256']!=analysis.identity():
        raise ValueError('Saved analysis version mismatch')
    if not isinstance(ids,list) or not ids or any(type(d) is not str for d in ids) or len(set(ids))!=len(ids) or set(ids)!=set(reports) or not set(attempts)<=set(ids):
        raise ValueError('Invalid saved dataset selection')
    summaries=[];case_ids={};total=0
    for dataset in ids:
        entry=registry.spec(dataset);report=reports[dataset]
        if not entry or not entry.get('input_file') or not isinstance(report,dict):raise ValueError('Saved dataset unavailable')
        for field,checksum in (('input_file','input_sha256'),('labels_file','labels_sha256')):
            if field not in entry:continue
            path=registry.path_for(entry,field)
            if path is None:raise ValueError('Saved source unavailable')
            with path.open('rb') as stream:
                if file_digest(stream,'sha256').hexdigest()!=entry[checksum]:raise ValueError('Saved source mismatch')
        if (report['dataset_id']!=dataset or report['input_sha256']!=entry['input_sha256']
                or report['engine_sha256']!=job['engine_sha256'] or report['counts']['cases']!=entry['cases']
                or len(report['rows'])!=entry['cases']
                or registry.digest({k:v for k,v in report.items() if k!='analysis_sha256'})!=report['analysis_sha256']):
            raise ValueError('Saved report mismatch')
        case_ids[dataset]={row['case_id'] for row in report['rows']}
        if len(case_ids[dataset])!=entry['cases']:raise ValueError('Saved case identities mismatch')
        summaries.append({k:v for k,v in report.items() if k!='rows'});total+=entry['cases']
    if job['total']!=total or job['processed']!=total or job['datasets']!=summaries:raise ValueError('Saved completion mismatch')
    restored={}
    for dataset,values in attempts.items():
        if not isinstance(values,list):raise ValueError('Invalid saved model attempts')
        for receipt in values:
            if not isinstance(receipt,dict):raise ValueError('Invalid saved model receipt')
            if (receipt['case_id'] not in case_ids[dataset] or receipt['analysis_sha256']!=reports[dataset]['analysis_sha256']
                    or receipt['state'] not in ('accepted','failed') or receipt['legal_validation'] is not False
                    or receipt['semantic_validation'] is not False
                    or registry.digest({k:v for k,v in receipt.items() if k!='explanation_sha256'})!=receipt['explanation_sha256']):
                raise ValueError('Saved model receipt mismatch')
            count=receipt.get('attempt_count');responses=receipt.get('responses')
            if type(count) is not int or not 0<=count<=2 or not isinstance(responses,list) or len(responses)>count:
                raise ValueError('Saved generation count mismatch')
            if receipt['state']=='accepted' and (not receipt.get('response') or not receipt.get('binding_validation')):
                raise ValueError('Saved accepted response missing')
            if receipt['state']=='accepted' and (not isinstance(receipt['response'],dict) or count<1 or len(responses)!=count or receipt['response']!=responses[-1]
                    or receipt['response'].get('done') is not True or receipt['response'].get('done_reason')=='length'
                    or receipt['response'].get('model')!=receipt['request']['model']):
                raise ValueError('Saved complete model response mismatch')
        restored[(identity,dataset)]=values
    return job,reports,restored


def register(app, model_lock, client_factory,storage=None):
    runs=Runs(storage); router=APIRouter(prefix='/api/operator/dataset-library')

    @router.get('')
    def catalog():
        try: return {**registry.catalog(),'current_run_id':runs.job['run_id'] if runs.job else None,'persistence':dict(runs.persistence)}
        except (OSError,ValueError) as exc: raise HTTPException(503,str(exc)) from None

    @router.get('/history')
    def history(offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50)):
        if runs.cache is None:
            return {'runs': [], 'total': 0, 'offset': offset}
        try:
            return runs.cache.history(offset, limit)
        except (OSError, ValueError, OverflowError):
            raise HTTPException(503, 'Kayıtlı analizlerin listesi okunamadı.') from None

    @router.post('/history/{identity}/open')
    def open_history(identity: UUID):
        return runs.open_archive(identity)

    @router.get('/performance')
    def model_performance():
        try:
            sources = registry.catalog()
            with runs.lock:
                identity = runs.job['run_id'] if runs.job else None
            job = runs.get(identity) if identity else None
            if job and job['status'] == 'completed':
                runs.dataset_snapshot(identity, job['dataset_ids'][0])  # Current engine guard, no rescoring.
            with runs.lock:
                if (runs.job['run_id'] if runs.job else None) != identity:
                    raise HTTPException(409, 'Çalışma değişti. Başarım ekranını yenileyin.')
                attempts = {dataset: list(values) for (run, dataset), values in runs.attempts.items() if run == identity}
            value = performance.snapshot(sources, job, attempts)
            with runs.lock:
                if (runs.job['run_id'] if runs.job else None) != identity:
                    raise HTTPException(409, 'Çalışma değişti. Başarım ekranını yenileyin.')
            return analysis.wire(value)
        except (OSError, ValueError) as exc:
            raise HTTPException(503, str(exc)) from None

    @router.get('/research')
    def research_evidence():
        with runs.lock:
            active = {identity: report['analysis_sha256'] for identity, report in runs.reports.items()} if runs.job and runs.job['status'] == 'completed' else {}
            engine = runs.job.get('engine_sha256') if runs.job else None
        if engine and analysis.identity() != engine: active = {}
        try: return research_desk.load(active)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(503, str(exc)) from None

    @router.get('/performance/trial')
    def model_trial():
        try: return trial.load()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(503, str(exc)) from None

    @router.get('/performance/trial-v5')
    def model_trial_v5():
        try: return trial.load_v5()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(503, str(exc)) from None

    @router.get('/performance/cases')
    def performance_cases(run_id: UUID, dataset: str, outcome: Literal['tp','fp','tn','fn'],
                          offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
        report, _ = runs.dataset_snapshot(run_id, dataset)
        entry = registry.spec(dataset)
        if not report.get('evaluation') or not entry or not entry.get('labels_available'):
            raise HTTPException(422, 'Bu kaynak için etiketli ML değerlendirmesi yok.')
        try:
            return performance.outcome_cases(report, registry.load(entry, labels=True), outcome, offset, limit)
        except (OSError, ValueError, KeyError) as exc:
            raise HTTPException(422, 'Etiket ve karar kıyası doğrulanamadı: ' + str(exc)) from None

    @router.get('/datasets/{dataset}/input')
    def download(dataset:str):
        entry=registry.spec(dataset)
        if not entry or 'input_file' not in entry: raise HTTPException(404,'Kaynak bulunamadı.')
        try: registry.load(entry)
        except (OSError,ValueError) as exc: raise HTTPException(422,str(exc)) from None
        return FileResponse(registry.path_for(entry),media_type='application/gzip',filename=entry['input_file'])

    @router.post('/runs',status_code=202)
    def start(body:Selection): return runs.start(body.dataset_ids)

    @router.get('/runs/{identity}')
    def status(identity:UUID): return runs.get(identity)

    @router.post('/runs/{identity}/cancel')
    def cancel(identity:UUID):
        runs.get(identity)
        with runs.lock:
            if not runs.job or runs.job['run_id']!=str(identity): raise HTTPException(404,'Çalışma değişti.')
            if runs.job['status']=='running': runs.cancelled.set(); runs.job['stage']='cancelling'
        return runs.get(identity)

    @router.post('/runs/{identity}/restore-previous')
    def restore_previous(identity: UUID):
        return runs.restore_previous(identity)

    @router.get('/runs/{identity}/datasets/{dataset}')
    def report(identity:UUID,dataset:str,status:str='all',offset:int=Query(0,ge=0),limit:int=Query(80,ge=1,le=200),q:str=Query('',max_length=120)):
        result,_=runs.dataset_snapshot(identity,dataset)
        rows=[r for r in result['rows'] if (status=='all' or r['status']==status) and
              q.casefold() in (r['case_id']+' '+' '.join(f['title'] for f in r['findings'])).casefold()]
        return {**result,'rows':rows[offset:offset+limit],'total_filtered':len(rows),'offset':offset}

    @router.get('/runs/{identity}/datasets/{dataset}/export')
    def export(identity:UUID,dataset:str):
        result,attempts=runs.dataset_snapshot(identity,dataset)
        return {'analysis':result,'source':registry.spec(dataset),'explanations':attempts}

    def selected(identity,dataset,case_id,*,active_only=False):
        report,attempts=runs.dataset_snapshot(identity,dataset,active_only=active_only)
        entry=registry.spec(dataset)
        try:
            cases=registry.load(entry)['cases']
            case=next(c for c in cases if c['id']==case_id)
            row=next(r for r in report['rows'] if r['case_id']==case_id)
        except (StopIteration,OSError,ValueError): raise HTTPException(404,'Kaynak kaydı doğrulanamadı.') from None
        from .features import source_values,learning_values
        case={**case,'_dataset_id':entry['id'],'records':[{**r,'values':source_values(case,r)} for r in case.get('records',[])]}
        if 'learning_values' in case:case['learning_values']=learning_values(case,entry)
        wanted=set(case.get('learning_context_record_ids',[]))
        if case.get('learning_context_group_id'):
            wanted.update(r['id'] for c in cases if c['group_id']==case['learning_context_group_id'] for r in c.get('records',[]))
        if wanted:
            context=[r for c in cases for r in c.get('records',[]) if r['id'] in wanted]
            if {r['id'] for r in context}!=wanted:raise HTTPException(422,'Model bağlamının kaynak kayıtları eksik.')
            case['learning_context_records']=context
        return report,case,row,attempts

    @router.get('/runs/{identity}/datasets/{dataset}/case')
    def detail(identity:UUID,dataset:str,case_id:str=Query(min_length=1,max_length=512)):
        report,case,row,attempts=selected(identity,dataset,case_id)
        value=native.review(case) if case.get('module') else None
        attempts=[a for a in attempts if a['case_id']==case_id and a['analysis_sha256']==report['analysis_sha256']]
        latest = attempts[-1] if attempts else None
        explanation = next((a for a in reversed(attempts) if a['state'] == 'accepted'), latest)
        return {'case':case,'row':row,'analysis_sha256':report['analysis_sha256'],
                'explanation_current':explanation.get('explanation_engine_sha256')==explanations.engine_identity() if explanation else None,
                'latest_explanation_failure_code':latest.get('failure_code') if latest and latest['state']=='failed' else None,
                'native_result':value,'rag':explanations.legal_packet(case,value,row['findings']),'explanation':explanation}

    @router.post('/runs/{identity}/datasets/{dataset}/explain')
    def explain(identity:UUID,dataset:str,body:ExplanationRequest):
        report,case,row,_=selected(identity,dataset,body.case_id,active_only=True)
        if report['analysis_sha256']!=body.analysis_sha256: raise HTTPException(409,'Görüntülenen analiz değişti.')
        if not model_lock.acquire(blocking=False): raise HTTPException(429,'Yerel model başka bir açıklama hazırlıyor.')
        try:
            attempt=explanations.generate(case,row,report['analysis_sha256'],client_factory)
            with runs.lock:
                if not runs.job or runs.job['run_id']!=str(identity): raise HTTPException(409,'Açıklama hazırlanırken çalışma değişti. Önceki sonuç yeni çalışmaya eklenmedi.')
                runs.attempts.setdefault((str(identity),dataset),[]).append(attempt)
                runs.save_locked()
            return attempt
        except ValueError as exc: raise HTTPException(422,str(exc)) from None
        finally: model_lock.release()

    app.include_router(router)
