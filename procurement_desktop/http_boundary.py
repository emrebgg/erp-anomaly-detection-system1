"""Browser isolation and bounded request bodies for the local application."""
from tempfile import SpooledTemporaryFile
from urllib.parse import urlsplit

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


APP_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)
SAFE_METHODS = frozenset(('GET', 'HEAD', 'OPTIONS'))


def _origin(value):
    """Compare complete origins, including scheme and effective port."""
    parsed = urlsplit(value)
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
        raise ValueError('invalid_origin')
    port = parsed.port
    return parsed.scheme, parsed.hostname, port if port is not None else (443 if parsed.scheme == 'https' else 80)


class LocalBoundary(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        rejection = None
        if request.client and request.client.host not in ('127.0.0.1', '::1', 'testclient'):
            rejection = 'Bu sürüm yalnız aynı bilgisayarda kullanılabilir.'
        elif request.method not in SAFE_METHODS:
            origin = request.headers.get('origin')
            site = request.headers.get('sec-fetch-site', '').lower()
            try:
                same_origin = origin is not None and _origin(origin) == _origin(str(request.base_url))
            except ValueError:
                same_origin = False
            # CLI requests without browser metadata remain usable. Browser
            # cross-origin requests must never become trusted by omitting Origin.
            if (site == 'cross-site' or (origin is not None and not same_origin)
                    or (site == 'same-site' and not same_origin)):
                rejection = 'Bu işlem uygulamanın kendi penceresinden yapılmalıdır.'
        response = (JSONResponse({'detail': rejection}, status_code=403) if rejection
                    else await call_next(request))
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
        # Printable reports carry a stricter nonce policy of their own.
        response.headers.setdefault('Content-Security-Policy', APP_CSP)
        if request.url.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        elif 'text/html' in response.headers.get('content-type', ''):
            response.headers['Cache-Control'] = 'no-cache'
        return response


class BodyLimit:
    def __init__(self, app, backup_bytes=64 * 1024 * 1024):
        self.app = app
        self.backup_bytes = backup_bytes

    def limit_for(self, path):
        if path == '/api/operator/backup/preview':
            return self.backup_bytes + 1024 * 1024
        if path == '/api/operator/live-invoices/runs':
            return 64 * 1024 * 1024
        if path == '/api/focus/stream/upload':
            return 96 * 1024 * 1024 + 64 * 1024
        if path == '/api/erp-audit/runs/upload':
            return 24 * 1024 * 1024 + 64 * 1024
        if path == '/api/erp-audit/triage/import':
            return 16 * 1024 * 1024 + 64 * 1024
        if path.endswith('/import-preview'):
            return 2 * 1024 * 1024
        return 512 * 1024

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope.get('method') not in ('POST', 'PATCH', 'PUT', 'DELETE'):
            return await self.app(scope, receive, send)
        limit = self.limit_for(scope.get('path', ''))
        lengths = [v for k, v in scope.get('headers', ()) if k.lower() == b'content-length']
        try:
            declared = int(lengths[0]) if lengths else None
            valid = len(lengths) <= 1 and (declared is None or 0 <= declared <= limit)
        except ValueError:
            valid = False
        error = JSONResponse({'detail': 'İstek dosya boyutu sınırını aşıyor.'}, status_code=413)
        if not valid:
            return await error(scope, receive, send)
        # Check the actual bytes before routing. Raising inside request.json()
        # can be converted to 400 by the framework, or bypassed by an endpoint
        # that does not read its body. Large uploads spill to a bounded temp file.
        with SpooledTemporaryFile(max_size=1024 * 1024) as body:
            size = 0
            while True:
                message = await receive()
                if message['type'] == 'http.disconnect':
                    return
                if message['type'] != 'http.request':
                    continue
                chunk = message.get('body', b'')
                size += len(chunk)
                if size > limit:
                    return await error(scope, receive, send)
                body.write(chunk)
                if not message.get('more_body', False):
                    break
            if declared is not None and declared != size:
                return await JSONResponse({'detail': 'İstek gövdesi bildirilen boyutla eşleşmiyor.'}, status_code=400)(scope, receive, send)
            body.seek(0)
            remaining = size
            complete = False

            async def replay():
                nonlocal remaining, complete
                if complete:
                    return await receive()
                chunk = body.read(min(64 * 1024, remaining))
                remaining -= len(chunk)
                complete = remaining == 0
                return {'type': 'http.request', 'body': chunk, 'more_body': not complete}

            return await self.app(scope, replay, send)
