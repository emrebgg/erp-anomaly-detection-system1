"""Developer-authored synthetic document-line examples, never expert labels."""
from copy import deepcopy


def line_case():
    return {
        'context': {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
                    'budget_scope': 'included', 'scope_reference': 'DEMO: kamu hastanesi kapsam belgesi',
                    'acceptance_scope': 'included', 'acceptance_scope_reference': 'DEMO: ihale ve kısmi kabul sözleşmesi',
                    'audit_date': '2026-10-31', 'data_origin': 'synthetic_demo'},
        'orders': [{'id': 'o', 'buyer_id': 'b', 'supplier_id': 's', 'date': '2026-10-01', 'amount': '100', 'currency': 'TRY', 'method': 'open'}],
        'invoices': [{'id': 'i', 'buyer_id': 'b', 'supplier_id': 's', 'order_id': 'o', 'invoice_no': 'DEMO-1',
                      'date': '2026-10-02', 'amount': '100', 'currency': 'TRY'}],
        'payments': [{'id': 'p', 'invoice_id': 'i', 'date': '2026-10-05', 'amount': '100', 'currency': 'TRY', 'kind': 'settlement', 'bank_reference': 'DEMO-BANK-1'}],
        'receipts': [{'id': 'r1', 'order_id': 'o', 'date': '2026-10-03', 'accepted': True},
                     {'id': 'r2', 'order_id': 'o', 'date': '2026-10-04', 'accepted': True}],
        'order_lines': [{'id': 'ol', 'order_id': 'o', 'product_id': 'DEMO-PRODUCT', 'unit': 'adet', 'quantity': '10',
                         'unit_price': '10', 'currency': 'TRY', 'price_basis': 'excluding_vat', 'agreement_reference': 'DEMO-CONTRACT-1'}],
        'invoice_lines': [{'id': 'il', 'invoice_id': 'i', 'order_line_id': 'ol', 'product_id': 'DEMO-PRODUCT', 'unit': 'adet',
                           'quantity': '10', 'unit_price': '10', 'currency': 'TRY', 'price_basis': 'excluding_vat'}],
        'receipt_lines': [{'id': 'rl1', 'receipt_id': 'r1', 'order_line_id': 'ol', 'product_id': 'DEMO-PRODUCT', 'unit': 'adet', 'quantity': '4'},
                          {'id': 'rl2', 'receipt_id': 'r2', 'order_line_id': 'ol', 'product_id': 'DEMO-PRODUCT', 'unit': 'adet', 'quantity': '6'}],
        'order_lines_complete': True, 'invoice_lines_complete': True, 'receipt_lines_complete': True,
        'receipts_complete': True, 'payments_complete': True, 'provider': 'template'}


def line_examples():
    base = line_case(); risky = deepcopy(base); partial = deepcopy(base)
    risky['invoice_lines'][0].update(quantity='12', unit_price='12')
    risky['invoices'][0]['amount'] = risky['payments'][0]['amount'] = '144'
    partial['payments'][0]['amount'] = '40'
    return [
        {'id': 'line_consistent', 'title': 'Kalem eşleştirme · iki kısmi teslim, tam ödeme', 'payload': base},
        {'id': 'line_signals', 'title': 'Kalem eşleştirme · miktar ve birim fiyat aşımı', 'payload': risky},
        {'id': 'line_partial', 'title': 'Kalem eşleştirme · kısmi ödeme, dağıtım belirsiz', 'payload': partial}]
