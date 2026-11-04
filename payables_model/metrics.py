"""Target workload includes off-target anomalies; missing evidence is explicit."""
import math

import numpy as np
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score

from payables_pilot.core import classify
from . import core


def labels(source, values):
    result = []
    for y, label in values:
        scope, family = classify(source, str(label), int(y))
        result.append(core.CLASSES.index(family if scope == 'target' else scope))
    return np.asarray(result, int)


def decode(probabilities, sources, threshold):
    p = np.asarray(probabilities, float)
    sources = np.asarray(sources, str)
    if p.shape != (len(sources), 6) or not np.isfinite(p).all() or (p < 0).any() or not np.allclose(p.sum(axis=1), 1., atol=1e-6):
        raise ValueError('Expected six finite class probabilities')
    if not set(sources) <= {'synb2b', 'finrca'} or not 0 <= threshold <= 1:
        raise ValueError('Unknown source or threshold')
    supported = np.ones_like(p, dtype=bool)
    supported[sources == 'synb2b', 2:4] = False  # explicit adapter contract, never evaluation labels
    top = p.argmax(axis=1)
    available = supported[np.arange(len(p)), top]
    target_values = np.where(supported[:, 1:5], p[:, 1:5], 0.)
    score = target_values.sum(axis=1)  # no renormalization or invented missing modality
    alarm = available & (score >= threshold)
    family = target_values.argmax(axis=1) + 1
    non_target = np.where(p[:, 0] >= p[:, 5], 0, 5)
    decision = np.where(alarm, family, non_target)
    decision[~available] = -1
    return {'score': score, 'available': available, 'alarm': alarm, 'decision': decision, 'raw_class': top}


def summary(y, probabilities, sources, threshold, identities=None):
    y = np.asarray(y, int)
    d = decode(probabilities, sources, threshold)
    if y.shape != d['score'].shape or not set(y) <= set(range(6)):
        raise ValueError('Invalid class labels')
    target, normal, outside = (y >= 1) & (y <= 4), y == 0, y == 5
    alarm = d['alarm']
    tp = int((target & alarm).sum())
    normal_fp, outside_fp = int((normal & alarm).sum()), int((outside & alarm).sum())
    metrics = {'records': len(y), 'target_positives': int(target.sum()), 'normal_cases': int(normal.sum()), 'outside_cases': int(outside.sum()),
        'target_tp': tp, 'normal_false_alarms': normal_fp, 'outside_target_alarms': outside_fp,
        'target_fn': int((target & ~alarm).sum()), 'target_alarms': int(alarm.sum()),
        'target_precision': tp / int(alarm.sum()) if alarm.any() else None,
        'target_recall': tp / int(target.sum()) if target.any() else None,
        'average_precision': float(average_precision_score(target, np.where(d['available'], d['score'], -1.))) if target.any() and (~target).any() else None,
        'decision_coverage': float(d['available'].mean()), 'abstentions': int((~d['available']).sum()),
        'positive_abstentions': int((target & ~d['available']).sum()),
        'typed_macro_f1': float(f1_score(y, d['decision'], labels=sorted(set(y)), average='macro', zero_division=0)),
        'class_order': core.CLASSES + ['insufficient_evidence'],
        'confusion': confusion_matrix(y, np.where(d['decision'] == -1, 6, d['decision']), labels=list(range(7))).tolist(),
        'families': []}
    for i, family in enumerate(core.CLASSES[1:5], 1):
        true, predicted = y == i, d['decision'] == i
        exact = int((true & predicted).sum())
        metrics['families'].append({'id': family, 'positives': int(true.sum()), 'typed_tp': exact,
            'detected': int((true & alarm).sum()), 'typed_precision': exact / int(predicted.sum()) if predicted.any() else None,
            'typed_recall': exact / int(true.sum()) if true.any() else None})
    if identities is not None:
        ids = np.asarray(identities, str)
        if len(ids) != len(y) or len(set(ids)) != len(ids):
            raise ValueError('Capacity needs unique aligned identities')
        metrics['capacities'] = []
        for share in [.01, .05]:
            # Unavailable records stay in the universe, but are not target candidates.
            ranked = np.lexsort((ids, -np.where(d['available'], d['score'], -1.)))
            chosen = ranked[:math.ceil(share * len(y))]
            found = int((target[chosen] & d['available'][chosen]).sum())
            metrics['capacities'].append({'share': share, 'reviewed': len(chosen), 'target_found': found,
                'target_recall': found / int(target.sum()) if target.any() else None,
                'normal_reviewed': int(normal[chosen].sum()), 'outside_reviewed': int(outside[chosen].sum()),
                'unavailable_reviewed': int((~d['available'][chosen]).sum())})
    return metrics


def choose_threshold(worlds):
    # Every distinct score, plus above-maximum (within [0,1]), assessed exactly.
    decoded = [decode(p, sources, .5) for _, p, sources in worlds]
    cuts = np.unique(np.r_[1., *[d['score'] for d in decoded]])
    valid = np.ones(len(cuts), bool)
    recalls, precisions, f1s = [], [], []
    for (y, _, _), d in zip(worlds, decoded):
        target = (np.asarray(y) >= 1) & (np.asarray(y) <= 4)
        values = np.where(d['available'], d['score'], -1.)
        order = np.argsort(values, kind='stable')
        prefix = np.r_[0, np.cumsum(target[order])]
        index = np.searchsorted(values[order], cuts, side='left')
        tp = prefix[-1] - prefix[index]
        n = len(values) - index
        p, r = tp / np.maximum(n, 1), tp / max(1, int(target.sum()))
        valid &= (p >= .90) & (tp >= 5)
        precisions.append(p); recalls.append(r); f1s.append(2 * p * r / np.maximum(p + r, 1e-12))
    p, r, f1 = [np.mean(values, axis=0) for values in [precisions, recalls, f1s]]
    eligible = np.flatnonzero(valid)
    pool = eligible if len(eligible) else np.arange(len(cuts))
    selected = pool[np.lexsort((cuts[pool], p[pool], f1[pool], r[pool]))[-1]] if len(eligible) else pool[np.lexsort((cuts[pool], p[pool], r[pool], f1[pool]))[-1]]
    return {'threshold': float(cuts[selected]), 'precision_gate_met': bool(len(eligible)),
            'macro_recall': float(r[selected]), 'macro_precision': float(p[selected])}
