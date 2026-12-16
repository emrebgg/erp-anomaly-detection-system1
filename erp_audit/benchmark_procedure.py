"""Measure the direct-procurement file alerts (``erp_audit.procedure``) on injected ledgers.

    python -m erp_audit.benchmark_procedure dev            # training + development ledgers (101-108, 501-502), free to rerun
    python -m erp_audit.benchmark_procedure fresh <commit> # pre-registered single blind run, ledgers 931-936

The fresh run follows ``docs/benchmarks/erp_audit_v1/procedure_blind_protocol.md`` and refuses to run twice.
Labels come from ``synth_procedure.inject``: developer-written definitions on synthetic data, not expert labels.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from .legal_supplement import SupplementedCorpus
from . import procedure
from .synth import generate
from .synth_procedure import generate_with_procedure

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/benchmarks/erp_audit_v1'
DEV = tuple(range(101, 109)) + (501, 502)
FRESH = tuple(range(931, 937))
FRESH_OUT = REPORT / 'procedure_fresh_blind_test.json'


def code_identity():
    root = Path(__file__).parent
    return {name: sha256((root / name).read_bytes()).hexdigest()
            for name in ('procedure.py', 'synth_procedure.py', 'synth.py', 'benchmark_procedure.py')}


def _rates(row):
    tp, fp, fn = row['tp'], row['fp'], row['fn']
    return {**row, 'precision': tp / (tp + fp) if tp + fp else None, 'recall': tp / (tp + fn) if tp + fn else None}


def evaluate(seeds):
    corpus = SupplementedCorpus()
    totals = {t: {'tp': 0, 'fp': 0, 'fn': 0} for t in procedure.TYPES}
    held = {t: {} for t in procedure.TYPES}
    rows = []
    started = time.time()
    for seed in seeds:
        base = procedure.scan(generate(seed), corpus)  # the uninjected ledger must give no candidate
        ledger = generate_with_procedure(seed)
        t0 = time.time()
        result = procedure.scan(ledger, corpus)
        per = procedure.score(ledger, result['alerts'])
        for t, v in per.items():
            for m in totals[t]:
                totals[t][m] += v[m]
        for u in result['unconfirmed']:
            key = u['engine']['status'] + ':' + ','.join(u['engine'].get('engine_statuses') or ['-'])
            held[u['type']][key] = held[u['type']].get(key, 0) + 1
        rows.append({'seed': seed, 'orders': len(ledger['orders']), 'candidates': result['candidates'],
                     'alerts': len(result['alerts']), 'base_candidates': base['candidates'],
                     'legal_ready': sum(1 for a in result['alerts'] if a['engine']['legal_ready']),
                     'seconds': round(time.time() - t0, 2), 'per_type': per})
    per_type = {t: _rates(v) for t, v in totals.items()}
    overall = _rates({m: sum(v[m] for v in totals.values()) for m in ('tp', 'fp', 'fn')})
    return {'version': procedure.VERSION, 'seeds': list(seeds), 'per_type': per_type, 'overall': overall,
            'held_back': held, 'ledgers': rows, 'seconds': round(time.time() - started, 2),
            'code_sha256': code_identity(), 'labels': 'synth_procedure.inject (developer-written, synthetic)',
            'synthetic': True, 'legal_validation': False, 'semantic_validation': False,
            'generated_at': datetime.now(timezone.utc).isoformat()}


def main(argv):
    if not argv or argv[0] not in ('dev', 'fresh'):
        raise SystemExit(__doc__)
    if argv[0] == 'dev':
        report = evaluate(DEV)
        (REPORT / 'procedure_dev.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        if FRESH_OUT.exists():
            raise SystemExit('Taze kör test zaten koşuldu; ikinci koşu protokole aykırı.')
        if len(argv) < 2:
            raise SystemExit('Ön kayıt commit kimliği gerekli: python -m erp_audit.benchmark_procedure fresh <commit>')
        report = evaluate(FRESH)
        report['frozen_commit'] = argv[1]
        report['protocol'] = 'docs/benchmarks/erp_audit_v1/procedure_blind_protocol.md'
        FRESH_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('seeds', 'per_type', 'overall', 'held_back')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(sys.argv[1:])
