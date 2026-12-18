"""Matcher v3 gate on three real payment ledgers (docs/benchmarks/matcher_v3/protocol.md).

    python -m research_tools.matcher_v3_eval college_station --write   # B: modes v1/v2/v3, seeds 1201+, sample 971
    python -m research_tools.matcher_v3_eval fulton --write            # C: modes v2/v3, seeds 1111-1118, sample 969
    python -m research_tools.matcher_v3_eval montgomery --write        # D: modes v2/v3, natural alerts only, sample 970
"""
import argparse
from collections import Counter, defaultdict
import glob
import json
from pathlib import Path
import random
import time

from erp_audit.detect import Matcher, flagged_units, scan, score
from erp_audit.duplicates import PairLimit, candidate_pairs, letters
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.service import parse_ledger
from research_tools.bpi_injection import wilson
from research_tools.fulton_duplicates import _records, convert, inject, sha
from research_tools import matcher_v2_eval as v2

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/benchmarks/matcher_v3'
SOURCES = {
    'college_station': {'raw': ROOT / 'data/college_station_checkbook/raw', 'seed': 1201, 'sample': 971,
                        'modes': (False, 2, 3), 'inject': True,
                        'dataset': 'College Station (TX) Open Checkbook, y2v6-fvti, checks FY2024-2026, mapping C1 '
                                   '(invoice_number is an internal record number; licence unstated)'},
    'fulton': {'raw': ROOT / 'data/fulton_vendor_payments/raw', 'seed': 1111, 'sample': 969, 'modes': (2, 3),
               'inject': True, 'dataset': 'Fulton County (GA) Vendor Payments, mxhc-krcg, CC BY 4.0, mapping F1'},
    'montgomery': {'raw': ROOT / 'data/montgomery_spending/raw', 'seed': None, 'sample': 970, 'modes': (2, 3),
                   'inject': False, 'dataset': 'Montgomery County (MD) County Spending, vpf9-6irq, FY2024-2026, mapping M1'},
}
NAME = {False: 'v1', 2: 'v2', 3: 'v3'}
CODE = ('erp_audit/detect.py', 'erp_audit/duplicates.py', 'research_tools/fulton_duplicates.py',
        'research_tools/matcher_v2_eval.py', 'research_tools/matcher_v3_eval.py')


def load(source):
    import pandas as pd
    if source != 'college_station':
        return v2.load(source)
    files = sorted(glob.glob(str(SOURCES[source]['raw'] / 'checks_*.csv')))
    df = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)
    df = df.rename(columns={'vendor_number': 'vendor_code', 'invoice_number': 'vendor_invoice_no', 'check_number': 'dis_doc_id',
                            'payment_amount': 'amount', 'payment_date': 'disb_date', 'fiscal_period': 'fy_period'})
    df['vendor_invoice_date'] = df['disb_date']
    df['check_status'] = 'Paid'
    df['amount'] = df['amount'].astype(float)
    df['vendor_invoice_no'] = df['vendor_invoice_no'].map(lambda v: ' '.join(v.split())[:60].strip() if isinstance(v, str) else v)
    return df


def _fits(ledgers):
    try:
        for _, ledger in ledgers:
            candidate_pairs(ledger)
        return True
    except PairLimit:
        return False


def convert_c1(df):
    """C1 chunks: fiscal year; a year over PairLimit -> fiscal quarters; a quarter over PairLimit -> fiscal months."""
    stats = Counter()
    period = df['fy_period'].astype(int)
    for year, part in sorted(df.groupby('fiscal_year')):
        ledgers = list(_records(part, stats, str(year)))
        if not _fits(ledgers):
            stats['years_split'] += 1
            ledgers = []
            sub_period = period.loc[part.index]
            for q, qpart in sorted(part.groupby((sub_period - 1) // 3 + 1)):
                chunk = list(_records(qpart, Counter(), f'{year}-Q{q}'))
                if not _fits(chunk):
                    stats['quarters_split'] += 1
                    chunk = [x for m, mpart in sorted(qpart.groupby(period.loc[qpart.index]))
                             for x in _records(mpart, Counter(), f'{year}-M{m:02d}')]
                ledgers += chunk
        for label, ledger in ledgers:
            yield label, ledger, dict(stats)


def chunks(source, df):
    if source == 'college_station':
        return convert_c1(df)
    if source == 'montgomery':
        return v2.convert_monthly(df)
    return convert(df)


def reading(row, batches):
    """Pre-registered reading classes, first match wins."""
    x, y = row['records']
    if abs(float(x['amount']) - float(y['amount'])) > 0.01:
        return 'tutar_farkli'
    if any(batches[(r['supplier_id'], r['date'], round(float(r['amount']), 2))] >= 5 for r in (x, y)):
        return 'toplu_seri'
    la, lb = letters(x['invoice_no']), letters(y['invoice_no'])
    if la and lb and not (la.startswith(lb) or lb.startswith(la) or la.endswith(lb) or lb.endswith(la)):
        return 'etiket_farkli'
    return 'olasi_mukerrer'


def run(source):
    cfg = SOURCES[source]
    df = load(source)
    credits = v2.credits_of(df)
    corpus = SupplementedCorpus()
    matchers = {}
    for g in cfg['modes']:
        matchers[g] = Matcher()
        matchers[g].gate = g
        matchers[g].cross_year = False  # results predate the cross-year rule
    pools = {g: [] for g in cfg['modes']}
    acc = {g: {'tp': 0, 'fn': 0, 'new': 0, 'typos': defaultdict(lambda: [0, 0])} for g in cfg['modes']}
    rows, n, stats = [], 0, {}
    for label, ledger, stats in chunks(source, df):
        started = time.time()
        batches = Counter((i['supplier_id'], i['date'], round(float(i['amount']), 2))
                          for i in ledger['invoices'] if i.get('status', 'issued') == 'issued')
        base = {g: scan(ledger, m, corpus) for g, m in matchers.items()}
        row = {'chunk': label, 'invoices': len(ledger['invoices'])}
        if cfg['inject']:
            reference = base[False if False in base else 2]['alerts']
            injected, _ = inject(ledger, reference, random.Random(cfg['seed'] + n), 60)
            parse_ledger(json.dumps({k: v for k, v in injected.items() if k != 'labels'}).encode())
            truth = {'|'.join(sorted((d['first'], d['second']))): d for d in injected['labels']['duplicate_pairs']}
            row.update(seed=cfg['seed'] + n, injected=len(truth))
        for g, m in matchers.items():
            nat = v2.natural(ledger, base[g]['alerts'], credits)
            for r in nat:
                r['reading'] = reading(r, batches) if r['method'] == 'near_duplicate_model' else None
            pools[g].extend({**r, 'chunk': label} for r in nat)
            side = {'natural': len(nat), 'natural_model': sum(r['method'] == 'near_duplicate_model' for r in nat)}
            if cfg['inject']:
                alerts = scan(injected, m, corpus)['alerts']
                per = score(injected, alerts)['duplicate_invoice']
                after = flagged_units(alerts)['duplicate_invoice']
                new = len(after - set(truth) - flagged_units(base[g]['alerts'])['duplicate_invoice'])
                side.update(tp=per['tp'], fn=per['fn'], new_false=new)
                acc[g]['tp'] += per['tp']
                acc[g]['fn'] += per['fn']
                acc[g]['new'] += new
                for u, d in truth.items():
                    acc[g]['typos'][d['typo']][0 if u in after else 1] += 1
            row[NAME[g]] = side
        row['seconds'] = round(time.time() - started, 1)
        rows.append(row)
        print(json.dumps({k: row[k] for k in ('chunk', 'invoices', 'seconds')}), flush=True)
        n += 1
    invoices = sum(r['invoices'] for r in rows)
    total = {}
    for g in cfg['modes']:
        pool = pools[g]
        model = [r for r in pool if r['method'] == 'near_duplicate_model']
        t = {'natural_alerts': len(pool), 'natural_model_alerts': len(model),
             'model_alerts_per_1000_invoices': round(1000 * len(model) / max(1, invoices), 2),
             'model_reading_all': dict(Counter(r['reading'] for r in model))}
        if cfg['inject']:
            a = acc[g]
            tp, fn, new = a['tp'], a['fn'], a['new']
            t.update(injected=tp + fn, tp=tp, fn=fn, recall=round(tp / max(1, tp + fn), 4), recall_ci95=wilson(tp, tp + fn),
                     new_false_alerts=new, precision_injection=round(tp / max(1, tp + new), 4),
                     precision_injection_ci95=wilson(tp, tp + new),
                     by_typo={k: {'found': f, 'missed': m} for k, (f, m) in sorted(a['typos'].items())})
        chosen = random.Random(cfg['sample']).sample(model, min(100, len(model)))
        likely = sum(r['reading'] == 'olasi_mukerrer' for r in chosen)
        t['sample'] = {'seed': cfg['sample'], 'n': len(chosen), 'reading': dict(Counter(r['reading'] for r in chosen)),
                       'likely_duplicate_share': round(likely / max(1, len(chosen)), 4),
                       'likely_duplicate_ci95': wilson(likely, len(chosen)),
                       'rows': [{'chunk': r['chunk'], 'reading': r['reading'], 'category': r['category'],
                                 'numbers': [x['invoice_no'] for x in r['records']],
                                 'amounts': [x['amount'] for x in r['records']],
                                 'dates': [x['date'] for x in r['records']],
                                 'supplier': r['records'][0]['supplier_id']} for r in chosen]}
        total[NAME[g]] = t
    raw = cfg['raw'] / 'SHA256SUMS'
    return {'version': 'matcher_v3_eval', 'source': source, 'dataset': cfg['dataset'],
            'protocol': 'matcher_v3/protocol.md', 'protocol_sha256': sha(DOCS / 'protocol.md'),
            'code_sha256': {p: sha(ROOT / p) for p in CODE}, 'model_sha256': matchers[cfg['modes'][-1]].state.get('model_sha256'),
            'threshold': matchers[cfg['modes'][-1]].threshold, 'invoices': invoices,
            'data_sha256': raw.read_text(encoding='utf-8').split('\n') if raw.exists() else None,
            'conversion': stats, 'total': total, 'chunks': rows}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('source', choices=sorted(SOURCES))
    ap.add_argument('--write', action='store_true')
    args = ap.parse_args()
    report = run(args.source)
    print(json.dumps({k: {m: v for m, v in t.items() if m not in ('by_typo', 'sample')} for k, t in report['total'].items()},
                     ensure_ascii=False, indent=1))
    if args.write:
        (DOCS / f'result_{args.source}.json').write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + '\n',
                                                        encoding='utf-8')
