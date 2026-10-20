"""Input-only mappings. No target, status, bank, country or vendor-type shortcuts."""
from datetime import timezone
import pandas as pd
from .schema import InvoiceEvent, FIELDS, frame, terms


def synb2b(raw):
    required = ['transaction_id', 'timestamp', 'buyer_id', 'supplier_id', 'amount', 'payment_terms_days']
    data = raw[required]
    rows = [{'record_id': str(r.transaction_id), 'observed_at': pd.Timestamp(float(r.timestamp), unit='s', tz='UTC').isoformat(),
             'buyer_id': str(r.buyer_id), 'supplier_id': str(r.supplier_id), 'amount': str(r.amount),
             'currency': 'NOMINAL', 'payment_terms_days': float(r.payment_terms_days)} for r in data.itertuples(index=False)]
    return frame(rows)


def finrca(invoices, ledger_id):
    if not isinstance(ledger_id, str) or not ledger_id:
        raise ValueError('A ledger owner namespace must be explicitly supplied')
    required = ['invoice_id', 'created_at', 'vendor_id', 'currency', 'invoice_total', 'payment_terms']
    rows, rejected = [], {}
    for r in invoices[required].itertuples(index=False):
        try:
            # Publisher timestamps have no zone; synthetic calendar is interpreted
            # consistently as UTC. This is retrospective, not payment-time truth.
            stamp = pd.Timestamp(r.created_at)
            if stamp.tzinfo is None:
                stamp = stamp.tz_localize('UTC')
            event = InvoiceEvent(record_id=str(r.invoice_id), observed_at=stamp.to_pydatetime(),
                buyer_id=ledger_id, supplier_id=str(r.vendor_id), currency=str(r.currency),
                amount=str(r.invoice_total), payment_terms_days=terms(r.payment_terms))
            rows.append(event)
        except (ValueError, TypeError, OverflowError) as exc:
            rejected[str(r.invoice_id)] = 'invalid_or_nonpositive_invoice'
    return frame(rows), rejected
