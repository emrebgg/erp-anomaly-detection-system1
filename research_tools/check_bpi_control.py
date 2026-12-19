"""Independent re-check of erp_audit control signals against the BPI 2019 event log.

Pre-registered in docs/benchmarks/erp_control_v1/protocol.md (Part B). Deliberately does NOT import erp_audit:
it re-reads the normalized event table (one row per SAP event) and checks, per sampled signal, that the flagged
condition holds in the events themselves.

- sod_order_receipt  (unit 'O:<case>'): a person user who created the PO item also recorded a goods receipt or
  service entry sheet in that case.
- sod_invoice_payment (unit 'P:<case>:<n>'): event n of the case is 'Clear Invoice' by a person user who also
  recorded an invoice receipt in that case.
- price_change_after_receipt (unit 'O:<case>'): a person user's 'Change Price' event is dated after the first
  goods receipt / service entry sheet / invoice receipt day of the case.

A person user is any user string other than 'NONE', empty, or starting with 'batch'.
"""
CREATE = 'Create Purchase Order Item'
RECEIPTS = ('Record Goods Receipt', 'Record Service Entry Sheet')
INVOICE = 'Record Invoice Receipt'
CLEAR = 'Clear Invoice'
CHANGE_PRICE = 'Change Price'


def person(user):
    text = '' if user is None or user != user else str(user).strip()
    return bool(text) and text != 'NONE' and not text.startswith('batch')


def check(events, unit, kind):
    """``events``: rows of one case sorted by source_order, each with activity, user, timestamp."""
    rows = list(events)
    if kind == 'sod_order_receipt':
        creators = {r['user'] for r in rows if r['activity'] == CREATE and person(r['user'])}
        return any(r['activity'] in RECEIPTS and r['user'] in creators for r in rows)
    if kind == 'sod_invoice_payment':
        n = int(unit.rsplit(':', 1)[1])
        if n >= len(rows) or rows[n]['activity'] != CLEAR or not person(rows[n]['user']):
            return False
        return any(r['activity'] == INVOICE and r['user'] == rows[n]['user'] for r in rows)
    if kind == 'price_change_after_receipt':
        days = [str(r['timestamp'])[:10] for r in rows if r['activity'] in (*RECEIPTS, INVOICE)]
        if not days:
            return False
        first = min(days)
        return any(r['activity'] == CHANGE_PRICE and person(r['user']) and str(r['timestamp'])[:10] > first
                   for r in rows)
    raise ValueError(kind)


def case_of(unit):
    return unit.split(':')[1]
