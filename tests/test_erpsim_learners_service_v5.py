from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from erpsim_context import learners_service_v5 as service_v5
from erpsim_context.models_v5 import CANDIDATES, PARAMETERS, DocumentLearner
from erpsim_context.service import ErpsimReview
from ledger_api.main import create_app


DOCS = pd.Index(["fraud_3:synthetic:1", "fraud_3:synthetic:2"], name="document_id")
SCHEMA = {"categorical": ["src_vendor"], "numeric": ["src_amount"]}
THRESHOLDS = {name: 0.4 + i * 0.01 for i, name in enumerate(CANDIDATES)}


class _Estimator:
    def __init__(self, params):
        self.params = dict(params)

    def get_params(self):
        return dict(self.params)


def _data():
    return pd.DataFrame({
        "src_vendor": ["V1", "V2"],
        "src_amount": [10.0, 20.0],
    }, index=DOCS)


def _score(name):
    position = CANDIDATES.index(name)
    return np.array([0.4 + position * 0.01, 0.8 + position * 0.01])


def _model(name, *, wrong_name=False, wrong_schema=False, wrong_params=False):
    # Construct a real DocumentLearner instance without training any estimator.
    model = DocumentLearner.__new__(DocumentLearner)
    model.name = "tampered" if wrong_name else name
    model.columns = ["src_vendor", "src_amount", "extra"] if wrong_schema else ["src_vendor", "src_amount"]
    model.categorical = list(SCHEMA["categorical"])
    model.training_rows = 10
    model.training_positives = 2
    params = dict(PARAMETERS[name]["params"])
    if wrong_params:
        key = next(iter(params))
        params[key] = "tampered"
    model.model = _Estimator(params)
    model.scores = lambda _data, candidate=name: _score(candidate)
    return model


def _fixture(monkeypatch, tmp_path, *, model_mutation=None, report_mutation=None, source_mutation=None,
             prediction_mutation=None):
    truth = pd.DataFrame({
        "is_fraud": [True, False],
        "source_rows": [2, 1],
        "positive_source_rows": [1, 0],
        "positive_scenarios": [["SyntheticScenario"], []],
    }, index=DOCS)
    data = _data()
    predictions = pd.DataFrame(index=DOCS)
    for name in CANDIDATES:
        score = _score(name)
        predictions[name + "_score"] = score
        predictions[name + "_flag"] = score >= THRESHOLDS[name]
    if prediction_mutation == "score":
        predictions.loc[DOCS[0], CANDIDATES[0] + "_score"] += 0.02
    elif prediction_mutation == "flag":
        predictions.loc[DOCS[0], CANDIDATES[0] + "_flag"] = False

    report = {
        "analysis_id": "f" * 64,
        "version": "erpsim_learners_v5",
        "candidates": list(CANDIDATES),
        "model_parameters": PARAMETERS,
        "learner_specs": {name: ["document", False, PARAMETERS[name]["engine"]] for name in CANDIDATES},
        "document_schema": SCHEMA,
        "development": {"documents": 10, "positive_documents": 2},
        "thresholds": THRESHOLDS,
        "selected_model": CANDIDATES[0],
        "scope_note": "Synthetic fixture.",
        "limitations": ["Synthetic fixture only."],
        "test": {},
    }
    if report_mutation == "parameters":
        report["model_parameters"] = {**PARAMETERS, CANDIDATES[0]: {"engine": "xgboost", "params": {}}}
    elif report_mutation == "learner_spec":
        report["learner_specs"][CANDIDATES[0]] = ["row", False, PARAMETERS[CANDIDATES[0]]["engine"]]

    source = pd.DataFrame({
        "document_id": [DOCS[0], DOCS[0], DOCS[1]],
        "record_id": ["r1", "r2", "r3"],
        "source_row": [1, 2, 1],
        "Label": ["SyntheticScenario", "NonFraud", "NonFraud"],
        "amount": [10.0, np.nan, 20.0],
    })
    if source_mutation == "coverage":
        source.loc[source.document_id == DOCS[1], "document_id"] = "fraud_3:synthetic:missing"
    if source_mutation == "duplicate_record":
        source.loc[1, "record_id"] = source.loc[0, "record_id"]

    models = {
        name: _model(name,
                     wrong_name=model_mutation == "identity" and name == CANDIDATES[0],
                     wrong_schema=model_mutation == "schema" and name == CANDIDATES[0],
                     wrong_params=model_mutation == "parameters" and name == CANDIDATES[0])
        for name in CANDIDATES
    }
    files = {
        "fraud_3_truth.parquet": truth,
        "fraud_3_predictions.parquet": predictions,
        "fraud_3_document_context_features.parquet": data,
    }
    monkeypatch.setattr(service_v5.pd, "read_parquet", lambda path: files[Path(path).name].copy())
    monkeypatch.setattr(service_v5.joblib, "load", lambda path: models[Path(path).name.removeprefix("final_").removesuffix(".joblib")])
    monkeypatch.setattr(service_v5, "load_run", lambda *_args: (source.copy(), [], []))
    from erpsim_context import attributions_v5
    monkeypatch.setattr(attributions_v5, "explain", lambda model, document, score: {
        "method": "native_tree_shap", "unit": "raw_log_odds", "score": score,
        "document_id": document.index[0], "contributions": [],
    })

    review = ErpsimReview.__new__(ErpsimReview)
    review.root = tmp_path
    review.output = tmp_path / "synthetic-v5"
    review.version = "v5"
    review.report = report
    review._validate_evaluation = lambda: None
    review._set_outcomes = ErpsimReview._set_outcomes
    review.assert_unchanged = lambda: None
    service_v5.load_review(review)
    return review, models


def test_loader_reconstructs_all_five_scores_inclusive_flags_and_document_only_evidence(monkeypatch, tmp_path):
    review, _models = _fixture(monkeypatch, tmp_path)
    assert review.features.keys() == {"document_context"}
    for name in CANDIDATES:
        np.testing.assert_array_equal(review.predictions[name + "_score"], _score(name))
        np.testing.assert_array_equal(review.predictions[name + "_flag"], _score(name) >= THRESHOLDS[name])
        assert review.predictions.loc[DOCS[0], name + "_flag"] is True or bool(review.predictions.loc[DOCS[0], name + "_flag"])

    details = review.evidence(DOCS[0], CANDIDATES[0])
    assert details["model_input_unit"] == "document"
    assert details["pooling_rule"] == "document"
    assert details["focus_record_id"] is None
    assert details["contributing_record_ids"] == []
    assert details["feature_values"] == {"src_vendor": "V1", "src_amount": 10.0}
    assert details["source_rows_total"] == 2


@pytest.mark.parametrize("model_mutation,message", [
    ("identity", "identity/schema"),
    ("schema", "identity/schema"),
    ("parameters", "estimator parameters"),
])
def test_loader_rejects_wrong_fitted_model_identity_schema_or_parameters(monkeypatch, tmp_path, model_mutation, message):
    with pytest.raises(ValueError, match=message):
        _fixture(monkeypatch, tmp_path, model_mutation=model_mutation)


@pytest.mark.parametrize("report_mutation,message", [
    ("parameters", "family differs"),
    ("learner_spec", "specification differs"),
])
def test_loader_rejects_protocol_parameter_or_learner_spec_tampering(monkeypatch, tmp_path, report_mutation, message):
    with pytest.raises(ValueError, match=message):
        _fixture(monkeypatch, tmp_path, report_mutation=report_mutation)


@pytest.mark.parametrize("prediction_mutation,message", [
    ("score", "does not reproduce"),
    ("flag", "flags differ"),
])
def test_loader_rejects_prediction_score_or_inclusive_flag_tampering(monkeypatch, tmp_path, prediction_mutation, message):
    with pytest.raises(ValueError, match=message):
        _fixture(monkeypatch, tmp_path, prediction_mutation=prediction_mutation)


@pytest.mark.parametrize("source_mutation,message", [
    ("coverage", "source document coverage differs"),
    ("duplicate_record", "source document coverage differs"),
])
def test_loader_rejects_source_document_or_record_coverage_tampering(monkeypatch, tmp_path, source_mutation, message):
    with pytest.raises(ValueError, match=message):
        _fixture(monkeypatch, tmp_path, source_mutation=source_mutation)


def test_v5_api_dispatch_model_validation_missing_document_and_version_validation(monkeypatch, tmp_path):
    review, _models = _fixture(monkeypatch, tmp_path)
    seen = []

    def review_factory(_root, version="v1"):
        seen.append(version)
        if version != "v5":
            raise ValueError("synthetic version dispatch mismatch")
        return review

    monkeypatch.setattr("erpsim_context.service.ErpsimReview", review_factory)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        report = client.get("/api/erpsim-context/report?version=v5")
        good = client.get(f"/api/erpsim-context/evidence/{DOCS[0]}?version=v5&model={CANDIDATES[0]}")
        bad_model = client.get(f"/api/erpsim-context/evidence/{DOCS[0]}?version=v5&model=unknown_model")
        missing = client.get("/api/erpsim-context/evidence/not-a-document?version=v5")
        bad_version = client.get("/api/erpsim-context/report?version=v6")

    assert report.status_code == good.status_code == 200
    assert report.json()["candidates"] == CANDIDATES
    assert good.json()["model_input_unit"] == "document"
    assert bad_model.status_code == bad_version.status_code == 422
    assert missing.status_code == 404
    assert seen and set(seen) == {"v5"}
