"""BPI Challenge 2019 (real SAP purchase-to-pay log, 4TU, CC BY 4.0) to ``erp_audit`` ledgers. Unlabelled.

Input is the normalised log that ``python bpi2019.py`` already writes (``data/bpi2019/normalized/cases.parquet`` and
``events.parquet``, publisher MD5 checked). The log has no labels, so nothing here measures precision: the run
reports alert rates, example alerts and whether the scan completes on real data.

Mapping (assumptions are written into every ledger under ``context.scope_reference`` and in the report):

* **Order** = one purchase-order *item* (a BPI case). Buyer = ``Company``, supplier = ``Vendor``, date = first
  "Create Purchase Order Item" (else the first event), amount = cumulative net worth (EUR) at that event,
  need = the purchase document (items of one PO share it). "Delete Purchase Order Item" marks it cancelled.
  The procurement method is unknown, so no 22/d rule can apply.
* **Invoice** = each "Record Invoice Receipt" event; amount = cumulative net worth at that event. BPI has no
  invoice numbers, so ``invoice_no`` is empty and the near-duplicate matcher (which needs a number) cannot run.
  "Cancel Invoice Receipt" cancels the latest open invoice of the item.
* **Receipt** = each "Record Goods Receipt" / "Record Service Entry Sheet" (accepted). "Cancel Goods Receipt"
  removes the latest receipt of the item. Items without the Goods Receipt flag get no receipt requirement,
  so they are left out of the payment-before-acceptance check by not exporting their payments as settlements.
* **Payment** = each "Clear Invoice"; it settles the latest uncleared invoice of the item with that invoice's
  amount (BPI records no paid amount). A second clearing of an already cleared invoice becomes a second payment.

Context: ``country: foreign`` (the source is a Dutch multinational). Findings are still engine-confirmed, but no
Turkish law packet is built and no model is called.

    python -m erp_audit.ingest_bpi [--data data/bpi2019/normalized] [--company ...] [--start 2018-01-01] [--end 2018-12-31]
                                   [--max-invoices 60000] [--write]
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/bpi2019/normalized'
OUT = ROOT / 'docs/benchmarks/erp_audit_v1/bpi2019_unlabelled.json'
CREATE = 'Create Purchase Order Item'
DELETE = 'Delete Purchase Order Item'
INVOICE = 'Record Invoice Receipt'
CANCEL_INVOICE = 'Cancel Invoice Receipt'
RECEIPTS = ('Record Goods Receipt', 'Record Service Entry Sheet')
CANCEL_RECEIPT = 'Cancel Goods Receipt'
REACTIVATE = 'Reactivate Purchase Order Item'
VENDOR_INVOICE = 'Vendor creates invoice'
CLEAR = 'Clear Invoice'
CHANGE_PRICE = 'Change Price'
# Documents SAP also clears against an invoice; with ``netting`` a repeat clearing is matched to them first.
OFFSETS = ('Cancel Invoice Receipt', 'Vendor creates debit memo', 'Record Subsequent Invoice', 'Cancel Subsequent Invoice')
ASSUMPTIONS = ('BPI 2019 (4TU, CC BY 4.0) gerçek SAP satın alma logu; etiket yok. Sipariş = sipariş kalemi; fatura = '
               '"Record Invoice Receipt"; kabul = mal/hizmet girişi; ödeme = "Clear Invoice", fatura tutarıyla. '
               'Fatura numarası ve ödeme tutarı kaynakta yok.')


def _id(text):
    """Identifier-safe form of a BPI key (keeps letters, digits, '-', '_', '.', ':')."""
    out = ''.join(c if c.isalnum() or c in '-_.:' else '_' for c in str(text))
    return out[:120] or 'UNKNOWN'


def _money(value):
    try:
        v = round(float(value), 2)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def _user_actor(row):
    raw = getattr(row, 'user', None)
    if raw is None:
        return 'NONE', 'system'
    try:
        is_na = bool(raw != raw)
    except TypeError:
        is_na = True
    if is_na:
        return 'NONE', 'system'
    text = str(raw).strip()
    if not text or text == 'NONE' or text.startswith('batch'):
        return (text or 'NONE')[:120], 'system'
    return text[:120], 'person'


def convert(cases, events, *, max_invoices=60000, mapping=1, trail=False):
    """Yield ledgers (dicts) of at most ``max_invoices`` invoices each, in purchase-document order.

    ``cases`` and ``events`` are pandas frames in the ``procurement.ingest.normalize`` schema.
    ``mapping`` 2 (netting): a clearing with no open invoice is an SAP offset, not a payment, while the item has
    unmatched cancellations, debit memos or subsequent invoices (``OFFSETS``); v1 (default) counts it as a payment.
    ``mapping`` 3 adds: "Reactivate Purchase Order Item" makes the order active again, and such a clearing pays a
    vendor invoice ("Vendor creates invoice") whose receipt the log lacks, while there are more vendor invoices than
    invoice records. Cost: a vendor invoice sent and paid twice is then read as two invoices (no numbers or paid
    amounts in BPI to tell them apart); ``unrecorded_invoice_clearings`` counts these.
    """
    from .synth import context
    info = cases.set_index('case_id').to_dict('index')
    events = events.sort_values(['case_id', 'source_order'])
    stats = Counter()
    chunk, by_doc = _empty(trail), defaultdict(list)
    for case_id, group in events.groupby('case_id', sort=False):
        by_doc[info.get(case_id, {}).get('purchase_document', case_id)].append((case_id, group))
    for doc in sorted(by_doc):
        part = _empty(trail)
        for case_id, group in by_doc[doc]:
            _case(part, case_id, info.get(case_id, {}), group, stats, mapping, trail=trail)
        if any(chunk[t] and len(chunk[t]) + len(part[t]) > cap for t, cap in _caps(max_invoices, trail).items()):
            yield _finish(chunk, context), dict(stats)
            chunk = _empty(trail)
        for t in part:
            chunk[t] += part[t]
    if chunk['orders'] or chunk['invoices']:
        yield _finish(chunk, context), dict(stats)


def _caps(max_invoices, trail=False):
    """Row caps per table: the upload limits, with the invoice cap lowered to ``max_invoices``."""
    from .service import MAX_ROWS
    caps = {**MAX_ROWS, 'invoices': min(max_invoices, MAX_ROWS['invoices'])}
    if trail:
        from .trail import MAX_ROWS as MAX_TRAIL
        caps['trail'] = MAX_TRAIL
    return caps


def _empty(trail=False):
    out = {'orders': [], 'invoices': [], 'receipts': [], 'payments': []}
    if trail:
        out['trail'] = []
    return out


def _finish(chunk, context):
    tables = ('orders', 'invoices', 'receipts', 'payments')
    all_tables = (*tables, 'trail') if 'trail' in chunk else tables
    dates = [r['date'] for t in all_tables for r in chunk[t]]
    ctx = context('user_supplied')
    ctx.update(country='foreign', institution_type='private_company', procurement_scope='unknown',
               budget_scope='unknown', acceptance_scope='unknown', scope_reference=ASSUMPTIONS[:500],
               acceptance_scope_reference='BPI: mal girişi gerektiren kalemlerde kabul kaydı aranır.',
               audit_date=max(dates))
    key = lambda r: (r['date'], r['id'])
    out = {'context': ctx, 'receipts_complete': True, 'payments_complete': True,
           **{t: sorted(chunk[t], key=key) for t in tables}}
    if 'trail' in chunk:
        out['trail'] = sorted(chunk['trail'], key=key)
    return out


def _case(part, case_id, case, group, stats, mapping=1, trail=False):
    cid = _id(case_id)
    rows = list(group.itertuples(index=False))
    create_idx, create = next(((n, r) for n, r in enumerate(rows) if r.activity == CREATE), (None, rows[0]))
    amount = _money(create.cumulative_net)
    buyer, supplier = _id(case.get('company', 'UNKNOWN')), _id(case.get('vendor', 'UNKNOWN'))
    if amount is None:
        stats['skipped_items_no_amount'] += 1
        return
    order = {'id': f'O:{cid}', 'buyer_id': buyer, 'supplier_id': supplier, 'date': _day(create.timestamp),
             'amount': amount, 'currency': 'EUR', 'need_id': _id(case.get('purchase_document', cid)),
             'method': 'unknown', 'status': 'active'}
    part['orders'].append(order)
    stats['orders'] += 1
    trail_rows = [] if trail else None
    dropped_receipts = set() if trail else None
    if trail and create_idx is not None:
        u, actor = _user_actor(create)
        trail_rows.append({'id': f'T:{cid}:{create_idx}', 'table': 'orders', 'record_id': order['id'],
                           'action': 'created', 'user': u, 'actor': actor, 'date': _day(create.timestamp)})
    gr_required = bool(case.get('goods_receipt_required', True))
    invoices, receipts, cleared, offsets, vendor_days = [], [], set(), 0, []
    for n, r in enumerate(rows):
        day = _day(r.timestamp)
        if r.activity in OFFSETS:
            offsets += 1
        if r.activity == VENDOR_INVOICE:
            vendor_days.append(day)
        if r.activity == DELETE:
            order['status'] = 'cancelled'
        elif r.activity == REACTIVATE and mapping >= 3:
            order['status'] = 'active'
        elif r.activity == INVOICE:
            value = _money(r.cumulative_net) or amount
            inv = {'id': f'I:{cid}:{n}', 'buyer_id': buyer, 'supplier_id': supplier, 'date': day, 'amount': value,
                   'currency': 'EUR', 'order_id': order['id'], 'status': 'issued'}
            invoices.append(inv)
            if trail:
                u, actor = _user_actor(r)
                trail_rows.append({'id': f'T:{cid}:{n}', 'table': 'invoices', 'record_id': inv['id'],
                                   'action': 'created', 'user': u, 'actor': actor, 'date': day})
        elif r.activity == CANCEL_INVOICE:
            live = [i for i in invoices if i['status'] == 'issued' and i['id'] not in cleared]
            if live:
                live[-1]['status'] = 'cancelled'
                stats['cancelled_invoices'] += 1
        elif r.activity in RECEIPTS:
            rec = {'id': f'R:{cid}:{n}', 'order_id': order['id'], 'date': day, 'accepted': True}
            receipts.append(rec)
            if trail:
                u, actor = _user_actor(r)
                trail_rows.append({'id': f'T:{cid}:{n}', 'table': 'receipts', 'record_id': rec['id'],
                                   'action': 'created', 'user': u, 'actor': actor, 'date': day})
        elif r.activity == CANCEL_RECEIPT and receipts:
            dropped = receipts.pop()
            if trail:
                dropped_receipts.add(dropped['id'])
            stats['cancelled_receipts'] += 1
        elif r.activity == CHANGE_PRICE and trail:
            u, actor = _user_actor(r)
            trail_rows.append({'id': f'T:{cid}:{n}', 'table': 'orders', 'record_id': order['id'],
                               'action': 'price_changed', 'user': u, 'actor': actor, 'date': day})
        elif r.activity == CLEAR:
            issued = [i for i in invoices if i['status'] == 'issued']
            target = next((i for i in reversed(issued) if i['id'] not in cleared), issued[-1] if issued else None)
            if mapping >= 2 and target and target['id'] in cleared and offsets:
                offsets -= 1
                stats['netting_clearings'] += 1
                continue
            if (mapping >= 3 and not offsets and (not target or target['id'] in cleared)
                    and len(vendor_days) > len(invoices)):
                target = {'id': f'I:{cid}:{n}:u', 'buyer_id': buyer, 'supplier_id': supplier,
                          'date': min(vendor_days[len(invoices)], day), 'amount': amount, 'currency': 'EUR',
                          'order_id': order['id'], 'status': 'issued'}
                invoices.append(target)
                stats['unrecorded_invoice_clearings'] += 1
            if not target:
                stats['clearings_without_invoice'] += 1
                continue
            if target['id'] in cleared:
                stats['repeat_clearings'] += 1
            cleared.add(target['id'])
            pay = {'id': f'P:{cid}:{n}', 'invoice_id': target['id'], 'date': day,
                   'amount': target['amount'], 'currency': 'EUR', 'bank_reference': f'BPI:{cid}:{n}',
                   'status': 'completed', 'kind': 'settlement' if gr_required else 'unknown'}
            part['payments'].append(pay)
            if trail:
                u, actor = _user_actor(r)
                trail_rows.append({'id': f'T:{cid}:{n}', 'table': 'payments', 'record_id': pay['id'],
                                   'action': 'created', 'user': u, 'actor': actor, 'date': day})
    part['invoices'] += invoices
    part['receipts'] += receipts
    if trail:
        part['trail'] += [t for t in trail_rows
                          if not (t['table'] == 'receipts' and t['record_id'] in dropped_receipts)]
    stats['invoices'] += len(invoices)


def _day(ts):
    return (ts.date() if hasattr(ts, 'date') else date.fromisoformat(str(ts)[:10])).isoformat()


def load(data=DATA, company=None, start=None, end=None):
    import pandas as pd
    cases = pd.read_parquet(Path(data) / 'cases.parquet')
    events = pd.read_parquet(Path(data) / 'events.parquet')
    if company:
        cases = cases[cases.company == company]
        events = events[events.case_id.isin(set(cases.case_id))]
    if start or end:
        first = events.groupby('case_id').timestamp.min()
        keep = first[(first >= pd.Timestamp(start or '1900-01-01', tz='UTC')) &
                     (first <= pd.Timestamp(end or '2100-01-01', tz='UTC') + pd.Timedelta(days=1))].index
        cases, events = cases[cases.case_id.isin(keep)], events[events.case_id.isin(set(keep))]
    return cases, events


def run(cases, events, *, max_invoices=60000, examples=3, max_ledgers=None, mapping=1, trail=False):
    """Scan each ledger chunk; unlabelled report with alert rates and examples."""
    from .detect import TYPES, Matcher, scan
    from .legal_supplement import SupplementedCorpus
    from .service import parse_ledger
    matcher, corpus = Matcher(), SupplementedCorpus()
    rows, stats = [], {}
    for n, (ledger, stats) in enumerate(convert(cases, events, max_invoices=max_invoices, mapping=mapping, trail=trail)):
        if max_ledgers is not None and n >= max_ledgers:
            break
        parse_ledger(json.dumps(ledger).encode())  # the same validation an upload gets
        started = time.time()
        result = scan(ledger, matcher, corpus)
        by = Counter(a['type'] for a in result['alerts'])
        rows.append({'ledger': n + 1, **{t: len(ledger[t]) for t in ('orders', 'invoices', 'receipts', 'payments')},
                     'seconds': round(time.time() - started, 2), 'candidates': result['candidates'],
                     'alerts': len(result['alerts']), 'by_type': {k: by.get(k, 0) for k in TYPES},
                     'alerts_per_1000_invoices': round(1000 * len(result['alerts']) / max(1, len(ledger['invoices'])), 2),
                     'legal_ready_alerts': sum(bool(a['engine'].get('legal_ready')) for a in result['alerts']),
                     'examples': [{k: a[k] for k in ('id', 'type', 'date', 'supplier_id', 'risk_amount', 'currency',
                                                     'invoices', 'orders', 'payment')}
                                  for t in TYPES for a in [x for x in result['alerts'] if x['type'] == t][:examples]]})
    return {'version': f'erp_audit_bpi_v{mapping}', 'mapping': mapping, 'dataset': 'BPI Challenge 2019 (4TU.ResearchData, CC BY 4.0)',
            'labelled': False, 'precision_claim': False, 'assumptions': ASSUMPTIONS, 'conversion': stats,
            'note': 'Etiket yok: isabet/yakalama ölçülmez. Fatura numarası olmadığı için mükerrer eşleştirici çalışmaz; '
                    'kural adayları motorla teyit edilir; yabancı veri olduğundan Türk mevzuatı paketi kurulmaz.',
            'ledgers': rows}


def control_report(cases, events, *, max_invoices=60000, examples=5):
    """Scan BPI chunks with audit trail (mapping 3) for internal-control review signals (unlabelled)."""
    from . import signals_control
    from .service import parse_ledger
    totals = {t: 0 for t in signals_control.TYPES}
    picked = {t: [] for t in signals_control.TYPES}
    persons = set()
    rows = []
    for n, (ledger, _) in enumerate(convert(cases, events, max_invoices=max_invoices, mapping=3, trail=True)):
        parsed = parse_ledger(json.dumps(ledger).encode())
        for tr in parsed.get('trail', ()):
            if tr['actor'] == 'person':
                persons.add(tr['user'])
        started = time.time()
        result = signals_control.scan(parsed)
        seconds = round(time.time() - started, 2)
        for t, count in result['by_type'].items():
            totals[t] += count
        for s in result['signals']:
            bucket = picked[s['type']]
            if len(bucket) < examples:
                d = s['detail']
                if s['type'] == 'sod_order_receipt':
                    ex = {'unit': s['unit'], 'user': d['user'], 'order_created': d['order_created'],
                          'date': s['date'], 'receipt_ids': d['receipt_ids']}
                elif s['type'] == 'sod_invoice_payment':
                    ex = {'unit': s['unit'], 'user': d['user'], 'invoice_recorded': d['invoice_recorded'],
                          'date': s['date']}
                else:
                    ex = {'unit': s['unit'], 'user': d['changed_by'], 'change_date': d['change_date'],
                          'first_receipt': d['first_receipt'], 'first_invoice': d['first_invoice'],
                          'same_user_as_receipt': d['same_user_as_receipt']}
                bucket.append(ex)
        rows.append({'ledger': n + 1,
                     **{t: len(parsed[t]) for t in ('orders', 'invoices', 'receipts', 'payments', 'trail')},
                     'seconds': seconds, 'by_type': result['by_type']})
    return {'version': signals_control.VERSION, 'ledgers': rows, 'by_type': totals,
            'persons': len(persons), 'examples': picked}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', default=str(DATA))
    parser.add_argument('--company')
    parser.add_argument('--start')
    parser.add_argument('--end')
    parser.add_argument('--max-invoices', type=int, default=60000)
    parser.add_argument('--max-ledgers', type=int)
    parser.add_argument('--mapping', type=int, choices=(1, 2, 3), default=1, help='2: SAP offsets; 3: + reactivation, unrecorded vendor invoices')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = run(*load(args.data, args.company, args.start, args.end), max_invoices=args.max_invoices,
                 max_ledgers=args.max_ledgers, mapping=args.mapping)
    print(json.dumps({k: v for k, v in report.items() if k != 'ledgers'}, ensure_ascii=False, indent=1))
    for row in report['ledgers']:
        print(json.dumps({k: v for k, v in row.items() if k != 'examples'}, ensure_ascii=False))
    if args.write:
        (OUT.with_name(f'bpi2019_unlabelled_v{args.mapping}.json') if args.mapping > 1 else OUT).write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
