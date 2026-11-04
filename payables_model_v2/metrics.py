"""Calibration-only operating points, class AP and world-level paired intervals."""
import numpy as np
from sklearn.metrics import average_precision_score
from payables_model import metrics as previous, core as v1_core
from . import core


def threshold(worlds):
    decoded = [previous.decode(p, src, .5) for _, p, src in worlds]
    cuts = np.unique(np.r_[1., *[d['score'] for d in decoded]])
    eligible = np.ones(len(cuts), bool)
    precisions, recalls = [], []
    for (y, _, _), d in zip(worlds, decoded):
        target = (y >= 1) & (y <= 4)
        scores = np.where(d['available'], d['score'], -1.)
        order = np.argsort(scores, kind='stable')
        prefix = np.r_[0, np.cumsum(target[order])]
        index = np.searchsorted(scores[order], cuts, side='left')
        tp, alarms = prefix[-1] - prefix[index], len(scores) - index
        p, r = tp / np.maximum(alarms, 1), tp / max(1, target.sum())
        eligible &= (p >= core.CALIBRATION_PRECISION) & (tp >= 10)
        precisions.append(p); recalls.append(r)
    p, r = np.mean(precisions, axis=0), np.mean(recalls, axis=0)
    f1 = 2 * p * r / np.maximum(p + r, 1e-12)
    choices = np.flatnonzero(eligible)
    gate = len(choices) > 0
    if not gate: choices = np.arange(len(cuts))
    keys = (cuts[choices], p[choices], f1[choices], r[choices]) if gate else (cuts[choices], p[choices], r[choices], f1[choices])
    chosen = choices[np.lexsort(keys)[-1]]
    return {'threshold': float(cuts[chosen]), 'precision_gate_met': bool(gate),
        'macro_precision': float(p[chosen]), 'macro_recall': float(r[chosen])}


def summary(y, p, kind, cut, identities=None):
    result = previous.summary(y, p, np.repeat(kind, len(y)), cut, identities)
    scores = []
    for i, item in enumerate(result['families'], 1):
        target = y == i
        item['average_precision'] = float(average_precision_score(target, p[:, i])) if target.any() else None
        if item['average_precision'] is not None: scores.append(item['average_precision'])
    result['family_macro_ap'] = float(np.mean(scores))
    return result


def mean_metrics(values):
    keys = ['target_precision', 'target_recall', 'average_precision', 'typed_macro_f1',
        'family_macro_ap', 'decision_coverage', 'normal_false_alarms', 'outside_target_alarms']
    result = {k: float(np.mean([v[k] for v in values])) if all(v[k] is not None for v in values) else None for k in keys}
    result['families'] = [{'id': name, **{k: float(np.mean([v['families'][i][k] for v in values]))
        if all(v['families'][i][k] is not None for v in values) else None
        for k in ['typed_precision', 'typed_recall', 'average_precision']}} for i, name in enumerate(v1_core.TARGETS)]
    result['capacities'] = [{'share': share, 'target_recall': float(np.mean([v['capacities'][i]['target_recall'] for v in values]))}
        for i, share in enumerate([.01, .05])] if 'capacities' in values[0] else []
    return result


def interval(differences):
    """Paired world means after averaging training seeds; not record/seed pseudoreplication."""
    values = np.asarray(differences, float)
    if len(values) < 2 or not np.isfinite(values).all(): raise ValueError('Need independent generated worlds')
    rng = np.random.default_rng(20261021)
    samples = rng.choice(values, size=(10000, len(values)), replace=True).mean(axis=1)
    low, high = np.quantile(samples, [.025, .975])
    return {'mean': float(values.mean()), 'low': float(low), 'high': float(high), 'worlds': len(values),
        'method': 'paired percentile bootstrap of world means; training seeds averaged first; conditional on this producer; only five worlds'}
