"""Version routing must isolate v1 and v2 without silently falling back."""
import pytest
from fastapi.testclient import TestClient

from invoice_benchmark import pair_service_v2, service
from invoice_benchmark.service import InvoiceCaseNotFound
from ledger_api.main import create_app
from ledger_api.store import Workspace


@pytest.fixture
def api(tmp_path, monkeypatch):
    state = {'v1': 0, 'v2': 0, 'v2_error': False}

    def reader(version):
        class Reader:
            def __init__(self, root):
                assert root == tmp_path
                state[version] += 1

            def metadata(self):
                if version == 'v2' and state['v2_error']:
                    raise ValueError('pair evidence mismatch')
                return {'version': version, 'analysis_id': version * 32}

            def cases(self, outcome, q, page, page_size, topology='all'):
                return {'version': version, 'outcome': outcome, 'page': page, 'topology': topology, 'items': []}

            def control_cases(self):
                return {'version': version, 'items': []}

            def evidence(self, identity):
                if identity == 'missing':
                    raise InvoiceCaseNotFound(identity)
                return {'version': version, 'event': {'transaction_id': identity}}
        return Reader

    monkeypatch.setattr(service, 'InvoiceBenchmarkService', reader('v1'))
    monkeypatch.setattr(pair_service_v2, 'InvoicePairBenchmarkService', reader('v2'))
    monkeypatch.setattr(Workspace, 'dataset', lambda *_args, **_kwargs: pytest.fail('No default ledger dependency'))
    with TestClient(create_app(root=tmp_path)) as client:
        yield client, state


def test_readers_are_cached_separately_and_v1_remains_default(api):
    client, state = api
    assert client.get('/api/invoice-benchmark/report').json()['version'] == 'v1'
    assert client.get('/api/invoice-benchmark/report?version=v2').json()['version'] == 'v2'
    assert client.get('/api/invoice-benchmark/report?version=v1').json()['version'] == 'v1'
    for path in ('cases', 'controls', 'cases/TX42'):
        assert client.get('/api/invoice-benchmark/' + path + '?version=v2').json()['version'] == 'v2'
    assert state['v1'] == state['v2'] == 1


@pytest.mark.parametrize('path', ['report', 'cases', 'controls', 'cases/TX42'])
def test_unknown_version_is_422_and_does_not_construct_a_reader(api, path):
    client, state = api
    assert client.get('/api/invoice-benchmark/' + path + '?version=v4').status_code == 422
    assert state['v1'] == state['v2'] == 0


def test_bad_v2_does_not_fall_back_to_v1_or_break_v1(api):
    client, state = api
    state['v2_error'] = True
    response = client.get('/api/invoice-benchmark/report?version=v2')
    assert response.status_code == 503 and 'analysis_id' not in response.json()
    assert client.get('/api/invoice-benchmark/report').status_code == 200
    assert client.get('/api/invoice-benchmark/cases/missing?version=v2').status_code == 404


def test_family_filter_is_explicit_and_rejects_unknown_labels(api):
    client, state = api
    response = client.get('/api/invoice-benchmark/cases?version=v2&topology=T2_invoice_cycling')
    assert response.json()['topology'] == 'T2_invoice_cycling'
    assert client.get('/api/invoice-benchmark/cases?version=v2&topology=unknown').status_code == 422
    assert state['v2'] == 1
