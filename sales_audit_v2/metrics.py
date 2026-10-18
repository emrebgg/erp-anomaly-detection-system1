"""Paired salesperson-cluster intervals for an explicitly reused holdout."""
import numpy as np
from literature_benchmark.metrics import WeightedAP
from .core import PRIMARY


def paired_interval(runs, repeats=1000):
    groups = np.unique(np.concatenate([run['groups'] for run in runs]))
    prepared = [(np.searchsorted(groups, r['groups']), r['y'], r[PRIMARY] >= r['threshold'],
        r['profile_catboost'] >= r['baseline_threshold'], WeightedAP(r['y'], r[PRIMARY]),
        WeightedAP(r['y'], r['profile_catboost'])) for r in runs]
    rng, draws = np.random.RandomState(20261020), []
    for _ in range(repeats):
        weights = np.bincount(rng.randint(len(groups), size=len(groups)), minlength=len(groups))
        values = []
        for ids, y, current, old, ap, baseline in prepared:
            w = weights[ids]
            metrics = []
            for flags in [current, old]:
                tp, fp, fn = (w * (flags & (y == 1))).sum(), (w * (flags & (y == 0))).sum(), (w * (~flags & (y == 1))).sum()
                p, r = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
                metrics.append(np.array([p, r, 2 * p * r / max(p + r, 1e-15)]))
            values.append([*(100 * (metrics[0] - metrics[1])), 100 * (ap(w) - baseline(w))])
        mean = np.mean(values, axis=0)
        if np.isfinite(mean).all():
            draws.append(mean)
    if len(draws) < .95 * repeats:
        raise ValueError('Too few valid paired sales bootstrap draws')
    lower, upper = np.quantile(draws, [.025, .975], axis=0)
    return {'repeats': repeats, 'valid_repeats': len(draws),
        'intervals': {name: {'lower': float(lower[i]), 'upper': float(upper[i])}
            for i, name in enumerate(['precision_delta_pp', 'recall_delta_pp', 'f1_delta_pp', 'ap_delta_pp'])},
        'interpretation': 'Reused V1 holdout; conditional fixed-model, shared-salesperson resampling. No independent blind validation or refit/selection/inspection-bias/product/company uncertainty.'}
