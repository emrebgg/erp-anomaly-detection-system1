"""Duplicate invoices on a real public-sector payment ledger (pre-registered: docs/benchmarks/fulton_v1/protocol.md).

Fulton County (GA) "Vendor Payments", data.fultoncountyga.gov mxhc-krcg, CC BY 4.0. Mapping F1: one invoice record per
(vendor, vendor invoice no, disbursement document), one payment per record. Known duplicates are injected into the
real background with the synthetic generator's distribution; natural duplicate alerts are sampled for a written review.

    python -m research_tools.fulton_duplicates [--seed 1001] [--per-ledger 60] [--only-year 2022] [--write]
    python -m research_tools.fulton_duplicates --sample 965 [--write]
"""
import argparse
from collections import Counter, defaultdict
import copy
from datetime import date, timedelta
import glob
import hashlib
import json
from pathlib import Path
import random
import re
import time

from erp_audit import ingest_bpi
from erp_audit.detect import Matcher, flagged_units, scan, score
from erp_audit.legal_supplement import SupplementedCorpus
from erp_audit.service import MAX_ROWS, parse_ledger
from erp_audit.synth import OCR, TYPO_WEIGHTS, TYPOS, context
from research_tools.bpi_injection import wilson

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data/fulton_vendor_payments/raw'
DOCS = ROOT / 'docs/benchmarks/fulton_v1'
CODE = ('erp_audit/detect.py', 'erp_audit/duplicates.py', 'research_tools/fulton_duplicates.py')
SCOPE = ('Fulton County (GA, ABD) satıcı ödemeleri, CC BY 4.0. Fatura = satıcı + fatura no + ödeme belgesi; ödeme = '
         'ödeme belgesi tutarı. Sipariş ve kabul kaydı yok.')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(raw=RAW):
    import pandas as pd
    files = sorted(glob.glob(str(Path(raw) / 'part_*.csv')))
    df = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)
    df['amount'] = df['amount'].astype(float)
    return df


def _day(text):
    return str(text)[:10] if isinstance(text, str) and text else None


def convert(df):
    """Yield (chunk label, ledger, stats): one ledger per fiscal year; a year whose candidate pairs exceed the matcher's
    memory bound (``PairLimit``) is split into fiscal quarters (protocol amendment 1)."""
    from erp_audit.duplicates import PairLimit, candidate_pairs
    stats = Counter()
    for year, part in sorted(df.groupby('fiscal_year'), key=lambda kv: kv[0]):
        ledgers = list(_records(part, stats, str(year)))
        try:
            for _, ledger in ledgers:
                candidate_pairs(ledger)
        except PairLimit:
            stats['years_split_into_quarters'] += 1
            quarter = (part['fy_period'].astype(int) - 1) // 3 + 1
            ledgers = [x for q, sub in sorted(part.groupby(quarter)) for x in _records(sub, Counter(), f'{year}-Q{q}')]
        for label, ledger in ledgers:
            yield label, ledger, dict(stats)


def _records(part, stats, label):
    invoices, payments = [], []
    for (vendor, number, doc), g in part.groupby(['vendor_code', 'vendor_invoice_no', 'dis_doc_id'], dropna=False, sort=True):
        if not isinstance(number, str) or not number.strip():
            stats['skipped_no_number'] += 1
            continue
        total = round(float(g['amount'].sum()), 2)
        if total <= 0:
            stats['skipped_non_positive'] += 1
            continue
        cancelled = bool((g['check_status'] == 'Cancelled').all())
        pay_day = _day(g['disb_date'].iloc[0])
        inv_day = _day(g['vendor_invoice_date'].dropna().iloc[0]) if g['vendor_invoice_date'].notna().any() else pay_day
        iid = ingest_bpi._id(f'I:{vendor}:{doc}:{number}')
        invoices.append({'id': iid, 'buyer_id': 'FULTON', 'supplier_id': ingest_bpi._id(vendor), 'invoice_no': number.strip()[:60],
                         'date': min(inv_day, pay_day), 'amount': total, 'currency': 'USD', 'order_id': None,
                         'status': 'cancelled' if cancelled else 'issued'})
        payments.append({'id': ingest_bpi._id(f'P:{doc}:{vendor}:{number}'), 'invoice_id': iid, 'date': pay_day,
                         'amount': total, 'currency': 'USD', 'bank_reference': ingest_bpi._id(f'F:{doc}'),
                         'status': 'reversed' if cancelled else 'completed', 'kind': 'unknown'})
        stats['invoices'] += 1
    cap = min(MAX_ROWS['invoices'], MAX_ROWS['payments'])
    for k in range(0, len(invoices), cap):
        yield (label if k == 0 else f'{label}-{k // cap + 1}'), _ledger(invoices[k:k + cap], payments[k:k + cap])


def _ledger(invoices, payments):
    ctx = context('user_supplied')
    ctx.update(country='foreign', institution_type='public_entity', procurement_scope='unknown', budget_scope='unknown',
               acceptance_scope='unknown', scope_reference=SCOPE[:500], audit_date=max(p['date'] for p in payments))
    key = lambda r: (r['date'], r['id'])
    return {'context': ctx, 'receipts_complete': False, 'payments_complete': True, 'orders': [], 'receipts': [],
            'invoices': sorted(invoices, key=key), 'payments': sorted(payments, key=key)}


# -- injection (protocol: synth.TYPOS / TYPO_WEIGHTS, adapted to real numbers) ---------------------------------
def typo(number, rng):
    kind = rng.choices(TYPOS, weights=TYPO_WEIGHTS)[0]
    out = number
    if kind == 'case':
        out = number.lower()
    elif kind == 'strip_prefix':
        out = number[2:] if len(number) > 4 else number
    elif kind == 'strip_zeros':
        out = re.sub(r'(?<![0-9])0+(?=[0-9])', '', number)
    elif kind == 'transpose':
        spots = [i for i in range(max(0, len(number) - 6), len(number) - 1)
                 if number[i] != number[i + 1] and number[i].isdigit() and number[i + 1].isdigit()]
        if spots:
            i = rng.choice(spots)
            out = number[:i] + number[i + 1] + number[i] + number[i + 2:]
    elif kind == 'ocr':
        spots = [i for i, c in enumerate(number) if c in OCR]
        if spots:
            i = rng.choice(spots)
            out = number[:i] + OCR[number[i]] + number[i + 1:]
    elif kind == 'separator':
        cut = len(number) // 2
        out = number[:cut] + rng.choice(['-', ' ', '/']) + number[cut:] if len(number) > 1 else number
    elif kind == 'digit':
        spots = [i for i in range(max(0, len(number) - 3), len(number)) if number[i].isdigit()]
        if spots:
            i = rng.choice(spots)
            d = int(number[i])
            out = number[:i] + str((d + (1 if d < 9 and rng.random() < 0.5 else -1)) % 10) + number[i + 1:]
    if out == number:
        kind = 'exact'
    return out, kind


def inject(ledger, base_alerts, rng, n):
    out = copy.deepcopy(ledger)
    touched = {i for a in base_alerts for i in a['invoices']}
    pool = [i for i in out['invoices'] if i['status'] == 'issued' and float(i['amount']) > 0 and i['id'] not in touched]
    audit = out['context']['audit_date']
    pairs = []
    for k, x in enumerate(rng.sample(pool, min(n, len(pool)))):
        number, kind = typo(x['invoice_no'], rng)
        u = rng.random()
        delta = rng.randint(0, 7) if u < 0.7 else rng.randint(8, 20) if u < 0.9 else rng.randint(21, 40)
        if rng.random() < 0.1:
            delta = -rng.randint(1, 3)
        on = min((date.fromisoformat(x['date']) + timedelta(days=delta)).isoformat(), audit)
        amount, amount_kind, v = float(x['amount']), 'same', rng.random()
        if v < 0.12:
            amount, amount_kind = round(amount * rng.choice([1.20, 1.10, 1.01]), 2), 'vat'
        elif v < 0.25:
            amount, amount_kind = max(0.01, round(amount + rng.choice([-1, 1]) * rng.choice([0.01, 0.1, 1.0]), 2)), 'rounding'
        y = {**x, 'id': f'INJ{k:03d}:{x["id"]}'[:120], 'invoice_no': number, 'date': on, 'amount': amount}
        out['invoices'].append(y)
        if rng.random() < 0.55:
            pay = min((date.fromisoformat(on) + timedelta(days=rng.randint(5, 40))).isoformat(), audit)
            out['payments'].append({'id': f'PINJ{k:03d}', 'invoice_id': y['id'], 'date': max(pay, on), 'amount': amount,
                                    'currency': 'USD', 'bank_reference': f'INJ{k:03d}', 'status': 'completed', 'kind': 'unknown'})
        pairs.append({'first': x['id'], 'second': y['id'], 'typo': kind, 'amount_kind': amount_kind, 'day_gap': abs(delta)})
    for t in ('invoices', 'payments'):
        out[t].sort(key=lambda r: (r['date'], r['id']))
    out['labels'] = {'duplicate_pairs': pairs}
    return out, len(pool)


def run(seed=1001, per_ledger=60, only_year=None):
    df = load()
    matcher, corpus = Matcher(), SupplementedCorpus()
    rows, n = [], 0
    for year, ledger, stats in convert(df):
        if only_year and not str(year).startswith(str(only_year)):
            continue
        started = time.time()
        base = scan(ledger, matcher, corpus)
        injected, pool = inject(ledger, base['alerts'], random.Random(seed + n), per_ledger)
        parse_ledger(json.dumps({k: v for k, v in injected.items() if k != 'labels'}).encode())
        result = scan(injected, matcher, corpus)
        per = score(injected, result['alerts'])['duplicate_invoice']
        truth = {'|'.join(sorted((d['first'], d['second']))): d for d in injected['labels']['duplicate_pairs']}
        before, after = flagged_units(base['alerts'])['duplicate_invoice'], flagged_units(result['alerts'])['duplicate_invoice']
        exact_after = {a['unit'] for a in result['alerts'] if a['type'] == 'duplicate_invoice' and a['method'] == 'exact_number'}
        by_typo = defaultdict(lambda: [0, 0])
        for u, d in truth.items():
            by_typo[d['typo']][0 if u in after else 1] += 1
        rows.append({'fiscal_year': year, 'seed': seed + n, 'invoices': len(ledger['invoices']), 'pool': pool,
                     'injected': len(truth), 'tp': per['tp'], 'fn': per['fn'], 'natural_before': len(before),
                     'natural_after': len(after - set(truth)), 'new_false': len(after - set(truth) - before),
                     'exact_rule_tp': len(set(truth) & exact_after), 'by_typo': {k: v for k, v in sorted(by_typo.items())},
                     'missed': [{'unit': u, **truth[u]} for u in sorted(set(truth) - after)],
                     'other_types_after': dict(Counter(a['type'] for a in result['alerts'] if a['type'] != 'duplicate_invoice')),
                     'seconds': round(time.time() - started, 1)})
        print(json.dumps({k: rows[-1][k] for k in ('fiscal_year', 'invoices', 'injected', 'tp', 'fn', 'natural_before',
                                                   'new_false', 'exact_rule_tp', 'seconds')}), flush=True)
        n += 1
    tp, fn = sum(r['tp'] for r in rows), sum(r['fn'] for r in rows)
    nat, new = sum(r['natural_after'] for r in rows), sum(r['new_false'] for r in rows)
    ex = sum(r['exact_rule_tp'] for r in rows)
    typos = defaultdict(lambda: [0, 0])
    for r in rows:
        for k, (a, b) in r['by_typo'].items():
            typos[k][0] += a
            typos[k][1] += b
    total = {'injected': tp + fn, 'tp': tp, 'fn': fn, 'recall': round(tp / max(1, tp + fn), 4), 'recall_ci95': wilson(tp, tp + fn),
             'precision_injection': round(tp / max(1, tp + new), 4), 'precision_injection_ci95': wilson(tp, tp + new),
             'new_false_alerts': new, 'natural_alerts_unlabelled': nat,
             'precision_strict': round(tp / max(1, tp + nat), 4), 'precision_strict_ci95': wilson(tp, tp + nat),
             'exact_rule_recall': round(ex / max(1, tp + fn), 4),
             'by_typo': {k: {'found': a, 'missed': b} for k, (a, b) in sorted(typos.items())}}
    return {'version': 'fulton_duplicates_v1', 'protocol': 'protocol.md', 'protocol_sha256': sha(DOCS / 'protocol.md'),
            'code_sha256': {p: sha(ROOT / p) for p in CODE}, 'model_sha256': matcher.state.get('model_sha256'),
            'threshold': matcher.threshold, 'data_sha256': (RAW / 'SHA256SUMS').read_text(encoding='utf-8').split('\n'),
            'dataset': 'Fulton County (GA) Vendor Payments, data.fultoncountyga.gov mxhc-krcg, CC BY 4.0, mapping F1',
            'seed_first': seed, 'per_ledger': per_ledger, 'conversion': stats, 'total': total, 'ledgers': rows}


# -- natural alerts: sample and written review --------------------------------------------------------------
def review(alert, inv, pays, credits):
    x, y = (inv[i] for i in alert['invoices'])
    if x['status'] == 'cancelled' or y['status'] == 'cancelled':
        return 'iptal_yeniden_odeme'
    same_amount = abs(float(x['amount']) - float(y['amount'])) <= 0.01
    done = lambda i: any(p['status'] == 'completed' for p in pays[i['id']])
    if same_amount:
        last = max([p['date'] for i in (x, y) for p in pays[i['id']]] or [max(x['date'], y['date'])])
        if any(d > last and abs(a - float(x['amount'])) <= 0.01 for d, a in credits.get(x['supplier_id'], [])):
            return 'iade_ile_dogrulanan'
        if done(x) and done(y):
            return 'mukerrer_odeme_adayi'
        return 'belirsiz'
    if x['invoice_no'] == y['invoice_no']:
        return 'kismi_odeme'
    return 'farkli_belge'


def sample(seed=965, n=100):
    df = load()
    credits = defaultdict(list)
    for r in df[df.amount < 0].itertuples(index=False):
        credits[ingest_bpi._id(r.vendor_code)].append((_day(r.disb_date), -float(r.amount)))
    matcher, corpus = Matcher(), SupplementedCorpus()
    alerts = []
    for year, ledger, _ in convert(df):
        inv = {i['id']: i for i in ledger['invoices']}
        pays = defaultdict(list)
        for p in ledger['payments']:
            pays[p['invoice_id']].append(p)
        for a in scan(ledger, matcher, corpus)['alerts']:
            if a['type'] == 'duplicate_invoice':
                alerts.append({'fiscal_year': year, 'id': a['id'], 'method': a['method'], 'probability': a['probability'],
                               'records': [inv[i] for i in a['invoices']], 'category': review(a, inv, pays, credits)})
    chosen = random.Random(seed).sample(alerts, min(n, len(alerts)))
    by = Counter(a['category'] for a in chosen)
    false = sum(by[k] for k in ('iptal_yeniden_odeme', 'kismi_odeme', 'farkli_belge'))
    return {'version': 'fulton_duplicates_sample_v1', 'reviewer': 'Claude (yazılı ölçüt, protocol.md); insan denetçi değil',
            'population_alerts': len(alerts), 'population_by_method': dict(Counter(a['method'] for a in alerts)),
            'seed': seed, 'n': len(chosen), 'categories': dict(by),
            'by_method': {m: dict(Counter(a['category'] for a in chosen if a['method'] == m)) for m in sorted({a['method'] for a in chosen})},
            'false_alarm_share': round(false / max(1, len(chosen)), 4), 'false_alarm_ci95': wilson(false, len(chosen)),
            'sample': chosen}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=1001)
    ap.add_argument('--per-ledger', type=int, default=60)
    ap.add_argument('--only-year')
    ap.add_argument('--sample', type=int)
    ap.add_argument('--write', action='store_true')
    args = ap.parse_args()
    if args.sample is not None:
        report = sample(args.sample)
        print(json.dumps({k: v for k, v in report.items() if k != 'sample'}, ensure_ascii=False, indent=1))
        name = f'natural_sample_{args.sample}.json'
    else:
        report = run(args.seed, args.per_ledger, args.only_year)
        print(json.dumps(report['total'], ensure_ascii=False, indent=1))
        name = 'result_v1.json'
    if args.write:
        DOCS.mkdir(parents=True, exist_ok=True)
        (DOCS / name).write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + '\n', encoding='utf-8')
