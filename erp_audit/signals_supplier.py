"""Supplier-level review signals: three more anomaly types, kept apart from the frozen alert pipeline.

| Type | Rule (per buyer) | Engine | Legal packet |
|---|---|---|---|
| ``near_limit_cluster`` | one supplier has >= 2 active 22/d orders at 90-100 % of the dated 22/d limit within 90 days | ``direct_22d_limit`` (each order is at or below the limit, so no finding is expected) | none: review mark only |
| ``supplier_concentration`` | one supplier takes >= 10 % of the buyer's active 22/d spend with >= 10 orders | no control | none: review mark only |
| ``ghost_supplier`` | a supplier has >= 2 completed payments and no accepted receipt for any of its orders | ``acceptance_before_payment`` on its payments | engine sources (5018 m.33), not a verdict |

Why signals and not alerts: none of the three breaks a rule the corpus states. Staying just under the 22/d limit
is lawful; a large share for one supplier can be a framework contract; a supplier without receipts can be a
service whose acceptance lives elsewhere. They point an auditor at a pattern; they never call the LLM and carry no
invented provision. The thresholds (90 %, 90 days, 10 %, 10 orders, 2 payments) were set from ERP audit practice
and the clean base generator (largest 22/d supplier share 2-3.4 % on training ledgers), before any blind ledger.
"""
from collections import defaultdict
from datetime import date

from procurement_legal.engine import analyze

from .detect import SubcaseLimit, _index, subcase
from .signals import NO_RULE

VERSION = 'erp_audit_supplier_signals_v1'
TYPES = {
    'near_limit_cluster': '22/d limitinin hemen altında tekrarlayan alım',
    'supplier_concentration': 'Doğrudan teminde tek tedarikçiye yoğunlaşma',
    'ghost_supplier': 'Hiç kabul kaydı olmadan ödeme alan tedarikçi',
}
ENGINE_CONTROL = {'near_limit_cluster': 'direct_22d_limit', 'ghost_supplier': 'acceptance_before_payment'}
NEAR_LOW, NEAR_DAYS, NEAR_MIN = 0.90, 90, 2
SHARE_MIN, SHARE_ORDERS = 0.10, 10
GHOST_PAYMENTS = 2


def _active_22d(ledger):
    return [o for o in ledger['orders'] if o.get('status', 'active') == 'active' and o.get('method') == 'direct_22d']


def _near_limit(ledger, corpus):
    groups = defaultdict(list)
    for o in _active_22d(ledger):
        limit = corpus.limit(date.fromisoformat(o['date']), o.get('limit_location', 'unknown'))
        if limit.get('status') != 'verified':
            continue
        ratio = float(o['amount']) / float(limit['amount'])
        if NEAR_LOW <= ratio <= 1.0:
            groups[(o['buyer_id'], o['supplier_id'], o['currency'])].append((o, ratio, limit['amount']))
    out = []
    for (buyer, supplier, currency), rows in sorted(groups.items()):
        rows.sort(key=lambda r: (r[0]['date'], r[0]['id']))
        best = []
        for k, (first, _, _) in enumerate(rows):
            d0 = date.fromisoformat(first['date'])
            window = [r for r in rows[k:] if (date.fromisoformat(r[0]['date']) - d0).days <= NEAR_DAYS]
            if len(window) > len(best):
                best = window
        if len(best) >= NEAR_MIN:
            orders = [r[0] for r in best]
            out.append({'type': 'near_limit_cluster', 'invoices': [], 'orders': [o['id'] for o in orders], 'payments': [],
                        'date': orders[-1]['date'], 'supplier_id': supplier,
                        'amount': round(sum(float(o['amount']) for o in orders), 2), 'currency': currency,
                        'unit': f'{buyer}|{supplier}',
                        'detail': {'orders': len(orders), 'days': (date.fromisoformat(orders[-1]['date'])
                                                                   - date.fromisoformat(orders[0]['date'])).days,
                                   'ratios': [round(r[1], 4) for r in best], 'limit': best[-1][2]}})
    return out


def _concentration(ledger):
    spend, count, ids = defaultdict(float), defaultdict(int), defaultdict(list)
    total = defaultdict(float)
    for o in _active_22d(ledger):
        key = (o['buyer_id'], o['currency'])
        total[key] += float(o['amount'])
        spend[key + (o['supplier_id'],)] += float(o['amount'])
        count[key + (o['supplier_id'],)] += 1
        ids[key + (o['supplier_id'],)].append(o)
    out = []
    for (buyer, currency, supplier), value in sorted(spend.items()):
        share = value / total[(buyer, currency)] if total[(buyer, currency)] else 0.0
        n = count[(buyer, currency, supplier)]
        if share >= SHARE_MIN and n >= SHARE_ORDERS:
            orders = sorted(ids[(buyer, currency, supplier)], key=lambda o: (o['date'], o['id']))
            out.append({'type': 'supplier_concentration', 'invoices': [], 'orders': [o['id'] for o in orders][:200],
                        'payments': [], 'date': orders[-1]['date'], 'supplier_id': supplier, 'amount': round(value, 2),
                        'currency': currency, 'unit': f'{buyer}|{supplier}',
                        'detail': {'share': round(share, 4), 'orders': n,
                                   'suppliers': len({k[2] for k in spend if k[:2] == (buyer, currency)})}})
    return out


def _ghost(ledger):
    accepted = {r['order_id'] for r in ledger['receipts'] if r.get('accepted')}
    orders = {o['id']: o for o in ledger['orders']}
    invoices = {i['id']: i for i in ledger['invoices']}
    paid, has_receipt = defaultdict(list), defaultdict(bool)
    for o in ledger['orders']:
        if o['id'] in accepted:
            has_receipt[(o['buyer_id'], o['supplier_id'])] = True
    for p in ledger['payments']:
        inv = invoices.get(p['invoice_id'])
        if p.get('status') == 'completed' and inv and inv.get('status', 'issued') == 'issued':
            paid[(inv['buyer_id'], inv['supplier_id'], p['currency'])].append(p)
    out = []
    for (buyer, supplier, currency), pays in sorted(paid.items()):
        if len(pays) < GHOST_PAYMENTS or has_receipt[(buyer, supplier)]:
            continue
        pays = sorted(pays, key=lambda p: (p['date'], p['id']))
        invs = list(dict.fromkeys(p['invoice_id'] for p in pays))
        linked = [invoices[i].get('order_id') for i in invs if invoices[i].get('order_id') in orders]
        out.append({'type': 'ghost_supplier', 'invoices': invs[:200], 'orders': list(dict.fromkeys(linked))[:200],
                    'payments': [p['id'] for p in pays][:200], 'date': pays[-1]['date'], 'supplier_id': supplier,
                    'amount': round(sum(float(p['amount']) for p in pays), 2), 'currency': currency,
                    'unit': f'{buyer}|{supplier}',
                    'detail': {'payments': len(pays), 'invoices': len(invs), 'orders': len(set(linked)),
                               'first_payment': pays[0]['date']}})
    return out


def candidates(ledger, corpus):
    return [*_near_limit(ledger, corpus), *_concentration(ledger), *_ghost(ledger)]


def _engine(ledger, signal, corpus, index):
    control = ENGINE_CONTROL.get(signal['type'])
    if control is None:
        return {'status': 'no_engine_control', 'note': NO_RULE, 'sources': []}
    try:
        kind = 'limit_22d' if signal['type'] == 'near_limit_cluster' else None
        body = subcase(ledger, signal['invoices'], signal['orders'], index, kind)
    except SubcaseLimit:
        return {'status': 'subcase_limit', 'sources': []}
    except ValueError as exc:
        return {'status': 'invalid_records', 'reason': str(exc)[:300], 'sources': []}
    result = analyze(body, corpus=corpus)
    statuses = sorted({f['status'] for f in result['findings'] if f['control'] == control})
    found = [f for f in result['findings'] if f['control'] == control]
    if not found:
        return {'status': 'no_engine_finding', 'control': control, 'sources': []}
    rank = ['review_candidate', 'insufficient_evidence', 'no_signal', 'not_applicable']
    f = min(found, key=lambda f: rank.index(f['status']) if f['status'] in rank else len(rank))
    return {'status': f['status'], 'control': control, 'statuses': statuses, 'finding_title': f['title'],
            'observation': f['observation'], 'missing_information': f['missing_information'],
            'sources': [{'source_id': r['source_id'], 'eligibility': r['applicability']['eligibility'],
                         'temporal_status': r['applicability']['temporal_status']} for r in f['legal_references']],
            'legal_verdict': f['legal_verdict']}


def scan(ledger, corpus):
    index = _index(ledger)
    rows = [{**s, 'id': f'T{n:05d}', 'title': TYPES[s['type']], 'engine': _engine(ledger, s, corpus, index)}
            for n, s in enumerate(candidates(ledger, corpus), 1)]
    rows.sort(key=lambda r: (-r['amount'], r['id']))
    return {'version': VERSION, 'signals': rows, 'by_type': {t: sum(r['type'] == t for r in rows) for t in TYPES}}


def score(ledger, signals):
    labels = ledger.get('signal_labels') or {}
    truth = {t: {r['unit'] for r in labels.get(t, [])} for t in TYPES}
    out = {}
    for t in TYPES:
        got = {s['unit'] for s in signals if s['type'] == t}
        out[t] = {'tp': len(got & truth[t]), 'fp': len(got - truth[t]), 'fn': len(truth[t] - got),
                  'overlap_existing_labels': 0}
    return out


def merge(block, extra, scored=None):
    """Append supplier signals to a ``signals.scan`` block (ids stay distinct: S vs T)."""
    block['signals'] = sorted([*block['signals'], *extra['signals']], key=lambda r: (-r['amount'], r['id']))
    block['by_type'] = {**block['by_type'], **extra['by_type']}
    block['supplier_version'] = extra['version']
    if scored is not None:
        block['score'] = {**(block.get('score') or {}), **scored}
    return block
