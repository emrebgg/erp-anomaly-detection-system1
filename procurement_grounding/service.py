"""Read-only research result and explicit, stateless evidence explanation."""
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from procurement_legal.corpus import CorpusError
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_legal.service import _llm_lock
from procurement_llm_study.core import read, file_sha
from .core import VERSION, EvidenceError
from .runtime import explain
from .study import verify

TRUSTED_PUBLICATION_SHA256 = '7e0d688a55da179e8163636eedf8e70d249a876976db0b34b0e6c61819bb0c17'


class ExplanationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    input: ReviewRequest
    expected_analysis_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')


def router(root):
    root = Path(root).resolve()
    api = APIRouter(prefix='/api/procurement-grounding', tags=['Procurement evidence'])

    @api.post('/explain')
    def explanation(body: ExplanationRequest):
        if body.input.model_case:
            raise HTTPException(422, 'Bu açıklama sipariş, fatura ve kabul kayıtlarıyla hazırlanır; model aktarımı için mevcut incelemeyi kullanın.')
        try:
            result = analyze(body.input)
        except CorpusError:
            raise HTTPException(503, 'Kaynak dosyaları doğrulanamadı.') from None
        if result['analysis_sha256'] != body.expected_analysis_sha256:
            raise HTTPException(409, 'Kayıtlar veya kaynaklar değişti. İncelemeyi yeniden hazırlayın.')
        locked = body.input.provider == 'ollama'
        if locked and not _llm_lock.acquire(blocking=False):
            raise HTTPException(429, 'Yerel model başka bir açıklama hazırlıyor. Tamamlandıktan sonra tekrar deneyin.')
        try:
            answer = explain(result, body.input.provider)
        except EvidenceError:
            raise HTTPException(422, 'Ölçü veya belge ilişkisi açıklama için doğrulanamadı. Asıl inceleme gözlemini kullanın.') from None
        finally:
            if locked:
                _llm_lock.release()
        return {**answer, 'analysis_sha256': result['analysis_sha256'], 'case_sha256': result['case_sha256']}

    def study_report():
        folder = root / 'docs/benchmarks' / VERSION
        try:
            if file_sha(folder / 'publication.json') != TRUSTED_PUBLICATION_SHA256:
                raise ValueError('unregistered_publication')
            plan = read(folder / 'plan.json')
            from procurement_desktop.history import LEGACY_ENGINE, LEGACY_CORPUS, verify_grounding_history
            if (plan['engine_sha256'], plan['corpus_registry_sha256']) == (LEGACY_ENGINE, LEGACY_CORPUS):
                verify_grounding_history(root)
            else:
                verify(folder)
            return read(folder / 'report.json')
        except (ValueError, OSError, KeyError, TypeError, IndexError):
            raise HTTPException(503, 'Açıklama deneyinin dosyaları veya kaynak sürümü doğrulanamadı.') from None

    @api.get('/study')
    def summary():
        report = study_report()
        keys = ('version', 'synthetic', 'expert_validated', 'independent_holdout', 'legal_accuracy',
                'semantic_accuracy', 'human_readability', 'cases', 'groups', 'active_cases', 'no_call_cases',
                'actual_attempts', 'unique_requests', 'deduplicated_reuses', 'arms', 'primary', 'preflight', 'typed_template', 'limits')
        return {**{key: report[key] for key in keys}, 'verified': True, 'archived': True,
                'report_sha256': file_sha(root / 'docs/benchmarks' / VERSION / 'report.json')}

    @api.get('/study/report')
    def download():
        study_report()
        return FileResponse(root / 'docs/benchmarks' / VERSION / 'report.json', media_type='application/json', filename='kanita-bagli-aciklama-deneyi.json')

    return api
