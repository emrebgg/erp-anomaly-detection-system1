"""A fixed member-selection policy; no test-based family, weight or threshold choice."""
from __future__ import annotations

import time

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import MinMaxScaler

from benchmark_controls.core import model, partition as grouped_partition
from literature_benchmark.models import BASELINES as FAMILIES, crossfit_folds, estimator
from literature_benchmark.metrics import WeightedAP

MEMBERS = ['cat', 'lgb', 'extra', 'svm']
BASELINES = ['default_' + n for n in FAMILIES]
PRIMARY = 'selected_single'
METHODS = BASELINES + MEMBERS + [PRIMARY, 'mean', 'stack']
SPLIT_SEED = 20261018


def partition(x, y):
    # Identical source rows for all three model seeds, not three independent tests.
    return grouped_partition(x, y, SPLIT_SEED)


def fit_suite(x, y, groups, seed):
    folds = crossfit_folds(x, y, groups, seed)
    oof, models, records = {}, {}, {}
    for name in MEMBERS:
        started = time.perf_counter()
        scores = np.full(len(y), np.nan)
        for train, valid in folds:
            fitted = model(name, seed).fit(x[train], y[train])
            scores[valid] = fitted.predict_proba(x[valid])[:, 1]
        if not np.isfinite(scores).all():
            raise ValueError('Missing prospective OOF predictions')
        oof[name] = scores
        models[name] = model(name, seed).fit(x, y)
        records[name] = {'oof_ap': float(average_precision_score(y, scores)), 'base_fits': 6,
            'fit_predict_seconds': time.perf_counter() - started}
        print('fit_member', name, flush=True)
    chosen = max(MEMBERS, key=lambda n: records[n]['oof_ap'])
    started = time.perf_counter()
    meta = LogisticRegression(C=1, max_iter=2000, random_state=seed).fit(np.column_stack([oof[n] for n in MEMBERS]), y)
    meta_seconds = time.perf_counter() - started
    for family, name in zip(FAMILIES, BASELINES):
        started = time.perf_counter()
        models[name] = make_pipeline(MinMaxScaler(), estimator(family, seed)).fit(x, y)
        records[name] = {'base_fits': 1, 'fit_predict_seconds': time.perf_counter() - started}
    shared_seconds = sum(records[n]['fit_predict_seconds'] for n in MEMBERS)
    budgets = {name: {'base_fits': records[name]['base_fits'], 'meta_fits': 0, 'fit_predict_seconds': records[name]['fit_predict_seconds']} for name in records}
    for name in [PRIMARY, 'mean', 'stack']:
        budgets[name] = {'base_fits': 24, 'meta_fits': int(name == 'stack'),
            'fit_predict_seconds': shared_seconds + (meta_seconds if name == 'stack' else 0)}
    return {'models': models, 'meta': meta, 'oof': oof, 'selection': records, 'chosen': chosen,
        'folds': folds, 'budgets': budgets, 'union_base_fits': 29, 'meta_fits': 1}


def predict(bundle, x):
    scores = {n: fitted.predict_proba(x)[:, 1] for n, fitted in bundle['models'].items()}
    matrix = np.column_stack([scores[n] for n in MEMBERS])
    scores[PRIMARY] = scores[bundle['chosen']]
    scores['mean'] = matrix.mean(axis=1)
    scores['stack'] = bundle['meta'].predict_proba(matrix)[:, 1]
    return scores


def baseline_bootstrap(predictions, repeats=1000):
    """Equal-weight tasks, common source-group resampling across model seeds."""
    prepared = []
    for runs in predictions.values():
        groups = np.unique(np.concatenate([r['groups'] for r in runs]))
        metrics = [(np.searchsorted(groups, r['groups']), {n: WeightedAP(r['y'], r[n]) for n in BASELINES + [PRIMARY]}) for r in runs]
        prepared.append((len(groups), metrics))
    rng, draws = np.random.RandomState(20261018), []
    for _ in range(repeats):
        task_deltas = []
        for size, metrics in prepared:
            weights = np.bincount(rng.randint(size, size=size), minlength=size)
            means = {n: float(np.mean([m[n](weights[ids]) for ids, m in metrics])) for n in BASELINES + [PRIMARY]}
            task_deltas.append(means[PRIMARY] - max(means[n] for n in BASELINES))
        difference = 100 * float(np.mean(task_deltas))
        if np.isfinite(difference):
            draws.append(difference)
    if len(draws) < repeats * .95:
        raise ValueError('Insufficient prospective bootstrap resamples')
    return {'lower_pp': float(np.quantile(draws, .025)), 'upper_pp': float(np.quantile(draws, .975)), 'repeats': repeats,
        'valid_repeats': len(draws), 'interpretation': 'Conditional on trained models and these fixed tasks; shared exact-input-group weights across model seeds. Strongest default reselected per task/resample. No refit uncertainty or population-of-tasks inference; digit tasks share a domain.'}
