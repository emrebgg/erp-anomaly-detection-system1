"""Warm ERPsim requests verify once and fail closed, using only synthetic data."""
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from erpsim_context import service as erpsim_service
from ledger_api.main import create_app


DOCUMENT = "synthetic_run:doc:1"
REQUESTS = (
    ("report", "/api/erpsim-context/report"),
    ("examples", "/api/erpsim-context/examples?outcome=tp&page_size=5"),
    ("evidence", "/api/erpsim-context/evidence/synthetic_run%3Adoc%3A1"),
)


def _review(root):
    # Bypass disk loading while retaining the actual public review methods.
    review = erpsim_service.ErpsimReview.__new__(erpsim_service.ErpsimReview)
    review.root = root
    review.output = root / "outputs" / "synthetic_erpsim"
    review.version = "v1"
    review.selected = "catboost_sqrt"
    review.report = {
        "analysis_id": "a" * 64,
        "version": "erpsim_context_v1_utf8",
        "selected_model": review.selected,
        "candidates": [review.selected],
        "thresholds": {review.selected: 0.5},
        "scope_note": "Synthetic fixture; no experiment files loaded.",
        "limitations": ["Synthetic request contract test."],
        "payload_marker": "synthetic_cached_report_payload",
    }
    index = pd.Index([DOCUMENT, "synthetic_run:doc:2"], name="document_id")
    review.truth = pd.DataFrame({
        "is_fraud": [True, False],
        "source_rows": [1, 1],
        "positive_source_rows": [1, 0],
        "positive_scenarios": [["synthetic_positive"], []],
    }, index=index)
    review.predictions = pd.DataFrame({
        review.selected + "_score": [0.8, 0.1],
        review.selected + "_flag": [True, False],
    }, index=index)
    review.features = pd.DataFrame({"synthetic_input": [3.0, 1.0]}, index=index)
    review.source = pd.DataFrame({
        "document_id": list(index),
        "record_id": ["synthetic_record:1", "synthetic_record:2"],
        "source_row": [1, 2],
        "Label": ["synthetic_positive", "synthetic_negative"],
        "amount": [80.0, 10.0],
    })
    review.joined = review.truth.copy()
    review.joined["score"] = review.predictions[review.selected + "_score"]
    review.joined["flag"] = review.predictions[review.selected + "_flag"]
    review._set_outcomes(review.joined)
    review.assert_unchanged = Mock(name="verify_before_serving")
    return review


@pytest.fixture
def requests_fixture(tmp_path, monkeypatch):
    monkeypatch.delenv("EXPERT_REVIEW_ONLY", raising=False)
    review = _review(tmp_path)
    factory = Mock(name="construct_review", return_value=review)
    monkeypatch.setattr(erpsim_service, "ErpsimReview", factory)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        yield SimpleNamespace(client=client, review=review, factory=factory)


def _request_once(fixture, route, status):
    calls = fixture.review.assert_unchanged.call_count
    response = fixture.client.get(route)
    assert response.status_code == status, response.text
    assert fixture.review.assert_unchanged.call_count == calls + 1
    assert fixture.factory.call_count == 1
    return response


def test_each_public_endpoint_verifies_once_on_cold_and_repeated_warm_requests(requests_fixture):
    fixture = requests_fixture
    for _ in range(3):
        for endpoint, route in REQUESTS:
            response = _request_once(fixture, route, 200)
            payload = response.json()
            assert payload["analysis_id"] == fixture.review.report["analysis_id"]
            if endpoint == "report":
                assert payload["payload_marker"] == "synthetic_cached_report_payload"
            elif endpoint == "examples":
                assert payload["total"] == 1
                assert payload["items"][0]["document_id"] == DOCUMENT
                assert payload["items"][0]["score"] == 0.8
            else:
                assert payload["document_id"] == DOCUMENT
                assert payload["source_rows"][0]["record_id"] == "synthetic_record:1"
                assert payload["feature_values"] == {"synthetic_input": 3.0}
    fixture.factory.assert_called_once_with(fixture.review.root)
    assert fixture.review.assert_unchanged.call_count == 9


def test_cached_report_examples_and_evidence_are_never_served_after_verification_failure(requests_fixture):
    fixture = requests_fixture
    for _, route in REQUESTS:
        _request_once(fixture, route, 200)

    fixture.review.assert_unchanged.side_effect = ValueError("synthetic frozen artifact hash changed")
    for _, route in REQUESTS:
        response = _request_once(fixture, route, 503)
        assert set(response.json()) == {"detail"}
        assert "synthetic frozen artifact hash changed" in response.json()["detail"]
        for cached_value in (fixture.review.report["analysis_id"], "synthetic_cached_report_payload",
                             DOCUMENT, "synthetic_record:1", "synthetic_input"):
            assert cached_value not in response.text

    # Recovery still requires verification and retains the same cached reader.
    fixture.review.assert_unchanged.side_effect = None
    for _, route in REQUESTS:
        _request_once(fixture, route, 200)
    assert fixture.review.assert_unchanged.call_count == 9
    fixture.factory.assert_called_once_with(fixture.review.root)


@pytest.mark.parametrize("route", [
    "/api/erpsim-context/examples?model=unknown_frozen_model",
    "/api/erpsim-context/evidence/synthetic_run%3Adoc%3A1?model=unknown_frozen_model",
])
def test_unknown_models_remain_query_errors_without_duplicate_verification(requests_fixture, route):
    fixture = requests_fixture
    _request_once(fixture, REQUESTS[0][1], 200)
    calls = fixture.review.assert_unchanged.call_count
    response = fixture.client.get(route)
    assert response.status_code == 422
    assert response.json() == {"detail": "Unknown frozen ERPsim model"}
    assert fixture.review.assert_unchanged.call_count == calls
    assert fixture.factory.call_count == 1


def test_unknown_document_is_404_after_one_verification_on_the_warm_reader(requests_fixture):
    fixture = requests_fixture
    _request_once(fixture, REQUESTS[0][1], 200)
    response = _request_once(fixture, "/api/erpsim-context/evidence/unknown_synthetic_document", 404)
    assert set(response.json()) == {"detail"}
    assert "bulunamadı" in response.json()["detail"]


@pytest.mark.parametrize("route", [
    "/api/erpsim-context/report?version=v6",
    "/api/erpsim-context/examples?version=v6",
    "/api/erpsim-context/evidence/synthetic_run%3Adoc%3A1?version=v6",
])
def test_invalid_version_is_rejected_before_constructing_or_verifying_a_reader(requests_fixture, route):
    fixture = requests_fixture
    response = fixture.client.get(route)
    assert response.status_code == 422
    assert any(error["loc"] == ["query", "version"] for error in response.json()["detail"])
    fixture.factory.assert_not_called()
    fixture.review.assert_unchanged.assert_not_called()
