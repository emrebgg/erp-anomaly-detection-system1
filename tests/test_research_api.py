"""Research endpoints are read-only, isolated and fail closed."""
import pytest
from fastapi.testclient import TestClient

from general_benchmark import service
from ledger_api.main import create_app
from ledger_api.store import Workspace


def test_research_routes_do_not_require_ledger_and_never_fall_back(tmp_path, monkeypatch):
    monkeypatch.setattr(Workspace, 'dataset', lambda *_a, **_kw: pytest.fail('Ledger must not be loaded'))
    monkeypatch.setattr(service, 'general_report', lambda root: {'training_labels_used': False})
    def broken(root):
        raise ValueError('snapshot hash differs')
    monkeypatch.setattr(service, 'hospital_report', broken)
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/general-benchmark').json() == {'training_labels_used': False}
        response = client.get('/api/research/hospital-procurement')
        assert response.status_code == 503 and 'report' not in response.json()
        assert client.post('/api/research/general-benchmark').status_code == 405


def test_missing_research_packages_are_explicit_503(tmp_path):
    with TestClient(create_app(root=tmp_path)) as client:
        assert client.get('/api/research/general-benchmark').status_code == 503
        assert client.get('/api/research/hospital-procurement').status_code == 503
        assert client.get('/api/research/bidcorpus').status_code == 503
