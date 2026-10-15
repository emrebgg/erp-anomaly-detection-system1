import pytest
from fastapi.testclient import TestClient

from ledger_api.main import create_app
from payment_benchmark import service as payment_service


@pytest.fixture
def api(monkeypatch, tmp_path):
    state = {"corrupt": False, "calls": 0, "constructed": 0}

    class Review:
        def __init__(self, root):
            state["constructed"] += 1

        def _check(self):
            state["calls"] += 1
            if state["corrupt"]:
                raise ValueError("changed card package")

        def report_payload(self):
            self._check()
            return {"analysis_id": "p" * 64, "test_metrics": {"tp": 3}}

        def examples(self, outcome, page, page_size, model):
            self._check()
            return {"outcome": outcome, "page": page, "page_size": page_size, "model": model, "items": []}

        def evidence(self, row_id, model):
            self._check()
            if row_id == 999:
                raise payment_service.CardRowNotFound(row_id)
            return {"row_id": row_id, "model": model, "score": 0.7}

    monkeypatch.setattr(payment_service, "PaymentReview", Review)
    with TestClient(create_app(root=tmp_path)) as client:
        yield client, state


def test_payment_routes_forward_valid_requests_and_cache_reader(api):
    client, state = api
    report = client.get("/api/card-payments/report")
    assert report.status_code == 200
    assert report.json()["analysis_id"] == "p" * 64

    result = client.get(
        "/api/card-payments/examples?model=doc_source_xgb_onehot_none&outcome=fp&page=2&page_size=5"
    )
    assert result.status_code == 200
    assert result.json() == {
        "outcome": "fp", "page": 2, "page_size": 5,
        "model": "doc_source_xgb_onehot_none", "items": [],
    }

    evidence = client.get("/api/card-payments/evidence/42?model=doc_source_cb_nan_balanced")
    assert evidence.status_code == 200
    assert evidence.json() == {"row_id": 42, "model": "doc_source_cb_nan_balanced", "score": 0.7}
    assert state["constructed"] == 1
    assert state["calls"] == 3


def test_failed_integrity_never_serves_cached_payload_and_can_recover(api):
    client, state = api
    assert client.get("/api/card-payments/report").status_code == 200
    state["corrupt"] = True
    for path in ("report", "examples", "evidence/42"):
        response = client.get("/api/card-payments/" + path)
        assert response.status_code == 503
        assert "analysis_id" not in response.json()
        assert "score" not in response.json()
    state["corrupt"] = False
    assert client.get("/api/card-payments/report").status_code == 200
    assert state["constructed"] == 1


@pytest.mark.parametrize("suffix", [
    "examples?model=other",
    "examples?outcome=other",
    "examples?page=0",
    "examples?page_size=51",
    "evidence/42?model=other",
    "evidence/-1",
])
def test_invalid_payment_query_or_row_id_is_422_before_reader_creation(api, suffix):
    client, state = api
    response = client.get("/api/card-payments/" + suffix)
    assert response.status_code == 422
    assert state["constructed"] == 0


def test_unknown_payment_test_row_is_404(api):
    client, state = api
    response = client.get("/api/card-payments/evidence/999")
    assert response.status_code == 404
    assert state["constructed"] == 1
    assert state["calls"] == 1
