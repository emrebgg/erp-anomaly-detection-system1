"""Optional RAG drafts bound to an immutable local review session."""
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

from procurement_legal.corpus import Corpus, CorpusError
from . import rationales


class RagDraftRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    session_id: str = Field(pattern=r'^[a-f0-9-]{36}$')
    expected_analysis_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    expected_rag_rationales_sha256: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')
    finding_id: str = Field(min_length=1, max_length=240)
    profile: Literal['standard', 'memory_saver'] = 'standard'


def register(app, sessions, lock, client_factory):
    @app.post('/api/operator/rag-rationales')
    def create_rag_draft(body: RagDraftRequest):
        from procurement_desktop.validation import validate_snapshot
        snapshot = sessions.get(body.session_id)
        result = snapshot['result']
        current = result.get('rag_rationales')
        if (result['analysis_sha256'] != body.expected_analysis_sha256
                or (current['bundle_sha256'] if current else None) != body.expected_rag_rationales_sha256):
            raise HTTPException(409, 'RAG isteği görüntülenen incelemeyle eşleşmedi.')
        if current and len(current['attempts']) >= rationales.MAX_ATTEMPTS:
            raise HTTPException(413, 'Bu incelemedeki RAG denemeleri sınırına ulaşıldı.')
        try:
            corpus = Corpus()
            validate_snapshot(snapshot, corpus)
            rationales.packet(result, body.finding_id, corpus)
        except CorpusError:
            raise HTTPException(503, 'Mevzuat kaynakları doğrulanamadı. RAG açıklaması hazırlanmadı.') from None
        except (ValueError, KeyError, TypeError):
            raise HTTPException(422, 'Bulgu ve kaynak kanıtları doğrulanamadı. İncelemeyi yeniden hazırlayın.') from None
        if not lock.acquire(blocking=False):
            raise HTTPException(429, 'Yerel model başka bir açıklama hazırlıyor. Tamamlandıktan sonra yeniden deneyin.')
        try:
            attempt = rationales.generate(result, body.finding_id, client_factory, profile=body.profile, corpus=corpus)
            result['rag_rationales'] = rationales.append(result, attempt, corpus)
            token = sessions.put(snapshot)
        finally:
            lock.release()
        return {**result, 'review_session_id': token}
