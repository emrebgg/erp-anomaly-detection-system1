from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ieee_benchmark import service
from payment_benchmark.recall_policy_v2 import MODES, evaluate_policy

IDS = pd.Index([101, 102, 103, 104, 105, 106, 107, 108], name="row_id")
LABELS = np.asarray([0, 1, 0, 1, 0, 1, 0, 1], dtype=np.int8)


def _fixture(monkeypatch):
    features = pd.DataFrame({"TransactionAmt": [2.0, 5, 6, 7, 10, 12, 20, 30],
                             "ProductCD": ["W", "C", "W", "W", "C", "C", "W", "W"],
                             "V1": [1.0, np.nan, 2, 3, 4, 5, 6, 7]}, index=IDS)
    truth = pd.DataFrame({"TransactionDT": np.arange(8) + 14_000_000, "isFraud": LABELS}, index=IDS)
    base = np.asarray([.1, .9, .7, .45, .2, .65, .3, .6])
    component_scores = {name: np.clip(base + index * .015, 0, 1) for index, name in enumerate(service.CANDIDATES)}
    scores = service.ensemble_scores(pd.DataFrame(component_scores, index=IDS))
    names = list(scores.columns)
    thresholds = {"precision90": .85, "balanced80": .6, "recall90": .3}
    selected_names = {"precision90": service.CANDIDATES[0], "balanced80": "mean_all", "recall90": "max_all"}
    selections = {mode: {"model": selected_names[mode], "threshold": thresholds[mode], "feasible": False} for mode in MODES}
    candidates = {name: {mode: {"model": name, "threshold": thresholds[mode], "feasible": False} for mode in MODES} for name in names}
    report = {
        "version": service.VERSION, "analysis_id": "ieee-fixture",
        "evaluation_kind": "independent_real_ieee_forward_time_holdout",
        "erp_performance": None, "legal_compliance": None, "system2_used": False,
        "primary_policy": "balanced80", "candidates": names, "selections": selections,
        "candidate_validation_selections": candidates,
        "feature_schema": {"columns": list(features.columns), "categorical": ["ProductCD"]},
        "split_summary": {"rows": {"test": 8, "train": 4}, "positives": {"test": 4, "train": 2}},
        "limitations": ["Real Vesta payments; no ERP or legal performance claim."],
        "test_metrics": {mode: evaluate_policy(truth.isFraud, scores[selected_names[mode]], thresholds[mode]) for mode in MODES},
        "candidate_test_metrics": {name: {mode: evaluate_policy(truth.isFraud, scores[name], thresholds[mode]) for mode in MODES} for name in names},
    }
    frames = {"test_features.parquet": features, "test_truth.parquet": truth, "test_scores.parquet": scores}
    verify_calls, load_calls, explain_calls = [], [], []

    def verify(root, output):
        verify_calls.append((root, output))
        return deepcopy(report)

    monkeypatch.setattr(service, "verify_bundle", verify)
    monkeypatch.setattr(service.pd, "read_parquet", lambda path: frames[Path(path).name].copy())

    class Estimator:
        def __init__(self, name):
            self.name = name

        def get_params(self):
            return {"fixture": self.name}

    class Learner:
        def __init__(self, name):
            self.name, self.model = name, Estimator(name)
            self.columns, self.categorical = list(features.columns), ["ProductCD"]
            self.training_rows, self.training_positives = 4, 2

        def scores(self, row):
            return scores.loc[row.index, self.name].to_numpy()

        def explain(self, row, expected_score):
            explain_calls.append((self.name, int(row.index[0]), expected_score))
            margin = float(np.log(expected_score / (1 - expected_score)))
            return {"method": "native_tree_shap", "unit": "raw_log_odds", "score": expected_score,
                    "base_value": 0.0, "other_contribution": margin - .2, "raw_margin": margin,
                    "additivity_error": 0.0,
                    "contributions": [{"feature": "V1", "value": row.iloc[0].V1, "contribution": .2}]}

    models = {name: Learner(name) for name in service.CANDIDATES}

    def load(path):
        load_calls.append(Path(path).name)
        return models[Path(path).stem]

    monkeypatch.setattr(service.joblib, "load", load)
    monkeypatch.setattr(service, "IeeeLearner", Learner)
    monkeypatch.setattr(service, "PARAMETERS", {name: {"params": {"fixture": name}} for name in service.CANDIDATES})
    return report, frames, models, verify_calls, load_calls, explain_calls


def test_report_and_examples_verify_each_request_and_select_policy_specific_models(monkeypatch):
    report, _frames, _models, calls, _loads, _explains = _fixture(monkeypatch)
    review = service.IeeeReview("fixture-root")
    payload = review.report_payload()
    assert payload["analysis_id"] == report["analysis_id"]
    assert "Vesta" in payload["scope_note"]
    assert payload["erp_performance"] is None
    payload["selections"]["balanced80"]["threshold"] = 0
    for mode in MODES:
        page = review.examples("all", 1, 3, mode)
        assert page["mode"] == mode
        assert page["model"] == report["selections"][mode]["model"]
        assert page["threshold"] == report["selections"][mode]["threshold"]
        assert page["total"] == 8 and page["pages"] == 3
        assert len(page["items"]) == 3
        assert page["items"][0]["row_id"] == 102
        assert "TransactionAmt" in page["items"][0]
        assert page["items"][0]["TransactionDT"] >= 14_000_000
    assert len(calls) == 4


def test_examples_all_outcomes_reproduce_full_population_metrics(monkeypatch):
    report, _frames, _models, _calls, _loads, _explains = _fixture(monkeypatch)
    review = service.IeeeReview("fixture-root")
    for mode in MODES:
        for name in ["selected", *report["candidates"]]:
            metrics = report["test_metrics"][mode] if name == "selected" else report["candidate_test_metrics"][name][mode]
            for outcome in ["tp", "fp", "fn", "tn"]:
                page = review.examples(outcome, 1, 50, mode, name)
                assert page["total"] == metrics[outcome]
                assert all(item["outcome"] == outcome for item in page["items"])
                assert all(item["flag"] == (item["score"] >= item["threshold"]) for item in page["items"])
    assert review.examples("all", 999, 50)["items"] == []


def test_single_and_ensemble_evidence_reproduce_components_without_combined_shap(monkeypatch):
    report, frames, _models, calls, loads, explains = _fixture(monkeypatch)
    review = service.IeeeReview("fixture-root")
    one = review.evidence(102, model=service.CANDIDATES[0])
    assert len(one["model_attributions"]) == 1
    assert one["ensemble_rule"] is None
    assert one["feature_values"]["V1"] is None
    assert one["model_attributions"][0]["attribution"]["method"] == "native_tree_shap"
    for name in ["mean_all", "max_all"]:
        evidence = review.evidence(104, mode="recall90", model=name)
        assert evidence["model"] == name
        assert evidence["threshold"] == report["candidate_validation_selections"][name]["recall90"]["threshold"]
        assert evidence["score"] == pytest.approx(frames["test_scores.parquet"].loc[104, name])
        assert evidence["flag"] == (evidence["score"] >= evidence["threshold"])
        assert [item["model"] for item in evidence["model_attributions"]] == service.CANDIDATES
        assert len(evidence["model_attributions"]) == len(service.CANDIDATES)
        assert "model_attribution" not in evidence
        assert "tek bir toplamsal" in evidence["ensemble_note"]
        assert evidence["ensemble_rule"] == ("fixed_equal_mean" if name == "mean_all" else "fixed_maximum")
    assert len(calls) == 3
    assert len(loads) == len(service.CANDIDATES)
    assert len(explains) == 1 + 2 * len(service.CANDIDATES)


def test_every_public_method_fails_closed_when_current_hash_verification_fails(monkeypatch):
    _fixture(monkeypatch)
    review = service.IeeeReview("fixture-root")
    review.report_payload()
    monkeypatch.setattr(service, "verify_bundle", lambda *_args: (_ for _ in ()).throw(ValueError("changed hash")))
    for operation in [review.report_payload, lambda: review.examples(), lambda: review.evidence(102)]:
        with pytest.raises(ValueError, match="changed hash"):
            operation()


def test_cached_analysis_identity_change_is_rejected(monkeypatch):
    report, _frames, _models, _calls, _loads, _explains = _fixture(monkeypatch)
    review = service.IeeeReview("fixture-root")
    review.report_payload()
    report["analysis_id"] = "new-experiment"
    with pytest.raises(ValueError, match="Cached IEEE report differs"):
        review.examples()


@pytest.mark.parametrize("kwargs,pattern", [
    ({"mode": "other"}, "policy mode"), ({"model": "other"}, "Unknown IEEE model"),
    ({"outcome": "other"}, "outcome or page"), ({"page": 0}, "outcome or page"),
    ({"page": True}, "outcome or page"), ({"page_size": 51}, "page size"),
    ({"page_size": False}, "page size"),
])
def test_invalid_queries_are_rejected(monkeypatch, kwargs, pattern):
    _fixture(monkeypatch)
    with pytest.raises(ValueError, match=pattern):
        service.IeeeReview("fixture-root").examples(**kwargs)


def test_missing_row_has_custom_404_exception_and_noninteger_id_is_invalid(monkeypatch):
    _fixture(monkeypatch)
    review = service.IeeeReview("fixture-root")
    with pytest.raises(service.IeeeRowNotFound):
        review.evidence(99999)
    with pytest.raises(ValueError, match="must be an integer"):
        review.evidence(True)


@pytest.mark.parametrize("kind", ["selected_metric", "candidate_metric", "ensemble", "labels", "feature_schema", "scope", "population", "policy"])
def test_invalid_artifacts_are_rejected_before_exposing_results(monkeypatch, kind):
    report, frames, _models, _calls, _loads, _explains = _fixture(monkeypatch)
    if kind == "selected_metric":
        report["test_metrics"]["balanced80"]["tp"] += 1
    elif kind == "candidate_metric":
        report["candidate_test_metrics"][service.CANDIDATES[-1]]["recall90"]["fp"] += 1
    elif kind == "ensemble":
        frames["test_scores.parquet"].loc[101, "mean_all"] = .99
    elif kind == "labels":
        frames["test_truth.parquet"]["isFraud"] = 1 - LABELS
    elif kind == "feature_schema":
        frames["test_features.parquet"].rename(columns={"V1": "TransactionDT"}, inplace=True)
    elif kind == "scope":
        report["erp_performance"] = .99
    elif kind == "population":
        report["split_summary"]["rows"]["test"] -= 1
    else:
        report["candidate_validation_selections"][service.CANDIDATES[0]]["recall90"]["threshold"] = True
    with pytest.raises(ValueError):
        service.IeeeReview("fixture-root").report_payload()


@pytest.mark.parametrize("kind", ["score", "identity", "params", "training"])
def test_fitted_model_must_reproduce_identity_params_and_prediction(monkeypatch, kind):
    _report, _frames, models, _calls, _loads, _explains = _fixture(monkeypatch)
    name = service.CANDIDATES[0]
    if kind == "score":
        models[name].scores = lambda _row: np.asarray([.123])
    elif kind == "identity":
        models[name].name = "other"
    elif kind == "params":
        models[name].model.get_params = lambda: {"fixture": "different"}
    else:
        models[name].training_rows = 99
    with pytest.raises(ValueError):
        service.IeeeReview("fixture-root").evidence(102, model=name)
