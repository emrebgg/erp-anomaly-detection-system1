import pytest
from fastapi.testclient import TestClient

from general_benchmark import service
from ledger_api.main import create_app
from ledger_api.store import Workspace


def test_new_source_endpoint_is_read_only_and_fails_closed_without_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(Workspace, 'dataset', lambda *_a, **_k: pytest.fail('No ledger dependency'))
    with TestClient(create_app(root=tmp_path)) as client:
        response = client.get('/api/research/prospective-benchmark')
        assert response.status_code == 503 and 'summary' not in response.json()
        monkeypatch.setattr(service, 'prospective_report', lambda root: {'version': 'adbench_prospective_v1'})
        assert client.get('/api/research/prospective-benchmark').json()['version'] == 'adbench_prospective_v1'
        assert client.post('/api/research/prospective-benchmark').status_code == 405


def test_new_source_endpoint_respects_expert_only_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/prospective-benchmark').status_code == 403
