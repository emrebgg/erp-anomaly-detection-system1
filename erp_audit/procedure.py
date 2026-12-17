"""Direct-procurement file checks as engine-confirmed alerts (kept out of the frozen ``detect.py``).

One alert type for active 22/d and 22/f orders, grounded in the official source the single-case engine already
uses (``TR-DT-4``: onay belgesi and piyasa fiyat araştırması in doğrudan temin):

* ``approval_sequence``: both dates are given and the market research is dated before the approval. Engine
  control ``approval_research_sequence``. Same-day dates stay ``insufficient_evidence`` (no time of day).

The missing-document check (engine control ``direct_documents``) started here as ``direct_documents`` and was
measured in the 931-936 blind run; the frozen pipeline v4 on main now ships it as ``missing_documents``, so it is
no longer emitted here (one alert per order, not two).

A candidate becomes an alert only when the engine, run on that order alone, returns ``review_candidate`` for the
control. An incomplete file, a missing date or an unverified source date is held back, never guessed. Alert ids
use the ``D`` prefix so the ``E`` ids of the frozen pipeline (and stored drafts matched to them) do not move.
"""
from copy import deepcopy

from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest

from . import detect

VERSION = 'erp-procedure-v2'
TYPES = {'approval_sequence': 'Onaydan önce fiyat araştırması'}
CONTROL = {'approval_sequence': 'approval_research_sequence'}
ALL_TYPES = {**detect.TYPES, **TYPES}
METHODS = ('direct_22d', 'direct_22f')
LABEL_KEYS = {'sequence_orders': 'approval_sequence'}


def _alert(kind, order):
    return {'type': kind, 'invoices': [], 'orders': [order['id']], 'payment': None, 'unit': order['id'],
            'probability': None, 'method': 'rule', 'risk_amount': float(order['amount']), 'currency': order['currency'],
            'date': order['date'], 'supplier_id': order['supplier_id']}


def candidates(ledger):
    """Liberal rule pass; the engine decides."""
    out = []
    for order in ledger['orders']:
        if order.get('status', 'active') != 'active' or order.get('method') not in METHODS:
            continue
        approval, research = order.get('approval_date'), order.get('market_research_date')
        if approval and research and research <= approval:
            out.append(_alert('approval_sequence', order))
    return out


def confirm(ledger, candidate, corpus, index=None):
    """Engine verdict for one candidate of any type: ``(status, result, finding_id)`` like ``detect.confirm``."""
    kind = candidate['type']
    if kind not in TYPES:
        return detect.confirm(ledger, candidate, corpus, index)
    orders = {o['id']: o for o in ledger['orders']}
    try:
        body = ReviewRequest.model_validate(deepcopy({
            'context': ledger['context'], 'orders': [orders[o] for o in candidate['orders']], 'invoices': [],
            'receipts': [], 'payments': [], 'receipts_complete': bool(ledger.get('receipts_complete')),
            'payments_complete': bool(ledger.get('payments_complete')), 'provider': 'template'}))
    except (KeyError, ValueError) as exc:
        return {'status': 'invalid_records', 'reason': str(exc)[:300]}, None, None
    result = analyze(body, corpus=corpus)
    finding = next((f for f in result['findings']
                    if f['control'] == CONTROL[kind] and f['status'] == 'review_candidate'), None)
    if finding is None:
        statuses = sorted({f['status'] for f in result['findings'] if f['control'] == CONTROL[kind]})
        return {'status': 'not_confirmed', 'engine_statuses': statuses}, result, None
    refs = [{'source_id': r['source_id'], 'eligibility': r['applicability']['eligibility'],
             'temporal_status': r['applicability']['temporal_status']} for r in finding['legal_references']]
    return {'status': 'confirmed', 'confirmed_by': 'engine', 'control': finding['control'],
            'finding_title': finding['title'], 'observation': finding['observation'], 'legal_references': refs,
            'legal_ready': any(r['eligibility'] == 'candidate' and r['temporal_status'] == 'verified' for r in refs)}, \
        result, finding['id']


def scan(ledger, corpus, progress=None):
    found = candidates(ledger)
    alerts, unconfirmed = [], []
    for n, candidate in enumerate(found):
        verdict, _, _ = confirm(ledger, candidate, corpus)
        row = {**candidate, 'id': f'D{n + 1:05d}', 'title': TYPES[candidate['type']], 'engine': verdict}
        (alerts if verdict['status'] == 'confirmed' else unconfirmed).append(row)
        if progress:
            progress(n + 1, len(found))
    return {'version': VERSION, 'alerts': alerts, 'unconfirmed': unconfirmed, 'candidates': len(found)}


def units(ledger):
    labels = ledger.get('labels') or {}
    return {kind: {r['order'] for r in labels.get(key, [])} for key, kind in LABEL_KEYS.items()}


def score(ledger, alerts):
    truth = units(ledger)
    got = {kind: {a['unit'] for a in alerts if a['type'] == kind} for kind in TYPES}
    return {kind: {'tp': len(got[kind] & truth[kind]), 'fp': len(got[kind] - truth[kind]),
                   'fn': len(truth[kind] - got[kind])} for kind in TYPES}


def merge(result, extra):
    """Add procedure alerts to a frozen-pipeline scan result, re-sorted by risk like ``detect.scan``."""
    result['alerts'] = sorted([*result['alerts'], *extra['alerts']], key=lambda a: (-a['risk_amount'], a['id']))
    result['unconfirmed'] = [*result['unconfirmed'], *extra['unconfirmed']]
    result['candidates'] += extra['candidates']
    result['procedure'] = {'version': VERSION, 'candidates': extra['candidates']}
    return result

