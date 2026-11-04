"""Developer-authored annual-cap demonstration; not institution or expert data."""
def example():
    return {
        'format': 'procurement_annual_budget_v1',
        'context': {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
                    'budget_scope': 'included', 'scope_reference': 'DEMO: kamu hastanesi ve 4734 kapsam belgesi',
                    'audit_date': '2026-11-03', 'data_origin': 'synthetic_demo'},
        'provider': 'template',
        'scopes': [{
            'id': 'DEMO-GOODS-2026', 'budget_owner_id': 'DEMO-BUDGET-OWNER', 'year': 2026, 'category': 'goods',
            'budget_holder_confirmed': 'yes', 'budget_kind': 'separate_revolving_fund',
            'scope_reference': 'DEMO: tek bağımsız döner sermaye bütçesi, bütün bağlı birimler ve mal alımı ödeneği',
            'standard_regime': 'yes', 'limit_location': 'metropolitan', 'location_reference': 'DEMO: büyükşehir sınırları',
            'calculation_basis_reference': 'DEMO: onaylı toplam mal alımı ödeneği ve KDV hariç gider hareketleri',
            'appropriations_complete': True, 'spending_complete': True, 'opinions_complete': True,
            'appropriations': [{'id': 'OPENING', 'effective_date': '2026-01-01', 'amount': '100000000.00',
                                'reference': 'DEMO: onaylı yılbaşı bütçesi', 'start_of_day_confirmed': True}],
            'spending': [{'id': f'SPEND-{i}', 'transaction_key': f'ERP-EXPENSE-{i}', 'budget_owner_id': 'DEMO-BUDGET-OWNER',
                          'spending_unit_id': 'DEMO-HOSPITAL', 'category': 'goods', 'spending_date': f'2026-10-0{i}',
                          'amount': '3000000.00', 'currency': 'TRY', 'procedure': 'negotiated_21f',
                          'purpose': 'ordinary', 'status': 'completed', 'vat_basis': 'excluding_vat',
                          'reference': f'DEMO: belgeli gider hareketi {i}'} for i in range(1, 5)],
            'opinions': [],
        }],
    }
