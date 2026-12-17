"""Measure the supplier-level review signals (``erp_audit.signals_supplier``) on injected ledgers.

    python -m erp_audit.benchmark_supplier dev            # training + development ledgers (101-108, 501-502), free to rerun
    python -m erp_audit.benchmark_supplier fresh <commit> # pre-registered single blind run, ledgers 941-946

The fresh run follows ``docs/benchmarks/erp_audit_v1/supplier_blind_protocol.md`` and refuses to run twice.
Labels come from ``synth_supplier.inject``: developer-written definitions on synthetic data, not expert labels.
Besides the signal scores, the frozen alert pipeline is scored on the same ledger before and after injection, so
any side effect of the injection on the alerts is visible.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from .detect import Matcher, scan as alert_scan, score as alert_score
from .legal_supplement import SupplementedCorpus
from . import signals_supplier
from .synth import generate
from .synth_supplier import inject

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/benchmarks/erp_audit_v1'
DEV = tuple(range(101, 109)) + (501, 502)
FRESH = tuple(range(941, 947))
FRESH_OUT = REPORT / 'supplier_fresh_blind_test.json'


def code_identity():
    root = Path(__file__).parent
    return {name: sha256((root / name).read_bytes()).hexdigest()
            for name in ('signals_supplier.py', 'synth_supplier.py', 'synth.py', 'detect.py', 'benchmark_supplier.py')}


def _rates(row):
    tp, fp, fn = row['tp'], row['fp'], row['fn']
    return {**row, 'precision': tp / (tp + fp) if tp + fp else None, 'recall': tp / (tp + fn) if tp + fn else None}


def evaluate(seeds):
    corpus, matcher = SupplementedCorpus(), Matcher()
    totals = {t: {'tp': 0, 'fp': 0, 'fn': 0} for t in signals_supplier.TYPES}
    engine = {t: {} for t in signals_supplier.TYPES}
    frozen = {'before': {}, 'after': {}}
    rows = []
    started = time.time()
    for seed in seeds:
        base = generate(seed)
        ledger = inject(base, seed, corpus)
        t0 = time.time()
        result = signals_supplier.scan(ledger, corpus)
        seconds = round(time.time() - t0, 2)
        per = signals_supplier.score(ledger, result['signals'])
        for t, v in per.items():
            for m in totals[t]:
                totals[t][m] += v[m]
        for s in result['signals']:
            engine[s['type']][s['engine']['status']] = engine[s['type']].get(s['engine']['status'], 0) + 1
        for key, led in (('before', base), ('after', ledger)):
            for t, v in alert_score(led, alert_scan(led, matcher, corpus)['alerts']).items():
                row = frozen[key].setdefault(t, {'tp': 0, 'fp': 0, 'fn': 0})
                for m in row:
                    row[m] += v[m]
        rows.append({'seed': seed, 'base_signals': signals_supplier.scan(base, corpus)['by_type'],
                     'signals': result['by_type'], 'seconds': seconds,
                     'per_type': {t: {m: v[m] for m in ('tp', 'fp', 'fn')} for t, v in per.items()}})
    per_type = {t: _rates(v) for t, v in totals.items()}
    overall = _rates({m: sum(v[m] for v in totals.values()) for m in ('tp', 'fp', 'fn')})
    return {'version': signals_supplier.VERSION, 'seeds': list(seeds), 'per_type': per_type, 'overall': overall,
            'engine_status': engine, 'frozen_alerts': {k: {t: _rates(v) for t, v in d.items()} for k, d in frozen.items()},
            'ledgers': rows, 'seconds': round(time.time() - started, 2), 'code_sha256': code_identity(),
            'labels': 'synth_supplier.inject (developer-written, synthetic)', 'synthetic': True,
            'legal_validation': False, 'semantic_validation': False,
            'generated_at': datetime.now(timezone.utc).isoformat()}


def main(argv):
    if not argv or argv[0] not in ('dev', 'fresh'):
        raise SystemExit(__doc__)
    if argv[0] == 'dev':
        report = evaluate(DEV)
        (REPORT / 'supplier_dev.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        if FRESH_OUT.exists():
            raise SystemExit('Taze kör test zaten koşuldu; ikinci koşu protokole aykırı.')
        if len(argv) < 2:
            raise SystemExit('Ön kayıt commit kimliği gerekli: python -m erp_audit.benchmark_supplier fresh <commit>')
        report = evaluate(FRESH)
        report['frozen_commit'] = argv[1]
        report['protocol'] = 'docs/benchmarks/erp_audit_v1/supplier_blind_protocol.md'
        FRESH_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('seeds', 'per_type', 'overall', 'engine_status', 'frozen_alerts')},
                     ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1:])
