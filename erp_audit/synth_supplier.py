"""Inject supplier-level anomalies into a generated hospital-year (``synth.generate`` stays frozen).

Deterministic in the seed; only records with no existing label are touched. Positives go to ``signal_labels``;
look-alike normals are injected next to them and are *not* labelled, so a signal on them is a false positive.

``near_limit_cluster``: a supplier gets 3 active 22/d orders raised to 90-99.5 % of the dated limit within 60 days.
  Look-alikes: a supplier with one such order; a supplier with two such orders 120-200 days apart; orders raised to
  80-89 %. Raised orders get a fresh need id, so no split-purchase window changes.
``supplier_concentration``: one supplier is given the buyer's other 22/d orders (and their invoices) until it holds
  >= 14 % of 22/d spend. Look-alike: another supplier raised to about 6 %. A moved order whose invoice would become a
  same-supplier look-alike of the target's invoices (a duplicate-matcher candidate pair) is given back, so the
  injection does not plant false duplicate alerts.
``ghost_supplier``: a new supplier with 3 order-invoice-payment chains (cloned from real chains with new ids,
  numbers and bank references, method ``open``, own need ids) and no receipt. Look-alikes: a new supplier with the
  same chains *and* accepted receipts; a new supplier with one unreceipted paid chain. Unreceipted settlement
  payments are genuine early payments, so they are also added to the frozen ``labels.early_payments``.
"""
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
import random

from .duplicates import candidate_pairs
from .synth import generate
from .synth_signals import _labelled

SALT = 130363
NEAR, GHOSTS = 4, 4


def _money(value):
    return str(Decimal(value).quantize(Decimal('0.01')))


def inject(ledger, seed, corpus=None):
    from .legal_supplement import SupplementedCorpus
    corpus = corpus or SupplementedCorpus()
    ledger = deepcopy(ledger)
    rng = random.Random(seed * SALT)
    taken = set(_labelled(ledger))
    labels = {'near_limit_cluster': [], 'supplier_concentration': [], 'ghost_supplier': []}
    invoices_of = {}
    for inv in ledger['invoices']:
        invoices_of.setdefault(inv.get('order_id'), []).append(inv)
    pays_of = {}
    for p in ledger['payments']:
        pays_of.setdefault(p['invoice_id'], []).append(p)
    buyer = ledger['orders'][0]['buyer_id']

    def limit(order, day=None):
        found = corpus.limit(date.fromisoformat(day or order['date']), order.get('limit_location', 'unknown'))
        return Decimal(found['amount']) if found.get('status') == 'verified' else None

    def free22(o):
        return (o['id'] not in taken and o.get('status', 'active') == 'active' and o.get('method') == 'direct_22d'
                and all(i['id'] not in taken for i in invoices_of.get(o['id'], [])))

    by_supplier = {}
    for o in ledger['orders']:
        if free22(o) and o['date'] >= '2025-02-01' and limit(o):
            by_supplier.setdefault(o['supplier_id'], []).append(o)
    suppliers = sorted(s for s, rows in by_supplier.items() if len(rows) >= 3)
    rng.shuffle(suppliers)

    def raise_to(order, low, high):
        cap = limit(order)
        order['amount'] = _money(cap * Decimal(str(rng.uniform(low, high))))
        order['need_id'] = f"{order.get('need_id') or 'IHT'}-Y{order['id'][-4:]}"
        taken.add(order['id'])

    def spaced(rows, min_gap, max_gap, n):
        rows = sorted(rows, key=lambda o: o['date'])
        for start in rows:
            pick = [start]
            for o in rows:
                gap = (date.fromisoformat(o['date']) - date.fromisoformat(pick[-1]['date'])).days
                if min_gap <= gap <= max_gap:
                    pick.append(o)
                if len(pick) == n:
                    return pick
        return None

    used = []
    for kind in ('positive', 'single', 'apart', 'low'):
        made = 0
        for s in suppliers:
            if made == NEAR or s in used:
                continue
            rows = [o for o in by_supplier[s] if o['id'] not in taken]
            if kind == 'positive':
                pick = spaced(rows, 5, 25, 3)
            elif kind == 'apart':
                pick = spaced(rows, 120, 200, 2)
            else:
                pick = rows[:1] if kind == 'single' else rows[:3]
            if not pick:
                continue
            for o in pick:
                raise_to(o, *((0.80, 0.89) if kind == 'low' else (0.90, 0.995)))
            if kind == 'positive':
                labels['near_limit_cluster'].append({'unit': f'{buyer}|{s}', 'orders': [o['id'] for o in pick]})
            used.append(s)
            made += 1

    # Concentration: hand other suppliers' free 22/d orders (with their invoices) to one supplier.
    spend = {}
    for o in ledger['orders']:
        if o.get('status', 'active') == 'active' and o.get('method') == 'direct_22d':
            spend[o['supplier_id']] = spend.get(o['supplier_id'], 0.0) + float(o['amount'])
    total = sum(spend.values())
    rest = [s for s in suppliers if s not in used]
    for target_share, label in ((0.14, True), (0.06, False)):
        target = rest.pop()
        donors = [o for o in ledger['orders'] if free22(o) and o['supplier_id'] not in used + [target]]
        rng.shuffle(donors)
        moved = {}

        def move(o, to):
            spend[o['supplier_id']] -= float(o['amount'])
            spend[to] += float(o['amount'])
            o['supplier_id'] = to
            for inv in invoices_of.get(o['id'], []):
                inv['supplier_id'] = to

        for _ in range(6):
            while spend[target] / total < target_share and donors:
                o = donors.pop()
                moved[o['id']] = (o, o['supplier_id'])
                move(o, target)
            # A moved invoice that now looks like a twin of the target's own invoices (same-supplier candidate pair)
            # would be an artefact of this injection, not of a duplicate: give its order back.
            clash = {inv.get('order_id') for x, y in candidate_pairs(ledger)[0] for inv in (x, y)
                     if inv['supplier_id'] == target and inv.get('order_id') in moved}
            if not clash:
                break
            for oid in clash:
                o, original = moved.pop(oid)
                move(o, original)
        for o, _ in moved.values():
            taken.add(o['id'])
            taken.update(inv['id'] for inv in invoices_of.get(o['id'], []))
        used.append(target)
        if label:
            labels['supplier_concentration'].append({'unit': f'{buyer}|{target}',
                                                     'share': round(spend[target] / total, 4)})

    # Ghost suppliers: cloned chains under new supplier ids.
    early = ledger['labels'].setdefault('early_payments', [])
    chains = []
    for inv in ledger['invoices']:
        settle = [p for p in pays_of.get(inv['id'], []) if p['status'] == 'completed']
        order = next((o for o in ledger['orders'] if o['id'] == inv.get('order_id')), None) if settle else None
        if order and inv['id'] not in taken and inv.get('status', 'issued') == 'issued':
            chains.append((order, inv, settle[-1]))
        if len(chains) >= 200:
            break
    rng.shuffle(chains)
    plan = [('ghost', 3)] * GHOSTS + [('received', 3)] * GHOSTS + [('single', 1)] * GHOSTS
    for k, (kind, n) in enumerate(plan):
        supplier = f'TED-G{seed}{k:02d}'
        for j in range(n):
            order, inv, pay = chains.pop()
            tag = f'G{k:02d}{j}'
            scale = Decimal(str(rng.uniform(0.5, 0.9)))
            amount = _money(Decimal(inv['amount']) * scale)
            o2 = {**deepcopy(order), 'id': order['id'] + tag, 'supplier_id': supplier, 'method': 'open',
                  'need_id': f'IHT-{tag}{seed}', 'amount': _money(Decimal(order['amount']) * scale)}
            for f in ('approval_reference', 'market_research_reference', 'procurement_documents_complete',
                      'direct_22d_branch', 'special_limit_review', 'limit_basis_reference'):
                o2.pop(f, None)
            i2 = {**deepcopy(inv), 'id': inv['id'] + tag, 'supplier_id': supplier, 'order_id': o2['id'],
                  'invoice_no': f'GHO{seed}{k:02d}{j}{rng.randint(10000, 99999)}', 'amount': amount}
            p2 = {**deepcopy(pay), 'id': pay['id'] + tag, 'invoice_id': i2['id'], 'amount': amount,
                  'bank_reference': f'TRG{seed}{k:02d}{j}{rng.randint(100000, 999999)}', 'kind': 'settlement'}
            ledger['orders'].append(o2)
            ledger['invoices'].append(i2)
            ledger['payments'].append(p2)
            if kind == 'received':
                day = min(i2['date'], p2['date'])
                ledger['receipts'].append({'id': 'R' + o2['id'], 'order_id': o2['id'],
                                           'date': max(day, o2['date']), 'accepted': True})
            else:
                early.append({'payment': p2['id'], 'note': 'synth_supplier ghost chain'})
        if kind == 'ghost':
            labels['ghost_supplier'].append({'unit': f'{buyer}|{supplier}'})
    ledger['signal_labels'] = {**(ledger.get('signal_labels') or {}), **labels}
    return ledger


def generate_with_supplier_signals(seed):
    return inject(generate(seed), seed)
