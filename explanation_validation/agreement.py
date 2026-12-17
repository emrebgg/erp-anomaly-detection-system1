"""Inter-rater agreement statistics (pure Python, missing-data aware).

* ``krippendorff_alpha``  nominal / ordinal / interval, any number of raters,
  missing values allowed (Krippendorff 2011, coincidence-matrix form).
* ``cohen_kappa``         two raters, unweighted / linear / quadratic weights.
* ``gwet_ac1``            two or more raters, nominal; robust to the
  prevalence paradox when most items get the same category.
* ``bootstrap_ci``        percentile CI by resampling items.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import permutations
import random


def _units(data):
    """data: list of rows (one per item), each a list of rater values (None = missing)."""
    return [[v for v in row if v is not None] for row in data]


def krippendorff_alpha(data, level: str = 'nominal'):
    units = [u for u in _units(data) if len(u) >= 2]
    if not units:
        return None
    coincid = defaultdict(float)
    for u in units:
        m = len(u)
        for a, b in permutations(range(m), 2):
            coincid[(u[a], u[b])] += 1.0 / (m - 1)
    values = sorted({k[0] for k in coincid})
    n_c = {c: sum(coincid[(c, k)] for k in values) for c in values}
    n = sum(n_c.values())
    if n <= 1 or len(values) < 2:
        return None

    if level == 'nominal':
        def delta(c, k):
            return 0.0 if c == k else 1.0
    elif level == 'interval':
        def delta(c, k):
            return float(c - k) ** 2
    elif level == 'ordinal':
        index = {v: i for i, v in enumerate(values)}

        def delta(c, k):
            lo, hi = sorted((index[c], index[k]))
            s = sum(n_c[values[g]] for g in range(lo, hi + 1)) - (n_c[values[lo]] + n_c[values[hi]]) / 2.0
            return s ** 2
    else:
        raise ValueError(level)

    d_o = sum(coincid[(c, k)] * delta(c, k) for c in values for k in values)
    d_e = sum(n_c[c] * n_c[k] * delta(c, k) for c in values for k in values) / (n - 1)
    if d_e == 0:
        return None
    return 1.0 - d_o / d_e


def cohen_kappa(a, b, weights: str | None = None, categories=None):
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if not pairs:
        return None
    cats = sorted(set(categories or []) | {x for p in pairs for x in p})
    idx = {c: i for i, c in enumerate(cats)}
    k = len(cats)
    if k < 2:
        return None
    n = len(pairs)
    obs = [[0.0] * k for _ in range(k)]
    for x, y in pairs:
        obs[idx[x]][idx[y]] += 1
    row = [sum(r) for r in obs]
    col = [sum(obs[i][j] for i in range(k)) for j in range(k)]

    def w(i, j):
        if weights is None:
            return 0.0 if i == j else 1.0
        if weights == 'linear':
            return abs(i - j) / (k - 1)
        if weights == 'quadratic':
            return ((i - j) / (k - 1)) ** 2
        raise ValueError(weights)

    po = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k)) / n
    pe = sum(w(i, j) * row[i] * col[j] for i in range(k) for j in range(k)) / (n * n)
    if pe == 0:
        return None
    return 1.0 - po / pe


def gwet_ac1(data, categories=None):
    units = [u for u in _units(data) if len(u) >= 2]
    if not units:
        return None
    cats = sorted(set(categories or []) | {v for u in units for v in u})
    q = len(cats)
    if q < 2:
        return None
    pa = 0.0
    for u in units:
        r = len(u)
        counts = Counter(u)
        pa += sum(c * (c - 1) for c in counts.values()) / (r * (r - 1))
    pa /= len(units)
    pi = {c: sum(Counter(u)[c] / len(u) for u in units) / len(units) for c in cats}
    pe = sum(p * (1 - p) for p in pi.values()) / (q - 1)
    if pe == 1:
        return None
    return (pa - pe) / (1 - pe)


def percent_agreement(data):
    units = [u for u in _units(data) if len(u) >= 2]
    if not units:
        return None
    agree = sum(sum(c * (c - 1) for c in Counter(u).values()) / (len(u) * (len(u) - 1)) for u in units)
    return agree / len(units)


def bootstrap_ci(data, stat, n_boot: int = 2000, seed: int = 20261216, alpha: float = 0.05):
    rng = random.Random(seed)
    values = []
    for _ in range(n_boot):
        sample = [data[rng.randrange(len(data))] for _ in data]
        v = stat(sample)
        if v is not None:
            values.append(v)
    if len(values) < n_boot * 0.5:
        return None
    values.sort()
    lo = values[int((alpha / 2) * len(values))]
    hi = values[min(len(values) - 1, int((1 - alpha / 2) * len(values)))]
    return [round(lo, 4), round(hi, 4)]
