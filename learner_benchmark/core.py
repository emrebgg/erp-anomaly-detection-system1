"""Fixed single learners, train-only categories and a registered cutoff policy."""
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.metrics import precision_recall_curve
from xgboost import XGBClassifier

from invoice_benchmark.features import CATEGORICAL_COLUMNS
from invoice_benchmark.pair_models_v2 import COLUMNS
from invoice_benchmark.metrics import evaluate

VERSION = 'learner_benchmark_v1'
SEEDS = [11, 22, 33]
METHODS = ['catboost', 'lightgbm', 'xgboost']
CALIBRATION_SEEDS = [2026101851, 2026101852]
TEST_SEEDS = [2026101853, 2026101854, 2026101855]
POINTS = ['precision92', 'pooled_recall95']
PARAMETERS = {
    'catboost': {'reused': 'matched_repeat_v1/control74', 'iterations': 1000, 'depth': 6, 'learning_rate': .04, 'backend': 'GPU'},
    'lightgbm': {'n_estimators': 1000, 'max_depth': 6, 'num_leaves': 63, 'learning_rate': .04,
        'min_child_samples': 20, 'reg_lambda': 3., 'subsample': 1., 'colsample_bytree': 1.,
        'n_jobs': 4, 'deterministic': True, 'force_col_wise': True, 'verbosity': -1},
    'xgboost': {'n_estimators': 1000, 'max_depth': 6, 'learning_rate': .04, 'reg_lambda': 3.,
        'subsample': 1., 'colsample_bytree': 1., 'min_child_weight': 1., 'max_bin': 256,
        'tree_method': 'hist', 'device': 'cpu', 'enable_categorical': True,
        'objective': 'binary:logistic', 'eval_metric': 'logloss', 'n_jobs': 4}}


def text(series):
    return series.fillna('').to_numpy(dtype=object).astype(str)


def categories(x):
    return {name: sorted(set(text(x[name]))) for name in CATEGORICAL_COLUMNS}


def encoded(x, levels):
    result = x[COLUMNS].copy()
    for name in CATEGORICAL_COLUMNS:
        values = text(result[name])
        known = np.isin(values, levels[name])
        result[name] = pd.Categorical(np.where(known, values, None), categories=levels[name], ordered=False)
    return result


def estimator(method, seed):
    if method == 'lightgbm':
        return LGBMClassifier(**PARAMETERS[method], random_state=seed)
    if method == 'xgboost':
        return XGBClassifier(**PARAMETERS[method], random_state=seed)
    raise ValueError('Reference CatBoost weights must be reused, not retrained')


def model_file(seed, method):
    if seed not in SEEDS or method not in METHODS:
        raise ValueError('Unregistered learner identity')
    return f'{seed}_{method}.' + ('ubj' if method == 'xgboost' else 'joblib')


def predict(model, method, x, levels):
    names = model.feature_names_ if method == 'catboost' else model.feature_name_ if method == 'lightgbm' else model.feature_names_in_.tolist()
    if list(names) != COLUMNS or list(model.classes_) != [0, 1]:
        raise ValueError('Learner feature/target identity differs')
    inputs = x[COLUMNS] if method == 'catboost' else encoded(x, levels)
    options = {'thread_count': 4} if method == 'catboost' else {}
    score = model.predict_proba(inputs, **options)[:, 1].astype(float)
    if not np.isfinite(score).all() or ((score < 0) | (score > 1)).any():
        raise ValueError('Invalid learner scores')
    return score


def operating_points(y, scores, groups):
    """Max recall with precision>=.92 and >=10TP in EACH independent cal network."""
    y, scores, groups = np.asarray(y), np.asarray(scores), np.asarray(groups)
    evaluate(y, scores, .5)
    if groups.shape != y.shape or len(np.unique(groups)) != 2:
        raise ValueError('Two aligned independent calibration networks required')
    values = np.unique(scores)
    feasible = np.ones(len(values), dtype=bool)
    total_tp, total_alarms = np.zeros(len(values)), np.zeros(len(values))
    for group in np.unique(groups):
        mask = groups == group
        target, score = y[mask], scores[mask]
        if set(target) != {0, 1}:
            raise ValueError('Calibration group lacks both classes')
        order = np.argsort(score, kind='stable')
        prefix = np.r_[0, np.cumsum(target[order])]
        positions = np.searchsorted(score[order], values, side='left')
        tp, alarms = prefix[-1] - prefix[positions], len(target) - positions
        feasible &= (tp >= 10) & (tp >= .92 * alarms)
        total_tp += tp
        total_alarms += alarms
    p, r = total_tp / np.maximum(total_alarms, 1), total_tp / y.sum()
    f1 = 2 * p * r / np.maximum(p + r, 1e-15)
    pool = np.flatnonzero(feasible)
    passed = bool(len(pool))
    if not passed:
        pool = np.arange(len(values))
        index = pool[np.lexsort((values[pool], p[pool], f1[pool]))[-1]]
    else:
        index = pool[np.lexsort((values[pool], p[pool], f1[pool], r[pool]))[-1]]
    _, recall, thresholds = precision_recall_curve(y, scores)
    high_recall = np.flatnonzero(recall[:-1] >= .95)
    return {'precision92': float(values[index]), 'pooled_recall95': float(thresholds[high_recall[-1]])}, passed
