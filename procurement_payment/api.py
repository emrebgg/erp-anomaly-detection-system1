import json
from datetime import date
from typing import Literal
from fastapi import File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from procurement_legal.corpus import Corpus, CorpusError
from procurement_legal.engine import analyze
from procurement_legal.imports import preview, ImportErrorDetail
from procurement_legal.schemas import ReviewRequest
from procurement_grounding.runtime import explain
from procurement_reasoning.runtime import reason
from procurement_desktop import VERSION as APP_VERSION
from procurement_desktop.intake import procurement_states, payment_states
from .schemas import PaymentRequest
from .runtime import review
from .examples import example


def register(app, sessions, lock, client_factory, review_factory=None):
    reviewer = review_factory or review
    @app.get('/api/operator/payments/example')
    def template(kind: Literal['overallocated', 'balanced', 'unresolved', 'wrong_payee'] = 'overallocated'):
        value = PaymentRequest.model_validate(example(kind)).model_dump(mode='json', exclude_none=True)
        return JSONResponse(value, headers={'Content-Disposition': 'attachment; filename="odeme-mutabakat-ornek.json"'})

    @app.post('/api/operator/payments/import-preview')
    async def import_preview(file: UploadFile = File(...)):
        try:
            raw = await file.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024: raise ValueError('too_large')
            notices = []
            if (file.filename or '').lower().endswith('.xlsx'):
                original = preview(raw, file.filename)['input']
            else:
                def unique(pairs):
                    result = {}
                    for k, v in pairs:
                        if k in result: raise ValueError('duplicate_key')
                        result[k] = v
                    return result
                data = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique,
                                  parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
                if not isinstance(data, dict): raise ValueError('object_required')
                original = None
                if 'format' not in data:
                    body = ReviewRequest.model_validate(data)
                    procurement_states(body)
                    original = body.model_dump(mode='json')
            if original is not None:
                data = {k: original[k] for k in ('context', 'invoices', 'payments', 'payments_complete')}
                data.update(format='procurement_payment_v1', provider='template')
                notices = ['Standart satın alma dosyasından yalnız fatura/ödeme ve kurum bağlamı alındı. Sipariş/kabul/kalem kontrolleri İnceleme ekranındadır.',
                           'Banka hareketleri ve dağıtım bağlantıları bu dosyada bulunmaz; formdan veya mutabakat JSON dosyasından ekleyin.']
            body = PaymentRequest.model_validate(data)
            payment_states(body)
            normalized = body.model_dump(mode='json', exclude_none=True)
            if len(json.dumps(normalized, ensure_ascii=False).encode()) > 400 * 1024: raise ValueError('normalized_limit')
            return {'input': normalized, 'notices': notices}
        except (ValueError, TypeError, UnicodeError, RecursionError, ImportErrorDetail):
            raise HTTPException(422, 'Ödeme mutabakat dosyası okunamadı. JSON/standart Excel alanlarını, tarihleri, bağlantıları ve 1 MB sınırını kontrol edin.') from None
        finally: await file.close()

    @app.post('/api/operator/payments/review')
    def payment_review(body: PaymentRequest):
        payment_states(body)
        try:
            corpus = Corpus()
            base_input = ReviewRequest(context=body.context, provider='template')
            result = analyze(base_input, corpus=corpus)
        except CorpusError:
            raise HTTPException(503, 'Kaynak dosyaları doğrulanamadığı için inceleme hazırlanmadı.') from None
        generated = explain(result, 'template')
        result['explanation'] = {'mode': 'template_only', 'claims': generated['claims'], 'attempts': 0,
            'reason': 'Banka/ERP mutabakatı ayrı sürümlü kayıt kontrolüdür.', 'legal_validation': False,
            'semantic_validation': False, 'generation_method': 'bounded_evidence', 'checks': ['finite_evidence_selection'], 'telemetry': None}
        result['legal_reasoning'] = reason(result, 'template')
        locked = body.provider == 'ollama'
        if locked and not lock.acquire(blocking=False): raise HTTPException(429, 'Yerel model başka bir incelemeyi hazırlıyor. Tamamlanınca yeniden deneyin.')
        try: result['payment_review'] = reviewer(body, result['analysis_sha256'], corpus, client_factory)
        finally:
            if locked: lock.release()
        snapshot = {'input': base_input.model_dump(mode='json', exclude_none=True), 'result': result,
                    'created_at': date.today().isoformat(), 'app_version': APP_VERSION, 'explainer_version': 'procurement_payment_v1'}
        return {**result, 'review_session_id': sessions.put(snapshot)}
