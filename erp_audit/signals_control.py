"""Internal-control review signals from an optional ERP audit trail (kept apart from alerts and the LLM).

| Type | Rule (person actors only) | Source basis | Legal packet |
|---|---|---|---|
| ``sod_order_receipt`` | active order whose creator also recorded an accepted receipt of that order | ``TR-KIKS-9`` (compliance standard, ``review_basis``) | Standard 9 excerpts, dated; not a verdict |
| ``sod_invoice_payment`` | completed payment whose payer also recorded its issued invoice | ``TR-KIKS-9`` (compliance standard, ``review_basis``) | Standard 9 excerpts, dated; not a verdict |
| ``price_change_after_receipt`` | active order with a price change strictly after its first accepted receipt or issued invoice | no control / no pinned source | none: review mark only |

Only ``trail`` rows with ``actor == 'person'`` count; ``system`` rows are ignored entirely. None of these signals
enters the alert pipeline or calls the LLM. Segregation of duties (Kamu İç Kontrol Standardı 9) is a compliance
standard, not proof of irregularity on its own.
"""
from collections import defaultdict

from procurement_legal.corpus import CorpusError

from . import control_sources

VERSION = 'erp_audit_control_v1'
TYPES = {
    'sod_order_receipt': 'Siparişi açan kişi teslim alımı da kaydetmiş',
    'sod_invoice_payment': 'Faturayı kaydeden kişi ödemeyi de yapmış',
    'price_change_after_receipt': 'Teslim veya faturadan sonra sipariş fiyatı değişmiş',
}
NOTE_SOD = (
    'Kamu İç Kontrol Standardı 9 (görevler ayrılığı) bir uyum standardıdır; tek başına usulsüzlük kanıtı değildir. '
    'Standart 9.2, personel yetersizliğinde ilkenin tam uygulanamayabileceğini ve yöneticinin riske karşı önlem '
    'alması gerektiğini söyler. Vekâlet, yetki devri veya sistem hesabı kullanımı açıklama olabilir.'
)
NOTE_PRICE = (
    'Kural motorunda ve sabitlenmiş kaynaklarda bu tür için doğrudan hüküm yok. Teslim veya faturadan sonra yapılan '
    'fiyat değişikliği bir inceleme işaretidir; hüküm uydurulmaz.'
)


def _index_trail(trail):
    created_by = defaultdict(dict)
    price_changes = defaultdict(list)
    for row in trail:
        if row.get('actor', 'person') != 'person':
            continue
        action = row.get('action')
        if action == 'created':
            users = created_by[(row['table'], row['record_id'])]
            user, day = row['user'], row['date']
            if user not in users or day < users[user]:
                users[user] = day
        elif action == 'price_changed' and row['table'] == 'orders':
            price_changes[row['record_id']].append((row['date'], row.get('id', ''), row['user']))
    for rows in price_changes.values():
        rows.sort()
    return created_by, price_changes


def _sod_order_receipt(orders, receipts_by_order, created_by):
    out = []
    for order in orders:
        if order.get('status', 'active') != 'active':
            continue
        o_creators = created_by.get(('orders', order['id']))
        if not o_creators:
            continue
        matched = []
        for rec in receipts_by_order.get(order['id'], ()):
            if not rec.get('accepted'):
                continue
            r_creators = created_by.get(('receipts', rec['id']))
            if not r_creators:
                continue
            for user in r_creators:
                if user in o_creators:
                    matched.append((rec['date'], rec['id'], user))
        if not matched:
            continue
        matched.sort()
        first_date, _, user = matched[0]
        receipt_ids = list(dict.fromkeys(rid for _, rid, u in matched if u == user))
        out.append({
            'type': 'sod_order_receipt',
            'invoices': [],
            'orders': [order['id']],
            'payments': [],
            'date': first_date,
            'supplier_id': order['supplier_id'],
            'amount': float(order['amount']),
            'currency': order['currency'],
            'unit': order['id'],
            'detail': {'user': user, 'order_created': o_creators[user], 'receipt_ids': receipt_ids},
        })
    return out


def _sod_invoice_payment(payments, invoices, orders, created_by):
    out = []
    for pay in payments:
        if pay.get('status') != 'completed':
            continue
        inv = invoices.get(pay['invoice_id'])
        if not inv or inv.get('status', 'issued') != 'issued':
            continue
        i_creators = created_by.get(('invoices', inv['id']))
        p_creators = created_by.get(('payments', pay['id']))
        if not i_creators or not p_creators:
            continue
        common = sorted(u for u in p_creators if u in i_creators)
        if not common:
            continue
        user = common[0]
        oid = inv.get('order_id')
        out.append({
            'type': 'sod_invoice_payment',
            'invoices': [inv['id']],
            'orders': [oid] if oid in orders else [],
            'payments': [pay['id']],
            'date': pay['date'],
            'supplier_id': inv['supplier_id'],
            'amount': float(pay['amount']),
            'currency': pay['currency'],
            'unit': pay['id'],
            'detail': {'user': user, 'invoice_recorded': i_creators[user]},
        })
    return out


def _price_change_after_receipt(orders, receipts_by_order, invoices_by_order, created_by, price_changes):
    out = []
    for order in orders:
        if order.get('status', 'active') != 'active':
            continue
        changes = price_changes.get(order['id'])
        if not changes:
            continue
        accepted = [r for r in receipts_by_order.get(order['id'], ()) if r.get('accepted')]
        issued = [i for i in invoices_by_order.get(order['id'], ()) if i.get('status', 'issued') == 'issued']
        first_receipt = min((r['date'] for r in accepted), default=None)
        first_invoice = min((i['date'] for i in issued), default=None)
        bounds = [d for d in (first_receipt, first_invoice) if d is not None]
        if not bounds:
            continue
        cutoff = min(bounds)
        after = [c for c in changes if c[0] > cutoff]
        if not after:
            continue
        change_date, _, changed_by = after[0]
        receipt_users = {u for r in accepted for u in created_by.get(('receipts', r['id']), ())}
        issued_sorted = sorted(issued, key=lambda i: (i['date'], i['id']))
        out.append({
            'type': 'price_change_after_receipt',
            'invoices': [i['id'] for i in issued_sorted][:200],
            'orders': [order['id']],
            'payments': [],
            'date': change_date,
            'supplier_id': order['supplier_id'],
            'amount': float(order['amount']),
            'currency': order['currency'],
            'unit': order['id'],
            'detail': {
                'changed_by': changed_by,
                'change_date': change_date,
                'first_receipt': first_receipt,
                'first_invoice': first_invoice,
                'same_user_as_receipt': changed_by in receipt_users,
            },
        })
    return out


def candidates(ledger):
    """Internal-control signals from ``ledger`` and its ``trail`` table, in a stable order."""
    trail = ledger.get('trail') or []
    if not trail:
        return []
    created_by, price_changes = _index_trail(trail)
    orders_list = sorted(ledger['orders'], key=lambda o: o['id'])
    orders = {o['id']: o for o in orders_list}
    invoices = {i['id']: i for i in ledger['invoices']}
    payments_list = sorted(ledger['payments'], key=lambda p: p['id'])
    receipts_by_order = defaultdict(list)
    for rec in ledger['receipts']:
        receipts_by_order[rec['order_id']].append(rec)
    invoices_by_order = defaultdict(list)
    for inv in ledger['invoices']:
        if inv.get('order_id') is not None:
            invoices_by_order[inv['order_id']].append(inv)
    return [
        *_sod_order_receipt(orders_list, receipts_by_order, created_by),
        *_sod_invoice_payment(payments_list, invoices, orders, created_by),
        *_price_change_after_receipt(orders_list, receipts_by_order, invoices_by_order, created_by, price_changes),
    ]


def _engine(signal, sources_available):
    if signal['type'] == 'price_change_after_receipt':
        return {'status': 'no_engine_control', 'sources': [], 'note': NOTE_PRICE}
    if not sources_available:
        return {'status': 'sources_unavailable', 'sources': []}
    ref = {**control_sources.reference('TR-KIKS-9', signal['date']), 'eligibility': 'review_basis'}
    return {'status': 'control_standard', 'sources': [ref], 'note': NOTE_SOD}


def scan(ledger):
    found = candidates(ledger)
    sources_available = True
    if any(s['type'] != 'price_change_after_receipt' for s in found):
        try:
            control_sources.load()
        except (CorpusError, OSError):
            sources_available = False
    rows = [
        {**s, 'id': f'C{n:05d}', 'title': TYPES[s['type']], 'engine': _engine(s, sources_available)}
        for n, s in enumerate(found, 1)
    ]
    rows.sort(key=lambda r: (-r['amount'], r['id']))
    return {'version': VERSION, 'signals': rows, 'by_type': {t: sum(r['type'] == t for r in rows) for t in TYPES}}


def score(ledger, signals):
    labels = ledger.get('control_labels') or {}
    truth = {t: {r['unit'] for r in labels.get(t, [])} for t in TYPES}
    out = {}
    for t in TYPES:
        got = {s['unit'] for s in signals if s['type'] == t}
        out[t] = {'tp': len(got & truth[t]), 'fp': len(got - truth[t]), 'fn': len(truth[t] - got)}
    return out


def merge(block, extra, scored=None):
    """Append internal-control signals to a ``signals.scan`` block (ids stay distinct: S vs T vs C)."""
    block['signals'] = sorted([*block['signals'], *extra['signals']], key=lambda r: (-r['amount'], r['id']))
    block['by_type'] = {**block['by_type'], **extra['by_type']}
    block['control_version'] = extra['version']
    if scored is not None:
        block['score'] = {**(block.get('score') or {}), **scored}
    return block
