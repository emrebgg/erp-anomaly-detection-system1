import pytest
from fastapi.testclient import TestClient

from general_benchmark import service
from ledger_api.main import create_app
from ledger_api.store import Workspace


def test_literature_endpoint_fails_closed_and_remains_ledger_independent(tmp_path, monkeypatch):
    monkeypatch.setattr(Workspace, 'dataset', lambda *_a, **_k: pytest.fail('No ledger dependency'))
    with TestClient(create_app(root=tmp_path)) as client:
        response = client.get('/api/research/literature-benchmark')
        assert response.status_code == 503 and 'summary' not in response.json()
        monkeypatch.setattr(service, 'literature_report', lambda root: {'version': 'adbench_supervised_literature_v1'})
        assert client.get('/api/research/literature-benchmark').json()['version'] == 'adbench_supervised_literature_v1'
        assert client.post('/api/research/literature-benchmark').status_code == 405


def test_expert_only_mode_does_not_expose_new_research_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/literature-benchmark').status_code == 403
