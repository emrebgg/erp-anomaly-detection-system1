"""Known anomalies injected into the real BPI 2019 SAP log (pre-registered: docs/benchmarks/bpi_injection_v1/protocol.md).

The background stays real (importer mapping v2 or v3); only the injected payments are labelled.
Mapping 2 (seeds 971-976) writes result_v1.json under protocol.md; mapping 3 (seeds 981-986) writes result_v3.json
under protocol_v3.md.

    python -m research_tools.bpi_injection [--mapping 2] [--per-type 50] [--seed 971] [--max-ledgers N] [--write]
"""
import argparse
from collections import defaultdict
import copy
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import random
import time

from erp_audit import ingest_bpi
from erp_audit.detect import Matcher, flagged_units, scan, score
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.service import parse_ledger

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/benchmarks/bpi_injection_v1'
KINDS = ('overpayment', 'payment_before_acceptance')
CODE = ('erp_audit/detect.py', 'erp_audit/ingest_bpi.py', 'erp_audit/duplicates.py', 'research_tools/bpi_injection.py')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def _day(text, days=0):
    return (date.fromisoformat(text) + timedelta(days=days)).isoformat()


def inject(ledger, base_alerts, rng, per_type):
    """Return (ledger copy with injected payments and ``labels``, counts). Records with a natural alert are skipped."""
    out = copy.deepcopy(ledger)
    touched = {r for a in base_alerts for r in (*a['invoices'], *(a['payment'] and [a['payment']] or []))}
    invoices = {i['id']: i for i in out['invoices']}
    pays = defaultdict(list)
    for p in out['payments']:
        pays[p['invoice_id']].append(p)
    first_receipt = {}
    for r in out['receipts']:
        if r['accepted'] and (r['order_id'] not in first_receipt or r['date'] < first_receipt[r['order_id']]):
            first_receipt[r['order_id']] = r['date']
    single = sorted(i for i, rows in pays.items()
                    if len(rows) == 1 and rows[0]['status'] == 'completed' and i in invoices
                    and invoices[i].get('status', 'issued') == 'issued' and i not in touched and rows[0]['id'] not in touched)
    audit_date = out['context']['audit_date']

    over = rng.sample(single, min(per_type, len(single)))
    labels = {'overpayment_invoices': [], 'early_payments': []}
    for n, inv_id in enumerate(over):
        inv, first = invoices[inv_id], pays[inv_id][0]
        amount = float(inv['amount']) if n < len(over) // 2 else round(float(inv['amount']) * rng.uniform(0.02, 0.50), 2)
        day = min(_day(first['date'], rng.randint(1, 60)), audit_date)
        out['payments'].append({**first, 'id': f'P:INJ:{inv_id}', 'date': day, 'amount': max(amount, 0.01),
                                'bank_reference': f'INJ:{inv_id}'})
        labels['overpayment_invoices'].append({'invoice': inv_id, 'form': 'duplicate' if n < len(over) // 2 else 'partial'})

    used = set(over)
    early_pool = []
    for inv_id in single:
        if inv_id in used:
            continue
        inv, p = invoices[inv_id], pays[inv_id][0]
        gr = first_receipt.get(inv.get('order_id'))
        if p.get('kind') == 'settlement' and gr and p['date'] >= gr and inv['date'] <= _day(gr, -2):
            early_pool.append(inv_id)
    for inv_id in rng.sample(early_pool, min(per_type, len(early_pool))):
        inv, p = invoices[inv_id], pays[inv_id][0]
        lo, hi = date.fromisoformat(inv['date']), date.fromisoformat(_day(first_receipt[inv['order_id']], -1))
        p['date'] = (lo + timedelta(days=rng.randint(0, (hi - lo).days))).isoformat()
        labels['early_payments'].append({'payment': p['id']})
    out['payments'].sort(key=lambda r: (r['date'], r['id']))
    out['labels'] = labels
    counts = {'overpayment': len(over), 'payment_before_acceptance': len(labels['early_payments']),
              'overpayment_pool': len(single), 'early_pool': len(early_pool)}
    return out, counts


def run(per_type=50, seed=971, max_ledgers=None, mapping=2):
    cases, events = ingest_bpi.load()
    matcher, corpus = Matcher(), SupplementedCorpus()
    rows = []
    conversion = {}
    for n, (ledger, conversion) in enumerate(ingest_bpi.convert(cases, events, mapping=mapping)):
        if max_ledgers is not None and n >= max_ledgers:
            break
        started = time.time()
        base = scan(ledger, matcher, corpus)
        injected, counts = inject(ledger, base['alerts'], random.Random(seed + n), per_type)
        parse_ledger(json.dumps({k: v for k, v in injected.items() if k != 'labels'}).encode())
        result = scan(injected, matcher, corpus)
        per = score(injected, result['alerts'])
        before, after = flagged_units(base['alerts']), flagged_units(result['alerts'])
        truth = {'overpayment': {d['invoice'] for d in injected['labels']['overpayment_invoices']},
                 'payment_before_acceptance': {d['payment'] for d in injected['labels']['early_payments']}}
        missed = {k: sorted(truth[k] - after[k]) for k in KINDS}
        held = {k: [{'unit': u['unit'], **u['engine']} for u in result['unconfirmed']
                    if u['type'] == k and u['unit'] in truth[k]][:20] for k in KINDS}
        rows.append({'ledger': n + 1, 'seed': seed + n, 'injected': counts, 'seconds': round(time.time() - started, 1),
                     **{t: len(ledger[t]) for t in ('orders', 'invoices', 'receipts', 'payments')},
                     'types': {k: {'tp': per[k]['tp'], 'fn': per[k]['fn'], 'natural_before': len(before[k]),
                                   'natural_after': len(after[k] - truth[k]),
                                   'new_false': len(after[k] - truth[k] - before[k])} for k in KINDS},
                     'missed': missed, 'missed_engine_verdicts': held,
                     'other_types_after': {k: len(v) for k, v in after.items() if k not in KINDS and v}})
        print(json.dumps({k: rows[-1][k] for k in ('ledger', 'injected', 'types', 'seconds')}), flush=True)
    total = {}
    for k in KINDS:
        tp = sum(r['types'][k]['tp'] for r in rows)
        fn = sum(r['types'][k]['fn'] for r in rows)
        nat = sum(r['types'][k]['natural_after'] for r in rows)
        new = sum(r['types'][k]['new_false'] for r in rows)
        total[k] = {'injected': tp + fn, 'tp': tp, 'fn': fn, 'recall': round(tp / max(1, tp + fn), 4),
                    'recall_ci95': wilson(tp, tp + fn),
                    'precision_strict': round(tp / max(1, tp + nat), 4), 'precision_strict_ci95': wilson(tp, tp + nat),
                    'natural_alerts_unlabelled': nat,
                    'precision_injection': round(tp / max(1, tp + new), 4), 'precision_injection_ci95': wilson(tp, tp + new),
                    'new_false_alerts': new}
    protocol = 'protocol.md' if mapping == 2 else f'protocol_v{mapping}.md'
    return {'version': f'bpi_injection_mapping_v{mapping}', 'protocol': protocol, 'protocol_sha256': sha(DOCS / protocol),
            'conversion': conversion,
            'code_sha256': {p: sha(ROOT / p) for p in CODE},
            'data_sha256': {p: sha(ingest_bpi.DATA / p) for p in ('cases.parquet', 'events.parquet')},
            'dataset': f'BPI Challenge 2019 (4TU.ResearchData, CC BY 4.0), importer mapping v{mapping}',
            'per_type': per_type, 'seed_first': seed, 'total': total, 'ledgers': rows}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--mapping', type=int, choices=(2, 3), default=2)
    ap.add_argument('--per-type', type=int, default=50)
    ap.add_argument('--seed', type=int, default=971)
    ap.add_argument('--max-ledgers', type=int)
    ap.add_argument('--write', action='store_true')
    args = ap.parse_args()
    report = run(args.per_type, args.seed, args.max_ledgers, args.mapping)
    print(json.dumps(report['total'], indent=1))
    if args.write:
        (DOCS / ('result_v1.json' if args.mapping == 2 else f'result_v{args.mapping}.json')).write_text(json.dumps(report, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
