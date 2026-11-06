from fastapi import HTTPException
from pydantic import Field
from threading import Lock

from procurement_legal.schemas import ReviewRequest
from procurement_desktop.intake import procurement_states
from procurement_desktop.validation import validate_snapshot
from .core import analyze
from .schemas import ProcessOptions


class ProcessRequest(ProcessOptions):
    session_id: str = Field(pattern=r'^[a-f0-9-]{36}$')
    expected_analysis_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    expected_process_sha256: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')


def register(app, sessions):
    process_lock=Lock()
    @app.get('/api/operator/process-example')
    def process_example():
        from .examples import demo
        data=demo()
        data['target']=ReviewRequest.model_validate(data['target']).model_dump(mode='json',exclude_none=True)
        data['options']=ProcessOptions.model_validate(data['options']).model_dump(mode='json')
        return data

    @app.post('/api/operator/process-review')
    def review_process(body: ProcessRequest):
        snapshot=sessions.get(body.session_id); result=snapshot['result']
        old=result.get('process_review')
        if result['analysis_sha256']!=body.expected_analysis_sha256 or (old['review_sha256'] if old else None)!=body.expected_process_sha256:
            raise HTTPException(409,'Süreç isteği görüntülenen incelemeyle eşleşmedi.')
        if body.reference: procurement_states(body.reference)
        options=ProcessOptions.model_validate(body.model_dump(exclude={'session_id','expected_analysis_sha256','expected_process_sha256'}))
        if not process_lock.acquire(blocking=False):
            raise HTTPException(429,'Başka bir süreç incelemesi hesaplanıyor. Tamamlandıktan sonra yeniden deneyin.')
        try:
            validate_snapshot(snapshot)
            review=analyze(ReviewRequest.model_validate(snapshot['input']),options,result['analysis_sha256'])
        except (ValueError,KeyError,TypeError) as exc:
            codes={'reference_context_mismatch':'Referans ve inceleme aynı ülke, kurum türü ve veri kökeninde olmalı.',
                'reference_overlaps_review_period':'Bütün referans süreçleri inceleme süreçlerinden önce tamamlanmış olmalı.',
                'reference_order_identity_overlap':'Aynı alıcı/sipariş kimliği referans ve incelemede birlikte kullanılamaz.',
                'reference_audit_after_current':'Referansın denetim tarihi incelemeden sonra olamaz.',
                'reference_size':'Referans dosyası işlem sınırını aşıyor.'}
            raise HTTPException(422,codes.get(str(exc),'Süreç ve referans kayıtları doğrulanamadı. Dosyaları ve tarihleri kontrol edin.')) from None
        finally:
            process_lock.release()
        result['process_review']=review
        # Replacing the model/process context invalidates explanations bound
        # to its prior hash; historical immutable sessions remain available.
        if old and old['review_sha256']!=review['review_sha256']:
            result.pop('process_rag_rationales',None)
        token=sessions.put(snapshot)
        return {**result,'review_session_id':token}
