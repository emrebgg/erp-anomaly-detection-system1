"""Bounded, stateless invoice-rule demo, independent of trained artifact bundles."""
import json

from fastapi import APIRouter, HTTPException
from starlette.responses import JSONResponse

from invoice_benchmark.live import LiveInvoiceRequest, analyze, examples

MAX_BODY_BYTES = 256 * 1024
router = APIRouter(prefix='/api/invoice-controls', tags=['Live invoice controls'])


class InvoiceJSONLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        bounded_paths = ('/api/invoice-controls/analyze', '/api/procurement-legal/review', '/api/procurement-legal/import-preview')
        if scope.get('type') != 'http' or scope.get('method') != 'POST' or scope.get('path') not in bounded_paths:
            return await self.app(scope, receive, send)
        is_import = scope.get('path') == '/api/procurement-legal/import-preview'
        limit = 1024 * 1024 + 64 * 1024 if is_import else MAX_BODY_BYTES
        try:
            declared = int(dict(scope.get('headers', [])).get(b'content-length', b'0'))
            if declared < 0:
                raise ValueError
        except ValueError:
            return await JSONResponse({'detail': 'Geçersiz Content-Length.'}, status_code=400)(scope, receive, send)
        if declared > limit:
            return await JSONResponse({'detail': 'Aktarım isteği dosya sınırını aşıyor.' if is_import else 'Kontrol isteği en fazla 256 KiB olabilir.'}, status_code=413)(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            body.extend(message.get('body', b''))
            if len(body) > limit:
                return await JSONResponse({'detail': 'Aktarım isteği dosya sınırını aşıyor.' if is_import else 'Kontrol isteği en fazla 256 KiB olabilir.'}, status_code=413)(scope, receive, send)
            if not message.get('more_body', False):
                break
        sent = False

        def unique_keys(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError('JSON alanı tekrarlanamaz: ' + key)
                result[key] = value
            return result

        def finite_only(value):
            raise ValueError('JSON NaN/Infinity değeri içeremez.')

        try:
            if not is_import:
                json.loads(body, object_pairs_hook=unique_keys, parse_constant=finite_only)
        except (ValueError, UnicodeError) as exc:
            return await JSONResponse({'detail': 'Geçersiz JSON: ' + str(exc)}, status_code=422)(scope, receive, send)

        async def replay():
            nonlocal sent
            if sent:
                return {'type': 'http.disconnect'}
            sent = True
            return {'type': 'http.request', 'body': bytes(body), 'more_body': False}

        return await self.app(scope, replay, send)


@router.get('/examples')
def teaching_examples():
    return examples()


@router.post('/analyze')
def live_invoice_check(payload: LiveInvoiceRequest):
    try:
        return analyze(payload)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
