import asyncio

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.testclient import TestClient

from procurement_desktop.http_boundary import BodyLimit, LocalBoundary


def browser_client():
    async def endpoint(request):
        return JSONResponse({'ok': True})
    app = Starlette(routes=[Route('/api/write', endpoint, methods=['POST', 'DELETE']),
                            Route('/', endpoint)])
    app.add_middleware(BodyLimit)
    app.add_middleware(LocalBoundary)
    return TestClient(app)


@pytest.mark.parametrize('headers', [
    {'Origin': 'http://['}, {'Origin': 'null'}, {'Origin': ''},
    {'Origin': 'https://testserver'}, {'Origin': 'http://testserver:81'},
    {'Origin': 'http://user@testserver'}, {'Origin': 'http://testserver/path'},
    {'Origin': 'http://testserver#fragment'}, {'Origin': 'http://testserver:bad'},
    {'Origin': 'http://unrelated.example'}, {'Sec-Fetch-Site': 'cross-site'},
    {'Sec-Fetch-Site': 'same-site'},
    {'Sec-Fetch-Site': 'cross-site', 'Origin': 'http://testserver'},
])
def test_browser_write_origins_fail_closed_without_server_errors(headers):
    response = browser_client().post('/api/write', json={}, headers=headers)
    assert response.status_code == 403
    assert response.headers['cache-control'] == 'no-store'
    assert response.headers['x-frame-options'] == 'DENY'


@pytest.mark.parametrize('headers', [
    {}, {'Origin': 'http://testserver'}, {'Origin': 'http://testserver:80'},
    {'Origin': 'http://TESTSERVER', 'Sec-Fetch-Site': 'same-origin'},
    {'Origin': 'http://testserver', 'Sec-Fetch-Site': 'same-site'},
])
def test_local_tools_and_same_origin_browser_requests_still_work(headers):
    assert browser_client().post('/api/write', json={}, headers=headers).status_code == 200


def test_interface_cannot_be_embedded_and_report_policy_is_preserved():
    c = browser_client()
    response = c.get('/')
    assert response.headers['x-frame-options'] == 'DENY'
    assert "frame-ancestors 'none'" in response.headers['content-security-policy']
    assert "script-src 'self'" in response.headers['content-security-policy']
    async def report(request):
        return Response('report', media_type='text/html',
                        headers={'Content-Security-Policy': "default-src 'none'; script-src 'nonce-report'"})
    app = Starlette(routes=[Route('/report', report)])
    app.add_middleware(LocalBoundary)
    response = TestClient(app).get('/report')
    assert response.headers['content-security-policy'] == "default-src 'none'; script-src 'nonce-report'"
    assert response.headers['cache-control'] == 'no-cache'


def exercise_body(chunks, *, headers=(), method='POST', disconnect=False):
    calls, messages, seen = [], [], []
    async def app(scope, receive, send):
        calls.append(True)
        while True:
            message = await receive()
            seen.append(message.get('body', b''))
            if not message.get('more_body'):
                break
        await Response('ok')(scope, receive, send)
    class SmallLimit(BodyLimit):
        def limit_for(self, path): return 8
    incoming = [{'type': 'http.request', 'body': b, 'more_body': i < len(chunks)-1}
                for i, b in enumerate(chunks)]
    if disconnect:
        incoming[-1]['more_body'] = True
        incoming.append({'type': 'http.disconnect'})
    async def receive():
        return incoming.pop(0)
    async def send(message): messages.append(message)
    scope = {'type': 'http', 'method': method, 'path': '/api/write', 'headers': headers}
    asyncio.run(SmallLimit(app)(scope, receive, send))
    status = next((m['status'] for m in messages if m['type'] == 'http.response.start'), None)
    return status, calls, b''.join(seen)


@pytest.mark.parametrize('headers', [[], [(b'content-length', b'2')]])
@pytest.mark.parametrize('method', ['POST', 'PATCH', 'PUT', 'DELETE'])
def test_streamed_or_false_small_length_cannot_bypass_body_limit(headers, method):
    status, calls, _ = exercise_body([b'1234', b'56789'], headers=headers, method=method)
    assert status == 413 and not calls


@pytest.mark.parametrize('lengths', [[b'9'], [b'-1'], [b'invalid'], [b'1', b'1']])
def test_invalid_declared_sizes_are_rejected_before_route(lengths):
    status, calls, _ = exercise_body([b'1'], headers=[(b'content-length', v) for v in lengths])
    assert status == 413 and not calls


def test_truncated_declared_body_and_disconnection_never_reach_route():
    status, calls, _ = exercise_body([b'12'], headers=[(b'content-length', b'3')])
    assert status == 400 and not calls
    status, calls, _ = exercise_body([b'12'], disconnect=True)
    assert status is None and not calls


@pytest.mark.parametrize('chunks', [[b''], [b'12345678'], [b'12', b'345', b'678']])
def test_accepted_bodies_replay_exact_original_bytes(chunks):
    status, calls, body = exercise_body(chunks)
    assert status == 200 and calls == [True] and body == b''.join(chunks)


def test_route_specific_upload_limits_remain_available():
    middleware = BodyLimit(None)
    assert middleware.limit_for('/api/operator/backup/preview') == 65 * 1024 * 1024
    assert middleware.limit_for('/api/operator/live-invoices/runs') == 64 * 1024 * 1024
    assert middleware.limit_for('/api/procurement-legal/import-preview') == 2 * 1024 * 1024
    assert middleware.limit_for('/api/write') == 512 * 1024


def test_built_web_index_has_no_inline_script():
    from pathlib import Path
    import re
    dist = Path(__file__).resolve().parents[1] / 'web' / 'dist'
    index = dist / 'index.html'
    if not index.is_file():
        pytest.skip('web/dist/index.html not built')
    html = index.read_text(encoding='utf-8')
    scripts = re.findall(r'<script\b([^>]*)>', html, flags=re.I)
    assert scripts and all('src=' in attrs for attrs in scripts)
    assert (dist / 'assets' / 'theme-init.js').is_file()
