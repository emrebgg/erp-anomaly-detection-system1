"""Review signals: three further anomaly types, kept apart from the frozen alert pipeline (``detect.py``).

| Type | Rule | Engine | Legal packet |
|---|---|---|---|
| ``invoice_before_order`` | issued invoice dated before its (active) order | no control | none: review mark only |
| ``payment_without_order`` | completed payment on an issued invoice with no active order | ``acceptance_before_payment`` → insufficient evidence | engine sources (5018 m.33), not a verdict |
| ``shared_bank_reference`` | one bank reference on completed payments of different invoices (same buyer) | ``payment_repeat`` → insufficient evidence | engine sources (5018 m.33), not a verdict |

The rules are written from ERP logic, not tuned on any ledger. ``detect.py`` is frozen by the pre-registered blind
test, so these signals are a separate module and a separate list on screen ("İnceleme işareti"). They never become
alerts and never call the LLM. The engine is re-run on each signal's own records: where it has a control, its
finding status, missing information and dated sources are attached as they are; where it has none, nothing is
invented (``sources: []``).
"""
from collections import defaultdict

from procurement_legal.engine import analyze

from .detect import SubcaseLimit, _index, subcase

VERSION = 'erp_audit_signals_v1'
TYPES = {
    'invoice_before_order': 'Siparişten önce tarihli fatura',
    'payment_without_order': 'Siparişsiz faturaya ödeme',
    'shared_bank_reference': 'Aynı banka referansıyla farklı faturalara ödeme',
}
ENGINE_CONTROL = {'payment_without_order': 'acceptance_before_payment', 'shared_bank_reference': 'payment_repeat'}
NO_RULE = ('Kural motorunda bu tür için kontrol ve korpusta doğrudan hüküm eşlemesi yok. İnceleme işaretidir; '
           'mevzuat paketi kurulmaz, hüküm uydurulmaz.')


def candidates(ledger):
    """Signals from the ledger alone, in a stable order."""
    orders = {o['id']: o for o in ledger['orders']}
    invoices = {i['id']: i for i in ledger['invoices']}
    out = []
    for inv in ledger['invoices']:
        order = orders.get(inv.get('order_id'))
        if inv.get('status', 'issued') == 'issued' and order and order.get('status', 'active') == 'active' \
                and inv['date'] < order['date']:
            out.append({'type': 'invoice_before_order', 'invoices': [inv['id']], 'orders': [order['id']], 'payments': [],
                        'date': inv['date'], 'supplier_id': inv['supplier_id'], 'amount': float(inv['amount']),
                        'currency': inv['currency'], 'unit': inv['id'],
                        'detail': {'invoice_date': inv['date'], 'order_date': order['date']}})
    for pay in ledger['payments']:
        inv = invoices.get(pay['invoice_id'])
        if pay.get('status') != 'completed' or not inv or inv.get('status', 'issued') != 'issued':
            continue
        order = orders.get(inv.get('order_id'))
        if order is None or order.get('status', 'active') != 'active':
            out.append({'type': 'payment_without_order', 'invoices': [inv['id']], 'orders': [], 'payments': [pay['id']],
                        'date': pay['date'], 'supplier_id': inv['supplier_id'], 'amount': float(pay['amount']),
                        'currency': pay['currency'], 'unit': pay['id'],
                        'detail': {'order_id': inv.get('order_id'), 'order_found': order is not None}})
    groups = defaultdict(list)
    for pay in ledger['payments']:
        inv = invoices.get(pay['invoice_id'])
        if pay.get('status') == 'completed' and pay.get('bank_reference') and inv:
            groups[(inv['buyer_id'], pay['bank_reference'])].append(pay)
    for (_, ref), rows in sorted(groups.items()):
        if len({p['invoice_id'] for p in rows}) < 2:
            continue
        rows = sorted(rows, key=lambda p: (p['date'], p['id']))
        first = invoices[rows[0]['invoice_id']]
        out.append({'type': 'shared_bank_reference', 'invoices': list(dict.fromkeys(p['invoice_id'] for p in rows)),
                    'orders': [], 'payments': [p['id'] for p in rows], 'date': rows[-1]['date'],
                    'supplier_id': first['supplier_id'], 'amount': round(sum(float(p['amount']) for p in rows), 2),
                    'currency': rows[0]['currency'], 'unit': ref, 'detail': {'bank_reference': ref}})
    return out


def _engine(ledger, signal, corpus, index):
    control = ENGINE_CONTROL.get(signal['type'])
    if control is None:
        return {'status': 'no_engine_control', 'note': NO_RULE, 'sources': []}
    try:
        body = subcase(ledger, signal['invoices'], signal['orders'], index)
    except SubcaseLimit:
        return {'status': 'subcase_limit', 'sources': []}
    except ValueError as exc:
        return {'status': 'invalid_records', 'reason': str(exc)[:300], 'sources': []}
    result = analyze(body, corpus=corpus)
    pays = {e['id'] for e in result['evidence'] if e['table'] == 'payments' and e['record']['id'] in signal['payments']}
    for f in result['findings']:
        linked = {e for fact in result['facts'] if fact['id'] in f['fact_ids'] for e in fact['evidence_ids']}
        if f['control'] == control and pays & linked:
            return {'status': f['status'], 'control': control, 'finding_title': f['title'], 'observation': f['observation'],
                    'missing_information': f['missing_information'],
                    'sources': [{'source_id': r['source_id'], 'eligibility': r['applicability']['eligibility'],
                                 'temporal_status': r['applicability']['temporal_status']} for r in f['legal_references']],
                    'legal_verdict': f['legal_verdict']}
    return {'status': 'no_engine_finding', 'control': control, 'sources': []}


def scan(ledger, corpus=None):
    from .legal_supplement import SupplementedCorpus
    corpus = corpus or SupplementedCorpus()
    index = _index(ledger)
    rows = []
    for n, s in enumerate(candidates(ledger), 1):
        rows.append({**s, 'id': f'S{n:05d}', 'title': TYPES[s['type']], 'engine': _engine(ledger, s, corpus, index)})
    rows.sort(key=lambda r: (-r['amount'], r['id']))
    return {'version': VERSION, 'signals': rows, 'by_type': {t: sum(r['type'] == t for r in rows) for t in TYPES}}


def score(ledger, signals):
    """Against ``signal_labels`` (injected by ``synth_signals``). Hits on records that carry an existing alert
    label (e.g. a duplicate's empty order) are reported as overlap, not as false positives."""
    labels = ledger.get('signal_labels') or {}
    truth = {t: {r['unit'] for r in labels.get(t, [])} for t in TYPES}
    old = ledger.get('labels') or {}
    known = {x for d in old.get('duplicate_pairs', []) for x in (d['first'], d['second'])}
    known |= {r['invoice'] for r in old.get('overpayment_invoices', [])}
    known |= {r['payment'] for r in old.get('early_payments', [])}
    out = {}
    for t in TYPES:
        got = [s for s in signals if s['type'] == t]
        tp = sum(s['unit'] in truth[t] for s in got)
        overlap = sum(s['unit'] not in truth[t] and bool(set(s['invoices'] + s['payments']) & known) for s in got)
        fp = len(got) - tp - overlap
        fn = len(truth[t] - {s['unit'] for s in got})
        out[t] = {'tp': tp, 'fp': fp, 'fn': fn, 'overlap_existing_labels': overlap}
    return out
