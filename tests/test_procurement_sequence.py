import numpy as np
import pandas as pd
import json
import pytest

import procurement.sequence as sequence_module

from procurement.sequence import (
    CohortResidual,
    TransitionSurprisal,
    _apply_frozen_threshold,
    _top_fraction_threshold,
    canonical_sequences,
)


def test_equal_timestamp_events_are_canonical_atomic_multisets():
    stamp = pd.Timestamp("2019-01-01", tz="UTC")
    left = pd.DataFrame([
        {"case_id": "a", "timestamp": stamp, "activity": "Receipt"},
        {"case_id": "a", "timestamp": stamp, "activity": "Invoice"},
        {"case_id": "a", "timestamp": stamp + pd.Timedelta(days=1), "activity": "Clear"},
    ])
    right = left.iloc[[1, 0, 2]].reset_index(drop=True)
    a = canonical_sequences(left)["a"]
    b = canonical_sequences(right)["a"]
    assert a == b
    assert a[0] == ("Invoice", "Receipt")
    assert a[1] == ("Clear",)


def test_transition_surprisal_uses_train_transitions_and_is_finite_for_unknowns():
    common = (("PO",), ("Invoice",), ("Receipt",), ("Clear",))
    sequences = {f"t{i}": common for i in range(60)}
    train = pd.DataFrame({"case_id": list(sequences), "item_category": ["A"] * 60})
    model = TransitionSurprisal(min_category_cases=20).fit(train, sequences)
    normal = model.score(pd.DataFrame({"case_id": ["t0"], "item_category": ["A"]}), sequences)
    sequences["u"] = (("PO",), ("Rare activity",), ("Rare close",))
    unusual = model.score(pd.DataFrame({"case_id": ["u"], "item_category": ["A"]}), sequences)
    assert np.isfinite(unusual).all()
    assert unusual[0] > normal[0]


def test_cohort_model_is_train_fitted_and_falls_back_for_sparse_group():
    train = pd.DataFrame({
        "item_category": ["A"] * 20,
        "spend_area": ["common"] * 20,
        "log_net": np.linspace(2, 2.2, 20),
        "log_duration": np.linspace(0.5, 0.7, 20),
        "event_count": [4] * 20,
        "human_resource_count": [2] * 20,
        "missing_resource_fraction": [0.0] * 20,
        "goods_count": [1] * 20,
        "invoice_count": [1] * 20,
        "clear_count": [1] * 20,
        "rework_count": [0] * 20,
        "payment_block_count": [0] * 20,
    })
    model = CohortResidual(min_spend_cases=10, min_category_cases=15).fit(train)
    before = model.score(train.iloc[[0]])
    validation_extreme = train.iloc[[0]].copy()
    validation_extreme["log_net"] = 1000
    validation_extreme["spend_area"] = "unseen"
    _ = model.score(validation_extreme)
    after = model.score(train.iloc[[0]])
    assert np.array_equal(before, after)
    assert model.spend_counts[("A", "common")] == 20
    assert ("A", "unseen") not in model.spend_stats


def test_validation_budget_threshold_resolves_ties_deterministically():
    ids = ["d", "c", "b", "a"]
    scores = np.ones(4)
    policy = _top_fraction_threshold(scores, ids, 0.5)
    flagged = _apply_frozen_threshold(scores, ids, policy)
    assert int(flagged.sum()) == 2
    assert set(np.asarray(ids)[flagged]) == {"a", "b"}


def test_threshold_rejects_invalid_scores_or_budget():
    with pytest.raises(ValueError):
        _top_fraction_threshold(np.array([1.0, np.nan]), ["a", "b"], 0.5)
    with pytest.raises(ValueError):
        _top_fraction_threshold(np.array([1.0]), ["a"], 1.0)


def test_frozen_rerun_verifies_without_refitting_or_overwriting(tmp_path, monkeypatch):
    output = tmp_path / "frozen"
    output.mkdir()
    names = ["freeze.json", "models.joblib", "case_scores.parquet",
             "review_candidates_top250.csv", "report.json"]
    for name in names:
        (output / name).write_bytes(f"immutable:{name}".encode())
    before = {name: (output / name).read_bytes() for name in names}
    observed = {}

    def fake_verify(root, path):
        observed["called"] = (root, path)
        return {"thresholds": {"frozen": 1}}, {"evaluation_kind": "frozen"}

    def forbidden(*args, **kwargs):
        raise AssertionError("a frozen rerun must not fit or serialize a model")

    monkeypatch.setattr(sequence_module, "verify_experiment", fake_verify)
    monkeypatch.setattr(sequence_module.joblib, "dump", forbidden)
    monkeypatch.setattr(sequence_module.TransitionSurprisal, "fit", forbidden)
    report = sequence_module.run_experiment(tmp_path, output)

    assert report == {"evaluation_kind": "frozen"}
    assert observed["called"] == (tmp_path, output)
    assert {name: (output / name).read_bytes() for name in names} == before


def test_incomplete_freeze_refuses_before_fitting(tmp_path, monkeypatch):
    output = tmp_path / "partial"
    output.mkdir()
    (output / "freeze.json").write_text(json.dumps({"partial": True}), encoding="utf-8")

    def forbidden(*args, **kwargs):
        raise AssertionError("partial frozen artifacts must not trigger fitting")

    monkeypatch.setattr(sequence_module.TransitionSurprisal, "fit", forbidden)
    with pytest.raises(RuntimeError, match="incomplete frozen"):
        sequence_module.run_experiment(tmp_path, output)
    assert not (output / "models.joblib").exists()
