"""Stateless API and request bounds, including bodies without Content-Length."""
import asyncio

from fastapi.testclient import TestClient
import pytest

from invoice_benchmark.live import examples
from ledger_api.invoice_controls import InvoiceJSONLimit, MAX_BODY_BYTES
from ledger_api.main import create_app
from ledger_api.store import Workspace


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv('EXPERT_REVIEW_ONLY', raising=False)
    monkeypatch.setattr(Workspace, 'dataset', lambda *_args, **_kwargs: pytest.fail('Live controls do not load trained datasets'))
    with TestClient(create_app(root=tmp_path)) as app:
        yield app, tmp_path


def test_operational_endpoint_works_without_model_bundles_and_saves_no_input(client):
    app, root = client
    samples = app.get('/api/invoice-controls/examples')
    assert samples.status_code == 200
    assert samples.json()['kind'] == 'authored_illustrative_inputs_not_accuracy_evaluation'
    value = samples.json()['items'][1]['payload']
    response = app.post('/api/invoice-controls/analyze', json=value)
    assert response.status_code == 200
    assert response.json()['findings'][0]['code'] == 'TOTAL_MISMATCH'
    assert response.json()['precision'] is None
    assert not (root / 'outputs').exists() and not (root / 'data').exists()


def test_invalid_input_is_422_with_no_stale_decision(client):
    app, _ = client
    value = examples()['items'][0]['payload']
    value['expected_decision'] = 'auto_approve'
    response = app.post('/api/invoice-controls/analyze', json=value)
    assert response.status_code == 422
    assert 'decision' not in response.json()


@pytest.mark.parametrize('body', [b'{', b'{"invoice":NaN}', b'{"invoice":Infinity}', b'{"total":"1","total":"2"}', b'\xff'])
def test_nonfinite_ambiguous_and_malformed_json_is_422(client, body):
    app, _ = client
    response = app.post('/api/invoice-controls/analyze', content=body, headers={'Content-Type': 'application/json'})
    assert response.status_code == 422
    assert 'decision' not in response.json()


def test_declared_and_streamed_oversize_requests_are_rejected(client):
    app, _ = client
    response = app.post('/api/invoice-controls/analyze', content=b'{}',
                        headers={'Content-Length': str(MAX_BODY_BYTES + 1), 'Content-Type': 'application/json'})
    assert response.status_code == 413
    response = app.post('/api/invoice-controls/analyze', content=b' ' * (MAX_BODY_BYTES + 1))
    assert response.status_code == 413


def test_body_limit_also_applies_when_content_length_is_absent():
    async def exercise():
        received, sent = [], []

        async def inner(scope, receive, send):
            received.append(await receive())

        chunks = iter([{'type': 'http.request', 'body': b'x' * MAX_BODY_BYTES, 'more_body': True},
                       {'type': 'http.request', 'body': b'x', 'more_body': False}])

        async def receive():
            return next(chunks)

        async def send(message):
            sent.append(message)

        await InvoiceJSONLimit(inner)({'type': 'http', 'method': 'POST', 'path': '/api/invoice-controls/analyze', 'headers': []}, receive, send)
        assert not received
        assert sent[0]['status'] == 413
    asyncio.run(exercise())


def test_review_only_mode_also_blocks_live_demo(tmp_path, monkeypatch):
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as app:
        assert app.get('/api/invoice-controls/examples').status_code == 403
        assert app.post('/api/invoice-controls/analyze', json=examples()['items'][0]['payload']).status_code == 403


@pytest.mark.parametrize('binding', ['ENGINE_SHA256', 'ADAPTER_SHA256'])
def test_engine_or_loaded_adapter_mismatch_fails_closed_as_503(client, monkeypatch, binding):
    from invoice_benchmark import live
    monkeypatch.setattr(live, binding, 'bad hash')
    response = client[0].post('/api/invoice-controls/analyze', json=examples()['items'][0]['payload'])
    assert response.status_code == 503 and 'decision' not in response.json()
