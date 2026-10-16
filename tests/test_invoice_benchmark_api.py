"""Fail-closed API behavior for the separate labelled-invoice experiment."""
import pytest
from fastapi.testclient import TestClient

from invoice_benchmark.service import InvoiceCaseNotFound
from invoice_benchmark import service as invoice_service
from ledger_api.main import create_app
from ledger_api.store import Workspace


@pytest.fixture
def api(monkeypatch, tmp_path):
    state = {'constructed': 0, 'calls': [], 'init_error': None, 'corrupt': False}

    class FakeInvoiceBenchmarkService:
        def __init__(self, root):
            state['constructed'] += 1
            assert root == tmp_path
            if state['init_error'] is not None:
                raise state['init_error']

        def _check(self, name):
            state['calls'].append(name)
            if state['corrupt']:
                raise state['corrupt']

        def metadata(self):
            self._check('metadata')
            return {'analysis_id': 'a' * 64, 'dataset': {'synthetic': True}}

        def cases(self, outcome='all', q='', page=1, page_size=20):
            self._check('cases')
            return {'analysis_id': 'a' * 64, 'outcome': outcome, 'q': q,
                    'page': page, 'page_size': page_size, 'items': [], 'total': 0}

        def evidence(self, identity):
            self._check('evidence')
            if identity == 'missing':
                raise InvoiceCaseNotFound(identity)
            return {'analysis_id': 'a' * 64, 'event': {'transaction_id': identity}, 'features': {}}

        def control_cases(self):
            self._check('controls')
            return {'analysis_id': 'b' * 64, 'items': [], 'total': 0}

    monkeypatch.setattr(invoice_service, 'InvoiceBenchmarkService', FakeInvoiceBenchmarkService)
    monkeypatch.setattr(Workspace, 'dataset', lambda *_args, **_kwargs: pytest.fail('invoice benchmark must not load the default ledger dataset'))
    with TestClient(create_app(root=tmp_path)) as client:
        yield client, state


def test_invoice_routes_are_workspace_local_and_reuse_one_reader(api):
    client, state = api
    report = client.get('/api/invoice-benchmark/report')
    assert report.status_code == 200
    assert report.json()['dataset']['synthetic'] is True
    assert client.get('/api/invoice-benchmark/cases').json() == {
        'analysis_id': 'a' * 64, 'outcome': 'all', 'q': '', 'page': 1, 'page_size': 20, 'items': [], 'total': 0,
    }
    assert client.get('/api/invoice-benchmark/cases', params={
        'outcome': 'fn', 'q': 'BUY-5', 'page': 2, 'page_size': 50,
    }).json()['page_size'] == 50
    assert client.get('/api/invoice-benchmark/cases/TX42').status_code == 200
    assert client.get('/api/invoice-benchmark/controls').json()['analysis_id'] == 'b' * 64
    assert state['constructed'] == 1
    assert state['calls'] == ['metadata', 'cases', 'cases', 'evidence', 'controls']


@pytest.mark.parametrize('query', [
    'outcome=unknown', 'outcome=ALL', 'page=0', 'page=1.5', 'page_size=0', 'page_size=101',
    'q=' + ('x' * 201),
])
def test_invalid_case_filters_return_422_before_reader_initialization(api, query):
    client, state = api
    response = client.get('/api/invoice-benchmark/cases?' + query)
    assert response.status_code == 422
    assert state['constructed'] == 0
    assert state['calls'] == []


def test_only_unknown_case_is_404_and_reader_remains_usable(api):
    client, state = api
    assert client.get('/api/invoice-benchmark/report').status_code == 200
    missing = client.get('/api/invoice-benchmark/cases/missing')
    assert missing.status_code == 404
    assert 'analysis_id' not in missing.json()
    assert client.get('/api/invoice-benchmark/cases/TX42').status_code == 200
    assert state['constructed'] == 1


@pytest.mark.parametrize('error', [ValueError('bad frozen bytes'), KeyError('missing artifact key')])
def test_cached_integrity_errors_fail_closed_as_503_not_404(api, error):
    client, state = api
    assert client.get('/api/invoice-benchmark/report').status_code == 200
    state['corrupt'] = error
    for path in ('report', 'cases', 'cases/TX42', 'controls'):
        response = client.get('/api/invoice-benchmark/' + path)
        assert response.status_code == 503
        assert 'analysis_id' not in response.json()
        assert 'items' not in response.json()
    assert state['constructed'] == 1


@pytest.mark.parametrize('error', [OSError('bundle is not ready'), ValueError('manifest mismatch'), KeyError('manifest field')])
def test_missing_or_invalid_bundle_is_503_and_failed_constructor_is_not_cached(api, error):
    client, state = api
    state['init_error'] = error
    response = client.get('/api/invoice-benchmark/report')
    assert response.status_code == 503
    assert 'analysis_id' not in response.json()
    state['init_error'] = None
    assert client.get('/api/invoice-benchmark/report').status_code == 200
    assert state['constructed'] == 2
    assert state['calls'] == ['metadata']
