"""Part B of docs/benchmarks/erp_control_v1/protocol.md: control signals on the real BPI 2019 log.

Scans every ledger chunk (mapping 3, trail on), counts signals, draws 30 per type with random.Random(973) and
re-checks each against the raw events with research_tools/check_bpi_control.py (which does not import erp_audit).

    python research_tools/run_bpi_control_v1.py --out docs/benchmarks/erp_control_v1/bpi_result.json
"""
import argparse
import hashlib
import json
import random
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'research_tools'))

SAMPLE_SEED = 973
PER_TYPE = 30


def main():
    import pandas as pd
    import check_bpi_control as checker
    from erp_audit import ingest_bpi, signals_control
    from erp_audit.service import parse_ledger

    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    # Protocol said 60,000-invoice chunks; with the trail a chunk exceeds the 64 MB upload limit, so chunks are
    # smaller. Chunks never split a purchase document and all three rules look inside one case, so the chunk size
    # cannot change which signals are found. Recorded in the output as a disclosed deviation.
    parser.add_argument('--max-invoices', type=int, default=25000)
    args = parser.parse_args()
    started = time.time()
    cases, events = ingest_bpi.load()
    found = {t: [] for t in signals_control.TYPES}
    totals = Counter()
    persons, ledgers = set(), []
    for ledger, _ in ingest_bpi.convert(cases, events, max_invoices=args.max_invoices, mapping=3, trail=True):
        parsed = parse_ledger(json.dumps(ledger).encode())
        persons |= {t['user'] for t in parsed['trail'] if t['actor'] == 'person'}
        for t in ('orders', 'invoices', 'receipts', 'payments', 'trail'):
            totals[t] += len(parsed[t])
        result = signals_control.scan(parsed)
        for s in result['signals']:
            found[s['type']].append({'unit': s['unit'], 'date': s['date'], 'amount': s['amount'], 'detail': s['detail']})
        ledgers.append({**{t: len(parsed[t]) for t in ('orders', 'invoices', 'payments', 'trail')},
                        'by_type': result['by_type']})

    rng = random.Random(SAMPLE_SEED)
    by_case = {cid: g.sort_values('source_order')[['activity', 'user', 'timestamp']].to_dict('records')
               for cid, g in events.groupby('case_id')}
    checks = {}
    for kind in signals_control.TYPES:
        units = sorted(found[kind], key=lambda s: s['unit'])
        sample = rng.sample(units, min(PER_TYPE, len(units)))
        rows = [{'unit': s['unit'], 'holds': checker.check(by_case.get(checker.case_of(s['unit']), []), s['unit'], kind)}
                for s in sample]
        checks[kind] = {'sampled': len(rows), 'holds': sum(r['holds'] for r in rows), 'rows': rows,
                        'criterion_met': sum(r['holds'] for r in rows) >= 29 if len(rows) == PER_TYPE else None}

    def file_sha(p):
        return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = {'version': signals_control.VERSION, 'protocol': 'docs/benchmarks/erp_control_v1/protocol.md',
           'commit': commit, 'sample_seed': SAMPLE_SEED, 'max_invoices_per_chunk': args.max_invoices,
           'deviation': 'Chunks of %d invoices instead of 60,000: a 60,000-invoice chunk with its trail exceeds the '
                        '64 MB upload limit. Chunks keep purchase documents whole and the rules are per case, so the '
                        'chunk size does not change the signals.' % args.max_invoices,
           'code_sha256': {p: file_sha(p) for p in ('erp_audit/signals_control.py', 'erp_audit/trail.py',
                                                    'erp_audit/ingest_bpi.py', 'research_tools/check_bpi_control.py')},
           'records': dict(totals), 'person_users': len(persons), 'ledgers': ledgers,
           'by_type': {t: len(v) for t, v in found.items()},
           'rates': {'sod_order_receipt_per_order': len(found['sod_order_receipt']) / max(totals['orders'], 1),
                     'sod_invoice_payment_per_payment': len(found['sod_invoice_payment']) / max(totals['payments'], 1),
                     'price_change_after_receipt_per_order':
                         len(found['price_change_after_receipt']) / max(totals['orders'], 1)},
           'examples': {t: v[:5] for t, v in found.items()},
           'mapping_check': checks, 'seconds': round(time.time() - started, 1)}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: out[k] for k in ('by_type', 'person_users', 'records')}, ensure_ascii=False))
    print({k: (v['holds'], v['sampled']) for k, v in checks.items()})


if __name__ == '__main__':
    main()
