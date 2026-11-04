import numpy as np
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score

from research_metrics import (binary_metrics, paired_ap_bootstrap,
                              top_budget_metrics)


def test_binary_metrics_counts_ranking_and_operational_rates():
    y = np.array([1, 0, 1, 1, 0, 0])
    scores = np.array([.9, .8, .7, .6, .5, .4])
    m = binary_metrics(y, scores, .65)
    assert (m['tp'], m['fp'], m['fn'], m['tn']) == (2, 1, 1, 2)
    assert (m['positives'], m['negatives'], m['alarms']) == (3, 3, 3)
    assert m['precision'] == pytest.approx(2 / 3)
    assert m['recall'] == pytest.approx(2 / 3)
    assert m['f1'] == pytest.approx(2 / 3)
    assert m['average_precision'] == pytest.approx(average_precision_score(y, scores))
    assert m['roc_auc'] == pytest.approx(roc_auc_score(y, scores))
    assert m['false_alarms_per_10000_negatives'] == pytest.approx(10000 / 3)
    assert m['review_fraction'] == pytest.approx(.5)
    assert m['coverage'] == 1 and m['unscored_positives'] == 0
    assert m['all_positive_case_detection'] == m['recall']


def test_single_class_ap_and_roc_are_null_not_normal_assumptions():
    negative = binary_metrics([0, 0, 0], [.1, .2, .3], .25)
    assert negative['average_precision'] is None and negative['roc_auc'] is None
    assert negative['recall'] is None and negative['precision'] == 0
    assert negative['tp'] == 0 and negative['fp'] == 1
    assert negative['false_alarms_per_10000_negatives'] == pytest.approx(10000 / 3)

    positive = binary_metrics([1, 1], [.6, .7], .5)
    assert positive['average_precision'] is None and positive['roc_auc'] is None
    assert positive['precision'] == positive['recall'] == positive['f1'] == 1
    assert positive['false_alarms_per_10000_negatives'] is None
    assert positive['all_positive_detection'] == 1

    empty_alarms = binary_metrics([0, 0], [.1, .2], .5)
    assert empty_alarms['precision'] is None and empty_alarms['recall'] is None
    assert empty_alarms['f1'] is None


@pytest.mark.parametrize('labels,scores', [
    ([0, 1], [.1]), ([0, 1], [.1, .2, .3]), ([0, 2], [.1, .2]),
    ([0, np.nan], [.1, .2]), ([0, 1], [.1, np.nan]), ([0, 1], [.1, np.inf]),
    ([], []),
])
def test_binary_metrics_rejects_misaligned_or_invalid_inputs(labels, scores):
    with pytest.raises(ValueError):
        binary_metrics(labels, scores)


@pytest.mark.parametrize('mask', [[True], [True, 2], [[True, False]]])
def test_binary_metrics_rejects_invalid_masks(mask):
    with pytest.raises(ValueError):
        binary_metrics([0, 1], [.1, .2], scored_mask=mask)


def test_unscored_rows_cannot_hide_nonfinite_scores_or_become_negatives():
    with pytest.raises(ValueError):
        binary_metrics([0, 1], [.1, np.nan], scored_mask=[True, False])

    y = np.array([1, 0, 1, 0])
    scores = np.array([.9, .2, .8, .1])
    m = binary_metrics(y, scores, .5, scored_mask=[True, True, False, False])
    assert (m['tp'], m['fp'], m['fn'], m['tn']) == (1, 0, 0, 1)
    assert m['precision'] == 1 and m['recall'] == 1
    assert m['all_positive_case_detection'] == .5
    assert m['unscored_positives'] == m['positive_abstentions'] == 1
    assert m['unscored_negatives'] == 1
    assert m['coverage'] == m['decision_coverage'] == .5
    assert m['review_fraction'] == .25
    assert m['average_precision'] == 1 and m['roc_auc'] == 1


def test_top_budget_uses_ceil_and_full_population_denominators():
    y = np.zeros(150, dtype=int)
    y[[0, 140, 149]] = 1
    scores = np.linspace(0, 1, 150)
    results = top_budget_metrics(y, scores)
    assert set(results) == {.01, .05}

    tiny = results[.01]
    assert tiny['top_count'] == tiny['selected'] == 2
    assert tiny['tp'] == 1 and tiny['precision'] == pytest.approx(.5)
    assert tiny['recall'] == pytest.approx(1 / 3)
    assert tiny['review_fraction'] == pytest.approx(2 / 150)

    small = results[.05]
    assert small['top_count'] == small['selected'] == 8
    assert small['tp'] == 1 and small['precision'] == pytest.approx(1 / 8)
    assert small['recall'] == pytest.approx(1 / 3)
    assert small['review_fraction'] == pytest.approx(8 / 150)

    scalar = top_budget_metrics(y, scores, fractions=.01)
    assert scalar['top_count'] == 2 and scalar['fraction'] == .01


def test_top_budget_ties_are_stable_by_row_not_by_label():
    scores = np.ones(4)
    first = top_budget_metrics([0, 0, 1, 1], scores, fractions=.5)
    assert first['selected'] == 2 and first['tp'] == 0
    assert first['precision'] == 0 and first['recall'] == 0
    # A label-aware tie break would have selected rows 2 and 3 above.
    second = top_budget_metrics([1, 1, 0, 0], scores, fractions=.5)
    assert second['selected'] == 2 and second['tp'] == 2
    assert second['precision'] == 1 and second['recall'] == 1


def test_top_budget_support_mask_preserves_coverage_and_positive_abstentions():
    y = np.zeros(100, dtype=int)
    y[[2, 90]] = 1
    scores = np.full(100, .1)
    scores[2], scores[90] = .9, 1.
    mask = np.zeros(100, dtype=bool)
    mask[:10] = True
    result = top_budget_metrics(y, scores, .05, scored_mask=mask)
    assert result['top_count'] == 5 and result['selected'] == 5
    assert result['shortfall'] == 0 and result['tp'] == 1
    assert result['precision'] == pytest.approx(1 / 5)
    assert result['recall'] == pytest.approx(1 / 2)
    assert result['scored_recall'] == 1
    assert result['coverage'] == pytest.approx(.1)
    assert result['unscored_positives'] == result['positive_abstentions'] == 1
    assert result['review_fraction'] == pytest.approx(.05)

    # A high-scoring unscored case is never silently promoted into the queue.
    short = top_budget_metrics(y, scores, .05, scored_mask=[True, True, True] + [False] * 97)
    assert short['selected'] == 3 and short['shortfall'] == 2
    assert short['tp'] == 1 and short['precision'] == pytest.approx(1 / 3)
    assert short['review_fraction'] == pytest.approx(.03)
    assert short['coverage'] == pytest.approx(.03)


@pytest.mark.parametrize('fractions', [0, -.01, 1.01, ()])
def test_top_budget_rejects_invalid_fraction_requests(fractions):
    with pytest.raises(ValueError):
        top_budget_metrics([0, 1], [.1, .2], fractions)


def _bootstrap_fixture():
    rng = np.random.RandomState(3)
    groups = np.repeat(np.arange(24), 5)
    y = (groups % 4 == 0).astype(int)
    strong = np.where(y == 1, .65, .35) + rng.normal(0, .12, len(y))
    weak = np.where(y == 1, .55, .45) + rng.normal(0, .12, len(y))
    return y, strong, weak, groups


def test_paired_group_bootstrap_is_seeded_conditional_and_reports_validity():
    y, strong, weak, groups = _bootstrap_fixture()
    first = paired_ap_bootstrap(y, strong, weak, groups, repeats=80, seed=11)
    again = paired_ap_bootstrap(y, strong, weak, groups, repeats=80, seed=11)
    assert first == again
    expected = average_precision_score(y, strong) - average_precision_score(y, weak)
    assert first['delta'] == pytest.approx(expected)
    assert first['delta'] > 0 and first['lower'] <= first['upper']
    assert 0 < first['valid_repeats'] <= first['repeats'] == 80
    assert first['invalid_repeats'] == 80 - first['valid_repeats']
    assert first['conditional'] and first['paired'] and first['unit'] == 'group'
    assert first['groups'] == 24 and first['records'] == len(y)


def test_paired_bootstrap_is_paired_and_invariant_to_row_order():
    y, strong, weak, groups = _bootstrap_fixture()
    same = paired_ap_bootstrap(y, strong, strong, groups, repeats=40, seed=5)
    assert same['delta'] == 0 and same['lower'] == same['upper'] == 0

    order = np.random.RandomState(9).permutation(len(y))
    shuffled = paired_ap_bootstrap(y[order], strong[order], weak[order], groups[order],
                                   repeats=80, seed=11)
    original = paired_ap_bootstrap(y, strong, weak, groups, repeats=80, seed=11)
    assert shuffled['valid_repeats'] == original['valid_repeats']
    assert shuffled['delta'] == pytest.approx(original['delta'])
    assert shuffled['lower'] == pytest.approx(original['lower'])
    assert shuffled['upper'] == pytest.approx(original['upper'])


def test_group_bootstrap_skips_draws_that_lose_a_class():
    groups = np.arange(21)
    y = np.r_[np.zeros(20, dtype=int), 1]
    scores = np.r_[np.linspace(.1, .4, 20), .9]
    baseline = np.full(21, .5)
    result = paired_ap_bootstrap(y, scores, baseline, groups, repeats=100, seed=3)
    assert 0 < result['valid_repeats'] < result['repeats']
    assert result['invalid_repeats'] == result['repeats'] - result['valid_repeats']
    assert result['lower'] <= result['upper']


@pytest.mark.parametrize('labels,scores,baseline,groups,repeats', [
    ([1, 1], [.1, .2], [.1, .2], [0, 1], 10),
    ([0, 1], [.1, .2], [.1], [0, 1], 10),
    ([0, 1], [.1, .2], [.1, np.nan], [0, 1], 10),
    ([0, 1], [.1, .2], [.1, .2], [0], 10),
    ([0, 1], [.1, .2], [.1, .2], [0, 1], 0),
])
def test_bootstrap_rejects_invalid_inputs(labels, scores, baseline, groups, repeats):
    with pytest.raises(ValueError):
        paired_ap_bootstrap(labels, scores, baseline, groups, repeats=repeats)
