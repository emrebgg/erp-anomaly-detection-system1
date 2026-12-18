"""Cross-year exact-number rule on College Station (docs/benchmarks/cross_year_v1/protocol.md).

    python -m research_tools.cross_year_eval --write   # seeds 1311-1313, old vs new rule on the same ledgers
"""
import argparse
import copy
from collections import Counter, defaultdict
from datetime import date, timedelta
import json
from pathlib import Path
import random
import time

from erp_audit.detect import Matcher, flagged_units, scan
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.service import parse_ledger
from research_tools.bpi_injection import wilson
from research_tools.fulton_duplicates import review, sha
from research_tools import matcher_v2_eval as v2
from research_tools import matcher_v3_eval as v3

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/benchmarks/cross_year_v1'
SEED, PER_CHUNK = 1311, 30
CODE = ('erp_audit/detect.py', 'erp_audit/duplicates.py', 'research_tools/matcher_v3_eval.py', 'research_tools/cross_year_eval.py')


def inject(ledger, touched, rng, n):
    """Copy December invoices with the same number and amount 5-40 days later, into the next calendar year."""
    out = copy.deepcopy(ledger)
    audit = date.fromisoformat(out['context']['audit_date'])
    pool = [i for i in out['invoices'] if i['date'][5:7] == '12' and i.get('status', 'issued') == 'issued'
            and i['id'] not in touched]
    pairs = []
    for k, x in enumerate(rng.sample(pool, min(n, len(pool)))):
        start = date.fromisoformat(x['date'])
        to_new_year = (date(start.year + 1, 1, 1) - start).days
        on = min(start + timedelta(days=rng.randint(max(5, to_new_year), 40)), audit)
        if on.year == start.year:
            continue
        y = {**x, 'id': f'XY{k:03d}:{x["id"]}'[:120], 'date': on.isoformat()}
        out['invoices'].append(y)
        if rng.random() < 0.55:
            pay = min(on + timedelta(days=rng.randint(5, 40)), audit)
            out['payments'].append({'id': f'PXY{k:03d}', 'invoice_id': y['id'], 'date': pay.isoformat(), 'amount': y['amount'],
                                    'currency': y['currency'], 'bank_reference': f'XY{k:03d}', 'status': 'completed',
                                    'kind': 'unknown'})
        pairs.append('|'.join(sorted((x['id'], y['id']))))
    for t in ('invoices', 'payments'):
        out[t].sort(key=lambda r: (r['date'], r['id']))
    return out, pairs


def run():
    df = v3.load('college_station')
    credits = v2.credits_of(df)
    corpus = SupplementedCorpus()
    new, old = Matcher(), Matcher()
    old.cross_year = False
    acc = {name: Counter() for name in ('new', 'old')}
    rows, natural, n = [], [], 0
    for label, ledger, stats in v3.chunks('college_station', df):
        started = time.time()
        base = {'new': scan(ledger, new, corpus), 'old': scan(ledger, old, corpus)}
        touched = {i for b in base.values() for a in b['alerts'] for i in a['invoices']}
        injected, truth = inject(ledger, touched, random.Random(SEED + n), PER_CHUNK)
        parse_ledger(json.dumps(injected).encode())
        row = {'chunk': label, 'seed': SEED + n, 'invoices': len(ledger['invoices']), 'injected': len(truth)}
        for name, m in (('new', new), ('old', old)):
            alerts = scan(injected, m, corpus)['alerts']
            after = flagged_units(alerts)['duplicate_invoice']
            before = flagged_units(base[name]['alerts'])['duplicate_invoice']
            methods = Counter(a['method'] for a in alerts if a['type'] == 'duplicate_invoice'
                              and '|'.join(sorted(a['invoices'])) in truth)
            side = {'found': sum(u in after for u in truth), 'new_false': len(after - set(truth) - before),
                    'found_by_method': dict(methods)}
            row[name] = side
            acc[name].update({'found': side['found'], 'new_false': side['new_false']})
        inv = {i['id']: i for i in ledger['invoices']}
        pays = defaultdict(list)
        for p in ledger['payments']:
            pays[p['invoice_id']].append(p)
        for a in base['new']['alerts']:
            if a['type'] == 'duplicate_invoice' and a['method'] == 'exact_number_cross_year':
                x, y = (inv[i] for i in a['invoices'])
                natural.append({'chunk': label, 'category': review(a, inv, pays, credits),
                                'numbers': [x['invoice_no'], y['invoice_no']], 'amounts': [x['amount'], y['amount']],
                                'dates': [x['date'], y['date']], 'supplier': x['supplier_id'],
                                'payments': [[p['status'] for p in pays[r['id']]] for r in (x, y)],
                                'engine': a.get('engine', {}).get('confirmed_by')})
        row['natural_cross_year_new'] = sum(1 for r in natural if r['chunk'] == label)
        row['natural_duplicates'] = {name: len(flagged_units(b['alerts'])['duplicate_invoice']) for name, b in base.items()}
        row['seconds'] = round(time.time() - started, 1)
        rows.append(row)
        print(json.dumps({k: row[k] for k in ('chunk', 'injected', 'seconds')}), flush=True)
        n += 1
    injected = sum(r['injected'] for r in rows)
    total = {name: {'injected': injected, 'found': a['found'], 'recall': round(a['found'] / max(1, injected), 4),
                    'recall_ci95': wilson(a['found'], injected), 'new_false_alerts': a['new_false']}
             for name, a in acc.items()}
    raw = v3.SOURCES['college_station']['raw'] / 'SHA256SUMS'
    return {'version': 'cross_year_eval_v1', 'protocol': 'cross_year_v1/protocol.md', 'protocol_sha256': sha(DOCS / 'protocol.md'),
            'dataset': v3.SOURCES['college_station']['dataset'], 'code_sha256': {p: sha(ROOT / p) for p in CODE},
            'injection': 'December issued invoices untouched by either base scan; copy with same number and amount on '
                         'start + randint(max(5, days to 1 Jan), 40), capped at the audit date; 55% get a completed payment',
            'data_sha256': raw.read_text(encoding='utf-8').split('\n') if raw.exists() else None,
            'total': total, 'chunks': rows,
            'natural_cross_year': {'n': len(natural), 'categories': dict(Counter(r['category'] for r in natural)),
                                   'reviewer': 'Claude (fulton_v1 yazılı ölçütü); insan denetçi değil', 'rows': natural}}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    args = ap.parse_args()
    report = run()
    print(json.dumps({'total': report['total'], 'natural': {k: v for k, v in report['natural_cross_year'].items() if k != 'rows'}},
                     ensure_ascii=False, indent=1))
    if args.write:
        (DOCS / 'result_college_station.json').write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + '\n',
                                                         encoding='utf-8')
