from copy import deepcopy

from invoice_benchmark.controls_v2 import score_controls, vendor_similarity


def inputs():
    record = {'record_id': 'arbitrary', 'invoice': {'vendor': 'Northwind Lab Ltd', 'invoice_number': 'N1',
              'invoice_date': '2026-01-01', 'due_date': '2026-01-31', 'po_number': 'PO-101', 'currency': 'GBP',
              'line_items': [{'sku': 'S1', 'description': 'Widget', 'quantity': '2', 'unit_price': '10', 'amount': '20'}],
              'subtotal': '20', 'discount': '0', 'tax': '4', 'total': '24'}}
    order = {'po_number': 'PO-101', 'vendor': 'Northwind Laboratory Limited', 'currency': 'GBP', 'receipt_required': False,
             'lines': [{'line_no': 1, 'sku': 'S1', 'description': 'Widget', 'quantity': '10', 'unit_price': '10'}]}
    return record, order


def test_generic_legal_and_industry_abbreviations_do_not_create_vendor_error():
    record, order = inputs()
    before = deepcopy((record, order))
    result = score_controls([record], [order], [])[0]
    assert vendor_similarity(record['invoice']['vendor'], order['vendor']) == 1
    assert result['decision'] == 'auto_approve' and result['findings'] == []
    assert before == (record, order)


def test_inferred_po_never_silently_approves_missing_printed_number():
    record, order = inputs()
    record['invoice']['po_number'] = None
    result = score_controls([record], [order], [])[0]
    assert result['decision'] == 'needs_review'
    finding = next(item for item in result['findings'] if item['code'] == 'PO_MISSING')
    assert finding['evidence']['suggested_po_number'] == 'PO-101'


def test_real_vendor_mismatch_rejects_without_committing_order_quantity():
    record, order = inputs()
    other = deepcopy(record)
    other['record_id'] = 'wrong'
    other['invoice']['vendor'] = 'Different Supplier Incorporated'
    other['invoice']['line_items'][0]['quantity'] = '9'
    result = score_controls([other, record], [order], [])
    assert result[0]['decision'] == 'reject'
    assert result[1]['decision'] == 'auto_approve'


def test_no_ocr_fact_is_fabricated_from_oracle_fields_or_scenario_identity():
    record, order = inputs()
    a = score_controls([record], [order], [])[0]
    record['record_id'] = 'OCR_FAILURE_OR_FRAUD_LABEL_IS_NOT_INPUT'
    record['expected'] = {'decision': 'reject'}
    b = score_controls([record], [order], [])[0]
    assert a['decision'] == b['decision'] == 'auto_approve'
    assert a['findings'] == b['findings']
