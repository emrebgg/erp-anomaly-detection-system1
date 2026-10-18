import pytest
from fastapi.testclient import TestClient

from general_benchmark import service
from ledger_api.main import create_app


def test_repeat_endpoints_fail_closed_read_only_and_validated(tmp_path, monkeypatch):
    with TestClient(create_app(root=tmp_path)) as client:
        for path in ['/api/research/repeat-benchmark', '/api/research/repeat-benchmark/cases', '/api/research/repeat-benchmark/explanation/2026101831/a']:
            assert client.get(path).status_code == 503
            assert client.post(path).status_code == 405
        for query in ['cohort=0', 'outcome=unknown', 'page=0', 'limit=101']:
            assert client.get('/api/research/repeat-benchmark/cases?' + query).status_code == 422
        assert client.get('/api/research/repeat-benchmark/cases?cohort=999').status_code == 404
        assert client.get('/api/research/repeat-benchmark/explanation/999/a').status_code == 404
        monkeypatch.setattr(service, 'repeat_report', lambda root: {'version': 'repeat_benchmark_v1'})
        assert client.get('/api/research/repeat-benchmark').json()['version'] == 'repeat_benchmark_v1'


def test_repeat_expert_only_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/repeat-benchmark').status_code == 403
        assert client.get('/api/research/repeat-benchmark/cases').status_code == 403


def test_repeat_unknown_identity_maps_to_404(tmp_path, monkeypatch):
    def absent(*args):
        raise LookupError('not in cohort')
    monkeypatch.setattr(service, 'repeat_explanation', absent)
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/repeat-benchmark/explanation/2026101831/absent').status_code == 404
