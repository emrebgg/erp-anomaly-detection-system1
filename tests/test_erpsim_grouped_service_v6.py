from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from erpsim_context import grouped_service_v6 as service
from erpsim_context.pipeline_grouped_v6 import CANDIDATES, SPECS, decision_metrics
from erpsim_context.relational_v6 import FEATURES as RELATIONAL_FEATURES


DOCS = [f"run{run}:doc{index}" for run in range(3) for index in range(2)]
LABELS = [False, True, False, True, False, True]
FOLDS = [0, 0, 1, 1, 2, 2]
SCORES = {
    name: np.asarray([0.1 + 0.04 * ix if not LABELS[ix] else 0.8 - 0.05 * ix for ix in range(6)])
    for name in CANDIDATES
}


def _fixtures(monkeypatch):
    source = pd.DataFrame({
        "document_id": DOCS,
        "record_id": [f"row:{i}" for i in range(6)],
        "source_row": np.arange(6),
        "is_fraud": LABELS,
        "Label": ["Fraud" if value else "NonFraud" for value in LABELS],
        "amount in local currency": [100.0 + ix for ix in range(6)],
        "amount": [100.0 + ix for ix in range(6)],
        "quantity": [1.0] * 6,
        "general ledger account": ["gl"] * 6,
        "account type": ["S"] * 6,
        "transaction": ["BSX"] * 6,
        "total stock": [2.0] * 6,
        "Position": [str(ix) for ix in range(6)],
    })
    truth = pd.DataFrame({
        "is_fraud": LABELS,
        "source_rows": [1] * 6,
        "positive_source_rows": [int(value) for value in LABELS],
        "positive_scenarios": [["Fraud"] if value else [] for value in LABELS],
    }, index=pd.Index(DOCS, name="document_id"))
    group_values = ["group-0", "group-0", *[f"group-{i}" for i in range(2, 6)]]
    groups = pd.DataFrame({"group": group_values, "fold": FOLDS},
                          index=pd.Index(DOCS, name="document_id"))
    relation = pd.DataFrame(0.25, index=truth.index, columns=RELATIONAL_FEATURES)
    # Make the per-fold threshold select distinct fixed-candidate outcomes.
    thresholds = {name: {0: 0.5, 1: 0.45 if i % 2 else 0.55, 2: 0.5}
                  for i, name in enumerate(CANDIDATES)}
    outer_choices = []
    selected_by_fold = [CANDIDATES[0], CANDIDATES[1], CANDIDATES[3]]
    nested_parts = []
    candidate_decisions = pd.DataFrame(
        index=truth.index,
        columns=[name + suffix for name in CANDIDATES for suffix in ("_flag", "_threshold")],
    )
    candidate_scores = pd.DataFrame({name: SCORES[name] for name in CANDIDATES}, index=truth.index)
    for fold in range(3):
        choice_thresholds = {name: thresholds[name][fold] for name in CANDIDATES}
        selected = selected_by_fold[fold]
        ids = truth.index[np.asarray(FOLDS) == fold]
        nested_parts.append(pd.DataFrame({
            "score": candidate_scores.loc[ids, selected],
            "threshold": choice_thresholds[selected],
            "flag": candidate_scores.loc[ids, selected].to_numpy() >= choice_thresholds[selected],
            "fold": fold, "model": selected,
        }, index=ids))
        for name in CANDIDATES:
            candidate_decisions.loc[ids, name + "_threshold"] = choice_thresholds[name]
            candidate_decisions.loc[ids, name + "_flag"] = candidate_scores.loc[ids, name].to_numpy() >= choice_thresholds[name]
        outer_choices.append({"fold": fold, "selected_model": selected, "thresholds": choice_thresholds})
    nested = pd.concat(nested_parts).reindex(truth.index)
    nested["fold"] = nested.fold.astype(int)
    nested["flag"] = nested.flag.astype(bool)
    # The pipeline initializes columns flag-then-threshold; assignment order
    # does not alter that persisted order.
    for name in CANDIDATES:
        candidate_decisions[name + "_threshold"] = candidate_decisions[name + "_threshold"].astype(float)
        candidate_decisions[name + "_flag"] = candidate_decisions[name + "_flag"].astype(bool)
    frozen_groups = groups.group
    report = {
        "version": service.VERSION,
        "analysis_id": "fixture-analysis",
        "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "protocol": {"outer_folds": 3},
        "candidates": CANDIDATES,
        "learner_specs": SPECS,
        "selected_model": CANDIDATES[0],
        "thresholds": {name: 0.5 for name in CANDIDATES},
        "limitations": ["simulation only"],
        "relational_schema": RELATIONAL_FEATURES,
        "grouping": {"documents": 6, "groups": 5, "groups_spanning_folds": 0},
        "nested": {"folds": outer_choices,
                   "metrics": decision_metrics(truth.is_fraud, nested.flag, frozen_groups)},
        "candidate_nested_metrics": {
            name: decision_metrics(truth.is_fraud, candidate_decisions[name + "_flag"], frozen_groups)
            for name in CANDIDATES
        },
    }
    frames = {
        "development_truth.parquet": truth,
        "groups.parquet": groups,
        "development_relational_features.parquet": relation,
        "nested_predictions.parquet": nested,
        "outer_candidate_oof.parquet": candidate_scores,
        "candidate_nested_decisions.parquet": candidate_decisions,
    }
    for fold in range(3):
        ids = truth.index[np.asarray(FOLDS) == fold]
        frames[f"outer_{fold}_validation_source.parquet"] = pd.DataFrame(
            {"src_category": ["a", "b"], "src_numeric": [1.0, 2.0]}, index=ids)

    monkeypatch.setattr(service, "verify_bundle", lambda root, output: report)
    monkeypatch.setattr(service.pd, "read_parquet", lambda path, *args, **kwargs: frames[Path(path).name].copy())
    def load_run(root, run):
        index = {"normal_2": 0, "fraud_1": 1, "fraud_2": 2}[run]
        return source.iloc[index * 2:(index + 1) * 2].copy(), [], []
    monkeypatch.setattr(service, "load_run", load_run)

    class FakeEstimator:
        def get_params(self):
            return {"fixture": True}

    class FakeLearner:
        def __init__(self, model_name, columns, candidate):
            self.name = model_name
            self.columns = list(columns)
            self.categorical = ["src_category"]
            self.feature_schema = {"columns": self.columns, "categorical": self.categorical}
            self.training_rows = 4
            self.training_positives = 2
            self.model = FakeEstimator()
            self.candidate = candidate

        def scores(self, x):
            lookup = {document_id: float(score) for document_id, score in zip(DOCS, SCORES[self.candidate])}
            return np.asarray([lookup[document_id] for document_id in x.index])

    models = {}
    for fold in range(3):
        for candidate in CANDIDATES:
            # Candidate model feature names follow the pipeline's own join rule.
            columns = ["src_category", "src_numeric"]
            if SPECS[candidate]["relational"]:
                columns += RELATIONAL_FEATURES
            models[f"outer_{fold}_{candidate}.joblib"] = FakeLearner(
                SPECS[candidate]["learner"], columns, candidate)
    monkeypatch.setattr(service.joblib, "load", lambda path: models[Path(path).name])
    monkeypatch.setattr(service, "DocumentLearner", FakeLearner)
    monkeypatch.setattr(service, "PARAMETERS", {
        spec["learner"]: {"params": {"fixture": True}} for spec in SPECS.values()
    })
    monkeypatch.setattr(service, "explain", lambda model, x, score: {
        "method": "native_tree_shap", "score": score, "contributions": []
    })
    return report, frames


def test_report_examples_and_evidence_verify_and_preserve_nested_fold_choice(monkeypatch):
    report, _ = _fixtures(monkeypatch)
    calls = []
    original_verify = service.verify_bundle
    monkeypatch.setattr(service, "verify_bundle", lambda root, output: (calls.append((root, output)) or original_verify(root, output)))
    review = service.GroupedReview(Path("fixture-root"))

    payload = review.report_payload()
    selected = review.examples("tn", 1, 10, "selected")
    alternative = review.examples("tn", 1, 10, CANDIDATES[1])
    item = review.evidence(DOCS[2], "selected")

    assert len(calls) == 4
    assert payload["analysis_id"] == report["analysis_id"]
    assert selected["total"] == 3
    assert all(not row["is_fraud"] and row["outcome"] == "tn" for row in selected["items"])
    assert {row["fold"] for row in selected["items"]} == {0, 1, 2}
    assert all(row["model"] == report["nested"]["folds"][row["fold"]]["selected_model"] for row in selected["items"])
    assert alternative["items"] and all(row["model"] == CANDIDATES[1] for row in alternative["items"])
    assert item["model"] == CANDIDATES[1] and item["fold"] == 1
    assert item["score"] == pytest.approx(SCORES[CANDIDATES[1]][2])
    assert item["flag"] == (item["score"] >= item["threshold"])
    assert item["is_fraud"] is False and item["outcome"] in {"tn", "fp"}
    assert item["model_input_unit"] == "document" and item["pooling_rule"] == "document"
    assert item["source_rows_total"] == 1 and len(item["source_rows"]) == 1
    assert item["source_rows"][0]["general_ledger"] == "gl"
    assert item["source_rows"][0]["account_type"] == "S"
    assert item["model_attribution"]["score"] == pytest.approx(item["score"])


def test_each_public_method_fails_closed_when_bundle_is_incomplete(monkeypatch):
    _fixtures(monkeypatch)
    review = service.GroupedReview(Path("fixture-root"))
    monkeypatch.setattr(service, "verify_bundle", lambda root, output: (_ for _ in ()).throw(ValueError("incomplete")))
    for call in [review.report_payload,
                 lambda: review.examples("tn", 1, 5),
                 lambda: review.evidence(DOCS[0])]:
        with pytest.raises(ValueError, match="incomplete"):
            call()


def test_rejects_corrupt_groups_metrics_and_unknown_requests(monkeypatch):
    _fixtures(monkeypatch)
    review = service.GroupedReview(Path("fixture-root"))
    with pytest.raises(ValueError, match="Unknown grouped v6 candidate"):
        review.examples("tn", 1, 10, "invented")
    with pytest.raises(service.GroupedDocumentNotFound):
        review.evidence("missing:doc")

    review = service.GroupedReview(Path("fixture-root"))
    original_read = service.pd.read_parquet
    def leaking_read(path, *args, **kwargs):
        frame = original_read(path, *args, **kwargs)
        if Path(path).name == "groups.parquet":
            frame.iloc[1, frame.columns.get_loc("fold")] = 1
        return frame
    monkeypatch.setattr(service.pd, "read_parquet", leaking_read)
    with pytest.raises(ValueError, match="spans outer folds"):
        review.report_payload()


@pytest.mark.parametrize(
    ("filename", "field", "delta", "message"),
    [
        ("nested_predictions.parquet", "score", 0.01, "Nested score differs"),
        ("nested_predictions.parquet", "threshold", 0.02, "Nested threshold differs"),
        ("development_truth.parquet", "source_rows", 1, "development truth differs from source"),
    ],
)
def test_fails_closed_on_prediction_threshold_and_truth_tampering(monkeypatch, filename, field, delta, message):
    _fixtures(monkeypatch)
    original_read = service.pd.read_parquet

    def tampered_read(path, *args, **kwargs):
        frame = original_read(path, *args, **kwargs)
        if Path(path).name == filename:
            frame.iloc[0, frame.columns.get_loc(field)] += delta
        return frame

    monkeypatch.setattr(service.pd, "read_parquet", tampered_read)
    with pytest.raises(ValueError, match=message):
        service.GroupedReview(Path("fixture-root")).report_payload()


def test_evidence_rejects_outer_model_parameter_mismatch(monkeypatch):
    _fixtures(monkeypatch)
    monkeypatch.setattr(service, "PARAMETERS", {
        spec["learner"]: {"params": {"fixture": False}} for spec in SPECS.values()
    })
    with pytest.raises(ValueError, match="estimator parameters differ"):
        service.GroupedReview(Path("fixture-root")).evidence(DOCS[0])
