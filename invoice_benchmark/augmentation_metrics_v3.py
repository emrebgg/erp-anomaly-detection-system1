"""Calibration-only operating points with a precision gate in each network."""
import numpy as np

from .metrics import evaluate


def grouped_metrics(labels, scores, groups, threshold):
    y, values, networks = np.asarray(labels), np.asarray(scores), np.asarray(groups)
    if y.shape != networks.shape:
        raise ValueError('Calibration network alignment differs')
    result = evaluate(y, values, threshold)
    result['calibration_groups'] = {str(group): evaluate(y[networks == group], values[networks == group], threshold)
                                    for group in np.unique(networks)}
    result['network_precision_gate'] = all(m['tp'] >= 10 and m['precision'] is not None and m['precision'] >= .9
                                           for m in result['calibration_groups'].values())
    return result


def grouped_operating_point(labels, scores, groups):
    y, values, networks = np.asarray(labels), np.asarray(scores, dtype=float), np.asarray(groups)
    evaluate(y, values, .5)
    if y.shape != networks.shape or len(np.unique(networks)) < 2:
        raise ValueError('At least two aligned calibration networks required')
    thresholds = np.unique(values)
    eligible = np.ones(len(thresholds), dtype=bool)
    total_tp, total_fp = np.zeros(len(thresholds)), np.zeros(len(thresholds))
    for group in np.unique(networks):
        mask = networks == group
        group_y, group_values = y[mask], values[mask]
        if set(group_y) != {0, 1}:
            raise ValueError('Each calibration network requires both classes')
        order = np.argsort(group_values, kind='stable')
        prefix = np.r_[0, np.cumsum(group_y[order])]
        positions = np.searchsorted(group_values[order], thresholds, side='left')
        tp = prefix[-1] - prefix[positions]
        alarms = len(group_y) - positions
        p = tp / np.maximum(alarms, 1)
        eligible &= (p >= .9) & (tp >= 10)
        total_tp += tp
        total_fp += alarms - tp
    p = total_tp / np.maximum(total_tp + total_fp, 1)
    r = total_tp / y.sum()
    f1 = 2 * p * r / np.maximum(p + r, 1e-12)
    pool = np.flatnonzero(eligible)
    if len(pool):
        index = pool[np.lexsort((thresholds[pool], p[pool], f1[pool], r[pool]))[-1]]
        threshold = float(thresholds[index])
    else:
        # Fallback is pooled maximum F1, not pooled precision-gated recall.
        threshold = float(thresholds[np.lexsort((thresholds, p, f1))[-1]])
    return threshold, grouped_metrics(y, values, networks, threshold)


def select_candidate(metrics):
    return max(metrics, key=lambda name: (metrics[name]['network_precision_gate'],
        metrics[name]['recall'] if metrics[name]['network_precision_gate'] else metrics[name]['f1'],
        metrics[name]['f1'], metrics[name]['average_precision'], name))
