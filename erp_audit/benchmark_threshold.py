"""Pre-registered blind comparison of two near-duplicate thresholds: 0.30 (arg-max F1) and 0.72 (precision >= 97 %).

    python -m erp_audit.benchmark_threshold fresh <commit>   # single run on ledgers 1201-1240; refuses to run twice

Protocol: ``docs/benchmarks/erp_audit_v1/threshold_blind_protocol.md`` (written and committed before any run).
The frozen model is scored once per arm; only ``Matcher.threshold`` differs. 0.56 (plateau middle) is reported
for information and takes no part in the decision. Labels are the generator's injection log, not expert labels.
"""
import json
import sys

import numpy as np

from .benchmark import REPORT, _rates, evaluate
from .detect import Matcher

FRESH = tuple(range(1201, 1241))
OUT = REPORT / 'threshold_blind_test.json'
CURRENT, ALTERNATIVE, INFO = 0.30, 0.72, 0.56
RECALL_FLOOR = 0.90
DRAWS, RNG_SEED = 2000, 20261217


def _dup(report):
    return [l['per_type']['duplicate_invoice'] for l in report['ledgers']]


def decide(current, alternative):
    """Rule fixed before the run. Inputs are summed duplicate tp/fp/fn per arm."""
    saved_fp = current['fp'] - alternative['fp']
    lost_tp = alternative['fn'] - current['fn']
    recall = _rates(alternative['tp'], alternative['fp'], alternative['fn'])['recall'] or 0.0
    adopt = saved_fp > lost_tp and recall >= RECALL_FLOOR
    return {'fp_saved_by_alternative': saved_fp, 'tp_lost_by_alternative': lost_tp,
            'alternative_recall': recall, 'adopt_alternative': adopt,
            'threshold_after_decision': ALTERNATIVE if adopt else CURRENT}


def delta_f1_ci(current_rows, alternative_rows, draws=DRAWS, seed=RNG_SEED):
    """95 % ledger-bootstrap interval of F1(alternative) - F1(current) for duplicates (paired by ledger)."""
    a = np.array([[r['tp'], r['fp'], r['fn']] for r in current_rows])
    b = np.array([[r['tp'], r['fp'], r['fn']] for r in alternative_rows])
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(draws):
        idx = rng.integers(0, len(a), len(a))
        out.append(_rates(*b[idx].sum(0).tolist())['f1'] - _rates(*a[idx].sum(0).tolist())['f1'])
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


def run(seeds=FRESH):
    arms = {}
    for t in (CURRENT, ALTERNATIVE, INFO):
        matcher = Matcher()
        matcher.threshold = t
        arms[t] = evaluate(seeds, matcher)
    others = {t: {k: v for k, v in r['per_type'].items() if k != 'duplicate_invoice'} for t, r in arms.items()}
    if not others[CURRENT] == others[ALTERNATIVE] == others[INFO]:
        raise SystemExit('Non-duplicate types differ between arms: the threshold leaked into other detectors.')
    totals = {t: {m: arms[t]['per_type']['duplicate_invoice'][m] for m in ('tp', 'fp', 'fn')} for t in arms}
    return {'kind': 'threshold_blind_synthetic_test', 'protocol': 'threshold_blind_protocol.md', 'seeds': list(seeds),
            'arms': {str(t): {'duplicate_invoice': arms[t]['per_type']['duplicate_invoice'], 'overall': arms[t]['overall'],
                              'per_ledger_duplicate': _dup(arms[t])} for t in arms},
            'non_duplicate_types_identical': True,
            'decision': decide(totals[CURRENT], totals[ALTERNATIVE]),
            'delta_f1_alternative_minus_current_ci95': delta_f1_ci(_dup(arms[CURRENT]), _dup(arms[ALTERNATIVE])),
            'informational_only': str(INFO), 'matcher': arms[CURRENT]['matcher'], 'code_sha256': arms[CURRENT]['code_sha256'],
            'registry_sha256': arms[CURRENT]['registry_sha256'], 'synthetic': True,
            'labels': 'generator injection log (developer-written), not expert or institution labels',
            'legal_validation': False, 'semantic_validation': False}


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] != 'fresh':
        raise SystemExit(__doc__)
    if OUT.exists():
        raise SystemExit(f'{OUT.name} already exists; the blind set is run once only.')
    report = run()
    report['frozen_commit'] = sys.argv[2] if len(sys.argv) > 2 else None
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('decision', 'delta_f1_alternative_minus_current_ci95')}, indent=2))
