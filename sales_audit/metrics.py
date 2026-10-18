"""Salesperson-cluster uncertainty conditional on fixed models and inspection cohort."""
import numpy as np

from literature_benchmark.metrics import WeightedAP
from .core import PRIMARY


def clustered_interval(runs, repeats=1000):
    groups = np.unique(np.concatenate([r['groups'] for r in runs]))
    prepared = [(np.searchsorted(groups, r['groups']), r['y'], r[PRIMARY] >= r['threshold'],
        WeightedAP(r['y'], r[PRIMARY]), WeightedAP(r['y'], r['raw_catboost'])) for r in runs]
    rng = np.random.RandomState(20261018)
    draws = []
    for _ in range(repeats):
        group_weights = np.bincount(rng.randint(len(groups), size=len(groups)), minlength=len(groups))
        values = []
        for ids, y, flags, ap, baseline in prepared:
            w = group_weights[ids]
            tp, fp, fn = (w * (flags & (y == 1))).sum(), (w * (flags & (y == 0))).sum(), (w * (~flags & (y == 1))).sum()
            values.append([tp / max(tp + fp, 1), tp / max(tp + fn, 1), ap(w), 100 * (ap(w) - baseline(w))])
        point = np.mean(values, axis=0)
        if np.isfinite(point).all():
            draws.append(point)
    if len(draws) < .95 * repeats:
        raise ValueError('Too few valid salesperson bootstrap resamples')
    quantiles = np.quantile(draws, [.025, .975], axis=0)
    return {'repeats': repeats, 'valid_repeats': len(draws),
        'intervals': {key: {'lower': float(quantiles[0, i]), 'upper': float(quantiles[1, i])}
            for i, key in enumerate(['precision', 'recall', 'average_precision', 'ap_gain_vs_raw_pp'])},
        'interpretation': 'Conditional on fixed models and the inspected-source cohort; shared salesperson resampling across model seeds. No refit, inspection-selection-bias, product/cohort or population-of-companies uncertainty.'}
