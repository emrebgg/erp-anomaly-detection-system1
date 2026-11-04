from datetime import date
import json
from fastapi import File, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from procurement_legal.corpus import Corpus, CorpusError
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_grounding.runtime import explain
from procurement_reasoning.runtime import reason
from procurement_desktop import VERSION as APP_VERSION
from procurement_legal.imports import ImportErrorDetail
from procurement_desktop.intake import budget_states
from .schemas import BudgetRequest
from .sources import verify
from .runtime import review
from .examples import example
from .imports import preview, template, MAX_FILE_BYTES, MAX_NORMALIZED_BYTES


def register(app, sessions, lock, client_factory):
    @app.get('/api/operator/budgets/example')
    def example_json(): return JSONResponse(example())

    @app.get('/api/operator/budgets/templates/{kind}')
    def excel_template(kind: str):
        if kind not in ('blank', 'example'): raise HTTPException(404, 'Şablon bulunamadı.')
        return Response(template(kind == 'example'), media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                        headers={'Content-Disposition': f'attachment; filename="yillik-alim-{kind}.xlsx"'})

    @app.get('/api/operator/budgets/source')
    def source():
        try: return verify()
        except CorpusError: raise HTTPException(503, 'Yıllık ödenek kontrolünün kaynakları doğrulanamadı.') from None

    @app.post('/api/operator/budgets/import-preview')
    async def import_preview(file: UploadFile = File(...)):
        try: return preview(await file.read(MAX_FILE_BYTES+1), file.filename)
        except ImportErrorDetail as exc: raise HTTPException(422, {'message': str(exc), 'issues': exc.issues}) from None
        finally: await file.close()

    @app.post('/api/operator/budgets/review')
    def budget_review(body: BudgetRequest):
        budget_states(body)
        if len(json.dumps(body.model_dump(mode='json', exclude_none=True), ensure_ascii=False).encode()) > MAX_NORMALIZED_BYTES:
            raise HTTPException(413, 'Yıllık bütçe incelemesi 256 KiB sınırını aşıyor; tam yıllık grupları ayrı dosyalarda inceleyin.')
        try:
            corpus = Corpus(); source = verify()
            base_input = ReviewRequest(context=body.context, provider='template')
            result = analyze(base_input, corpus=corpus)
        except CorpusError: raise HTTPException(503, 'Kaynak dosyaları doğrulanamadığı için inceleme hazırlanmadı.') from None
        generated = explain(result, 'template')
        result['explanation'] = {'mode': 'template_only', 'claims': generated['claims'], 'attempts': 0,
            'reason': 'Yıllık ödenek kontrolü diğer satın alma kontrollerinden ayrı hesaplandı.',
            'legal_validation': False, 'semantic_validation': False, 'generation_method': 'bounded_evidence',
            'checks': ['finite_evidence_selection'], 'telemetry': None}
        result['legal_reasoning'] = reason(result, 'template')
        locked = body.provider == 'ollama'
        if locked and not lock.acquire(blocking=False): raise HTTPException(429, 'Yerel model başka bir incelemeyi hazırlıyor. Tamamlanınca yeniden deneyin.')
        try: result['budget_review'] = review(body, result['analysis_sha256'], source, client_factory)
        finally:
            if locked: lock.release()
        snapshot = {'input': base_input.model_dump(mode='json', exclude_none=True), 'result': result,
                    'created_at': date.today().isoformat(), 'app_version': APP_VERSION, 'explainer_version': 'annual_procurement_budget_v1'}
        return {**result, 'review_session_id': sessions.put(snapshot)}
