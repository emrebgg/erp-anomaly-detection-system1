"""Matcher v2 gate on two real payment ledgers, gate on vs off on the same chunks (docs/benchmarks/matcher_v2/protocol.md).

    python -m research_tools.matcher_v2_eval fulton --write       # seeds 1011+, sample 966
    python -m research_tools.matcher_v2_eval montgomery --write   # seeds 1021+, sample 967
    python -m research_tools.matcher_v2_eval fulton --dev         # seed 98, first chunk only, nothing written
"""
import argparse
from collections import Counter, defaultdict
import glob
import json
from pathlib import Path
import random
import time

from erp_audit import ingest_bpi
from erp_audit.detect import Matcher, flagged_units, scan, score
from erp_audit.duplicates import norm, numbers_related, tail_number
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.service import parse_ledger
from research_tools.bpi_injection import wilson
from research_tools.fulton_duplicates import _day, convert, inject, review, sha
from research_tools import fulton_duplicates

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/benchmarks/matcher_v2'
SOURCES = {
    'fulton': {'raw': ROOT / 'data/fulton_vendor_payments/raw', 'seed': 1011, 'sample': 966,
               'dataset': 'Fulton County (GA) Vendor Payments, mxhc-krcg, CC BY 4.0, mapping F1'},
    'montgomery': {'raw': ROOT / 'data/montgomery_spending/raw', 'seed': 1021, 'sample': 967,
                   'dataset': 'Montgomery County (MD) County Spending, vpf9-6irq, FY2024-2026, mapping M1 (licence unstated)'},
}
CODE = ('erp_audit/detect.py', 'erp_audit/duplicates.py', 'research_tools/fulton_duplicates.py',
        'research_tools/matcher_v2_eval.py')


def load(source):
    import pandas as pd
    if source == 'fulton':
        return fulton_duplicates.load(SOURCES['fulton']['raw'])
    files = sorted(glob.glob(str(SOURCES['montgomery']['raw'] / 'fy*.csv')))
    df = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)
    df = df.rename(columns={'vendor_id': 'vendor_code', 'invoice_id': 'vendor_invoice_no', 'payment_id': 'dis_doc_id',
                            'payment_status': 'check_status', 'payment_date': 'disb_date', 'inv_date': 'vendor_invoice_date',
                            'fiscal_year_period': 'fy_period'})
    df['amount'] = df['amount'].astype(float)
    # amendment 2: whitespace runs (incl. line breaks) in invoice numbers become one space
    df['vendor_invoice_no'] = df['vendor_invoice_no'].map(lambda v: ' '.join(v.split())[:60].strip() if isinstance(v, str) else v)
    return df


def convert_monthly(df):
    """Montgomery M1 chunks (amendment 1): one ledger per fiscal month; a month over PairLimit is split at day 15."""
    from erp_audit.duplicates import PairLimit, candidate_pairs
    from research_tools.fulton_duplicates import _records
    stats = Counter()
    month = df['fy_period'].astype(int)
    for (year, m), part in sorted(df.groupby(['fiscal_year', month])):
        ledgers = list(_records(part, stats, f'{year}-M{m:02d}'))
        try:
            for _, ledger in ledgers:
                candidate_pairs(ledger)
        except PairLimit:
            stats['months_split_in_half'] += 1
            day = part['vendor_invoice_date'].fillna(part['disb_date']).str[8:10].astype(int)
            ledgers = [x for h, sub in sorted(part.groupby(day > 15)) for x in _records(sub, Counter(), f'{year}-M{m:02d}{"b" if h else "a"}')]
        for label, ledger in ledgers:
            yield label, ledger, dict(stats)


def relation(x, y):
    if numbers_related(x, y):
        return 'iliskili'
    tx, ty = tail_number(x), tail_number(y)
    if tx is not None and ty is not None and abs(tx - ty) <= 3 and len(norm(x)) == len(norm(y)):
        return 'ardisik'
    return 'ilgisiz'


def credits_of(df):
    out = defaultdict(list)
    for r in df[df.amount < 0].itertuples(index=False):
        out[ingest_bpi._id(r.vendor_code)].append((_day(r.disb_date), -float(r.amount)))
    return out


def natural(ledger, alerts, credits):
    inv = {i['id']: i for i in ledger['invoices']}
    pays = defaultdict(list)
    for p in ledger['payments']:
        pays[p['invoice_id']].append(p)
    rows = []
    for a in alerts:
        if a['type'] != 'duplicate_invoice':
            continue
        x, y = (inv[i] for i in a['invoices'])
        rows.append({'method': a['method'], 'category': review(a, inv, pays, credits),
                     'relation': relation(x['invoice_no'], y['invoice_no']), 'records': [x, y]})
    return rows


def run(source, dev=False):
    cfg = SOURCES[source]
    df = load(source)
    credits = credits_of(df)
    on, off, corpus = Matcher(), Matcher(), SupplementedCorpus()
    off.gate = False
    on.gate = 2  # v2 results, pinned
    on.cross_year = off.cross_year = False  # results predate the cross-year rule
    seed = 98 if dev else cfg['seed']
    rows, pool_on, pool_off, n, stats = [], [], [], 0, {}
    for label, ledger, stats in (convert_monthly(df) if source == 'montgomery' else convert(df)):
        started = time.time()
        base_off, base_on = scan(ledger, off, corpus), scan(ledger, on, corpus)
        injected, pool = inject(ledger, base_off['alerts'], random.Random(seed + n), 60)
        parse_ledger(json.dumps({k: v for k, v in injected.items() if k != 'labels'}).encode())
        truth = {'|'.join(sorted((d['first'], d['second']))): d for d in injected['labels']['duplicate_pairs']}
        row = {'chunk': label, 'seed': seed + n, 'invoices': len(ledger['invoices']), 'injected': len(truth)}
        for name, matcher, base in (('gate_on', on, base_on), ('gate_off', off, base_off)):
            result = scan(injected, matcher, corpus)
            per = score(injected, result['alerts'])['duplicate_invoice']
            before = flagged_units(base['alerts'])['duplicate_invoice']
            after = flagged_units(result['alerts'])['duplicate_invoice']
            typos = defaultdict(lambda: [0, 0])
            for u, d in truth.items():
                typos[d['typo']][0 if u in after else 1] += 1
            nat = natural(ledger, base['alerts'], credits)
            (pool_on if name == 'gate_on' else pool_off).extend({**r, 'chunk': label} for r in nat)
            row[name] = {'tp': per['tp'], 'fn': per['fn'], 'new_false': len(after - set(truth) - before),
                         'natural': len(before), 'natural_model': sum(r['method'] == 'near_duplicate_model' for r in nat),
                         'by_typo': dict(typos)}
        row['seconds'] = round(time.time() - started, 1)
        rows.append(row)
        print(json.dumps({k: row[k] for k in ('chunk', 'invoices', 'seconds')}), flush=True)
        n += 1
        if dev:
            break
    total = {}
    for name, pool in (('gate_on', pool_on), ('gate_off', pool_off)):
        tp = sum(r[name]['tp'] for r in rows)
        fn = sum(r[name]['fn'] for r in rows)
        new = sum(r[name]['new_false'] for r in rows)
        typos = defaultdict(lambda: [0, 0])
        for r in rows:
            for k, (a, b) in r[name]['by_typo'].items():
                typos[k][0] += a
                typos[k][1] += b
        refunds = sum(r['category'] == 'iade_ile_dogrulanan' for r in pool)
        total[name] = {'injected': tp + fn, 'tp': tp, 'fn': fn, 'recall': round(tp / max(1, tp + fn), 4),
                       'recall_ci95': wilson(tp, tp + fn), 'new_false_alerts': new,
                       'precision_injection': round(tp / max(1, tp + new), 4), 'precision_injection_ci95': wilson(tp, tp + new),
                       'natural_alerts': len(pool), 'natural_model_alerts': sum(r['method'] == 'near_duplicate_model' for r in pool),
                       'natural_by_relation': dict(Counter(r['relation'] for r in pool if r['method'] == 'near_duplicate_model')),
                       'refund_share': round(refunds / max(1, len(pool)), 4), 'refund_share_ci95': wilson(refunds, len(pool)),
                       'by_typo': {k: {'found': a, 'missed': b} for k, (a, b) in sorted(typos.items())}}
    off_model = total['gate_off']['natural_model_alerts']
    total['model_alert_reduction'] = round(1 - total['gate_on']['natural_model_alerts'] / max(1, off_model), 4)
    chosen = random.Random(cfg['sample']).sample(pool_on, min(100, len(pool_on)))
    by = Counter(r['category'] for r in chosen)
    false = sum(by[k] for k in ('iptal_yeniden_odeme', 'kismi_odeme', 'farkli_belge'))
    sample = {'seed': cfg['sample'], 'n': len(chosen), 'reviewer': 'Claude (yazılı ölçüt, fulton_v1/protocol.md); insan denetçi değil',
              'categories': dict(by), 'false_alarm_share': round(false / max(1, len(chosen)), 4),
              'false_alarm_ci95': wilson(false, len(chosen)),
              'by_method': {m: dict(Counter(r['category'] for r in chosen if r['method'] == m)) for m in sorted({r['method'] for r in chosen})},
              'model_by_relation': dict(Counter(r['relation'] for r in chosen if r['method'] == 'near_duplicate_model')),
              'rows': chosen}
    raw = cfg['raw'] / 'SHA256SUMS'
    return {'version': 'matcher_v2_eval', 'source': source, 'dataset': cfg['dataset'], 'dev': dev,
            'protocol': 'matcher_v2/protocol.md', 'protocol_sha256': sha(DOCS / 'protocol.md'),
            'code_sha256': {p: sha(ROOT / p) for p in CODE}, 'model_sha256': on.state.get('model_sha256'),
            'threshold': on.threshold, 'data_sha256': raw.read_text(encoding='utf-8').split('\n') if raw.exists() else None,
            'conversion': stats, 'total': total, 'chunks': rows, 'natural_sample': sample}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('source', choices=sorted(SOURCES))
    ap.add_argument('--dev', action='store_true')
    ap.add_argument('--write', action='store_true')
    args = ap.parse_args()
    report = run(args.source, args.dev)
    print(json.dumps({k: {m: v for m, v in t.items() if m != 'by_typo'} if isinstance(t, dict) else t
                      for k, t in report['total'].items()}, ensure_ascii=False, indent=1))
    if args.write and not args.dev:
        (DOCS / f'result_{args.source}.json').write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + '\n',
                                                        encoding='utf-8')
