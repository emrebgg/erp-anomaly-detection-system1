"""Attach a synthetic ERP audit trail with labelled internal-control positives and decoys.

Deterministic in ``seed`` (own RNG ``random.Random(f'{seed}-control')``). By default every order chain gets
four distinct person users from ``u01``..``u08`` (order creator, receipt recorder, invoice recorder, payer).
Then 12 positives and 12 non-firing decoys are injected per control-signal type, with positive units recorded
in ``ledger['control_labels']``.
"""
from collections import defaultdict
from copy import deepcopy
from datetime import date, timedelta
import random

PERSONS = tuple(f'u{i:02d}' for i in range(1, 9))
SYSTEM = 'batch01'
PER_TYPE = 12


def _taken(ledger):
    old = ledger.get('labels') or {}
    ids = {x for d in old.get('duplicate_pairs', []) for x in (d['first'], d['second'])}
    ids |= {r['invoice'] for r in old.get('overpayment_invoices', [])}
    ids |= {r['payment'] for r in old.get('early_payments', [])}
    ids |= {o for r in old.get('split_orders', []) for o in r['orders']}
    ids |= {r['order'] for r in old.get('limit_orders', [])}
    ids |= {r['order'] for r in old.get('missing_documents', [])}
    ids |= {r['order'] for r in old.get('research_before_approval', [])}
    return ids


def add_trail(ledger, seed):
    """Return a copy of ``ledger`` with ``trail`` and ``control_labels`` attached."""
    ledger = deepcopy(ledger)
    rng = random.Random(f'{seed}-control')
    audit_date = date.fromisoformat(ledger['context']['audit_date'])
    orders = {o['id']: o for o in ledger['orders']}
    invoices = {i['id']: i for i in ledger['invoices']}
    receipts_by_order = defaultdict(list)
    for rec in ledger['receipts']:
        receipts_by_order[rec['order_id']].append(rec)
    invoices_by_order = defaultdict(list)
    for inv in ledger['invoices']:
        if inv.get('order_id') in orders:
            invoices_by_order[inv['order_id']].append(inv)
    payments_by_invoice = defaultdict(list)
    for pay in ledger['payments']:
        payments_by_invoice[pay['invoice_id']].append(pay)

    # Default separation of duties: four distinct persons per order chain.
    roles = {}
    for o in ledger['orders']:
        roles[o['id']] = rng.sample(PERSONS, 4)

    trail = []
    seq = 0

    def next_id():
        nonlocal seq
        seq += 1
        return f'TC-{seq:06d}'

    def add_row(table, record_id, action, user, actor, on):
        row = {'id': next_id(), 'table': table, 'record_id': record_id,
               'action': action, 'user': user, 'actor': actor, 'date': on}
        trail.append(row)
        return row

    order_row = {}
    for o in ledger['orders']:
        u_o = roles[o['id']][0]
        order_row[o['id']] = add_row('orders', o['id'], 'created', u_o, 'person', o['date'])

    receipt_row = {}
    for rec in ledger['receipts']:
        oid = rec['order_id']
        u_r = roles[oid][1] if oid in roles else rng.choice(PERSONS)
        receipt_row[rec['id']] = add_row('receipts', rec['id'], 'created', u_r, 'person', rec['date'])

    invoice_row = {}
    orphan_payer = {}
    for inv in ledger['invoices']:
        oid = inv.get('order_id')
        if oid in roles:
            u_i = roles[oid][2]
        else:
            u_i, u_p = rng.sample(PERSONS, 2)
            orphan_payer[inv['id']] = u_p
        invoice_row[inv['id']] = add_row('invoices', inv['id'], 'created', u_i, 'person', inv['date'])

    payment_row = {}
    for pay in ledger['payments']:
        inv = invoices.get(pay['invoice_id'])
        oid = inv.get('order_id') if inv else None
        if oid in roles:
            u_p = roles[oid][3]
        elif pay['invoice_id'] in orphan_payer:
            u_p = orphan_payer[pay['invoice_id']]
        else:
            u_p = rng.choice(PERSONS)
        payment_row[pay['id']] = add_row('payments', pay['id'], 'created', u_p, 'person', pay['date'])

    taken = _taken(ledger)
    used_orders = set()
    used_payments = set()
    labels = {'sod_order_receipt': [], 'sod_invoice_payment': [], 'price_change_after_receipt': []}

    def order_free(o):
        if o['id'] in used_orders or o['id'] in taken or o.get('status', 'active') != 'active':
            return False
        invs = invoices_by_order.get(o['id'], ())
        if any(i['id'] in taken for i in invs):
            return False
        if any(p['id'] in taken for i in invs for p in payments_by_invoice.get(i['id'], ())):
            return False
        return True

    def first_accepted(oid):
        dates = [r['date'] for r in receipts_by_order.get(oid, ()) if r.get('accepted')]
        return min(dates) if dates else None

    def first_issued(oid):
        dates = [i['date'] for i in invoices_by_order.get(oid, ()) if i.get('status', 'issued') == 'issued']
        return min(dates) if dates else None

    # 1) sod_order_receipt: 12 positives + 12 decoys (6 system actor, 6 cancelled order).
    sod_or_pool = [o for o in ledger['orders'] if order_free(o)
                   and any(r.get('accepted') for r in receipts_by_order.get(o['id'], ()))]
    rng.shuffle(sod_or_pool)
    for k, o in enumerate(sod_or_pool[:PER_TYPE * 2]):
        accepted = [r for r in receipts_by_order[o['id']] if r.get('accepted')]
        rec = rng.choice(accepted)
        u_o = order_row[o['id']]['user']
        used_orders.add(o['id'])
        if k < PER_TYPE:
            receipt_row[rec['id']]['user'] = u_o
            labels['sod_order_receipt'].append({'unit': o['id']})
        elif k < PER_TYPE + PER_TYPE // 2:
            receipt_row[rec['id']]['user'] = u_o
            receipt_row[rec['id']]['actor'] = 'system'
        else:
            o['status'] = 'cancelled'
            receipt_row[rec['id']]['user'] = u_o

    # 2) sod_invoice_payment: 12 positives + 12 decoys (6 system actor, 6 cancelled invoice).
    sod_ip_pool = []
    for pay in ledger['payments']:
        inv = invoices.get(pay['invoice_id'])
        if (pay.get('status') != 'completed' or not inv or inv.get('status', 'issued') != 'issued'
                or pay['id'] in used_payments or pay['id'] in taken or inv['id'] in taken):
            continue
        oid = inv.get('order_id')
        if oid in used_orders or oid in taken:
            continue
        if oid in orders and orders[oid].get('status', 'active') != 'active':
            continue
        sod_ip_pool.append(pay)
    rng.shuffle(sod_ip_pool)
    picked_ip = []
    seen_inv = set()
    for pay in sod_ip_pool:
        if pay['invoice_id'] in seen_inv:
            continue
        seen_inv.add(pay['invoice_id'])
        oid = invoices[pay['invoice_id']].get('order_id')
        if oid in used_orders:
            continue
        picked_ip.append(pay)
        if oid:
            used_orders.add(oid)
        used_payments.add(pay['id'])
        if len(picked_ip) == PER_TYPE * 2:
            break
    for k, pay in enumerate(picked_ip):
        inv = invoices[pay['invoice_id']]
        u_i = invoice_row[inv['id']]['user']
        if k < PER_TYPE:
            payment_row[pay['id']]['user'] = u_i
            labels['sod_invoice_payment'].append({'unit': pay['id']})
        elif k < PER_TYPE + PER_TYPE // 2:
            payment_row[pay['id']]['user'] = u_i
            payment_row[pay['id']]['actor'] = 'system'
        else:
            inv['status'] = 'cancelled'
            payment_row[pay['id']]['user'] = u_i

    # 3) price_change_after_receipt: 12 positives + 12 decoys (4 before receipt/invoice, 4 system, 4 cancelled).
    pc_pool = []
    for o in ledger['orders']:
        if not order_free(o):
            continue
        fr = first_accepted(o['id'])
        fi = first_issued(o['id'])
        if not fr or date.fromisoformat(fr) >= audit_date:
            continue
        bound = min(d for d in (fr, fi) if d is not None)
        if bound > '2025-01-10':
            pc_pool.append((o, fr, bound))
    rng.shuffle(pc_pool)
    for k, (o, fr, bound) in enumerate(pc_pool[:PER_TYPE * 2]):
        used_orders.add(o['id'])
        fr_date = date.fromisoformat(fr)
        bound_date = date.fromisoformat(bound)
        if k < PER_TYPE:
            after = min(fr_date + timedelta(days=rng.randint(1, 30)), audit_date)
            add_row('orders', o['id'], 'price_changed', rng.choice(PERSONS), 'person', after.isoformat())
            labels['price_change_after_receipt'].append({'unit': o['id']})
        elif k < PER_TYPE + 4:
            before = bound_date - timedelta(days=rng.randint(1, 10))
            add_row('orders', o['id'], 'price_changed', rng.choice(PERSONS), 'person', before.isoformat())
        elif k < PER_TYPE + 8:
            after = min(fr_date + timedelta(days=rng.randint(1, 30)), audit_date)
            add_row('orders', o['id'], 'price_changed', SYSTEM, 'system', after.isoformat())
        else:
            o['status'] = 'cancelled'
            after = min(fr_date + timedelta(days=rng.randint(1, 30)), audit_date)
            add_row('orders', o['id'], 'price_changed', rng.choice(PERSONS), 'person', after.isoformat())

    ledger['trail'] = trail
    ledger['control_labels'] = labels
    return ledger
