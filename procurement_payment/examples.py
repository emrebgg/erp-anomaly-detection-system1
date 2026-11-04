def example(kind='overallocated'):
    total = '1000.00' if kind != 'overallocated' else '900.00'
    data = {'format': 'procurement_payment_v1', 'provider': 'template',
            'context': {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
                        'budget_scope': 'included', 'scope_reference': 'ORNEK-KAPSAM', 'audit_date': '2026-11-03', 'data_origin': 'synthetic_demo'},
            'payments_complete': True, 'bank_extract_complete': True, 'allocations_complete': True,
            'invoices': [{'id': 'FATURA-01', 'buyer_id': 'HASTANE-01', 'supplier_id': 'TEDARIKCI-01', 'invoice_no': 'F-001', 'status': 'issued', 'date': '2026-10-01', 'amount': '600.00', 'currency': 'TRY'},
                         {'id': 'FATURA-02', 'buyer_id': 'HASTANE-01', 'supplier_id': 'TEDARIKCI-01', 'invoice_no': 'F-002', 'status': 'issued', 'date': '2026-10-02', 'amount': '400.00', 'currency': 'TRY'}],
            'payments': [{'id': 'ODEME-01', 'invoice_id': 'FATURA-01', 'date': '2026-10-05', 'amount': '600.00', 'currency': 'TRY', 'bank_reference': 'ORTAK-REF-01', 'status': 'completed', 'kind': 'settlement'},
                         {'id': 'ODEME-02', 'invoice_id': 'FATURA-02', 'date': '2026-10-05', 'amount': '400.00', 'currency': 'TRY', 'bank_reference': 'ORTAK-REF-01', 'status': 'completed', 'kind': 'settlement'}],
            'bank_transactions': [{'id': 'BANKA-01', 'account_id': 'HESAP-01', 'transaction_key': 'GERCEK-HAREKET-01', 'bank_reference': 'ORTAK-REF-01',
                                   'buyer_id': 'HASTANE-01', 'supplier_id': 'TEDARIKCI-01', 'date': '2026-10-05', 'amount': total, 'currency': 'TRY',
                                   'direction': 'debit', 'status': 'posted', 'transaction_type': 'transfer', 'purpose': 'procurement',
                                   'source_reference': 'EKSTRE-01-SATIR-17', 'party_mapping_reference': 'TARAF-ESLESTIRME-01'}],
            'allocations': [{'id': 'DAGITIM-01', 'payment_id': 'ODEME-01', 'bank_transaction_id': 'BANKA-01', 'reference': 'ODEME-DAGITIM-01'},
                            {'id': 'DAGITIM-02', 'payment_id': 'ODEME-02', 'bank_transaction_id': 'BANKA-01', 'reference': 'ODEME-DAGITIM-01'}]}
    if kind == 'unresolved':
        data.update(bank_transactions=[], allocations=[], bank_extract_complete=False, allocations_complete=False)
    if kind == 'wrong_payee':
        data['bank_transactions'][0]['supplier_id'] = 'BASKA-TEDARIKCI'
    return data
