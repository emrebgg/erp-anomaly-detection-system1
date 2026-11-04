"""Installation readiness must include failed documents, excerpts and modules."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from procurement_desktop.app import create_app
from procurement_legal.corpus import Corpus


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


@pytest.mark.parametrize('part', ['document', 'excerpt'])
def test_failed_core_evidence_is_never_reported_ready(tmp_path, monkeypatch, corpus, part):
    damaged = deepcopy(corpus)
    collection = damaged.documents if part == 'document' else damaged.excerpts
    next(iter(collection.values()))['verified'] = False
    monkeypatch.setattr('procurement_desktop.app.Corpus', lambda: damaged)
    with TestClient(create_app(folder=tmp_path)) as client:
        response = client.get('/api/operator/health')
    assert response.status_code == 200
    assert response.json()['sources']['ready'] is False


@pytest.mark.parametrize('module', ['procurement_tender.sources', 'procurement_contract.sources'])
@pytest.mark.parametrize('failure', ['changed', 'missing'])
def test_module_registry_failure_is_reported_as_not_ready(tmp_path, monkeypatch, corpus, module, failure):
    monkeypatch.setattr('procurement_desktop.app.Corpus', lambda: corpus)
    if failure == 'changed':
        monkeypatch.setattr(module + '.REGISTRY_SHA256', '0' * 64)
    elif module == 'procurement_tender.sources':
        monkeypatch.setattr(module + '.REGISTRY', tmp_path / 'missing.json')
    else:
        monkeypatch.setattr(module + '.ROOT', tmp_path / 'missing')
    with TestClient(create_app(folder=tmp_path / 'records')) as client:
        response = client.get('/api/operator/health')
    assert response.status_code == 200
    assert response.json()['sources']['ready'] is False
    assert not list(tmp_path.rglob('missing.json'))


def test_intact_sources_are_ready_without_claiming_current_law(tmp_path, monkeypatch, corpus):
    monkeypatch.setattr('procurement_desktop.app.Corpus', lambda: corpus)
    with TestClient(create_app(folder=tmp_path)) as client:
        result = client.get('/api/operator/health').json()
    assert result['sources']['ready'] is True
    assert result['sources']['verified_documents'] == result['sources']['total_documents']
    assert result['legal_validation'] is False
