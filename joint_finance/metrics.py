"""One calibration threshold per classifier, equal influence for each cohort."""
import numpy as np
from invoice_benchmark.metrics import evaluate


def grouped(y, scores, groups, threshold):
    labels, values, g = np.asarray(y, int), np.asarray(scores, float), np.asarray(groups, str)
    details = {key: evaluate(labels[g == key], values[g == key], threshold) for key in np.unique(g)}
    return {'groups': details, 'macro_precision': float(np.mean([r['precision'] or 0 for r in details.values()])),
        'macro_recall': float(np.mean([r['recall'] or 0 for r in details.values()])),
        'macro_f1': float(np.mean([r['f1'] for r in details.values()])),
        'macro_ap': float(np.mean([r['average_precision'] for r in details.values()])),
        'precision_gate': all(r['precision'] is not None and r['precision'] >= .9 and r['tp'] >= 10 for r in details.values())}


def operating_point(y, scores, groups):
    y, values, groups = np.asarray(y, int), np.asarray(scores, float), np.asarray(groups, str)
    if y.shape != values.shape or y.shape != groups.shape or len(set(groups)) < 2 or not np.isfinite(values).all():
        raise ValueError('Invalid joint calibration arrays')
    cuts = np.unique(values)
    eligible = np.ones(len(cuts), bool)
    precisions, recalls, f1s = [], [], []
    for group in np.unique(groups):
        labels, scores = y[groups == group], values[groups == group]
        if set(labels) != {0, 1}:
            raise ValueError('Each calibration world requires both classes')
        order = np.argsort(scores, kind='stable')
        prefix = np.r_[0, np.cumsum(labels[order])]
        index = np.searchsorted(scores[order], cuts, side='left')
        tp = prefix[-1] - prefix[index]
        alarms = len(labels) - index
        p, r = tp / np.maximum(alarms, 1), tp / labels.sum()
        f1 = 2 * p * r / np.maximum(p + r, 1e-12)
        eligible &= (p >= .9) & (tp >= 10)
        precisions.append(p); recalls.append(r); f1s.append(f1)
    p, r, f1 = [np.mean(v, axis=0) for v in [precisions, recalls, f1s]]
    candidates = np.flatnonzero(eligible)
    if len(candidates):
        chosen = candidates[np.lexsort((cuts[candidates], p[candidates], f1[candidates], r[candidates]))[-1]]
    else:
        chosen = np.lexsort((cuts, p, r, f1))[-1]
    return float(cuts[chosen]), grouped(y, values, groups, float(cuts[chosen]))
