"""Train the near-duplicate matcher out-of-fold, freeze it, then score the locked test once.

    python -m erp_audit.benchmark train   # ledgers 101-108, leave-one-ledger-out threshold
    python -m erp_audit.benchmark test    # ledgers 901-906, end-to-end with engine confirmation

Test ledgers are never used for features, threshold or model choice. Labels come from
the generator's injection log; they are synthetic, not expert or institution labels.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import numpy as np

from erp_audit.legal_supplement import SupplementedCorpus

from . import VERSION
from .detect import MODEL_DIR, TYPES, Matcher, scan, score, units
from .duplicates import FEATURES, pair_labels, pair_matrix
from .synth import generate

ROOT = Path(__file__).resolve().parents[1]
TRAIN = tuple(range(101, 109))
TEST = tuple(range(901, 907))
DEV = (501, 502)  # pipeline debugging only; neither training nor locked test
# Pre-registered blind set (docs/benchmarks/erp_audit_v1/fresh_blind_protocol.md):
# never generated before the frozen run; `fresh` refuses to run twice.
FRESH = tuple(range(911, 917))
FRESH_V4 = tuple(range(921, 927))  # pre-registered in fresh_blind_protocol_v4.md
FRESH_V5 = tuple(range(931, 937))  # pre-registered in fresh_blind_protocol_v5.md
FRESH_V6 = tuple(range(961, 967))  # matcher v2 gate, pre-registered in matcher_v2/protocol.md
FRESH_V7 = tuple(range(1101, 1107))  # matcher v3 gate, pre-registered in matcher_v3/protocol.md
FRESH_V8 = tuple(range(1301, 1307))  # cross-year exact rule, pre-registered in cross_year_v1/protocol.md
REPORT = ROOT / 'docs/benchmarks/erp_audit_v1'
PARAMS = {'objective': 'binary', 'learning_rate': 0.05, 'num_leaves': 15, 'min_data_in_leaf': 10,
          'feature_fraction': 1.0, 'bagging_fraction': 1.0, 'seed': 20261216, 'deterministic': True,
          'force_row_wise': True, 'num_threads': 1, 'verbose': -1}
ROUNDS = 300


def _sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def code_identity():
    root = Path(__file__).parent
    return {name: _sha(root / name) for name in ('synth.py', 'duplicates.py', 'detect.py', 'benchmark.py')}


def _rates(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else 0.0
    return {'tp': tp, 'fp': fp, 'fn': fn, 'precision': p, 'recall': r, 'f1': f}


def train(directory=MODEL_DIR):
    import lightgbm as lgb
    blocks = []
    for seed in TRAIN:
        ledger = generate(seed)
        pairs, matrix = pair_matrix(ledger)
        y, truth = pair_labels(ledger, pairs)
        blocks.append((seed, matrix, y, len(truth)))
    oof = []
    for k, (seed, matrix, y, _) in enumerate(blocks):
        X = np.vstack([b[1] for j, b in enumerate(blocks) if j != k])
        Y = np.concatenate([b[2] for j, b in enumerate(blocks) if j != k])
        booster = lgb.train(PARAMS, lgb.Dataset(X, Y, feature_name=FEATURES), ROUNDS)
        oof.append(booster.predict(matrix))
    scores = np.concatenate(oof)
    labels = np.concatenate([b[2] for b in blocks])
    exact = np.concatenate([b[1][:, 0] for b in blocks]) == 1.0
    truth = sum(b[3] for b in blocks)
    best = None
    for threshold in np.round(np.arange(0.05, 0.96, 0.01), 2):
        flag = exact | (scores >= threshold)
        tp = int((flag & (labels == 1)).sum())
        row = _rates(tp, int((flag & (labels == 0)).sum()), truth - tp)
        if best is None or row['f1'] > best[1]['f1'] + 1e-12:
            best = (float(threshold), row)
    booster = lgb.train(PARAMS, lgb.Dataset(np.vstack([b[1] for b in blocks]), labels, feature_name=FEATURES), ROUNDS)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    booster.save_model(str(directory / 'dup_lgbm.txt'))
    exact_tp = int((exact & (labels == 1)).sum())
    state = {'version': VERSION, 'features': FEATURES, 'params': PARAMS, 'rounds': ROUNDS,
             'threshold': best[0], 'threshold_rule': 'max F1 on leave-one-ledger-out predictions, exact-number repeats always flagged',
             'train_seeds': list(TRAIN), 'test_seeds_used': False,
             'oof': {'pairs': int(len(labels)), 'positive_pairs': truth, **best[1]},
             'oof_exact_rule_only': _rates(exact_tp, int((exact & (labels == 0)).sum()), truth - exact_tp),
             'model_sha256': _sha(directory / 'dup_lgbm.txt'), 'code_sha256': code_identity(),
             'trained_at': datetime.now(timezone.utc).isoformat()}
    (directory / 'state.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    return state


def evaluate(seeds=TEST, matcher=None):
    matcher = matcher or Matcher()
    corpus = SupplementedCorpus()
    totals = {k: {'tp': 0, 'fp': 0, 'fn': 0} for k in TYPES}
    exact_only = {'tp': 0, 'fp': 0, 'fn': 0}
    split_raw = {'tp': 0, 'fp': 0, 'fn': 0}
    ledgers, started = [], time.time()
    for seed in seeds:
        ledger = generate(seed)
        t0 = time.time()
        run = scan(ledger, matcher, corpus)
        per = score(ledger, run['alerts'])
        for k, row in per.items():
            for m in row:
                totals[k][m] += row[m]
        truth = units(ledger)['duplicate_invoice']
        exact = {a['unit'] for a in run['alerts'] if a['type'] == 'duplicate_invoice' and a['method'] == 'exact_number'}
        exact_only['tp'] += len(truth & exact)
        exact_only['fp'] += len(exact - truth)
        exact_only['fn'] += len(truth - exact)
        # Engine's raw 7-day heuristic, before the dated-limit gate.
        raw = {o for a in run['alerts'] + run['unconfirmed'] if a['type'] == 'split_purchase'
               and a['engine']['status'] in ('confirmed', 'below_threshold') for o in a['orders']}
        split_truth = units(ledger)['split_purchase']
        split_raw['tp'] += len(split_truth & raw)
        split_raw['fp'] += len(raw - split_truth)
        split_raw['fn'] += len(split_truth - raw)
        ledgers.append({'seed': seed, 'invoices': len(ledger['invoices']), 'payments': len(ledger['payments']),
                        'orders': len(ledger['orders']), 'receipts': len(ledger['receipts']),
                        'candidates': run['candidates'], 'alerts': len(run['alerts']),
                        'unconfirmed': len(run['unconfirmed']), 'seconds': round(time.time() - t0, 2), 'per_type': per})
    overall = {m: sum(t[m] for t in totals.values()) for m in ('tp', 'fp', 'fn')}
    return {'version': VERSION, 'kind': 'locked_synthetic_test', 'seeds': list(seeds),
            'generated_at': datetime.now(timezone.utc).isoformat(), 'seconds': round(time.time() - started, 1),
            'per_type': {k: _rates(**v) for k, v in totals.items()}, 'overall': _rates(**overall),
            'duplicate_exact_rule_only': _rates(**exact_only),
            'split_engine_heuristic_only': _rates(**split_raw), 'ledgers': ledgers,
            'matcher': matcher.state, 'code_sha256': code_identity(), 'registry_sha256': corpus.registry_sha256,
            'synthetic': True, 'labels': 'generator injection log (developer-written), not expert or institution labels',
            'legal_validation': False, 'semantic_validation': False}


if __name__ == '__main__':
    command = sys.argv[1] if len(sys.argv) > 1 else 'train'
    REPORT.mkdir(parents=True, exist_ok=True)
    if command == 'train':
        state = train()
        print(json.dumps({k: state[k] for k in ('threshold', 'oof', 'oof_exact_rule_only')}, indent=2))
    elif command == 'fresh':
        out = REPORT / 'fresh_blind_test.json'
        if out.exists():
            raise SystemExit('fresh_blind_test.json already exists; the blind set is run once only.')
        report = evaluate(FRESH)
        report.update(kind='fresh_blind_synthetic_test', protocol='fresh_blind_protocol.md',
                      frozen_commit=sys.argv[2] if len(sys.argv) > 2 else None)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    elif command == 'fresh-v4':
        out = REPORT / 'fresh_blind_test_v4.json'
        if out.exists():
            raise SystemExit('fresh_blind_test_v4.json already exists; the blind set is run once only.')
        report = evaluate(FRESH_V4)
        report.update(kind='fresh_blind_synthetic_test', protocol='fresh_blind_protocol_v4.md',
                      frozen_commit=sys.argv[2] if len(sys.argv) > 2 else None)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({k: report[k] for k in ('per_type', 'overall', 'duplicate_exact_rule_only', 'seconds')}, indent=2))
    elif command == 'fresh-v5':
        out = REPORT / 'fresh_blind_test_v5.json'
        if out.exists():
            raise SystemExit('fresh_blind_test_v5.json already exists; the blind set is run once only.')
        report = evaluate(FRESH_V5)
        report.update(kind='fresh_blind_synthetic_test', protocol='fresh_blind_protocol_v5.md',
                      frozen_commit=sys.argv[2] if len(sys.argv) > 2 else None)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({k: report[k] for k in ('per_type', 'overall', 'duplicate_exact_rule_only', 'seconds')}, indent=2))
    elif command == 'fresh-v6':
        out = REPORT / 'fresh_blind_test_v6.json'
        if out.exists():
            raise SystemExit('fresh_blind_test_v6.json already exists; the blind set is run once only.')
        report = evaluate(FRESH_V6)
        report.update(kind='fresh_blind_synthetic_test', protocol='../matcher_v2/protocol.md',
                      frozen_commit=sys.argv[2] if len(sys.argv) > 2 else None)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({k: report[k] for k in ('per_type', 'overall', 'duplicate_exact_rule_only', 'seconds')}, indent=2))
    elif command == 'fresh-v7':
        out = REPORT / 'fresh_blind_test_v7.json'
        if out.exists():
            raise SystemExit('fresh_blind_test_v7.json already exists; the blind set is run once only.')
        report = evaluate(FRESH_V7)
        report.update(kind='fresh_blind_synthetic_test', protocol='../matcher_v3/protocol.md',
                      frozen_commit=sys.argv[2] if len(sys.argv) > 2 else None)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({k: report[k] for k in ('per_type', 'overall', 'duplicate_exact_rule_only', 'seconds')}, indent=2))
    elif command == 'fresh-v8':
        out = REPORT / 'fresh_blind_test_v8.json'
        if out.exists():
            raise SystemExit('fresh_blind_test_v8.json already exists; the blind set is run once only.')
        report = evaluate(FRESH_V8)
        old = Matcher()
        old.cross_year = False
        before = evaluate(FRESH_V8, old)
        report.update(kind='fresh_blind_synthetic_test', protocol='../cross_year_v1/protocol.md',
                      frozen_commit=sys.argv[2] if len(sys.argv) > 2 else None,
                      paired_old_rule={k: before[k] for k in ('per_type', 'overall')})
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'new': report['per_type']['duplicate_invoice'], 'old': before['per_type']['duplicate_invoice'],
                          'same_other_types': all(report['per_type'][k] == before['per_type'][k]
                                                  for k in report['per_type'] if k != 'duplicate_invoice'),
                          'overall': report['overall']}, indent=2))
    elif command in ('test', 'dev'):
        seeds = TEST if command == 'test' else DEV
        report = evaluate(seeds)
        name = 'locked_test_rerun.json' if command == 'test' else 'dev_check.json'
        (REPORT / name).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({k: report[k] for k in ('per_type', 'overall', 'duplicate_exact_rule_only', 'split_engine_heuristic_only', 'seconds')}, indent=2))
