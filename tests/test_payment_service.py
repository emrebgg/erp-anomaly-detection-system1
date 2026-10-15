from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from payment_benchmark import service
from payment_benchmark.metrics import evaluate
from payment_benchmark.splits import FEATURE_COLUMNS


ROW_IDS = pd.Index([101, 102, 103, 104, 105, 106, 107, 108], name="row_id")
LABELS = np.asarray([0, 1, 0, 1, 0, 1, 0, 1], dtype=np.int8)
SCORES = {
    name: np.asarray([0.1 + i * 0.01 if LABELS[i] == 0 else (0.3 if i == 7 else 0.8 - i * 0.02) for i in range(8)])
    for name in service.CANDIDATES
}


def _fixtures(monkeypatch):
    features = pd.DataFrame(
        {column: np.arange(8, dtype=float) + index / 10 for index, column in enumerate(FEATURE_COLUMNS)},
        index=ROW_IDS,
    )
    features["Amount"] = [4.5, 0.0, 20.0, 6.0, 2.0, 8.0, 11.0, 3.0]
    truth = pd.DataFrame(
        {"Time": np.arange(8, dtype=float) + 130_000, "Class": LABELS}, index=ROW_IDS
    )
    predictions = pd.DataFrame(index=ROW_IDS)
    thresholds = {name: 0.5 for name in service.CANDIDATES}
    metrics = {}
    for name in service.CANDIDATES:
        predictions[name + "_score"] = SCORES[name]
        predictions[name + "_flag"] = SCORES[name] >= thresholds[name]
        metrics[name] = evaluate(LABELS, SCORES[name], thresholds[name])
    selected = service.CANDIDATES[0]
    report = {
        "version": service.VERSION,
        "analysis_id": "payment-fixture-analysis",
        "evaluation_kind": "external_publisher_labels_real_card_transactions",
        "selected_model": selected,
        "candidates": list(service.CANDIDATES),
        "thresholds": thresholds,
        "test_metrics": metrics,
        "limitations": ["Anonymous PCA components have no direct business interpretation."],
        "erp_performance": None,
        "legal_compliance": None,
        "target_met_on_test": False,
    }
    training_features = features.iloc[:4].copy()
    training_truth = pd.DataFrame({"Class": [0, 1, 0, 1]}, index=training_features.index)
    frames = {
        "test_truth.parquet": truth,
        "test_features.parquet": features,
        "test_predictions.parquet": predictions,
        "train_features.parquet": training_features,
        "train_truth.parquet": training_truth,
    }
    calls = []

    def verify(root, output):
        calls.append((root, output))
        return report

    def read_parquet(path, *args, **kwargs):
        return frames[Path(path).name].copy()

    monkeypatch.setattr(service, "verify_bundle", verify)
    monkeypatch.setattr(service.pd, "read_parquet", read_parquet)

    class FakeEstimator:
        def get_params(self):
            return {"fixture": True}

    class FakeLearner:
        def __init__(self, candidate):
            self.name = candidate
            self.columns = list(FEATURE_COLUMNS)
            self.categorical = []
            self.training_rows = len(training_features)
            self.training_positives = int(training_truth.Class.sum())
            self.feature_schema = {"columns": list(FEATURE_COLUMNS), "categorical": []}
            self.model = FakeEstimator()
            self.candidate = candidate

        def scores(self, x):
            lookup = dict(zip(ROW_IDS, SCORES[self.candidate]))
            return np.asarray([lookup[row_id] for row_id in x.index])

    models = {name: FakeLearner(name) for name in service.CANDIDATES}
    monkeypatch.setattr(service.joblib, "load", lambda path: models[Path(path).stem.removeprefix("final_")])
    monkeypatch.setattr(service, "DocumentLearner", FakeLearner)
    monkeypatch.setattr(service, "PARAMETERS", {
        name: {"params": {"fixture": True}} for name in service.CANDIDATES
    })
    monkeypatch.setattr(service, "explain", lambda model, row, score: {
        "method": "native_tree_shap", "unit": "raw_log_odds", "score": score,
        "contributions": [{"feature": "V1", "value": float(row.iloc[0]["V1"]), "contribution": 0.2}],
    })
    return report, frames, calls, models


def test_report_examples_and_evidence_use_verified_predictions(monkeypatch):
    report, _frames, calls, _models = _fixtures(monkeypatch)
    review = service.PaymentReview(Path("fixture-root"))

    payload = review.report_payload()
    examples = review.examples("all", 1, 5)
    false_negatives = review.examples("fn", 1, 50, service.CANDIDATES[1])
    evidence = review.evidence(102)

    assert len(calls) == 4
    assert payload["analysis_id"] == report["analysis_id"]
    assert payload["erp_performance"] is None
    assert "benchmark" in payload["scope_note"]
    assert examples["total"] == len(ROW_IDS)
    assert len(examples["items"]) == 5
    assert examples["items"][0]["row_id"] == 102
    assert examples["items"][0]["truth"] is True
    assert examples["items"][0]["outcome"] == "tp"
    assert false_negatives["items"] and all(item["outcome"] == "fn" for item in false_negatives["items"])
    assert all(item["model"] == service.CANDIDATES[1] for item in false_negatives["items"])
    assert evidence["row_id"] == 102 and evidence["truth"] is True
    assert evidence["score"] == pytest.approx(SCORES[service.CANDIDATES[0]][1])
    assert evidence["flag"] is True and evidence["outcome"] == "tp"
    assert evidence["model_attribution"]["method"] == "native_tree_shap"
    assert evidence["model_attribution"]["score"] == pytest.approx(evidence["score"])
    assert "PCA" in evidence["limitations"][0]


def test_each_public_method_verifies_and_rejects_incomplete_bundle(monkeypatch):
    _fixtures(monkeypatch)
    review = service.PaymentReview(Path("fixture-root"))
    monkeypatch.setattr(
        service, "verify_bundle",
        lambda *_args: (_ for _ in ()).throw(ValueError("incomplete payment bundle")),
    )
    for call in (review.report_payload, lambda: review.examples("all", 1, 5),
                 lambda: review.evidence(101)):
        with pytest.raises(ValueError, match="incomplete payment bundle"):
            call()


def test_invalid_candidate_paging_and_missing_row_are_rejected(monkeypatch):
    _fixtures(monkeypatch)
    review = service.PaymentReview(Path("fixture-root"))
    with pytest.raises(ValueError, match="Unknown payment candidate"):
        review.examples("all", 1, 10, "invented")
    with pytest.raises(ValueError, match="page size"):
        review.examples("all", 1, 51)
    with pytest.raises(ValueError, match="outcome or page"):
        review.examples("unknown", 1, 10)
    with pytest.raises(service.CardRowNotFound):
        review.evidence(999_999)


@pytest.mark.parametrize(
    ("filename", "mutate", "message"),
    [
        ("test_features.parquet", lambda frame: frame.rename(columns={"V1": "Time"}, inplace=True), "feature schema"),
        ("test_predictions.parquet", lambda frame: frame.__setitem__(frame.columns[0], frame.iloc[:, 0].mask(frame.index == 101, 0.9)), "decisions do not reproduce"),
        ("test_truth.parquet", lambda frame: frame.__setitem__("Class", 1 - frame["Class"]), "metric differs"),
    ],
)
def test_tampered_final_test_artifacts_fail_closed(monkeypatch, filename, mutate, message):
    _report, frames, _calls, _models = _fixtures(monkeypatch)
    original_read = service.pd.read_parquet

    def tampered_read(path, *args, **kwargs):
        frame = original_read(path, *args, **kwargs)
        if Path(path).name == filename:
            mutate(frame)
        return frame

    monkeypatch.setattr(service.pd, "read_parquet", tampered_read)
    with pytest.raises(ValueError, match=message):
        service.PaymentReview(Path("fixture-root")).report_payload()


def test_evidence_rejects_nonreproducible_model_score(monkeypatch):
    _report, _frames, _calls, models = _fixtures(monkeypatch)
    models[service.CANDIDATES[0]].scores = lambda _x: np.asarray([0.123])
    with pytest.raises(ValueError, match="score does not reproduce"):
        service.PaymentReview(Path("fixture-root")).evidence(101)
