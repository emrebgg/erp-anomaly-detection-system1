"""Immutable experiment records and calibration-only decision policies."""
from pathlib import Path
import numpy as np
from finrca_benchmark.core import read, sha, write_once
from research_metrics import binary_metrics, top_budget_metrics

VERSION = 'research_phase2_v1'
SEEDS = [11, 22, 33]


def output(root):
    return Path(root).resolve() / 'outputs' / VERSION


def checked(base, hashes):
    base = Path(base).resolve()
    for name, expected in hashes.items():
        path = (base / name).resolve()
        if not path.is_relative_to(base) or sha(path) != expected:
            raise ValueError('Frozen artifact differs: ' + name)


def register(root, name, details, sources):
    root = Path(root).resolve()
    folder = output(root) / name
    code = {p.relative_to(root).as_posix(): sha(p) for p in (root / 'research_phase2').glob('*.py')}
    from joint_finance_v3.pipeline import registered
    _, _, previous = registered(root)
    code.update(previous['code_sha256'])
    code.update({p: sha(root / p) for p in ['cartel_benchmark/core.py', 'cartel_benchmark/data.py',
                'cartel_benchmark/features.py', 'research_metrics.py']})
    record = {'version': VERSION, 'experiment': name, 'promoted': False,
              'code_sha256': code, 'source_sha256': {p: sha(root / p) for p in sources}, **details}
    if (folder / 'plan.json').exists():
        if read(folder / 'plan.json') != record:
            raise ValueError('Existing protocol differs; preserve previous run')
    else:
        write_once(folder / 'plan.json', record)
    checked(root, code)
    checked(root, record['source_sha256'])
    return folder, record


def verify_plan(root, folder):
    plan = read(folder / 'plan.json')
    checked(root, plan['code_sha256'])
    checked(root, plan['source_sha256'])
    return plan


def threshold(y, scores, precision=.9):
    """Maximize recall subject to calibration precision; fall back to max F1."""
    y, scores = np.asarray(y), np.asarray(scores, float)
    if y.ndim != 1 or scores.shape != y.shape or set(y) != {0, 1} or not np.isfinite(scores).all():
        raise ValueError('Binary aligned calibration required')
    order = np.argsort(-scores, kind='stable')
    ends = np.r_[np.flatnonzero(np.diff(scores[order])), len(y)-1]
    tp = np.cumsum(y[order])[ends]
    count = ends + 1
    p, r = tp/count, tp/y.sum()
    f = 2*tp/(count+y.sum())
    eligible = np.flatnonzero((p >= precision) & (tp >= 10))
    index = (eligible[np.lexsort((p[eligible], r[eligible]))[-1]] if len(eligible)
             else np.lexsort((p, r, f))[-1])
    cut = float(scores[order][ends[index]])
    return cut


def measure(y, scores, cut):
    return {**binary_metrics(y, scores, cut), 'budgets': top_budget_metrics(y, scores)}


def capacity_mask(scores, ids, fraction):
    """Deterministic capacity queue; ties use identity, never labels."""
    scores, ids = np.asarray(scores, float), np.asarray(ids, str)
    if not 0 < fraction <= 1 or scores.ndim != 1 or scores.shape != ids.shape or not len(ids):
        raise ValueError('Invalid review population/budget')
    if not np.isfinite(scores).all() or len(set(ids)) != len(ids):
        raise ValueError('Scores/identities invalid')
    mask = np.zeros(len(ids), bool)
    mask[np.lexsort((ids, -scores))[:int(np.ceil(len(ids)*fraction))]] = True
    return mask


def save_report(root, folder, report):
    verify_plan(root, folder)
    lock = read(folder / 'prediction_lock.json')
    if lock['plan_sha256'] != sha(folder / 'plan.json'):
        raise ValueError('Prediction lock differs')
    checked(folder, lock['artifacts'])
    if (folder/'freeze.json').exists():
        if lock['freeze_sha256'] != sha(folder/'freeze.json'):
            raise ValueError('Prediction model freeze differs')
        checked(folder, read(folder/'freeze.json')['artifacts'])
    write_once(folder / 'report.json', {'version': VERSION, 'experiment': folder.name,
        'promoted': False, 'plan_sha256': sha(folder / 'plan.json'),
        'prediction_lock_sha256': sha(folder / 'prediction_lock.json'), **report})
