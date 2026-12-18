"""Candidates the rule engine did not confirm stay visible, with the reason, instead of vanishing."""
import json

from erp_audit import detect, service
from erp_audit.legal_supplement import SupplementedCorpus


def _ledger(bank_reference):
    pay = {'currency': 'TRY', 'status': 'completed', 'kind': 'settlement', **({'bank_reference': bank_reference} if bank_reference else {})}
    raw = {'context': {'audit_date': '2025-12-31', 'country': 'TR'}, 'receipts_complete': True, 'payments_complete': True,
           'orders': [{'id': 'S1', 'buyer_id': 'H1', 'supplier_id': 'T1', 'date': '2025-03-10', 'amount': '12500.00', 'currency': 'TRY'}],
           'invoices': [{'id': 'F1', 'buyer_id': 'H1', 'supplier_id': 'T1', 'invoice_no': 'A-1', 'date': '2025-03-15',
                         'amount': '12500.00', 'currency': 'TRY', 'order_id': 'S1'}],
           'receipts': [{'id': 'K1', 'order_id': 'S1', 'date': '2025-03-12', 'accepted': True}],
           'payments': [{'id': 'P1', 'invoice_id': 'F1', 'date': '2025-03-25', 'amount': '12500.00', **pay,
                         **({'bank_reference': bank_reference + '1'} if bank_reference else {})},
                        {'id': 'P2', 'invoice_id': 'F1', 'date': '2025-03-30', 'amount': '12500.00', **pay,
                         **({'bank_reference': bank_reference + '2'} if bank_reference else {})}]}
    return service.parse_ledger(json.dumps(raw).encode())


def _status(ledger):
    run = service.Run(ledger, 'test')
    run.result = detect.scan(ledger, detect.Matcher(), SupplementedCorpus())
    run.state, run.seconds = 'done', 0.1
    return service.status(run)


def test_overpayment_without_bank_reference_is_listed_with_its_reason():
    body = _status(_ledger(None))
    assert body['held_by_type'] == {'overpayment': 1}
    (item,) = body['held_items']
    assert item['type'] == 'overpayment' and item['invoices'] == ['F1'] and item['risk_amount'] == 12500.0
    assert 'banka referansı' in item['reason'] and item['engine_status'] == 'insufficient_evidence'


def test_confirmed_overpayment_is_an_alert_not_a_held_item():
    body = _status(_ledger('REF'))
    assert body['held_items'] == [] and [a['type'] for a in body['alerts']] == ['overpayment']
