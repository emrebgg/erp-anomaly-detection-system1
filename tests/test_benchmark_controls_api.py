import pytest
from fastapi.testclient import TestClient

from general_benchmark import service
from ledger_api.main import create_app
from ledger_api.store import Workspace


def test_controls_missing_bundle_fails_closed_without_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(Workspace, 'dataset', lambda *_a, **_k: pytest.fail('No ledger dependency'))
    with TestClient(create_app(root=tmp_path)) as client:
        response = client.get('/api/research/benchmark-controls')
        assert response.status_code == 503 and 'summary' not in response.json()
        monkeypatch.setattr(service, 'controls_report', lambda root: {'version': 'adbench_controls_v1'})
        assert client.get('/api/research/benchmark-controls').json()['version'] == 'adbench_controls_v1'
        assert client.post('/api/research/benchmark-controls').status_code == 405


def test_controls_expert_only_guard(tmp_path, monkeypatch):
    monkeypatch.setenv('EXPERT_REVIEW_ONLY', '1')
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/benchmark-controls').status_code == 403
