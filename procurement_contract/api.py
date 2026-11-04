import json
from datetime import date
from fastapi import File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from procurement_legal.corpus import Corpus, CorpusError
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_grounding.runtime import explain
from procurement_reasoning.runtime import reason
from procurement_desktop import VERSION as APP_VERSION
from procurement_desktop.intake import contract_states
from .schemas import ContractRequest
from .sources import verify
from .runtime import review
from .examples import example


def register(app,sessions,lock,client_factory,review_factory=None):
    reviewer=review_factory or review
    @app.get('/api/operator/contracts/example')
    def template(): return JSONResponse(example(),headers={'Content-Disposition':'attachment; filename="sozlesme-ornek.json"'})

    @app.get('/api/operator/contracts/source')
    def source():
        try: return verify()
        except CorpusError: raise HTTPException(503,'Sözleşme hükmünün kaynak delili doğrulanamadı.') from None

    @app.post('/api/operator/contracts/import-preview')
    async def import_preview(file:UploadFile=File(...)):
        try:
            raw=await file.read(1024*1024+1)
            if len(raw)>1024*1024: raise ValueError('too_large')
            def unique(pairs):
                result={}
                for key,value in pairs:
                    if key in result: raise ValueError('duplicate_key')
                    result[key]=value
                return result
            data=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique)
            body=ContractRequest.model_validate(data)
            contract_states(body)
            return {'input':body.model_dump(mode='json',exclude_none=True)}
        except (ValueError,TypeError,UnicodeError,RecursionError,ValidationError): raise HTTPException(422,'Sözleşme JSON dosyası okunamadı. Alanları, tarihleri, tekrar eden kimlikleri ve 1 MB sınırını kontrol edin.') from None
        finally: await file.close()

    @app.post('/api/operator/contracts/review')
    def contract_review(body:ContractRequest):
        contract_states(body)
        try:
            corpus=Corpus(); source=verify()
            base_input=ReviewRequest(context=body.context,provider='template')
            result=analyze(base_input,corpus=corpus)
        except CorpusError: raise HTTPException(503,'Kaynak dosyaları doğrulanamadığı için sözleşme incelemesi hazırlanmadı.') from None
        generated=explain(result,'template')
        result['explanation']={'mode':'template_only','claims':generated['claims'],'attempts':0,
            'reason':'Fatura/ödeme kontrolleri ile sözleşme süreci sonuçları ayrı tutulur.','legal_validation':False,
            'semantic_validation':False,'generation_method':'bounded_evidence','checks':['finite_evidence_selection'],'telemetry':None}
        result['legal_reasoning']=reason(result,'template')
        locked=body.provider=='ollama'
        if locked and not lock.acquire(blocking=False): raise HTTPException(429,'Yerel model başka bir incelemeyi hazırlıyor. Tamamlandıktan sonra yeniden deneyin.')
        try: result['contract_review']=reviewer(body,result['analysis_sha256'],source,client_factory)
        finally:
            if locked: lock.release()
        snapshot={'input':base_input.model_dump(mode='json',exclude_none=True),'result':result,
                  'created_at':date.today().isoformat(),'app_version':APP_VERSION,'explainer_version':'procurement_contract_v1'}
        return {**result,'review_session_id':sessions.put(snapshot)}
