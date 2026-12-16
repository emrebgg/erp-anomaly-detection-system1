"""Inject the three review-signal anomalies into a generated hospital-year (``synth.generate`` stays frozen).

Per ledger, from records that carry no existing label, deterministic in the seed:

* ``invoice_before_order``: an issued invoice of an order dated 15 Feb 2025 or later is back-dated 1-30 days before
  its order.
* ``payment_without_order``: a paid invoice loses its order link (``order_id`` removed); every completed payment on
  it is a labelled unit.
* ``shared_bank_reference``: a completed payment takes the bank reference of another payment of the same buyer on a
  different invoice; the shared reference is the unit.

Labels go to ``signal_labels``; ``labels`` (the frozen alert labels) is not touched. The look-alike normals of the
base generator stay as they are, e.g. annual service invoices dated 1 January for framework orders registered on
2 January: the rules are not tuned to skip them, so they count as false positives.
"""
from copy import deepcopy
from datetime import date, timedelta
import random

from .synth import generate

PER_TYPE = 8
SALT = 7919


def _labelled(ledger):
    old = ledger['labels']
    ids = {x for d in old['duplicate_pairs'] for x in (d['first'], d['second'])}
    ids |= {r['invoice'] for r in old['overpayment_invoices']} | {r['payment'] for r in old['early_payments']}
    ids |= {o for r in old['split_orders'] for o in r['orders']} | {r['order'] for r in old['limit_orders']}
    return ids


def inject(ledger, seed, per_type=PER_TYPE):
    ledger = deepcopy(ledger)
    rng = random.Random(seed * SALT)
    taken = _labelled(ledger)
    orders = {o['id']: o for o in ledger['orders']}
    pays = {}
    for p in ledger['payments']:
        pays.setdefault(p['invoice_id'], []).append(p)
    labels = {'invoice_before_order': [], 'payment_without_order': [], 'shared_bank_reference': []}

    def free(inv):
        return (inv['id'] not in taken and inv.get('order_id') not in taken and inv.get('status', 'issued') == 'issued'
                and inv.get('order_id') in orders and all(p['id'] not in taken for p in pays.get(inv['id'], [])))

    pool = [i for i in ledger['invoices'] if free(i) and orders[i['order_id']]['date'] >= '2025-02-15']
    for inv in rng.sample(pool, per_type):
        order_day = date.fromisoformat(orders[inv['order_id']]['date'])
        inv['date'] = (order_day - timedelta(days=rng.randint(1, 30))).isoformat()
        labels['invoice_before_order'].append({'unit': inv['id'], 'order': inv['order_id']})
        taken |= {inv['id'], inv['order_id']}

    paid = [i for i in ledger['invoices'] if free(i) and any(p['status'] == 'completed' for p in pays.get(i['id'], []))]
    for inv in rng.sample(paid, per_type):
        labels['payment_without_order'] += [{'unit': p['id'], 'invoice': inv['id']} for p in pays[inv['id']]
                                            if p['status'] == 'completed']
        taken |= {inv['id'], inv['order_id'], *(p['id'] for p in pays[inv['id']])}
        del inv['order_id']

    invoices = {i['id']: i for i in ledger['invoices']}
    completed = [p for p in ledger['payments'] if p['status'] == 'completed' and p.get('bank_reference')
                 and p['id'] not in taken and p['invoice_id'] not in taken]
    for _ in range(per_type):
        a, b = rng.sample(completed, 2)
        while invoices[a['invoice_id']]['buyer_id'] != invoices[b['invoice_id']]['buyer_id'] or a['invoice_id'] == b['invoice_id']:
            a, b = rng.sample(completed, 2)
        b['bank_reference'] = a['bank_reference']
        labels['shared_bank_reference'].append({'unit': a['bank_reference'], 'payments': [a['id'], b['id']]})
        taken |= {a['id'], b['id'], a['invoice_id'], b['invoice_id']}
        completed = [p for p in completed if p['id'] not in taken and p['invoice_id'] not in taken]
    ledger['signal_labels'] = labels
    return ledger


def generate_with_signals(seed, per_type=PER_TYPE):
    return inject(generate(seed), seed, per_type)
