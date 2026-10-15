"""V2 scope/model guards around inherited full-population artifact audits."""
from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ieee_benchmark import service, service_v2
from ieee_benchmark.models import IeeeLearner
from ieee_benchmark.models_v2 import CANDIDATES, ContextLearner, PARAMETERS, ensemble_scores
from payment_benchmark.recall_policy_v2 import MODES, evaluate_policy


@pytest.fixture
def bundle(monkeypatch, tmp_path):
    output = tmp_path / "outputs" / "ieee_context_recall_v2"
    output.mkdir(parents=True)
    ids = pd.Index([101, 102, 103, 104], name="row_id")
    features = pd.DataFrame({"TransactionAmt": [2., 5, 8, 11],
                             "ProductCD": ["W", "C", "W", "C"],
                             "context_amount_ratio": [1., np.nan, .7, 1.1]}, index=ids)
    truth = pd.DataFrame({"TransactionDT": np.arange(4) + 14_000_000,
                          "isFraud": np.asarray([0, 1, 0, 1], dtype=np.int8)}, index=ids)
    scores = ensemble_scores(pd.DataFrame({
        name: np.asarray([.1, .9, .8, .4]) + number * .01
        for number, name in enumerate(CANDIDATES)
    }, index=ids))
    names, cutoffs = list(scores), {"precision90": .85, "balanced80": .6, "recall90": .3}
    selected = {"precision90": CANDIDATES[1], "balanced80": "mean_all", "recall90": "max_all"}
    selections = {mode: {"model": selected[mode], "threshold": cutoffs[mode], "feasible": False}
                  for mode in MODES}
    candidate_selections = {
        name: {mode: {"model": name, "threshold": cutoffs[mode], "feasible": False} for mode in MODES}
        for name in names
    }
    report = {
        "version": service_v2.VERSION, "analysis_id": "v2-fixture",
        "evaluation_kind": service_v2.EVALUATION_KIND,
        "erp_performance": None, "legal_compliance": None, "system2_used": False,
        "protocol": {"prior_test_seen": True, "independent_test": False},
        "primary_policy": "balanced80", "candidates": names, "selections": selections,
        "candidate_validation_selections": candidate_selections,
        "feature_schema": {"columns": list(features), "categorical": ["ProductCD"]},
        "split_summary": {"rows": {"train": 10, "test": 4}, "positives": {"train": 2, "test": 2}},
        "test_metrics": {mode: evaluate_policy(truth.isFraud, scores[selected[mode]], cutoffs[mode]) for mode in MODES},
        "candidate_test_metrics": {
            name: {mode: evaluate_policy(truth.isFraud, scores[name], cutoffs[mode]) for mode in MODES}
            for name in names
        },
        "limitations": ["V2 is development on an already seen period."],
    }
    features.to_parquet(output / "test_features.parquet")
    truth.to_parquet(output / "test_truth.parquet")
    scores.to_parquet(output / "test_scores.parquet")
    calls, loads, models = [], [], {}

    def verify(root, target):
        calls.append((root, target))
        return deepcopy(report)

    class Estimator:
        def __init__(self, name):
            self.params = deepcopy(PARAMETERS[name]["params"])

        def get_params(self):
            return self.params

    for name in CANDIDATES:
        learner = ContextLearner(name, ["ProductCD"])
        learner.columns = list(features)
        learner.training_rows, learner.training_positives = 10, 2
        learner.model = Estimator(name)
        learner.scores = lambda row, name=name: scores.loc[row.index, name].to_numpy()
        learner.explain = lambda row, expected: {"method": "fixture_native_explanation", "score": expected}
        models[name] = learner

    def load(path):
        loads.append(Path(path).name)
        return models[Path(path).stem]

    monkeypatch.setattr(service_v2, "verify_bundle", verify)
    monkeypatch.setattr(service_v2.joblib, "load", load)
    return {"root": tmp_path, "output": output, "report": report, "models": models,
            "scores": scores, "calls": calls, "loads": loads}


def test_v2_default_output_and_alias_leave_original_service_globals_unchanged(bundle):
    original = (service.VERSION, service.DEFAULT_OUTPUT, deepcopy(service.PARAMETERS), service.IeeeLearner)
    review = service_v2.IeeeReview(bundle["root"])
    assert isinstance(review, service_v2.IeeeContextReview)
    assert review.output == bundle["output"]
    review.report_payload()
    review.evidence(102, model=CANDIDATES[1])
    assert (service.VERSION, service.DEFAULT_OUTPUT, service.PARAMETERS, service.IeeeLearner) == original
    assert service_v2.IeeeContextReview(bundle["root"], bundle["output"]).output == bundle["output"]


def test_every_public_payload_discloses_seen_period_and_verifies_again(bundle):
    review = service_v2.IeeeContextReview(bundle["root"])
    payloads = [review.report_payload(), review.examples("fn"), review.evidence(102, model=CANDIDATES[0])]
    for payload in payloads:
        assert payload["prior_test_seen"] is True
        assert payload["independent_test"] is False
        assert "daha önce görüldü" in payload["scope_note"]
        assert "bağımsız kör test değildir" in payload["scope_note"]
        assert "ERP" in payload["scope_note"]
    assert len(bundle["calls"]) == 3
    payloads[0]["protocol"]["prior_test_seen"] = False
    assert review.report_payload()["protocol"]["prior_test_seen"] is True


def test_inherited_outcome_metrics_and_ensemble_reconstruction_use_v2_models(bundle):
    review = service_v2.IeeeContextReview(bundle["root"])
    for mode in MODES:
        for model in ["selected", *bundle["report"]["candidates"]]:
            metrics = (bundle["report"]["test_metrics"][mode] if model == "selected"
                       else bundle["report"]["candidate_test_metrics"][model][mode])
            for outcome in ("tp", "fp", "fn", "tn"):
                page = review.examples(outcome, 1, 50, mode, model)
                assert page["total"] == metrics[outcome]
                assert all(item["flag"] == (item["score"] >= item["threshold"]) for item in page["items"])
    for name in ("mean_all", "max_all"):
        evidence = review.evidence(104, "recall90", name)
        assert evidence["score"] == pytest.approx(bundle["scores"].loc[104, name])
        assert [item["model"] for item in evidence["model_attributions"]] == CANDIDATES
    assert len(bundle["loads"]) == len(CANDIDATES)


@pytest.mark.parametrize("field,value", [
    ("version", service.VERSION),
    ("evaluation_kind", "independent_real_ieee_forward_time_holdout"),
    ("erp_performance", .99), ("legal_compliance", True), ("system2_used", True),
    ("protocol", None),
    ("protocol", {"prior_test_seen": False, "independent_test": False}),
    ("protocol", {"prior_test_seen": True, "independent_test": True}),
    ("protocol", {"prior_test_seen": 1, "independent_test": 0}),
])
def test_wrong_version_or_independent_test_claim_fails_closed(bundle, field, value):
    bundle["report"][field] = value
    with pytest.raises(ValueError, match="development identity or reused-test scope"):
        service_v2.IeeeContextReview(bundle["root"]).report_payload()
    assert not bundle["loads"]


def test_current_verification_failure_rejects_every_cached_public_method(bundle, monkeypatch):
    review = service_v2.IeeeContextReview(bundle["root"])
    review.evidence(102, model=CANDIDATES[0])
    monkeypatch.setattr(service_v2, "verify_bundle", lambda *_: (_ for _ in ()).throw(ValueError("changed V2 bytes")))
    for operation in (review.report_payload, review.examples, lambda: review.evidence(102)):
        with pytest.raises(ValueError, match="changed V2 bytes"):
            operation()


def test_changed_cached_analysis_is_rejected_before_reusing_examples(bundle):
    review = service_v2.IeeeContextReview(bundle["root"])
    review.report_payload()
    bundle["report"]["analysis_id"] = "another-v2-analysis"
    with pytest.raises(ValueError, match="Cached IEEE V2 report differs"):
        review.examples()
    assert len(bundle["calls"]) == 2


@pytest.mark.parametrize("kind", ["v1_type", "v1_params", "name", "columns", "categorical", "rows", "positives", "score"])
def test_fitted_context_model_identity_and_v2_registry_are_required(bundle, kind):
    name = CANDIDATES[1]
    model = bundle["models"][name]
    if kind == "v1_type":
        old = IeeeLearner(name, ["ProductCD"])
        old.__dict__.update(model.__dict__)
        bundle["models"][name] = old
    elif kind == "v1_params":
        model.model.params = deepcopy(service.PARAMETERS[name]["params"])
    elif kind == "name":
        model.name = CANDIDATES[0]
    elif kind == "columns":
        model.columns = list(reversed(model.columns))
    elif kind == "categorical":
        model.categorical = []
    elif kind == "rows":
        model.training_rows += 1
    elif kind == "positives":
        model.training_positives += 1
    else:
        model.scores = lambda _row: np.asarray([.123])
    with pytest.raises(ValueError):
        service_v2.IeeeContextReview(bundle["root"]).evidence(102, model=name)


def test_v2_retains_base_full_population_metric_audit(bundle):
    bundle["report"]["candidate_test_metrics"]["max_all"]["recall90"]["fp"] += 1
    with pytest.raises(ValueError, match="IEEE metric differs"):
        service_v2.IeeeContextReview(bundle["root"]).report_payload()


def test_v2_missing_holdout_row_retains_custom_not_found_exception(bundle):
    with pytest.raises(service_v2.IeeeRowNotFound):
        service_v2.IeeeContextReview(bundle["root"]).evidence(99999)
