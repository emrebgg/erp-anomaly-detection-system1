"""Fixed operating point and paired cluster intervals; never select a test cutoff."""
import numpy as np
from sklearn.metrics import (average_precision_score, auc, confusion_matrix,
    precision_recall_curve, precision_score, recall_score, f1_score, roc_auc_score, roc_curve)


def evaluate(y, score):
    decision = score >= .5
    tn, fp, fn, tp = confusion_matrix(y, decision, labels=[0, 1]).ravel()
    precision, recall, _ = precision_recall_curve(y, score)
    fpr, tpr, _ = roc_curve(y, score, drop_intermediate=False)
    return {'average_precision': float(average_precision_score(y, score)),
        'pr_auc_trapezoid': float(auc(recall, precision)), 'roc_auc': float(roc_auc_score(y, score)),
        'recall_at_5pct_fpr_interpolated': float(np.interp(.05, fpr, tpr)),
        'precision': float(precision_score(y, decision, zero_division=0)),
        'recall': float(recall_score(y, decision, zero_division=0)),
        'f1': float(f1_score(y, decision, zero_division=0)),
        'review_fraction': float(decision.mean()), 'tp': int(tp), 'fp': int(fp), 'fn': int(fn), 'tn': int(tn)}


def ap_cache(y, score):
    order = np.argsort(-score, kind='stable')
    ends = np.r_[np.flatnonzero(np.diff(score[order])), len(score) - 1]
    return order, ends, y[order]


def weighted_ap(cache, weights):
    order, ends, y = cache
    w = weights[order]
    tp, total = np.cumsum(w * y)[ends], np.cumsum(w)[ends]
    if tp[-1] == 0:
        return np.nan
    return float(np.sum(np.diff(np.r_[0., tp]) * np.divide(tp, total, out=np.zeros_like(tp), where=total > 0)) / tp[-1])


def paired_intervals(runs, primary, baselines, repeats=500):
    y, groups = runs[0]['y'], runs[0]['groups']
    unique, inverse = np.unique(groups, return_inverse=True)
    names = [primary, *baselines]
    caches = [{name: ap_cache(y, run[name]) for name in names} for run in runs]
    rng, differences = np.random.default_rng(20261018), {name: [] for name in baselines}
    for _ in range(repeats):
        counts = np.bincount(rng.integers(len(unique), size=len(unique)), minlength=len(unique))
        weights = counts[inverse].astype(float)
        if np.sum(weights * y) == 0 or np.sum(weights * (1 - y)) == 0:
            continue
        values = {name: np.mean([weighted_ap(cache[name], weights) for cache in caches]) for name in names}
        for name in baselines:
            differences[name].append(100 * (values[primary] - values[name]))
    return {name: {'low_pp': float(np.quantile(v, .025)), 'high_pp': float(np.quantile(v, .975)),
        'valid_resamples': len(v), 'resamples': repeats, 'groups': len(unique),
        'scope': 'Paired shared-group bootstrap of mean model-seed AP difference; fixed fitted models and source cohort, not refits/new companies.'}
        for name, v in differences.items()}
