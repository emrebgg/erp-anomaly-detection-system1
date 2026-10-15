import pytest
from fastapi.testclient import TestClient
from ieee_benchmark import service, service_v2
from ledger_api.main import create_app


def test_ieee_versions_keep_separate_readers_and_fail_closed(monkeypatch, tmp_path):
    state = {'v1': 0, 'v2': 0, 'bad': False}

    class V1:
        def __init__(self, root):
            state['v1'] += 1

        def report_payload(self):
            return {'version': 'v1'}

    class V2:
        def __init__(self, root):
            state['v2'] += 1

        def report_payload(self):
            if state['bad']:
                raise ValueError('changed')
            return {'version': 'v2', 'independent_test': False}

        def examples(self, *args):
            return {'version': 'v2', 'args': list(args)}

        def evidence(self, row_id, mode, model):
            raise service.IeeeRowNotFound(row_id)

    monkeypatch.setattr(service, 'IeeeReview', V1)
    monkeypatch.setattr(service_v2, 'IeeeContextReview', V2)
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/ieee/report').json() == {'version': 'v1'}
        assert client.get('/api/ieee/report?version=v2').json()['independent_test'] is False
        assert client.get('/api/ieee/examples?version=v2&mode=recall90&model=mean_all').json()['args'] == ['fn', 1, 10, 'recall90', 'mean_all']
        assert client.get('/api/ieee/evidence/10?version=v2').status_code == 404
        state['bad'] = True
        assert client.get('/api/ieee/report?version=v2').status_code == 503
        assert client.get('/api/ieee/report').status_code == 200
        state['bad'] = False
        assert client.get('/api/ieee/report?version=v2').status_code == 200
        for path in ('report', 'examples', 'evidence/10'):
            assert client.get('/api/ieee/' + path + '?version=v3').status_code == 422
    assert state['v1'] == state['v2'] == 1
