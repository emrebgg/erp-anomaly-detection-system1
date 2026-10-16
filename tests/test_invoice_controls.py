from copy import deepcopy

from invoice_benchmark.controls import score_controls


def sample():
    invoice = {'vendor': 'Example Company', 'invoice_number': 'INV-1', 'invoice_date': '2025-01-01',
               'due_date': '2025-01-31', 'po_number': 'PO-1', 'currency': 'USD',
               'line_items': [{'description': 'Steel panel', 'quantity': '2', 'unit_price': '10', 'amount': '20', 'sku': 'P1'}],
               'subtotal': '20', 'discount': '2', 'tax': '1.80', 'total': '19.80'}
    order = {'po_number': 'PO-1', 'vendor': 'Example Company', 'currency': 'USD', 'receipt_required': True,
             'lines': [{'line_no': 1, 'description': 'Steel panel', 'quantity': '10', 'unit_price': '10', 'sku': 'P1'}]}
    receipts = [{'receipt_id': 'R1', 'po_number': 'PO-1', 'date': '2025-01-01', 'lines': [{'line_no': 1, 'quantity': '10'}]}]
    return invoice, order, receipts


def predict(invoice, order, receipts):
    return score_controls([{'record_id': 'A', 'invoice': invoice}], [order], receipts)[0]


def test_valid_discount_invoice_is_not_anomaly_and_inputs_unchanged():
    invoice, order, receipts = sample()
    before = deepcopy((invoice, order, receipts))
    assert predict(invoice, order, receipts)['decision'] == 'auto_approve'
    assert before == (invoice, order, receipts)


def test_arithmetic_mismatch_has_printed_and_computed_evidence():
    invoice, order, receipts = sample()
    invoice['line_items'][0]['amount'] = '999'
    result = predict(invoice, order, receipts)
    codes = {item['code']: item for item in result['findings']}
    assert result['decision'] == 'needs_review'
    assert codes['LINE_AMOUNT_MISMATCH']['evidence'] == {'description': 'Steel panel', 'printed': '999', 'calculated': '20.00'}
    assert 'SUBTOTAL_MISMATCH' in codes


def test_exact_duplicate_rejected_but_partial_nonduplicate_not_rejected():
    invoice, order, receipts = sample()
    result = score_controls([{'record_id': 'A', 'invoice': invoice}, {'record_id': 'B', 'invoice': deepcopy(invoice)}], [order], receipts)
    assert result[0]['decision'] == 'auto_approve'
    assert result[1]['decision'] == 'reject'
    assert 'DUPLICATE_INVOICE' in {item['code'] for item in result[1]['findings']}


def test_ordered_quantity_is_fatal_and_receipt_gap_is_review():
    invoice, order, receipts = sample()
    order['lines'][0]['quantity'] = '1'
    assert predict(invoice, order, receipts)['decision'] == 'reject'
    order['lines'][0]['quantity'] = '10'
    receipts[0]['lines'][0]['quantity'] = '1'
    result = predict(invoice, order, receipts)
    assert result['decision'] == 'needs_review'
    assert 'QUANTITY_EXCEEDS_RECEIPT' in {item['code'] for item in result['findings']}


def test_cumulative_orders_use_own_prior_decisions_without_labels():
    invoice, order, receipts = sample()
    order['lines'][0]['quantity'] = '3'
    other = deepcopy(invoice)
    other['invoice_number'] = 'INV-2'
    result = score_controls([{'record_id': 'A', 'invoice': invoice}, {'record_id': 'B', 'invoice': other}], [order], receipts)
    assert result[1]['decision'] == 'reject'
    assert 'QUANTITY_EXCEEDS_PO' in {item['code'] for item in result[1]['findings']}


def test_unambiguous_missing_po_can_be_matched_but_ambiguous_is_review():
    invoice, order, receipts = sample()
    invoice['po_number'] = None
    assert predict(invoice, order, receipts)['decision'] == 'auto_approve'
    second = deepcopy(order)
    second['po_number'] = 'PO-2'
    result = score_controls([{'record_id': 'A', 'invoice': invoice}], [order, second], receipts)[0]
    assert 'PO_NOT_FOUND' in {item['code'] for item in result['findings']}


def test_price_and_currency_mismatch_are_review_and_identity_is_not_predictive():
    invoice, order, receipts = sample()
    order['lines'][0]['unit_price'] = '9'
    invoice['currency'] = 'EUR'
    a = predict(invoice, order, receipts)
    b = score_controls([{'record_id': 'arbitrary', 'invoice': invoice}], [order], receipts)[0]
    assert a['decision'] == b['decision'] == 'needs_review'
    assert a['findings'] == b['findings']
    assert {'PRICE_VARIANCE', 'CURRENCY_MISMATCH'} <= {item['code'] for item in a['findings']}
