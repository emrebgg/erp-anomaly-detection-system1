import pytest
from fastapi.testclient import TestClient

from erpsim_context import grouped_service_v6
from ledger_api.main import create_app


@pytest.fixture
def api(monkeypatch, tmp_path):
    state = {"corrupt": False, "calls": 0, "constructed": 0}

    class Review:
        def __init__(self, root):
            state["constructed"] += 1

        def _check(self):
            state["calls"] += 1
            if state["corrupt"]:
                raise ValueError("changed package")

        def report_payload(self):
            self._check()
            return {"analysis_id": "a" * 64, "nested": {"metrics": {"tp": 3}}}

        def examples(self, outcome, page, page_size, model):
            self._check()
            return {"outcome": outcome, "page": page, "page_size": page_size, "model": model, "items": []}

        def evidence(self, document_id, model):
            self._check()
            if document_id == "missing":
                raise grouped_service_v6.GroupedDocumentNotFound(document_id)
            return {"document_id": document_id, "model": model, "score": .7}

    monkeypatch.setattr(grouped_service_v6, "GroupedReview", Review)
    with TestClient(create_app(root=tmp_path)) as client:
        yield client, state


def test_grouped_routes_forward_valid_requests_and_cache_reader(api):
    client, state = api
    assert client.get('/api/erpsim-grouped/report').status_code == 200
    result = client.get('/api/erpsim-grouped/examples?model=relation_cb_sqrt&outcome=fp&page=2&page_size=5')
    assert result.json() == {"outcome": "fp", "page": 2, "page_size": 5, "model": "relation_cb_sqrt", "items": []}
    assert client.get('/api/erpsim-grouped/evidence/doc?model=source_cb_sqrt').json()["model"] == "source_cb_sqrt"
    assert state["constructed"] == 1
    assert state["calls"] == 3


def test_failed_integrity_never_serves_cached_payload_and_can_recover(api):
    client, state = api
    assert client.get('/api/erpsim-grouped/report').status_code == 200
    state["corrupt"] = True
    for path in ["report", "examples", "evidence/doc"]:
        response = client.get('/api/erpsim-grouped/' + path)
        assert response.status_code == 503
        assert "analysis_id" not in response.json() and "score" not in response.json()
    state["corrupt"] = False
    assert client.get('/api/erpsim-grouped/report').status_code == 200
    assert state["constructed"] == 1


@pytest.mark.parametrize("suffix", ['examples?model=other', 'examples?outcome=other', 'examples?page=0',
    'examples?page_size=101', 'evidence/doc?model=other'])
def test_invalid_grouped_query_is_422_before_constructing_reader(api, suffix):
    client, state = api
    assert client.get('/api/erpsim-grouped/' + suffix).status_code == 422
    assert state["constructed"] == 0


def test_unknown_grouped_document_is_404(api):
    client, _state = api
    assert client.get('/api/erpsim-grouped/evidence/missing').status_code == 404
