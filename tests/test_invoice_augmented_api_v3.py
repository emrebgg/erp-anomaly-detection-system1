"""Third version stays isolated, fails closed and accepts namespaced identities."""
import pytest
from fastapi.testclient import TestClient

from invoice_benchmark import augmentation_service_v3, pair_service_v2, service
from invoice_benchmark.service import InvoiceCaseNotFound
from ledger_api.main import create_app
from ledger_api.store import Workspace


@pytest.fixture
def api(tmp_path, monkeypatch):
    state = {'v1': 0, 'v2': 0, 'v3': 0, 'broken': False}
    def reader(version):
        class Reader:
            def __init__(self, root):
                assert root == tmp_path
                state[version] += 1
            def metadata(self):
                if version == 'v3' and state['broken']:
                    raise ValueError('fresh network hash mismatch')
                return {'version': version}
            def cases(self, outcome, q, page, page_size, topology='all'):
                return {'version': version, 'topology': topology, 'outcome': outcome, 'items': []}
            def evidence(self, identity):
                if identity == 'missing': raise InvoiceCaseNotFound(identity)
                return {'version': version, 'transaction_id': identity}
            def control_cases(self): return {'version': version, 'items': []}
        return Reader
    monkeypatch.setattr(service, 'InvoiceBenchmarkService', reader('v1'))
    monkeypatch.setattr(pair_service_v2, 'InvoicePairBenchmarkService', reader('v2'))
    monkeypatch.setattr(augmentation_service_v3, 'AugmentedInvoiceService', reader('v3'))
    monkeypatch.setattr(Workspace, 'dataset', lambda *_a, **_k: pytest.fail('No ledger dependency'))
    with TestClient(create_app(root=tmp_path)) as client:
        yield client, state


def test_three_readers_cache_independently_and_legacy_default_stays_v1(api):
    client, state = api
    assert client.get('/api/invoice-benchmark/report').json()['version'] == 'v1'
    for version in ('v2', 'v3', 'v1', 'v3'):
        assert client.get('/api/invoice-benchmark/report?version=' + version).json()['version'] == version
    assert [state[name] for name in ('v1', 'v2', 'v3')] == [1, 1, 1]


def test_namespaced_case_family_filter_and_controls(api):
    client, _ = api
    response = client.get('/api/invoice-benchmark/cases/2026101621:TX000001?version=v3')
    assert response.json() == {'version': 'v3', 'transaction_id': '2026101621:TX000001'}
    response = client.get('/api/invoice-benchmark/cases?version=v3&topology=T2_invoice_cycling&outcome=fn')
    assert response.json()['outcome'] == 'fn' and response.json()['topology'] == 'T2_invoice_cycling'
    assert client.get('/api/invoice-benchmark/controls?version=v3').json()['version'] == 'v3'
    assert client.get('/api/invoice-benchmark/cases/missing?version=v3').status_code == 404


def test_broken_v3_has_no_fallback_and_does_not_break_v2(api):
    client, state = api
    state['broken'] = True
    response = client.get('/api/invoice-benchmark/report?version=v3')
    assert response.status_code == 503 and 'version' not in response.json()
    assert client.get('/api/invoice-benchmark/report?version=v2').status_code == 200
    assert client.get('/api/invoice-benchmark/report?version=v4').status_code == 422
