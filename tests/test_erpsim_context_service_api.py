"""Read-only ERPsim review/API contracts using synthetic in-memory fixtures."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from erpsim_context import service as erpsim_service
from ledger_api.main import create_app


def _review(root):
    review = erpsim_service.ErpsimReview.__new__(erpsim_service.ErpsimReview)
    review.root = root
    review.output = root / "outputs" / "erpsim_context_v1"
    review.report = {
        "analysis_id": "a" * 64,
        "version": "erpsim_context_v1",
        "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None,
        "real_company_recall": None,
        "scope_note": "Publisher-labeled ERPsim synthetic evaluation.",
        "limitations": ["Previously seen run; development only."],
        "selected_model": "catboost_sqrt",
        "candidates": ["catboost_sqrt", "extra_trees"],
        "thresholds": {"catboost_sqrt": 0.5, "extra_trees": 0.75},
        "test": {"scenario_recall": [
            {"scenario": "invoice price alteration", "positive_documents": 1,
             "detected_documents": 1, "recall": 1.0},
        ]},
    }
    review.truth = pd.DataFrame({
        "is_fraud": [True, True, False],
        "source_rows": [2, 1, 1],
        "positive_source_rows": [1, 1, 0],
        "positive_scenarios": [["invoice price alteration"], ["duplicate payment"], []],
    }, index=pd.Index(["fraud_3:doc:1", "fraud_3:doc:2", "fraud_3:doc:3"], name="document_id"))
    review.predictions = pd.DataFrame({
        "catboost_sqrt_score": [np.float64(0.9), np.float64(0.2), np.float64(0.8)],
        "catboost_sqrt_flag": [True, False, True],
        "extra_trees_score": [np.float64(0.8), np.float64(0.1), np.float64(0.3)],
        "extra_trees_flag": [True, False, False],
    }, index=review.truth.index)
    review.features = pd.DataFrame({"document_role_count": [2, 1, 1], "amount_ratio": [np.nan, np.nan, 1.0]},
                                   index=review.truth.index)
    review.source = pd.DataFrame({
        "document_id": ["fraud_3:doc:1", "fraud_3:doc:1", "fraud_3:doc:2", "fraud_3:doc:3"],
        "source_row": [1, 2, 3, 4],
        "Label": ["InvoicePriceAlteration", "NonFraud", "DuplicatePayment", "NonFraud"],
        "amount": [np.float64(90.0), np.float64(np.nan), np.float64(40.0), np.float64(np.nan)],
    })
    review.selected = review.report["selected_model"]
    review.joined = review.truth.copy()
    review.joined["score"] = review.predictions[review.selected + "_score"]
    review.joined["flag"] = review.predictions[review.selected + "_flag"].astype(bool)
    review.joined["outcome"] = np.where(review.joined.is_fraud,
                                        np.where(review.joined.flag, "tp", "fn"),
                                        np.where(review.joined.flag, "fp", "tn"))
    review.assert_unchanged = lambda: None
    return review


def _stub_service(monkeypatch, review):
    monkeypatch.setattr(erpsim_service, "ErpsimReview", lambda _root: review)


def test_api_returns_json_scenario_arrays_and_sanitized_evidence(tmp_path, monkeypatch):
    review = _review(tmp_path)
    _stub_service(monkeypatch, review)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        report = client.get("/api/erpsim-context/report")
        examples = client.get("/api/erpsim-context/examples?outcome=tp&page=1&page_size=20")
        evidence = client.get("/api/erpsim-context/evidence/fraud_3%3Adoc%3A1")

    assert report.status_code == examples.status_code == evidence.status_code == 200
    assert report.json()["test"]["scenario_recall"] == [
        {"scenario": "invoice price alteration", "positive_documents": 1,
         "detected_documents": 1, "recall": 1.0},
    ]
    item = examples.json()["items"][0]
    assert item["positive_scenarios"] == ["invoice price alteration"]
    details = evidence.json()
    assert details["positive_scenarios"] == ["invoice price alteration"]
    assert details["source_rows_total"] == 2
    assert details["source_rows"][1]["amount"] is None
    assert details["feature_values"]["amount_ratio"] is None
    assert details["model_scores"]["catboost_sqrt"]["score"] == pytest.approx(0.9)


def test_missing_bundle_returns_503_without_fallback(tmp_path, monkeypatch):
    def unavailable(_root):
        raise FileNotFoundError("ERPsim output is missing")

    monkeypatch.setattr(erpsim_service, "ErpsimReview", unavailable)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        response = client.get("/api/erpsim-context/report")

    assert response.status_code == 503
    assert "missing" in response.json()["detail"].lower()


def test_unknown_document_returns_404_and_bad_query_returns_422(tmp_path, monkeypatch):
    review = _review(tmp_path)
    _stub_service(monkeypatch, review)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        missing = client.get("/api/erpsim-context/evidence/not-a-publisher-document")
        bad_outcome = client.get("/api/erpsim-context/examples?outcome=all")
        bad_page = client.get("/api/erpsim-context/examples?page=0")

    assert missing.status_code == 404
    assert bad_outcome.status_code == bad_page.status_code == 422


def test_review_only_mode_blocks_erpsim_api_and_redirects_erpsim_page(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERT_REVIEW_ONLY", "1")
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite"), follow_redirects=False) as client:
        api = client.get("/api/erpsim-context/report")
        page = client.get("/etiketli-erpsim")

    assert api.status_code == 403
    assert page.status_code == 307
    assert page.headers["location"] == "/uzman-incelemesi"


def test_cached_service_identity_change_returns_503(tmp_path, monkeypatch):
    review = _review(tmp_path)
    identity = {"value": "a" * 64}
    monkeypatch.setattr(erpsim_service, "verify", lambda *_: {"analysis_id": identity["value"]})
    del review.assert_unchanged
    _stub_service(monkeypatch, review)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        first = client.get("/api/erpsim-context/report")
        identity["value"] = "b" * 64
        second = client.get("/api/erpsim-context/report")

    assert first.status_code == 200
    assert second.status_code == 503
    assert "identity differs" in second.json()["detail"]


def test_model_inspection_filter_changes_examples_and_evidence_not_experiment_selection(tmp_path, monkeypatch):
    review = _review(tmp_path)
    review.report["selected_model"] = "lightgbm_sqrt"
    review.report["candidates"] = ["catboost_sqrt", "lightgbm_sqrt", "extra_trees", "tabicl_2"]
    review.report["thresholds"] = {
        "catboost_sqrt": 0.5, "lightgbm_sqrt": 0.55,
        "extra_trees": 0.75, "tabicl_2": 0.8,
    }
    review.predictions["lightgbm_sqrt_score"] = [0.9, 0.85, 0.1]
    review.predictions["lightgbm_sqrt_flag"] = [True, True, False]
    review.predictions["extra_trees_score"] = [0.2, 0.3, 0.2]
    review.predictions["extra_trees_flag"] = [False, False, False]
    review.predictions["tabicl_2_score"] = [0.2, 0.9, 0.9]
    review.predictions["tabicl_2_flag"] = [False, True, True]
    review.selected = "lightgbm_sqrt"
    review.joined["score"] = review.predictions["lightgbm_sqrt_score"]
    review.joined["flag"] = review.predictions["lightgbm_sqrt_flag"]
    review.joined["outcome"] = np.where(review.joined.is_fraud,
                                        np.where(review.joined.flag, "tp", "fn"),
                                        np.where(review.joined.flag, "fp", "tn"))
    _stub_service(monkeypatch, review)

    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        report = client.get("/api/erpsim-context/report")
        catboost_fp = client.get("/api/erpsim-context/examples?outcome=fp&model=catboost_sqrt")
        extra_trees_fn = client.get("/api/erpsim-context/examples?outcome=fn&model=extra_trees")
        catboost_evidence = client.get("/api/erpsim-context/evidence/fraud_3:doc:3?model=catboost_sqrt")
        extra_trees_evidence = client.get("/api/erpsim-context/evidence/fraud_3:doc:3?model=extra_trees")

    assert report.status_code == 200
    assert report.json()["selected_model"] == "lightgbm_sqrt"
    assert catboost_fp.status_code == extra_trees_fn.status_code == 200
    assert catboost_fp.json()["model"] == "catboost_sqrt"
    assert [row["document_id"] for row in catboost_fp.json()["items"]] == ["fraud_3:doc:3"]
    assert extra_trees_fn.json()["model"] == "extra_trees"
    assert {row["document_id"] for row in extra_trees_fn.json()["items"]} == {"fraud_3:doc:1", "fraud_3:doc:2"}
    cat_evidence = catboost_evidence.json()
    tree_evidence = extra_trees_evidence.json()
    assert cat_evidence["selected_model"] == "catboost_sqrt"
    assert tree_evidence["selected_model"] == "extra_trees"
    assert cat_evidence["experiment_selected_model"] == tree_evidence["experiment_selected_model"] == "lightgbm_sqrt"
    assert cat_evidence["flag"] is True and tree_evidence["flag"] is False
