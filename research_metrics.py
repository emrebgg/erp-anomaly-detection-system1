"""Bounded shared evaluation primitives for binary operational research.

All functions are label-blind at decision time. Scores are validated as finite
before any optional support mask is applied, so an unscored row can never hide
a non-finite score. Unscored rows are reported explicitly rather than being
silently treated as negatives. The module fits no models and performs no I/O.
"""
from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

DEFAULT_FRACTIONS = (.01, .05)
DEFAULT_BOOTSTRAP_SEED = 20261020


def _prepare(labels, scores, scored_mask=None):
    y = np.asarray(labels)
    values = np.asarray(scores, dtype=float)
    if y.ndim != 1 or values.ndim != 1 or y.shape != values.shape or not len(y):
        raise ValueError('Aligned non-empty one-dimensional labels and scores required')
    if not np.isin(y, [0, 1]).all():
        raise ValueError('Labels must be binary 0/1')
    if not np.isfinite(values).all():
        raise ValueError('All scores must be finite, including unscored rows')
    mask = np.ones(len(y), dtype=bool) if scored_mask is None else np.asarray(scored_mask)
    if mask.ndim != 1 or mask.shape != y.shape:
        raise ValueError('scored_mask must align with labels')
    if mask.dtype != bool:
        if not np.isin(mask, [0, 1]).all():
            raise ValueError('scored_mask must be boolean')
        mask = mask.astype(bool)
    return y.astype(np.int8), values, mask


def _ratio(numerator, denominator):
    return None if denominator == 0 else float(numerator / denominator)


def binary_metrics(labels, scores, threshold=.5, scored_mask=None):
    """Threshold metrics and ranking metrics for binary labels.

    Confusion counts and precision/recall/F1 use scored rows only. When a
    support mask is supplied, ``all_positive_case_detection`` keeps every
    labeled positive in its denominator and ``unscored_positives`` (also named
    ``positive_abstentions``) records positives that could not be decided.
    AP and ROC AUC are null when the scored population has fewer than two
    classes; no unsupported metric is replaced by a normal-class assumption.
    """
    y, values, mask = _prepare(labels, scores, scored_mask)
    if not np.isfinite(float(threshold)):
        raise ValueError('Threshold must be finite')
    threshold = float(threshold)

    flagged = mask & (values >= threshold)
    positive = y == 1
    scored_positive = positive & mask
    scored_negative = ~positive & mask
    tp = int((flagged & positive).sum())
    fp = int((flagged & ~positive).sum())
    fn = int((scored_positive & ~flagged).sum())
    tn = int((scored_negative & ~flagged).sum())
    alarms = tp + fp
    positives = int(positive.sum())
    negatives = int((~positive).sum())
    scored_positives = int(scored_positive.sum())
    scored_negatives = int(scored_negative.sum())
    scored_records = int(mask.sum())
    unscored_positives = positives - scored_positives

    precision = _ratio(tp, alarms)
    recall = _ratio(tp, scored_positives)
    f1_denominator = 2 * tp + fp + fn
    f1 = _ratio(2 * tp, f1_denominator)
    both_scored_classes = scored_positives > 0 and scored_negatives > 0
    scored_y, scored_values = y[mask], values[mask]
    average_precision = (float(average_precision_score(scored_y, scored_values))
                         if both_scored_classes else None)
    roc_auc = float(roc_auc_score(scored_y, scored_values)) if both_scored_classes else None
    all_positive_detection = _ratio(tp, positives)
    coverage = float(mask.mean())

    return {
        'records': len(y), 'positives': positives, 'negatives': negatives,
        'positive_records': positives, 'negative_records': negatives,
        'scored_records': scored_records, 'unscored_records': len(y) - scored_records,
        'scored_positives': scored_positives, 'scored_negatives': scored_negatives,
        'unscored_positives': unscored_positives, 'positive_abstentions': unscored_positives,
        'unscored_negatives': negatives - scored_negatives,
        'coverage': coverage, 'decision_coverage': coverage, 'case_coverage': coverage,
        'threshold': threshold, 'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn, 'alarms': alarms,
        'precision': precision, 'recall': recall, 'f1': f1,
        'average_precision': average_precision, 'roc_auc': roc_auc,
        'false_alarms_per_10000_negatives': (10000 * fp / scored_negatives
                                             if scored_negatives else None),
        'review_fraction': alarms / len(y),
        'all_positive_detection': all_positive_detection,
        'all_positive_case_detection': all_positive_detection,
    }


def _budget(labels, scores, fraction, mask):
    y, values = labels, scores
    population = len(y)
    if not 0 < fraction <= 1:
        raise ValueError('Budget fractions must be in (0, 1]')
    eligible = np.flatnonzero(mask)
    order = eligible[np.argsort(-values[eligible], kind='stable')]
    requested = int(np.ceil(fraction * population))
    selected_count = min(requested, len(order))
    selected = order[:selected_count]
    tp = int(y[selected].sum())
    positives = int(y.sum())
    scored_positives = int(y[mask].sum())
    coverage = float(mask.mean())
    precision = _ratio(tp, selected_count)
    all_positive_recall = _ratio(tp, positives)
    return {
        'fraction': float(fraction), 'population': population, 'positives': positives,
        'top_count': requested, 'selected': selected_count, 'shortfall': requested - selected_count,
        'tp': tp, 'fp': selected_count - tp,
        'precision': precision, 'recall': all_positive_recall,
        'scored_recall': _ratio(tp, scored_positives),
        'all_positive_recall': all_positive_recall,
        'all_positive_case_detection': all_positive_recall,
        'review_fraction': selected_count / population,
        'coverage': coverage, 'decision_coverage': coverage,
        'scored_records': int(mask.sum()), 'unscored_records': int((~mask).sum()),
        'unscored_positives': positives - scored_positives,
        'positive_abstentions': positives - scored_positives,
    }


def top_budget_metrics(labels, scores, fractions=DEFAULT_FRACTIONS, scored_mask=None):
    """Metrics at fixed top-score review budgets.

    The budget is ``ceil(fraction * population)`` where population is every
    labeled row, never a class-balanced or silently reduced denominator. Rows
    are ranked by score only, with a stable original-row tie break, so labels
    cannot influence selection. Recall uses all labeled positives; precision
    uses the selected alerts. With a support mask, only scored rows can be
    selected, and any inability to fill the requested budget is explicit in
    ``shortfall``. A scalar fraction returns one metric dict; a sequence
    returns a dict keyed by the requested fractions.
    """
    y, values, mask = _prepare(labels, scores, scored_mask)
    scalar = np.isscalar(fractions)
    requested = [float(fractions)] if scalar else [float(f) for f in fractions]
    if not requested:
        raise ValueError('At least one budget fraction required')
    result = {f: _budget(y, values, f, mask) for f in requested}
    return result[requested[0]] if scalar else result


def _weighted_ap(y, scores, weights):
    """Average precision for integer group weights, grouping exact ties."""
    order = np.argsort(-scores, kind='stable')
    sorted_scores, sorted_y, sorted_weights = scores[order], y[order], weights[order]
    starts = np.r_[0, np.flatnonzero(np.diff(sorted_scores)) + 1]
    positives = np.add.reduceat(sorted_weights * sorted_y, starts)
    totals = np.add.reduceat(sorted_weights, starts)
    total_positive = positives.sum()
    if total_positive <= 0:
        return float('nan')
    precision = np.divide(np.cumsum(positives), np.cumsum(totals),
                          out=np.zeros_like(positives, dtype=float),
                          where=np.cumsum(totals) > 0)
    return float(np.sum(precision * positives) / total_positive)


def paired_ap_bootstrap(labels, scores, baseline_scores, groups, repeats=1000,
                        seed=DEFAULT_BOOTSTRAP_SEED, scored_mask=None):
    """Group-level paired bootstrap interval for an AP difference.

    Each replicate samples groups with replacement and keeps every row of the
    selected groups, using the same draws for both score vectors. Resamples
    without both classes are skipped because AP is unsupported there. The
    result is explicitly conditional on the fixed scores and observed groups;
    it does not cover refitting or model-selection uncertainty.
    """
    y, values, mask = _prepare(labels, scores, scored_mask)
    baseline = np.asarray(baseline_scores, dtype=float)
    raw_groups = np.asarray(groups, dtype=object)
    if baseline.ndim != 1 or baseline.shape != y.shape:
        raise ValueError('Baseline scores must align with labels')
    if not np.isfinite(baseline).all():
        raise ValueError('All baseline scores must be finite, including unscored rows')
    if raw_groups.ndim != 1 or raw_groups.shape != y.shape:
        raise ValueError('Groups must align with labels')
    if not isinstance(repeats, (int, np.integer)) or repeats <= 0:
        raise ValueError('repeats must be a positive integer')
    if not isinstance(seed, (int, np.integer)):
        raise ValueError('seed must be an integer')

    y, values, baseline = y[mask], values[mask], baseline[mask]
    raw_groups = raw_groups[mask]
    if not len(y) or len(np.unique(y)) < 2:
        raise ValueError('AP bootstrap requires both classes in the scored population')
    if any(value is None or (isinstance(value, float) and not np.isfinite(value))
           for value in raw_groups):
        raise ValueError('Group identifiers must be non-null')

    groups_as_text = raw_groups.astype(str)
    _, inverse = np.unique(groups_as_text, return_inverse=True)
    group_count = int(inverse.max()) + 1
    rng = np.random.RandomState(int(seed))
    differences = []
    for _ in range(int(repeats)):
        counts = np.bincount(rng.randint(0, group_count, size=group_count),
                             minlength=group_count)
        weights = counts[inverse].astype(float)
        positive_weight = float(np.sum(weights * y))
        total_weight = float(weights.sum())
        # Whole-group draws can omit a class; AP is unsupported in that replicate.
        if positive_weight <= 0 or positive_weight >= total_weight:
            continue
        difference = _weighted_ap(y, values, weights) - _weighted_ap(y, baseline, weights)
        if np.isfinite(difference):
            differences.append(float(difference))

    observed = _weighted_ap(y, values, np.ones(len(y), dtype=float)) - \
        _weighted_ap(y, baseline, np.ones(len(y), dtype=float))
    valid = len(differences)
    if valid:
        lower, upper = np.quantile(differences, [.025, .975])
        lower, upper = float(lower), float(upper)
    else:
        lower = upper = None
    return {
        'delta': float(observed), 'observed_delta': float(observed),
        'lower': lower, 'upper': upper,
        'lower_pp': None if lower is None else 100 * lower,
        'upper_pp': None if upper is None else 100 * upper,
        'repeats': int(repeats), 'valid_repeats': valid,
        'invalid_repeats': int(repeats) - valid, 'seed': int(seed),
        'groups': group_count, 'records': len(y),
        'unit': 'group', 'paired': True, 'conditional': True,
        'interpretation': ('Conditional on fixed scores and the observed group composition; '
                           'entire groups are resampled with shared draws for both methods. '
                           'Refitting, model-selection, and new-group uncertainty are excluded.'),
    }


# Short aliases for callers that use the common repository vocabulary.
evaluate = binary_metrics
top_budget = top_budget_metrics
paired_group_bootstrap = paired_ap_bootstrap
grouped_paired_bootstrap = paired_ap_bootstrap

__all__ = ['binary_metrics', 'top_budget_metrics', 'paired_ap_bootstrap', 'evaluate',
           'top_budget', 'paired_group_bootstrap', 'grouped_paired_bootstrap',
           'DEFAULT_FRACTIONS', 'DEFAULT_BOOTSTRAP_SEED']
