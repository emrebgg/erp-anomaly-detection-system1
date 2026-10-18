"""Operating metrics and paired supplier-group conditional recall intervals."""
import numpy as np
from domain_benchmark.metrics import evaluate as half_metrics
from .core import T2


def evaluate(y, score, cutoff, topology):
    result = half_metrics(y, score)
    decision = score >= cutoff
    tp, fp = int((decision & (y == 1)).sum()), int((decision & (y == 0)).sum())
    fn, tn = int((~decision & (y == 1)).sum()), int((~decision & (y == 0)).sum())
    p, r = tp / (tp + fp) if tp + fp else 0., tp / (tp + fn)
    result.update(threshold=float(cutoff), precision=p, recall=r, f1=2 * p * r / (p + r) if p + r else 0.,
        tp=tp, fp=fp, fn=fn, tn=tn, review_fraction=float(decision.mean()),
        per_topology={name: {'positives': int(mask.sum()), 'tp': int((decision & mask).sum()),
            'recall': float(decision[mask].mean())} for name in np.unique(topology[y == 1]) if (mask := (topology == name)).any()})
    return result


def paired_recall(cohorts, repeats=500):
    """One shared supplier resample per network for all fitted model seeds."""
    packed = []
    for runs in cohorts:
        groups, inverse = np.unique(runs[0]['groups'], return_inverse=True)
        per_seed = []
        for run in runs:
            y, t2 = run['y'], run['topology'] == T2
            fields = [y == 1, t2]
            fields += [run[name] & (y == 1) for name in ['primary', 'control']]
            fields += [run[name] & t2 for name in ['primary', 'control']]
            per_seed.append(np.array([np.bincount(inverse, weights=v, minlength=len(groups)) for v in fields]))
        packed.append(np.asarray(per_seed))
    rng, differences = np.random.default_rng(20261018), []
    for _ in range(repeats):
        networks = []
        for values in packed:
            counts = np.bincount(rng.integers(values.shape[-1], size=values.shape[-1]), minlength=values.shape[-1])
            totals = values @ counts
            if np.any(totals[:, :2] == 0):
                break
            networks.append(np.mean(np.column_stack([(totals[:, 2] - totals[:, 3]) / totals[:, 0],
                (totals[:, 4] - totals[:, 5]) / totals[:, 1]]), axis=0))
        if len(networks) == len(packed):
            differences.append(100 * np.mean(networks, axis=0))
    values = np.asarray(differences)
    return {key: {'low_pp': float(np.quantile(values[:, i], .025)), 'high_pp': float(np.quantile(values[:, i], .975)),
        'valid_resamples': len(values), 'resamples': repeats,
        'scope': 'Shared supplier draws within each fixed generated network, averaged across model seeds/networks; conditional fixed models/three generated cohorts, not a population-of-companies interval.'}
        for i, key in enumerate(['recall', 't2_recall'])}
