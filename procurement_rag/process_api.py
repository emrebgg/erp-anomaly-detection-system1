"""Optional process-model drafts share the local model lock, not v1 receipts."""
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

from procurement_legal.corpus import Corpus, CorpusError
from . import process_rationales as policy


class ProcessRagRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    session_id: str = Field(pattern=r'^[a-f0-9-]{36}$')
    expected_analysis_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    expected_process_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    expected_process_rag_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    finding_id: str = Field(min_length=1,max_length=240)
    profile: Literal['standard','memory_saver']='standard'


def register(app,sessions,lock,client_factory):
    @app.post('/api/operator/process-rag-rationales')
    def create(body:ProcessRagRequest):
        from procurement_desktop.validation import validate_snapshot
        snapshot=sessions.get(body.session_id);result=snapshot['result'];old=result.get('process_rag_rationales')
        from procurement_desktop.history import is_historical
        if is_historical(result):
            raise HTTPException(409,'Eski motorla hazırlanmış incelemeye yeni açıklama eklenmez. Kayıtları yeniden inceleyin.')
        if (result['analysis_sha256']!=body.expected_analysis_sha256
                or result.get('process_review',{}).get('review_sha256')!=body.expected_process_sha256
                or (old['bundle_sha256'] if old else None)!=body.expected_process_rag_sha256):
            raise HTTPException(409,'Süreç açıklaması görüntülenen kayıt ve model incelemesiyle eşleşmedi.')
        if old and len(old['attempts'])>=policy.MAX_ATTEMPTS:
            raise HTTPException(413,'Bu incelemedeki süreç açıklaması deneme sınırına ulaşıldı.')
        try:
            corpus=Corpus();validate_snapshot(snapshot,corpus);policy.packet(result,body.finding_id,corpus)
        except CorpusError:
            raise HTTPException(503,'Mevzuat kaynakları doğrulanamadı. Süreç açıklaması hazırlanmadı.') from None
        except (ValueError,KeyError,TypeError):
            raise HTTPException(422,'Süreç bulgusu ve kaynak kanıtları doğrulanamadı.') from None
        if not lock.acquire(blocking=False):
            raise HTTPException(429,'Yerel model başka bir açıklama hazırlıyor. Tamamlanınca yeniden deneyin.')
        try:
            attempt=policy.generate(result,body.finding_id,client_factory,profile=body.profile,corpus=corpus)
            result['process_rag_rationales']=policy.append(result,attempt,corpus)
            token=sessions.put(snapshot)
        finally: lock.release()
        return {**result,'review_session_id':token}
