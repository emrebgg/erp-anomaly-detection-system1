"""Original BPI events -> scoped abstention -> actual, durable model draft."""
import gzip
import threading
from hashlib import file_digest,sha256
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter,HTTPException

from procurement_desktop import dataset_full as full
from . import analysis,explanations,registry
from .api import ExplanationRequest
from .storage import Cache


def project(result,case_id):
    row=next((r for r in result['rows'] if r['case_id']==case_id),None)
    source=next((c for c in result['cases'] if c['case_id']==case_id),None)
    if not row or not source or row['status']!='review_candidate':raise ValueError('Kaynağa bağlı BPI inceleme adayı bulunamadı.')
    records=[{'id':e['event_id'],'table':'BPI original events','values':e} for e in source['events']]
    valid={r['id'] for r in records}
    findings=[]
    for f in row['findings']:
        if not set(f['evidence_ids'])<=valid:raise ValueError('BPI olay dayanağı doğrulanamadı.')
        findings.append({**{k:f[k] for k in ('id','control','title','expected','observation','facts','evidence_ids','alternative')},
            'origin':'process_mining','status':'review_candidate','legal_verdict':'not_determined'})
    focused={e for f in findings for e in f['evidence_ids']}
    case={'id':case_id,'_dataset_id':'bpi2019','records':records,
        'values':{'scope':'Yalnız hesaplanan kontrol ve dayanak olayları; tam geçmiş ayrıca kaynak rapordadır.'},
        'events':[{'id':e['event_id'],'activity':e['activity'],'timestamp':e['timestamp'],'record_id':e['event_id']} for e in source['events'] if e['event_id'] in focused]}
    return case,{'case_id':case_id,'status':row['status'],'model_scored':False,'findings':findings}


def source_verified():
    path=full.source_path()
    if path is None:raise ValueError('BPI özgün kaynak dosyası yok.')
    opener=gzip.open if path.suffix=='.gz' else open
    with opener(path,'rb') as stream:
        if file_digest(stream,'sha256').hexdigest()!=full.SOURCE_SHA256:raise ValueError('BPI özgün kaynak kimliği değişti.')


class Evidence:
    def __init__(self,scanner,storage):
        self.scanner=scanner;self.attempts={};self.cache=None;self.save_lock=threading.Lock()
        if storage is not None:
            try:
                root=Path(storage).resolve();folder=root/'dataset-full'
                if not folder.resolve().is_relative_to(root):raise ValueError('Invalid BPI storage')
                self.cache=Cache(folder);payload=self.cache.read()
                if payload is not None:
                    job,attempts=self.validate(payload)
                    scanner.job=job;self.attempts[job['job_id']]=attempts
                    scanner.persistence={'state':'restored','reason':'Saklanan özgün BPI taraması ve model yanıtları yeniden açıldı; yeni tarama/model çağrısı yok.'}
            except (ValueError,OSError,KeyError,TypeError,RuntimeError):
                scanner.persistence={'state':'unavailable','reason':'Saklanan BPI sonucu bu kaynak ve sürümle doğrulanamadı; yeniden tarayın.'}
        scanner.completed_callback=self.save

    def validate(self,payload):
        if not isinstance(payload,dict) or set(payload)!={'kind','job','scan_job','attempts'} or payload['kind']!='bpi_full_v1':raise ValueError('Invalid BPI snapshot')
        job=payload['scan_job'];result=job['result'];attempts=payload['attempts']
        if job['status']!='completed' or str(UUID(job['job_id']))!=payload['job']['run_id'] or result['run_id']!=job['job_id']:
            raise ValueError('Invalid BPI completion')
        if result['engine_sha256']!=full.engine_identity() or result['input_sha256']!=full.SOURCE_SHA256:raise ValueError('BPI version mismatch')
        excluded=['analysis_sha256','executed_at','duration_seconds','run_id']
        if result['analysis_hash_excludes']!=excluded or full.demo.digest({k:v for k,v in result.items() if k not in excluded})!=result['analysis_sha256']:
            raise ValueError('BPI report mismatch')
        source_verified()
        if not isinstance(attempts,list):raise ValueError('Invalid BPI model receipts')
        for a in attempts:
            project(result,a['case_id'])
            if a['analysis_sha256']!=result['analysis_sha256'] or a['state'] not in ('accepted','failed') or registry.digest({k:v for k,v in a.items() if k!='explanation_sha256'})!=a['explanation_sha256']:
                raise ValueError('BPI model receipt mismatch')
            if a['legal_validation'] is not False or a['semantic_validation'] is not False:raise ValueError('Invalid BPI validation claim')
            count=a.get('attempt_count');responses=a.get('responses')
            if type(count) is not int or not 0<=count<=2 or not isinstance(responses,list) or len(responses)>count:
                raise ValueError('Invalid BPI generation count')
            if a['state']=='accepted' and (not a.get('binding_validation') or count<1 or len(responses)!=count
                or not isinstance(a.get('response'),dict) or a['response']!=responses[-1]
                or a['response'].get('done') is not True or a['response'].get('done_reason')=='length'
                or a['response'].get('model')!=a['request']['model'] or a.get('legal_scope')!='scope_abstention' or a.get('legal_sources')!=[]):
                raise ValueError('Invalid BPI accepted response')
        return job,attempts

    def save(self,job):
        # Serialize writes, never the scan/read lock. A newer completed run
        # writes after an older one; an obsolete callback cannot replace it.
        with self.save_lock:
            with self.scanner.lock:
                if not self.scanner.job or self.scanner.job['job_id']!=job['job_id']:return
                attempts=list(self.attempts.get(job['job_id'],[]))
                self.scanner.persistence={'state':'saving','reason':'Tarama tamamlandı; kaynak ve model kanıtları kalıcı kayda yazılıyor.'}
            try:
                if self.cache is None:raise OSError('BPI cache unavailable')
                source_verified()
                self.cache.write({'kind':'bpi_full_v1','job':{'run_id':job['job_id']},'scan_job':job,'attempts':attempts})
                state={'state':'saved','reason':'Tam BPI taraması ve model yanıtları bu bilgisayarda saklandı.'}
            except Exception:
                state={'state':'failed','reason':'BPI kalıcı kayda yazılamadı; kapatmadan rapor ve model yanıtlarını indirin.'}
            with self.scanner.lock:
                if self.scanner.job and self.scanner.job['job_id']==job['job_id']:self.scanner.persistence=state


def register(app,scanner,model_lock,client_factory,storage):
    evidence=Evidence(scanner,storage);router=APIRouter(prefix='/api/operator/dataset-full')

    @router.get('/{identity}/explanations')
    def attempts(identity:UUID):
        scanner.get(identity)
        with scanner.lock:
            if scanner.job['job_id']!=str(identity):raise HTTPException(404,'Bu tarama artık geçerli değil.')
            return {'attempts':list(evidence.attempts.get(str(identity),[])),'persistence':dict(scanner.persistence),
                'current_explanation_engine_sha256':explanations.engine_identity(),
                'current_source_adapter_sha256':sha256(Path(__file__).read_bytes()).hexdigest()}

    @router.post('/{identity}/explain')
    def explain(identity:UUID,body:ExplanationRequest):
        job=scanner.get(identity)
        if job['status']!='completed':raise HTTPException(409,'Tam BPI taraması bitmeden açıklama hazırlanmaz.')
        result=job['result']
        if result['engine_sha256']!=full.engine_identity() or result['analysis_sha256']!=body.analysis_sha256:raise HTTPException(409,'BPI taraması değişti; yeniden tarayın.')
        try:case,row=project(result,body.case_id)
        except ValueError as exc:raise HTTPException(422,str(exc)) from None
        if not model_lock.acquire(blocking=False):raise HTTPException(429,'Yerel model başka bir açıklama hazırlıyor.')
        try:
            receipt=explanations.generate(case,row,result['analysis_sha256'],client_factory)
            receipt['source_adapter_sha256']=sha256(Path(__file__).read_bytes()).hexdigest()
            receipt.pop('explanation_sha256',None);receipt['explanation_sha256']=registry.digest(analysis.wire(receipt))
            with scanner.lock:
                if not scanner.job or scanner.job['job_id']!=str(identity):raise HTTPException(409,'Açıklama hazırlanırken BPI taraması değişti; önceki yanıt yeni çalışmaya eklenmedi.')
                evidence.attempts.setdefault(str(identity),[]).append(receipt)
                completed=dict(scanner.job)
            evidence.save(completed)
            return receipt
        except ValueError as exc:raise HTTPException(422,str(exc)) from None
        finally:model_lock.release()

    app.include_router(router)
