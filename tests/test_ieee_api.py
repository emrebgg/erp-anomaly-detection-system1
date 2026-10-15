"""HTTP validation and fail-closed boundaries for the separate IEEE experiment."""
import pytest
from fastapi.testclient import TestClient

from ieee_benchmark import service as ieee_service
from ledger_api.main import create_app


MODELS = (
    "selected", "catboost_baseline_gpu", "catboost_sqrt_gpu",
    "catboost_balanced_gpu", "lightgbm_weight10", "lightgbm_balanced",
    "mean_all", "max_all",
)
MODES = ("balanced80", "precision90", "recall90")


@pytest.fixture
def api(monkeypatch, tmp_path):
    state = {"corrupt": False, "constructor_error": False, "calls": 0,
             "constructed": 0, "seen": []}

    class Review:
        def __init__(self, root):
            state["constructed"] += 1
            assert root == tmp_path
            if state["constructor_error"]:
                raise ValueError("IEEE package not published yet")

        def _check(self):
            state["calls"] += 1
            if state["corrupt"]:
                raise ValueError("changed IEEE package")

        def report_payload(self):
            self._check()
            return {"analysis_id": "a" * 64, "system2_used": False}

        def examples(self, outcome, page, page_size, mode, model):
            self._check()
            result = {"outcome": outcome, "page": page, "page_size": page_size,
                      "mode": mode, "model": model, "items": []}
            state["seen"].append(result)
            return result

        def evidence(self, row_id, mode, model):
            self._check()
            if row_id == 999:
                raise ieee_service.IeeeRowNotFound(row_id)
            return {"row_id": row_id, "mode": mode, "model": model, "score": .7}

    monkeypatch.setattr(ieee_service, "IeeeReview", Review)
    with TestClient(create_app(root=tmp_path)) as client:
        yield client, state


def test_defaults_forward_and_reader_is_reused_but_checked_each_request(api):
    client, state = api
    assert client.get("/api/ieee/report").json() == {
        "analysis_id": "a" * 64, "system2_used": False,
    }
    examples = client.get("/api/ieee/examples")
    assert examples.status_code == 200
    assert examples.json() == {
        "outcome": "fn", "page": 1, "page_size": 10,
        "mode": "balanced80", "model": "selected", "items": [],
    }
    evidence = client.get("/api/ieee/evidence/0")
    assert evidence.status_code == 200
    assert evidence.json() == {
        "row_id": 0, "mode": "balanced80", "model": "selected", "score": .7,
    }
    assert state["constructed"] == 1
    assert state["calls"] == 3


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("model", MODELS)
def test_all_frozen_policy_and_candidate_names_forward_without_swapping(api, mode, model):
    client, state = api
    result = client.get("/api/ieee/examples", params={
        "mode": mode, "model": model, "outcome": "fp", "page": 2, "page_size": 50,
    })
    assert result.status_code == 200
    assert result.json() == {
        "outcome": "fp", "page": 2, "page_size": 50,
        "mode": mode, "model": model, "items": [],
    }
    evidence = client.get("/api/ieee/evidence/42", params={"mode": mode, "model": model})
    assert evidence.status_code == 200
    assert evidence.json() == {"row_id": 42, "mode": mode, "model": model, "score": .7}
    assert state["calls"] == 2
    assert state["constructed"] == 1


@pytest.mark.parametrize("suffix", [
    "examples?model=other", "examples?model=mean_all_extra",
    "examples?mode=other", "examples?mode=RECALL90", "examples?outcome=all",
    "examples?outcome=other", "examples?page=0", "examples?page=1.5",
    "examples?page_size=0", "examples?page_size=51",
    "evidence/42?model=other", "evidence/42?mode=other",
    "evidence/-1", "evidence/1.5", "evidence/not-a-row",
])
def test_invalid_requests_are_422_before_reader_creation(api, suffix):
    client, state = api
    assert client.get("/api/ieee/" + suffix).status_code == 422
    assert state["constructed"] == 0
    assert state["calls"] == 0


def test_changed_package_hides_cached_data_and_recovers_on_all_public_routes(api):
    client, state = api
    assert client.get("/api/ieee/report").status_code == 200
    state["corrupt"] = True
    for path in ("report", "examples", "evidence/42"):
        response = client.get("/api/ieee/" + path)
        assert response.status_code == 503
        assert "changed IEEE package" in response.json()["detail"]
        assert "analysis_id" not in response.json()
        assert "score" not in response.json()
        assert "items" not in response.json()
    state["corrupt"] = False
    for path in ("report", "examples", "evidence/42"):
        assert client.get("/api/ieee/" + path).status_code == 200
    assert state["constructed"] == 1
    assert state["calls"] == 7


def test_constructor_failure_is_not_cached_and_next_request_can_retry(api):
    client, state = api
    state["constructor_error"] = True
    response = client.get("/api/ieee/report")
    assert response.status_code == 503
    assert state["calls"] == 0
    state["constructor_error"] = False
    assert client.get("/api/ieee/report").status_code == 200
    assert state["constructed"] == 2
    assert state["calls"] == 1


def test_unknown_holdout_row_is_404_and_does_not_poison_cached_reader(api):
    client, state = api
    assert client.get("/api/ieee/report").status_code == 200
    response = client.get("/api/ieee/evidence/999")
    assert response.status_code == 404
    assert "score" not in response.json()
    assert client.get("/api/ieee/evidence/42").status_code == 200
    assert state["constructed"] == 1
    assert state["calls"] == 3
