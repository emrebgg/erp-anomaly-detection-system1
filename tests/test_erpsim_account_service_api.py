"""Synthetic artifact/API checks for versioned ERPsim review."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from erpsim_context import service as erpsim_service
from ledger_api.main import create_app


def _v2_review(root):
    review = erpsim_service.ErpsimReview.__new__(erpsim_service.ErpsimReview)
    review.root = root
    review.output = root / "outputs" / "erpsim_account_v2"
    review.version = "v2"
    review.report = {
        "analysis_id": "b" * 64,
        "version": "erpsim_account_v2",
        "scope_note": "Publisher-labeled ERPsim simulation; development and reused-run stress.",
        "limitations": ["Previously seen stress run."],
        "selected_model": "doc_context_cb",
        "candidates": [
            "doc_context_cb", "doc_account_cb", "doc_account_lgb",
            "row_context_cb_max", "row_context_cb_top2",
            "row_account_cb_max", "row_account_cb_top2",
            "row_account_xgb_max", "row_account_xgb_top2",
        ],
        "thresholds": {},
        "learner_specs": {
            "doc_context_cb": ["document", False, "catboost_sqrt"],
            "doc_account_cb": ["document", True, "catboost_sqrt"],
            "doc_account_lgb": ["document", True, "lightgbm_native"],
            "row_context_cb": ["row", False, "catboost_sqrt"],
            "row_account_cb": ["row", True, "catboost_sqrt"],
            "row_account_xgb": ["row", True, "xgboost_sqrt"],
        },
    }
    review.truth = pd.DataFrame({
        "is_fraud": [True, False], "source_rows": [3, 2],
        "positive_source_rows": [1, 0],
        "positive_scenarios": [["publisher scenario"], []],
    }, index=pd.Index(["fraud_3:doc:1", "fraud_3:doc:2"], name="document_id"))
    source = pd.DataFrame({
        "document_id": ["fraud_3:doc:1"] * 3 + ["fraud_3:doc:2"] * 2,
        "record_id": ["r1", "r2", "r3", "r4", "r5"],
        "source_row": [0, 1, 2, 3, 4],
        "Label": ["NonFraud", "Fraud", "NonFraud", "NonFraud", "NonFraud"],
        "amount": [10.0, 20.0, 30.0, 40.0, 50.0],
    })
    review.source = source
    review.row_predictions = pd.DataFrame({
        "row_context_cb_score": [0.20, 0.95, 0.70, 0.10, 0.30],
        "row_account_cb_score": [0.10, 0.40, 0.80, 0.40, 0.20],
        "row_account_xgb_score": [0.20, 0.50, 0.90, 0.15, 0.25],
    }, index=pd.Index(source.record_id, name="record_id"))
    document_scores = {
        "doc_context_cb": [0.80, 0.20],
        "doc_account_cb": [0.70, 0.30],
        "doc_account_lgb": [0.60, 0.40],
        "row_context_cb_max": [0.95, 0.30],
        "row_context_cb_top2": [0.825, 0.20],
        "row_account_cb_max": [0.80, 0.40],
        "row_account_cb_top2": [0.60, 0.30],
        "row_account_xgb_max": [0.90, 0.25],
        "row_account_xgb_top2": [0.70, 0.20],
    }
    predictions = {}
    for name in review.report["candidates"]:
        review.report["thresholds"][name] = 0.5
        predictions[name + "_score"] = document_scores[name]
        predictions[name + "_flag"] = np.asarray(document_scores[name]) >= 0.5
    review.predictions = pd.DataFrame(predictions, index=review.truth.index)
    review.features = {
        "document_context": pd.DataFrame({"context_document_signal": [10.0, 20.0]}, index=review.truth.index),
        "document_account": pd.DataFrame({"account_document_signal": [100.0, 200.0]}, index=review.truth.index),
        "row_context": pd.DataFrame({"context_row_signal": [1, 2, 3, 4, 5]}, index=review.row_predictions.index),
        "row_account": pd.DataFrame({"account_row_signal": [11, 12, 13, 14, 15]}, index=review.row_predictions.index),
    }
    review.selected = review.report["selected_model"]
    review.joined = review.truth.copy()
    review.joined["score"] = review.predictions[review.selected + "_score"]
    review.joined["flag"] = review.predictions[review.selected + "_flag"].astype(bool)
    review._set_outcomes(review.joined)
    review.assert_unchanged = lambda: None
    return review


def _v1_review(root):
    review = erpsim_service.ErpsimReview.__new__(erpsim_service.ErpsimReview)
    review.root = root
    review.output = root / "outputs" / "erpsim_context_v1_utf8"
    review.version = "v1"
    review.report = {
        "analysis_id": "a" * 64, "version": "erpsim_context_v1_utf8",
        "scope_note": "Original context experiment.", "limitations": [],
        "selected_model": "catboost_sqrt", "candidates": ["catboost_sqrt"],
        "thresholds": {"catboost_sqrt": 0.5},
    }
    review.truth = pd.DataFrame({
        "is_fraud": [True], "source_rows": [1], "positive_source_rows": [1],
        "positive_scenarios": [["scenario"]],
    }, index=pd.Index(["fraud_3:old"], name="document_id"))
    review.predictions = pd.DataFrame({
        "catboost_sqrt_score": [0.8], "catboost_sqrt_flag": [True],
    }, index=review.truth.index)
    review.features = pd.DataFrame({"old_feature": [1]}, index=review.truth.index)
    review.source = pd.DataFrame({"document_id": ["fraud_3:old"], "source_row": [0], "Label": ["Fraud"]})
    review.selected = "catboost_sqrt"
    review.joined = review.truth.copy()
    review.joined["score"] = review.predictions["catboost_sqrt_score"]
    review.joined["flag"] = review.predictions["catboost_sqrt_flag"]
    review._set_outcomes(review.joined)
    review.assert_unchanged = lambda: None
    return review


def _v3_review(root):
    review = _v2_review(root)
    review.output = root / "outputs" / "erpsim_source_v3"
    review.version = "v3"
    review.report = {
        **review.report,
        "analysis_id": "c" * 64,
        "version": "erpsim_source_v3",
        "selected_model": "doc_source_cb",
        "candidates": [
            "doc_source_cb", "doc_source_account_cb", "row_source_cb_max", "row_source_cb_top2",
            "row_source_account_cb_max", "row_source_account_cb_top2",
        ],
        "learner_specs": {
            "doc_source_cb": ["document", False, "catboost_sqrt"],
            "doc_source_account_cb": ["document", True, "catboost_sqrt"],
            "row_source_cb": ["row", False, "catboost_sqrt"],
            "row_source_account_cb": ["row", True, "catboost_sqrt"],
        },
        "thresholds": {},
    }
    review.row_predictions = pd.DataFrame({
        "row_source_cb_score": [0.20, 0.95, 0.70, 0.10, 0.30],
        "row_source_account_cb_score": [0.10, 0.40, 0.80, 0.40, 0.20],
    }, index=review.row_predictions.index)
    score_values = {
        "doc_source_cb": [0.80, 0.20],
        "doc_source_account_cb": [0.70, 0.30],
        "row_source_cb_max": [0.95, 0.30],
        "row_source_cb_top2": [0.825, 0.20],
        "row_source_account_cb_max": [0.80, 0.40],
        "row_source_account_cb_top2": [0.60, 0.30],
    }
    prediction = {}
    for candidate, values in score_values.items():
        review.report["thresholds"][candidate] = 0.5
        prediction[candidate + "_score"] = values
        prediction[candidate + "_flag"] = np.asarray(values) >= 0.5
    review.predictions = pd.DataFrame(prediction, index=review.truth.index)
    review.selected = review.report["selected_model"]
    review.joined = review.truth.copy()
    review.joined["score"] = review.predictions[review.selected + "_score"]
    review.joined["flag"] = review.predictions[review.selected + "_flag"].astype(bool)
    review._set_outcomes(review.joined)
    return review


def test_row_candidate_evidence_uses_own_features_and_keeps_focus_in_source_cap(tmp_path):
    review = _v2_review(tmp_path)
    details = review.evidence("fraud_3:doc:1", "row_context_cb_top2")
    assert details["selected_model"] == "row_context_cb_top2"
    assert details["experiment_selected_model"] == "doc_context_cb"
    assert details["model_input_unit"] == "source_row"
    assert details["pooling_rule"] == "top_two_mean"
    assert details["focus_record_id"] == "r2"
    assert details["contributing_record_ids"] == ["r2", "r3"]
    assert details["feature_values"] == {"context_row_signal": 2}
    assert [row["record_id"] for row in details["source_rows"]] == ["r2", "r3", "r1"]
    assert [row["inspection_score"] for row in details["source_rows"]] == [0.95, 0.7, 0.2]
    # The document outcome is not copied onto source rows as an alarm label.
    assert all("alarm" not in row for row in details["source_rows"])


def test_document_account_evidence_uses_document_matrix_and_never_claims_row_pooling(tmp_path):
    review = _v2_review(tmp_path)
    details = review.evidence("fraud_3:doc:1", "doc_account_cb")
    assert details["model_input_unit"] == "document"
    assert details["pooling_rule"] == "document"
    assert details["focus_record_id"] is None
    assert details["contributing_record_ids"] == []
    assert details["feature_values"] == {"account_document_signal": 100}
    assert [row["source_row"] for row in details["source_rows"]] == [0, 1, 2]
    assert all(row["inspection_score"] is None for row in details["source_rows"])


def test_v1_default_and_version_caches_are_isolated_and_selection_is_immutable(tmp_path, monkeypatch):
    v1, v2 = _v1_review(tmp_path), _v2_review(tmp_path)
    calls = []

    def factory(_root, version="v1"):
        calls.append(version)
        return v1 if version == "v1" else v2

    monkeypatch.setattr(erpsim_service, "ErpsimReview", factory)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        default = client.get("/api/erpsim-context/report")
        v2_report = client.get("/api/erpsim-context/report?version=v2")
        explicit_v1 = client.get("/api/erpsim-context/report?version=v1")
        inspected = client.get("/api/erpsim-context/evidence/fraud_3%3Adoc%3A1?version=v2&model=row_account_xgb_max")
        bad_version = client.get("/api/erpsim-context/report?version=v6")
        unknown_model = client.get("/api/erpsim-context/examples?version=v2&model=not_a_candidate")

    assert default.status_code == explicit_v1.status_code == v2_report.status_code == inspected.status_code == 200
    assert default.json()["analysis_id"] == explicit_v1.json()["analysis_id"] == "a" * 64
    assert v2_report.json()["analysis_id"] == "b" * 64
    assert inspected.json()["selected_model"] == "row_account_xgb_max"
    assert inspected.json()["experiment_selected_model"] == "doc_context_cb"
    assert v2.report["selected_model"] == "doc_context_cb"
    assert bad_version.status_code == unknown_model.status_code == 422
    assert calls.count("v1") == calls.count("v2") == 1


def test_v3_review_uses_source_output_and_shared_v2_evidence_loader(tmp_path, monkeypatch):
    visited = []
    monkeypatch.setattr(erpsim_service, "verify", lambda _root, output: {
        "analysis_id": "c" * 64, "version": "erpsim_source_v3",
    })
    monkeypatch.setattr(erpsim_service.ErpsimReview, "_load_v2",
                        lambda self: visited.append((self.version, self.output.name)))

    review = erpsim_service.ErpsimReview(tmp_path, version="v3")

    assert review.version == "v3"
    assert review.output == tmp_path / "outputs" / "erpsim_source_v3_complete"
    assert visited == [("v3", "erpsim_source_v3_complete")]


def test_v1_v2_v3_api_caches_and_model_identity_are_independent(tmp_path, monkeypatch):
    v1, v2, v3 = _v1_review(tmp_path), _v2_review(tmp_path), _v3_review(tmp_path)
    calls = []
    reviews = {"v1": v1, "v2": v2, "v3": v3}

    def factory(_root, version="v1"):
        calls.append(version)
        return reviews[version]

    monkeypatch.setattr(erpsim_service, "ErpsimReview", factory)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        default = client.get("/api/erpsim-context/report")
        v2_response = client.get("/api/erpsim-context/report?version=v2")
        v3_response = client.get("/api/erpsim-context/report?version=v3")
        v3_model = client.get(
            "/api/erpsim-context/evidence/fraud_3%3Adoc%3A1?version=v3&model=row_source_cb_top2")
        unknown_model = client.get("/api/erpsim-context/examples?version=v3&model=row_source_cb_lgb_max")
        invalid_version = client.get("/api/erpsim-context/report?version=v6")

    assert default.status_code == v2_response.status_code == v3_response.status_code == v3_model.status_code == 200
    assert default.json()["analysis_id"] == "a" * 64
    assert v2_response.json()["analysis_id"] == "b" * 64
    assert v3_response.json()["analysis_id"] == "c" * 64
    assert v3_model.json()["selected_model"] == "row_source_cb_top2"
    assert v3_model.json()["experiment_selected_model"] == "doc_source_cb"
    assert v3_model.json()["model_input_unit"] == "source_row"
    assert unknown_model.status_code == invalid_version.status_code == 422
    assert calls.count("v1") == calls.count("v2") == calls.count("v3") == 1


def test_missing_v2_is_503_without_falling_back_to_v1(tmp_path, monkeypatch):
    v1 = _v1_review(tmp_path)

    def factory(_root, version="v1"):
        if version == "v2":
            raise FileNotFoundError("v2 artifact bundle is missing")
        return v1

    monkeypatch.setattr(erpsim_service, "ErpsimReview", factory)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        default = client.get("/api/erpsim-context/report")
        missing = client.get("/api/erpsim-context/report?version=v2")
        still_v1 = client.get("/api/erpsim-context/report")

    assert default.status_code == still_v1.status_code == 200
    assert missing.status_code == 503
    assert missing.json()["detail"].find("missing") >= 0
