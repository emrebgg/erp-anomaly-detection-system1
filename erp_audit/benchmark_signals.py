"""Measure the review signals (``erp_audit.signals``) on injected ledgers.

    python -m erp_audit.benchmark_signals dev            # training + development ledgers (101-108, 501-502), free to rerun
    python -m erp_audit.benchmark_signals fresh <commit> # pre-registered single blind run, ledgers 921-926

The fresh run follows ``docs/benchmarks/erp_audit_v1/signals_blind_protocol.md`` and refuses to run twice.
Labels come from ``synth_signals.inject``: developer-written definitions on synthetic data, not expert labels.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from .legal_supplement import SupplementedCorpus
from . import signals
from .synth_signals import generate_with_signals

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/benchmarks/erp_audit_v1'
DEV = tuple(range(101, 109)) + (501, 502)
FRESH = tuple(range(921, 927))
FRESH_OUT = REPORT / 'signals_fresh_blind_test.json'


def code_identity():
    root = Path(__file__).parent
    return {name: sha256((root / name).read_bytes()).hexdigest()
            for name in ('signals.py', 'synth_signals.py', 'synth.py', 'detect.py', 'benchmark_signals.py')}


def _rates(row):
    tp, fp, fn = row['tp'], row['fp'], row['fn']
    return {**row, 'precision': tp / (tp + fp) if tp + fp else None, 'recall': tp / (tp + fn) if tp + fn else None}


def evaluate(seeds):
    corpus = SupplementedCorpus()
    totals = {t: {'tp': 0, 'fp': 0, 'fn': 0, 'overlap_existing_labels': 0} for t in signals.TYPES}
    engine = {t: {} for t in signals.TYPES}
    rows = []
    started = time.time()
    for seed in seeds:
        ledger = generate_with_signals(seed)
        t0 = time.time()
        result = signals.scan(ledger, corpus)
        per = signals.score(ledger, result['signals'])
        for t, v in per.items():
            for m in totals[t]:
                totals[t][m] += v[m]
        for s in result['signals']:
            engine[s['type']][s['engine']['status']] = engine[s['type']].get(s['engine']['status'], 0) + 1
        rows.append({'seed': seed, 'invoices': len(ledger['invoices']), 'payments': len(ledger['payments']),
                     'signals': len(result['signals']), 'seconds': round(time.time() - t0, 2), 'per_type': per})
    per_type = {t: _rates(v) for t, v in totals.items()}
    overall = _rates({m: sum(v[m] for v in totals.values()) for m in ('tp', 'fp', 'fn', 'overlap_existing_labels')})
    return {'version': signals.VERSION, 'seeds': list(seeds), 'per_type': per_type, 'overall': overall,
            'engine_status': engine, 'ledgers': rows, 'seconds': round(time.time() - started, 2),
            'code_sha256': code_identity(), 'labels': 'synth_signals.inject (developer-written, synthetic)',
            'synthetic': True, 'legal_validation': False, 'semantic_validation': False,
            'generated_at': datetime.now(timezone.utc).isoformat()}


def main(argv):
    if not argv or argv[0] not in ('dev', 'fresh'):
        raise SystemExit(__doc__)
    if argv[0] == 'dev':
        report = evaluate(DEV)
        (REPORT / 'signals_dev.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        if FRESH_OUT.exists():
            raise SystemExit('Taze kör test zaten koşuldu; ikinci koşu protokole aykırı.')
        if len(argv) < 2:
            raise SystemExit('Ön kayıt commit kimliği gerekli: python -m erp_audit.benchmark_signals fresh <commit>')
        report = evaluate(FRESH)
        report['frozen_commit'] = argv[1]
        report['protocol'] = 'docs/benchmarks/erp_audit_v1/signals_blind_protocol.md'
        FRESH_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('seeds', 'per_type', 'overall')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(sys.argv[1:])
