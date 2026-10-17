"""Paired input-group bootstrap; shared group weights preserve overlap across seeds."""
import numpy as np
from sklearn.metrics import average_precision_score, precision_score, recall_score, f1_score, roc_auc_score

from .models import BASELINES, PRIMARY


def evaluate(y, score):
    y, score = np.asarray(y), np.asarray(score)
    if y.shape != score.shape or set(np.unique(y)) != {0, 1} or not np.isfinite(score).all() or np.any((score < 0) | (score > 1)):
        raise ValueError('Aligned finite binary probability scores required')
    flags = score >= .5
    return {'average_precision': float(average_precision_score(y, score)), 'roc_auc': float(roc_auc_score(y, score)),
        'threshold': .5, 'precision': float(precision_score(y, flags, zero_division=0)),
        'recall': float(recall_score(y, flags, zero_division=0)), 'f1': float(f1_score(y, flags, zero_division=0)),
        'tp': int(np.sum(flags & (y == 1))), 'fp': int(np.sum(flags & (y == 0))),
        'fn': int(np.sum(~flags & (y == 1))), 'tn': int(np.sum(~flags & (y == 0)))}


class WeightedAP:
    """Cache score sorting, preserve tied scores exactly as sklearn average_precision_score."""
    def __init__(self, y, scores):
        order = np.argsort(-np.asarray(scores), kind='stable')
        self.y = np.asarray(y)[order]
        self.order = order
        sorted_scores = np.asarray(scores)[order]
        self.starts = np.r_[0, np.flatnonzero(np.diff(sorted_scores)) + 1]

    def __call__(self, weights):
        weights = np.asarray(weights)[self.order]
        positives = np.add.reduceat(weights * self.y, self.starts)
        totals = np.add.reduceat(weights, self.starts)
        total_positive = positives.sum()
        if total_positive <= 0:
            return float('nan')
        cumulative_total = np.cumsum(totals)
        precision = np.divide(np.cumsum(positives), cumulative_total, out=np.zeros_like(cumulative_total, dtype=float), where=cumulative_total > 0)
        return float(np.sum(precision * positives) / total_positive)


def paired_group_bootstrap(runs, repeats=1000, seed=20261017):
    """Each replicate reselects strongest baseline; never selects/retrains the proposed model."""
    groups = np.unique(np.concatenate([r['groups'] for r in runs]))
    prepared = [(np.searchsorted(groups, r['groups']), {name: WeightedAP(r['y'], r[name]) for name in BASELINES + [PRIMARY]}) for r in runs]
    rng = np.random.RandomState(seed)
    differences = []
    for _ in range(repeats):
        weights = np.bincount(rng.randint(0, len(groups), size=len(groups)), minlength=len(groups))
        means = {name: float(np.mean([metrics[name](weights[indices]) for indices, metrics in prepared])) for name in BASELINES + [PRIMARY]}
        delta = means[PRIMARY] - max(means[name] for name in BASELINES)
        if np.isfinite(delta):
            differences.append(delta * 100)
    if len(differences) < repeats * .95:
        raise ValueError('Insufficient valid paired group bootstrap resamples')
    return {'repeats': repeats, 'valid_repeats': len(differences), 'lower_pp': float(np.quantile(differences, .025)),
        'upper_pp': float(np.quantile(differences, .975)),
        'interpretation': 'Conditional on fitted models, shared exact-input-group resampling across overlapping seeds; excludes model refitting uncertainty. Secondary datasets exploratory.'}
