"""Fixed matched learners; family and cutoff selection reads calibration only."""
import numpy as np
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import precision_recall_curve, average_precision_score
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits

from domain_benchmark.core import PARAMETERS, transformer
from invoice_benchmark.pair_models_v2 import COLUMNS
from .features import EXTRA

SEEDS = [11, 22, 33]
METHODS = ['control_catboost', 'repeat_catboost', 'weighted_catboost', 'repeat_or_specialist', 'repeat_hgb']
CANDIDATES = METHODS[:-1]
ALL_COLUMNS = [*COLUMNS, *EXTRA]
POINTS = ['precision_policy', 'calibration_recall95', 'fixed_half']
PRIMARY = 'selected_repeat'
T2 = 'T2_invoice_cycling'
FRESH_SEEDS = [2026101831, 2026101832, 2026101833]


def fit(x, y, topologies, seed):
    if len(x) != 50000:
        raise ValueError('Repeat fitting is restricted to first50000 source rows')
    cats = ['supplier_category', 'buyer_country']
    models = {}
    for name, columns, target, weighted in [
        ('control_catboost', COLUMNS, y, False), ('repeat_catboost', ALL_COLUMNS, y, False),
        ('weighted_catboost', ALL_COLUMNS, y, True), ('t2_specialist', ALL_COLUMNS, (topologies == T2).astype(int), True)]:
        options = {**PARAMETERS['catboost'], **({'auto_class_weights': 'SqrtBalanced'} if weighted else {})}
        models[name] = CatBoostClassifier(random_seed=seed, cat_features=cats, **options).fit(x[columns], target)
    with threadpool_limits(limits=4):
        models['repeat_hgb'] = make_pipeline(transformer(x, cats), HistGradientBoostingClassifier(random_state=seed, **PARAMETERS['hgb'])).fit(x, y)
    return {'models': models, 'seed': seed}


def predict(bundle, x):
    scores = {}
    for name, model in bundle['models'].items():
        columns = COLUMNS if name == 'control_catboost' else ALL_COLUMNS
        with threadpool_limits(limits=4):
            scores[name] = model.predict_proba(x[columns])[:, 1]
    scores['repeat_or_specialist'] = np.maximum(scores['repeat_catboost'], scores.pop('t2_specialist'))
    if any(not np.isfinite(v).all() or ((v < 0) | (v > 1)).any() for v in scores.values()):
        raise ValueError('Invalid repeat scores')
    return {name: scores[name] for name in METHODS}


def policy_cutoff(y, score, halves):
    """Max recall with pooledP>=.95, each halfP>=.90 and >=10TP. Fallback maxF1."""
    if len(y) != len(score) or len(y) != len(halves) or set(np.unique(y)) != {0, 1} or set(np.unique(halves)) != {0, 1} or not np.isfinite(score).all():
        raise ValueError('Calibration requires two classes/two halves and finite aligned scores')
    order = np.argsort(-score, kind='stable')
    s, target, half = score[order], y[order], halves[order]
    ends = np.r_[np.flatnonzero(np.diff(s)), len(s) - 1]
    tp = np.cumsum(target)[ends]
    alarms = ends + 1
    precision, recall = tp / alarms, tp / target.sum()
    feasible = precision >= .95
    for part in [0, 1]:
        a = np.cumsum(half == part)[ends]
        t = np.cumsum((half == part) & (target == 1))[ends]
        feasible &= (t >= 10) & (t >= .90 * a)
    if feasible.any():
        # Maximize TP, then highest cutoff (fewest unnecessary extra alarms).
        eligible = np.flatnonzero(feasible)
        index = eligible[np.argmax(tp[eligible])]
        passed = True
    else:
        f1 = np.divide(2 * precision * recall, precision + recall, out=np.zeros_like(precision), where=(precision + recall) > 0)
        index = int(np.argmax(f1))  # Highest cutoff on exact F1 ties.
        passed = False
    return float(s[ends[index]]), passed


def cuts(y, score, halves):
    threshold, passed = policy_cutoff(y, score, halves)
    _, recall, values = precision_recall_curve(y, score)
    feasible = np.flatnonzero(recall[:-1] >= .95)
    return {'precision_policy': threshold, 'calibration_recall95': float(values[feasible[-1]]), 'fixed_half': .5}, passed


def choose(y, scores, thresholds, gates):
    def rank(name):
        decision = scores[name] >= thresholds[name]['precision_policy']
        tp = int((decision & (y == 1)).sum())
        precision = tp / decision.sum() if decision.any() else 0.
        recall = tp / y.sum()
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.
        quality = (recall, f1) if any(gates[n] for n in CANDIDATES) else (f1, recall)
        return gates[name], *quality, average_precision_score(y, scores[name])
    return max(CANDIDATES, key=rank)
