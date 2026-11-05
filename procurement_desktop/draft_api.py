"""Generate a new unsaved snapshot; saved cases and prior session tokens stay intact."""
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

from procurement_legal.corpus import CorpusError
from procurement_reasoning import drafts
from .validation import validate_snapshot


class DraftRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    session_id: str = Field(pattern=r'^[a-f0-9-]{36}$')
    expected_analysis_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    expected_model_rationales_sha256: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')
    section: Literal['main', 'tender', 'contract', 'budget']
    finding_id: str = Field(min_length=1, max_length=240)
    argument_id: str = Field(min_length=1, max_length=240)
    execution_profile: Literal['standard', 'memory_saver'] = 'standard'


def register(app, sessions, lock, client_factory):
    @app.post('/api/operator/model-rationales')
    def create_draft(body: DraftRequest):
        snapshot = sessions.get(body.session_id)
        result = snapshot['result']
        current = result.get('model_rationales')
        if (result['analysis_sha256'] != body.expected_analysis_sha256
                or (current['bundle_sha256'] if current else None) != body.expected_model_rationales_sha256):
            raise HTTPException(409, 'Gerekçe isteği görüntülenen incelemeyle eşleşmedi.')
        try:
            validate_snapshot(snapshot)
            drafts.packet(result, body.section, body.finding_id, body.argument_id)
        except CorpusError:
            raise HTTPException(503, 'Mevzuat kaynakları doğrulanamadı. Gerekçe hazırlanmadı.') from None
        except (ValueError, KeyError, TypeError):
            raise HTTPException(422, 'Bu bulguda tarih ve kurum kapsamı doğrulanmış yeterli mevzuat dayanağı bulunamadı. Kayıtları yeniden inceleyin.') from None
        if current and len(current['attempts']) >= drafts.MAX_ATTEMPTS:
            raise HTTPException(413, 'Bu incelemedeki gerekçe denemeleri sınırına ulaşıldı. Sonucu kaydedip yeni bir inceleme hazırlayın.')
        if not lock.acquire(blocking=False):
            raise HTTPException(429, 'Yerel model başka bir gerekçe hazırlıyor. Tamamlandıktan sonra yeniden deneyin.')
        try:
            attempt = drafts.generate(result, body.section, body.finding_id, client_factory,
                                      argument_id=body.argument_id, execution_profile=body.execution_profile)
            result['model_rationales'] = drafts.append(result, attempt)
            token = sessions.put(snapshot)
        finally:
            lock.release()
        return {**result, 'review_session_id': token}
