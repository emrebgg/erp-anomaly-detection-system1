"""Validation-only capacity selection; all test negatives remain in evaluation."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve


def evaluate(labels, scores, threshold):
    y, values = np.asarray(labels), np.asarray(scores, dtype=float)
    if (y.ndim != 1 or y.shape != values.shape or not len(y) or not np.isin(y, [0, 1]).all()
            or not np.isfinite(values).all() or ((values < 0) | (values > 1)).any()
            or not np.isfinite(threshold) or not 0 <= threshold <= 1):
        raise ValueError('Aligned binary labels and finite [0,1] scores required')
    positive, flagged = y.astype(bool), values >= threshold
    tp, fp = int((positive & flagged).sum()), int((~positive & flagged).sum())
    fn, tn = int((positive & ~flagged).sum()), int((~positive & ~flagged).sum())
    p, r = (tp / (tp + fp) if tp + fp else None), (tp / (tp + fn) if tp + fn else None)
    return {'records': len(y), 'positives': int(positive.sum()), 'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
            'precision': p, 'recall': r, 'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
            'average_precision': float(average_precision_score(y, values)) if positive.any() else None,
            'alarms': tp + fp, 'both_90_targets_met': bool(tp >= 10 and p is not None and p >= .9 and r >= .9)}


def operating_point(labels, scores):
    y, scores = np.asarray(labels), np.asarray(scores)
    evaluate(y, scores, .5)
    if set(y) != {0, 1}:
        raise ValueError('Calibration requires both classes')
    p, r, threshold = precision_recall_curve(y, scores)
    p, r = p[:-1], r[:-1]
    f1 = 2 * p * r / np.maximum(p + r, 1e-12)
    eligible = np.flatnonzero((p >= .9) & (r * y.sum() >= 10 - 1e-8))
    if len(eligible):
        index = eligible[np.lexsort((threshold[eligible], p[eligible], f1[eligible], r[eligible]))[-1]]
    else:
        index = np.lexsort((threshold, p, f1))[-1]
    selected = float(threshold[index])
    return selected, evaluate(y, scores, selected)


def supplier_bootstrap(labels, flags, suppliers, seed=20261016):
    frame = np.column_stack([np.asarray(labels).astype(bool), np.asarray(flags).astype(bool)])
    _, inverse = np.unique(np.asarray(suppliers).astype(str), return_inverse=True)
    count = int(inverse.max()) + 1
    values = np.zeros((count, 3), dtype=float)
    for column, mask in enumerate((frame[:, 0] & frame[:, 1], ~frame[:, 0] & frame[:, 1], frame[:, 0] & ~frame[:, 1])):
        values[:, column] = np.bincount(inverse, weights=mask, minlength=count)
    weights = np.random.default_rng(seed).multinomial(count, np.ones(count) / count, size=1000)
    tp, fp, fn = (weights @ values).T
    with np.errstate(divide='ignore', invalid='ignore'):
        p, r = tp / (tp + fp), tp / (tp + fn)
    def bounds(values):
        finite = values[np.isfinite(values)]
        return np.quantile(finite, [.025, .975]).tolist() if len(finite) else None
    return {'precision': bounds(p),
            'recall': bounds(r), 'supplier_groups': count,
            'method': '1000 fixed-model supplier-cluster bootstrap resamples; buyer cross-dependence and model-selection uncertainty not covered'}
