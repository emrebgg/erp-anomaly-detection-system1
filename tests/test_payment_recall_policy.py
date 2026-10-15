import numpy as np
import pandas as pd
import pytest

from payment_benchmark.recall_policy_v2 import (
    evaluate_policy, select_model, select_models, select_operating_point,
)


def test_precision_floor_trades_precision_for_recall_using_full_negative_population():
    # Ten high-score frauds, two medium frauds, and two medium false alarms.
    labels = [1] * 10 + [1, 1, 0, 0] + [0] * 100
    scores = [.9] * 10 + [.5] * 4 + [.1] * 100
    conservative = select_operating_point(labels, scores, "precision90")
    broad = select_operating_point(labels, scores, "balanced80")
    assert conservative["feasible"] and conservative["threshold"] == .9
    assert conservative["metrics"]["recall"] == pytest.approx(10 / 12)
    assert broad["feasible"] and broad["threshold"] == .5
    assert broad["metrics"]["recall"] == 1
    assert broad["metrics"]["precision"] == pytest.approx(12 / 14)
    assert broad["metrics"]["tn"] == 100
    assert broad["metrics"]["false_alarms_per_10000_negatives"] == pytest.approx(20000 / 102)


def test_recall_target_prefers_precision_and_includes_exact_boundary_score():
    labels = [1] * 20 + [0] * 30
    scores = [.8] * 18 + [.2] * 2 + [.4] * 2 + [.1] * 28
    chosen = select_operating_point(labels, scores, "recall90")
    assert chosen["feasible"] and chosen["threshold"] == .8
    assert chosen["metrics"]["tp"] == 18 and chosen["metrics"]["fp"] == 0
    assert chosen["metrics"]["recall"] == .9
    assert chosen["metrics"]["f2"] == pytest.approx(90 / 98)


def test_infeasible_policy_keeps_actual_fallback_counts_even_at_score_one():
    labels = [1] * 9 + [0]
    scores = [1.] * 9 + [0.]
    for mode in ("precision90", "balanced80", "recall90"):
        chosen = select_operating_point(labels, scores, mode)
        assert not chosen["feasible"]  # Nine TP cannot satisfy the support rule.
        assert chosen["threshold"] == 1.
        assert chosen["metrics"]["tp"] == 9
        assert chosen["metrics"]["fp"] == 0
        assert chosen["metrics"]["f2"] == 1


def test_recall_policy_all_positive_cutoff_is_permitted_and_honest():
    labels = [1] * 10 + [0] * 90
    chosen = select_operating_point(labels, [.5] * 100, "recall90")
    assert chosen["feasible"] and chosen["threshold"] == .5
    assert chosen["metrics"]["recall"] == 1
    assert chosen["metrics"]["precision"] == .1
    assert chosen["metrics"]["fp"] == 90
    assert not select_operating_point(labels, [.5] * 100, "precision90")["feasible"]


def test_fallback_maximizes_f2_instead_of_returning_an_unverified_sentinel():
    labels = [1] * 10 + [0] * 100
    scores = [.9] * 8 + [.2] * 2 + [.8] * 20 + [.1] * 80
    result = select_operating_point(labels, scores, "precision90")
    assert not result["feasible"] and result["threshold"] == .9
    assert result["metrics"]["tp"] == 8
    assert result["metrics"]["f2"] > evaluate_policy(labels, scores, .2)["f2"]


def test_false_positives_above_every_positive_do_not_cause_division_by_zero():
    labels = [1] * 10 + [0] * 20
    chosen = select_operating_point(labels, [.2] * 10 + [.9] * 20, "precision90")
    assert not chosen["feasible"] and chosen["threshold"] == .2
    assert chosen["metrics"]["tp"] == 10 and chosen["metrics"]["fp"] == 20
    assert chosen["metrics"]["f2"] == pytest.approx(50 / 70)


def test_feasible_recall_tie_prefers_higher_f2_and_higher_cutoff():
    labels = [1] * 10 + [0] * 20
    scores = [.8] * 10 + [.6] + [.1] * 19
    chosen = select_operating_point(labels, scores, "precision90")
    assert chosen["feasible"] and chosen["threshold"] == .8
    assert chosen["metrics"]["recall"] == 1 and chosen["metrics"]["precision"] == 1


def test_model_selection_prefers_feasibility_then_mode_objective_then_stable_name():
    labels = [1] * 12 + [0] * 100
    good = [.9] * 10 + [.4] * 2 + [.5] * 3 + [.1] * 97
    infeasible = [.9] * 8 + [.4] * 4 + [.5] * 50 + [.1] * 50
    chosen = select_model(labels, {"z_good": good, "a_bad": infeasible}, "precision90")
    assert chosen["model"] == "z_good" and chosen["feasible"]
    first = select_models(labels, {"z": good, "a": good})
    reverse = select_models(labels, {"a": good, "z": good})
    assert first == reverse
    assert {result["model"] for result in first.values()} == {"a"}


def test_series_indexes_are_validated_before_conversion():
    y = pd.Series([0, 1], index=["a", "b"])
    with pytest.raises(ValueError, match="align"):
        select_operating_point(y, pd.Series([.1, .9], index=["b", "a"]), "recall90")
    with pytest.raises(ValueError, match="unique"):
        select_operating_point(pd.Series([0, 1], index=["a", "a"]), [.1, .9], "recall90")
    with pytest.raises(ValueError, match="nonmissing"):
        select_operating_point(y, pd.Series([.1, .9], index=["a", None]), "recall90")


@pytest.mark.parametrize("labels,scores", [
    ([0, True], [.1, .9]), ([0, .2, 1], [.1, .2, .9]), ([1, 1], [.1, .9]),
    ([0, 1], [False, .9]), ([0, 1], [".1", ".9"]), ([0, 1], [np.nan, .9]),
    ([0, 1], [np.inf, .9]), ([0, 1], [-.1, .9]), ([0, 1], [.1, 1.1]),
    ([0, 1], [.1]), ([], []), ([[0, 1]], [[.1, .9]]),
])
def test_invalid_inputs_rejected_without_coercing_booleans_or_fractional_labels(labels, scores):
    with pytest.raises(ValueError):
        select_operating_point(labels, scores, "recall90")


def test_unknown_modes_and_unnamed_models_rejected():
    with pytest.raises(ValueError, match="Unknown"):
        select_operating_point([0, 1], [.1, .9], "test_tuned")
    for models in ({}, {1: [.1, .9]}, {"": [.1, .9]}):
        with pytest.raises(ValueError):
            select_model([0, 1], models, "precision90")


@pytest.mark.parametrize("threshold", [True, np.nan, -.1, 1.1, "0.5"])
def test_external_evaluation_rejects_invalid_threshold(threshold):
    with pytest.raises(ValueError):
        evaluate_policy([0, 1], [.1, .9], threshold)
