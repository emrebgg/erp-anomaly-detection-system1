"""Group-safe tuning, shared-member ablation and separate cutoff calibration."""
from __future__ import annotations

import time

import numpy as np
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import MinMaxScaler

from literature_benchmark.models import estimator, PRIMARY as OLD_PRIMARY, crossfit_folds
from literature_benchmark.metrics import evaluate, WeightedAP
from literature_benchmark.source import split

MEMBERS = ['cat', 'lgb', 'extra', 'svm']
METHODS = MEMBERS + ['selected_member', 'tuned_cat', 'tuned_lgb', 'tuned_best', 'mean', 'stack']
PRIMARY = 'stack'
# Candidate zero is exactly the fixed member configuration. No test-guided search.
GRID = {
    'cat': [{}, {'depth': 4}, {'depth': 8}, {'l2_leaf_reg': 10}],
    'lgb': [{}, {'num_leaves': 31}, {'num_leaves': 63, 'min_child_samples': 20}, {'n_estimators': 1000, 'learning_rate': .02}],
}


def partition(x, y, seed):
    """Reuse the declared group holdout, then reserve 20% of its train groups for cutoffs."""
    outer = split(x, y, seed, 'group_holdout')
    ids = outer['train_ids']
    groups = outer['train_groups']
    unique, inverse = np.unique(groups, return_inverse=True)
    labels = np.zeros(len(unique), dtype=int)
    np.maximum.at(labels, inverse, y[ids])
    fit_groups, cal_groups = train_test_split(unique, test_size=.2, stratify=labels, random_state=seed + 1000)
    fit_ids = ids[np.isin(groups, fit_groups)]
    cal_ids = ids[np.isin(groups, cal_groups)]
    _, all_groups = np.unique(x, axis=0, return_inverse=True)
    result = {'fit_ids': fit_ids, 'cal_ids': cal_ids, 'test_ids': outer['test_ids'],
        'fit_x': x[fit_ids], 'fit_y': y[fit_ids], 'fit_groups': all_groups[fit_ids],
        'cal_x': x[cal_ids], 'cal_y': y[cal_ids], 'cal_groups': all_groups[cal_ids],
        'test_x': x[outer['test_ids']], 'test_y': y[outer['test_ids']], 'test_groups': all_groups[outer['test_ids']]}
    group_sets = [set(result[k]) for k in ['fit_groups', 'cal_groups', 'test_groups']]
    if any(group_sets[a] & group_sets[b] for a, b in [(0, 1), (0, 2), (1, 2)]):
        raise ValueError('Fit, calibration and test groups must be disjoint')
    result['audit'] = {**outer['audit'], 'fit_rows': len(fit_ids), 'calibration_rows': len(cal_ids),
        'fit_positives': int(y[fit_ids].sum()), 'calibration_positives': int(y[cal_ids].sum()),
        'fit_calibration_shared_input_groups': 0, 'calibration_test_shared_input_groups': 0}
    return result


def model(name, seed, override=None):
    # A new MinMax is fitted within EVERY fold, rather than before inner CV.
    fixed = dict(estimator(OLD_PRIMARY, seed, []).estimators)[name]
    fixed = clone(fixed).set_params(**(override or {}))
    return make_pipeline(MinMaxScaler(), fixed)


def cutoff(y, scores, target=.9):
    """Highest validation threshold achieving target recall, including all tied scores."""
    y, scores = np.asarray(y), np.asarray(scores)
    if y.ndim != 1 or y.shape != scores.shape or set(np.unique(y)) != {0, 1} or not np.isfinite(scores).all() or np.any((scores < 0) | (scores > 1)) or not 0 < target <= 1:
        raise ValueError('Binary aligned calibration data required')
    required = int(np.ceil(target * int(y.sum())))
    return float(np.sort(scores[y == 1])[::-1][required - 1])


def operating_metrics(y, scores, threshold):
    result = evaluate(y, scores)
    flags = scores >= threshold
    result.update(threshold=float(threshold), precision=float(precision_score(y, flags, zero_division=0)),
        recall=float(recall_score(y, flags, zero_division=0)), f1=float(f1_score(y, flags, zero_division=0)),
        tp=int(np.sum(flags & (y == 1))), fp=int(np.sum(flags & (y == 0))),
        fn=int(np.sum(~flags & (y == 1))), tn=int(np.sum(~flags & (y == 0))),
        review_fraction=float(flags.mean()))
    return result


def predict(bundle, x):
    values = {name: fitted.predict_proba(x)[:, 1] for name, fitted in bundle['models'].items()}
    values['selected_member'] = values[bundle['selected_member']]
    values['tuned_best'] = values[bundle['selected_tuned']]
    matrix = np.column_stack([values[name] for name in MEMBERS])
    values['mean'] = matrix.mean(axis=1)
    values['stack'] = bundle['meta'].predict_proba(matrix)[:, 1]
    return values


def fit_suite(x, y, groups, seed):
    """No calibration/test features or labels accepted here. Fit count is explicitly audited."""
    folds = crossfit_folds(x, y, groups, seed)
    records, oof, fitted, refits = {}, {}, {}, {}
    for name in MEMBERS:
        candidates = GRID.get(name, [{}])
        candidate_oof, cv_records = [], []
        for index, params in enumerate(candidates):
            started = time.perf_counter()
            scores = np.full(len(y), np.nan)
            for train, valid in folds:
                current = model(name, seed, params).fit(x[train], y[train])
                scores[valid] = current.predict_proba(x[valid])[:, 1]
            if not np.isfinite(scores).all():
                raise ValueError('Incomplete out-of-fold coverage')
            candidate_oof.append(scores)
            cv_records.append({'candidate': index, 'override': params, 'oof_ap': float(average_precision_score(y, scores)),
                'fit_count': len(folds), 'fit_predict_seconds': time.perf_counter() - started})
        best = int(np.argmax([r['oof_ap'] for r in cv_records]))
        for index in sorted({0, best}):
            started = time.perf_counter()
            fitted_model = model(name, seed, candidates[index]).fit(x, y)
            refits[name, index] = time.perf_counter() - started
            if index == 0:
                fitted[name], oof[name] = fitted_model, candidate_oof[index]
            if name in GRID and index == best:
                fitted['tuned_' + name], oof['tuned_' + name] = fitted_model, candidate_oof[index]
        records[name] = {'selected_candidate': best, 'candidates': cv_records,
            'refit_seconds': {str(index): refits[name, index] for index in sorted({0, best})}}
        print('member', name, 'candidate', best, flush=True)
    selected_member = max(MEMBERS, key=lambda n: average_precision_score(y, oof[n]))
    selected_tuned = max(['tuned_cat', 'tuned_lgb'], key=lambda n: average_precision_score(y, oof[n]))
    started = time.perf_counter()
    meta = LogisticRegression(C=1, max_iter=2000, random_state=seed).fit(np.column_stack([oof[n] for n in MEMBERS]), y)
    meta_seconds = time.perf_counter() - started
    budgets = {}
    for name in MEMBERS:
        budgets[name] = {'base_fits': 6, 'meta_fits': 0,
            'fit_predict_seconds': records[name]['candidates'][0]['fit_predict_seconds'] + refits[name, 0]}
    for name in GRID:
        best = records[name]['selected_candidate']
        budgets['tuned_' + name] = {'base_fits': 21, 'meta_fits': 0,
            'fit_predict_seconds': sum(r['fit_predict_seconds'] for r in records[name]['candidates']) + refits[name, best]}
    budgets['tuned_best'] = {'base_fits': 42, 'meta_fits': 0,
        'fit_predict_seconds': sum(budgets['tuned_' + n]['fit_predict_seconds'] for n in GRID)}
    shared_seconds = sum(budgets[n]['fit_predict_seconds'] for n in MEMBERS)
    for name in ['selected_member', 'mean', 'stack']:
        budgets[name] = {'base_fits': 24, 'meta_fits': int(name == 'stack'),
            'fit_predict_seconds': shared_seconds + (meta_seconds if name == 'stack' else 0)}
    return {'models': fitted, 'meta': meta, 'selected_member': selected_member, 'selected_tuned': selected_tuned,
        'selection': records, 'oof': oof, 'budgets': budgets,
        'folds': folds, 'union_base_fits': sum(len(r['candidates']) * 5 + len(r['refit_seconds']) for r in records.values())}


def paired_interval(runs, other, repeats=1000):
    """Descriptive conditional interval; does not make reused holdouts confirmatory."""
    groups = np.unique(np.concatenate([r['groups'] for r in runs]))
    prepared = [(np.searchsorted(groups, r['groups']), WeightedAP(r['y'], r[PRIMARY]), WeightedAP(r['y'], r[other])) for r in runs]
    rng = np.random.RandomState(20261018)
    deltas = []
    for _ in range(repeats):
        weights = np.bincount(rng.randint(len(groups), size=len(groups)), minlength=len(groups))
        delta = float(np.mean([a(weights[ids]) - b(weights[ids]) for ids, a, b in prepared]))
        if np.isfinite(delta):
            deltas.append(100 * delta)
    if len(deltas) < .95 * repeats:
        raise ValueError('Too few valid paired resamples')
    return {'lower_pp': float(np.quantile(deltas, .025)), 'upper_pp': float(np.quantile(deltas, .975)),
        'repeats': repeats, 'valid_repeats': len(deltas),
        'interpretation': 'Descriptive, conditional on fitted models; shared exact-input-group weights across seeds; no refitting uncertainty or multiple-comparison correction; reused development holdouts.'}
