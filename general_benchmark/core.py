"""Label-free estimators and prespecified splits; no model/threshold selection on labels."""
from __future__ import annotations

import math
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.preprocessing import MinMaxScaler

METHODS = ('isolation_forest', 'knn', 'lof', 'rank_mean')
PRIMARY = 'rank_mean'
PARAMETERS = {
    'isolation_forest': {'n_estimators': 100, 'max_samples': 'auto', 'contamination': 'auto', 'n_jobs': 4},
    'knn': {'n_neighbors': 5, 'metric': 'minkowski', 'p': 2, 'n_jobs': 4},
    'lof': {'n_neighbors': 20, 'novelty': True, 'contamination': 'auto', 'n_jobs': 4},
    'rank_mean': 'Equal mean of three training-reference empirical mid-CDF ranks; fixed before any test',
}


def partitions(x, y, seed, mode):
    """Official-style 10k cap/70:30 stratification, plus a separate duplicate-group audit."""
    if mode not in ('adbench_style', 'group_holdout'):
        raise ValueError('Unknown split mode')
    rng = np.random.RandomState(seed)
    source = np.arange(len(y))
    if len(source) > 10000:
        source = rng.choice(source, 10000, replace=False)
    values, truth = x[source], y[source]
    _, group = np.unique(values, axis=0, return_inverse=True)
    if mode == 'adbench_style':
        train, test = train_test_split(np.arange(len(source)), test_size=.3, stratify=truth, random_state=rng)
    else:
        groups = np.arange(group.max() + 1)
        group_label = np.zeros(len(groups), dtype=np.int64)
        np.maximum.at(group_label, group, truth)
        train_groups, test_groups = train_test_split(groups, test_size=.3, stratify=group_label, random_state=rng)
        train, test = np.flatnonzero(np.isin(group, train_groups)), np.flatnonzero(np.isin(group, test_groups))
    overlap = np.intersect1d(group[train], group[test])
    positive = np.bincount(group, weights=truth)
    negative = np.bincount(group, weights=1 - truth)
    scaler = MinMaxScaler().fit(values[train])
    return {
        'train_x': scaler.transform(values[train]), 'test_x': scaler.transform(values[test]),
        'train_ids': source[train], 'test_ids': source[test], 'test_y': truth[test], 'test_groups': group[test],
        'audit': {'train_rows': len(train), 'test_rows': len(test), 'test_positives': int(truth[test].sum()),
                  'sampled_rows': len(source), 'full_source_rows': len(y), 'distinct_input_groups': len(np.unique(group)),
                  'train_test_shared_input_groups': len(overlap),
                  'conflicting_label_groups': int(np.sum((positive > 0) & (negative > 0)))},
    }


def empirical_rank(reference, values):
    reference = np.sort(np.asarray(reference, dtype=float))
    values = np.asarray(values, dtype=float)
    if reference.ndim != 1 or len(reference) == 0 or not np.isfinite(reference).all() or not np.isfinite(values).all():
        raise ValueError('Finite nonempty score references required')
    return (np.searchsorted(reference, values, side='left') + np.searchsorted(reference, values, side='right')) / (2 * len(reference))


class UnsupervisedSuite:
    """No target parameter: injected/source labels cannot be passed to training."""
    def __init__(self, seed):
        self.seed = seed

    def fit(self, x):
        x = np.asarray(x)
        self.forest = IsolationForest(random_state=self.seed, **PARAMETERS['isolation_forest']).fit(x)
        self.knn = NearestNeighbors(**PARAMETERS['knn']).fit(x)
        self.local = LocalOutlierFactor(**PARAMETERS['lof']).fit(x)
        self.reference = {
            'isolation_forest': -self.forest.score_samples(x),
            # Query without explicit X excludes the training observation itself.
            'knn': self.knn.kneighbors(n_neighbors=5, return_distance=True)[0][:, -1],
            'lof': -self.local.negative_outlier_factor_,
        }
        return self

    def scores(self, x):
        result = {
            'isolation_forest': -self.forest.score_samples(x),
            'knn': self.knn.kneighbors(x, n_neighbors=5, return_distance=True)[0][:, -1],
            'lof': -self.local.score_samples(x),
        }
        result[PRIMARY] = np.mean([empirical_rank(self.reference[name], result[name]) for name in result], axis=0)
        if any(not np.isfinite(score).all() for score in result.values()):
            raise ValueError('Nonfinite anomaly score')
        return result


def evaluate(y, score, ids):
    y, score, ids = np.asarray(y), np.asarray(score), np.asarray(ids)
    if len(y) != len(score) or len(y) != len(ids) or len(np.unique(ids)) != len(ids) or set(np.unique(y)) != {0, 1}:
        raise ValueError('Aligned binary test labels and unique source IDs required')
    if not np.isfinite(score).all():
        raise ValueError('Finite evaluation scores required')
    result = {'average_precision': float(average_precision_score(y, score)), 'roc_auc': float(roc_auc_score(y, score))}
    # Batch review budgets, NOT oracle anomaly-rate cutoffs or real-time thresholds.
    order = np.lexsort((ids, -score))
    for fraction in (.01, .05):
        count = max(1, math.ceil(len(y) * fraction))
        tp = int(y[order[:count]].sum())
        result[f'top_{int(fraction * 100)}pct'] = {'reviewed': count, 'tp': tp, 'fp': count - tp,
            'fn': int(y.sum()) - tp, 'precision': tp / count, 'recall': tp / int(y.sum())}
    return result
