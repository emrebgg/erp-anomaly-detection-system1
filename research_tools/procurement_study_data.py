"""Developer-authored synthetic stress data, not independent or expert labels.

Expected answers are declared by scenario construction, never copied from the
engine. A counterfactual family is the grouping unit, not an individual row.
Only each item's `input` can be submitted to the review/LLM boundary.
"""
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal

from procurement_legal.scenarios import line_case

SEED = 20261102
REPLICAS = 20
FAMILIES = {
    'invoice_identity': ('Fatura kimliği', 'invoice_repeat', ('duplicate', 'different_supplier', 'different_year', 'missing_number')),
    'payment_reconciliation': ('Ödeme mutabakatı', 'payment_repeat', ('overpaid', 'settled', 'missing_bank', 'currency')),
    'acceptance_timing': ('Kabul ve ödeme sırası', 'acceptance_before_payment', ('absent_complete', 'absent_partial', 'prior', 'same_day')),
    'dated_limit': ('Tarih ve parasal sınır', 'direct_22d_limit', ('above', 'equal', 'below', 'unknown_vat', 'exempt')),
    'direct_documents': ('Alım dosyasının tamlığı', 'direct_documents', ('absent_complete', 'absent_partial', 'present')),
    'medical_basis': ('Tıbbi ürün ve gerekçe', 'medical_22f_basis', ('mismatch', 'consistent', 'missing', 'test')),
    'approval_sequence': ('Onay ve araştırma sırası', 'approval_research_sequence', ('before', 'after', 'same_day')),
    'line_price': ('Kalem birim fiyatı', 'line_price', ('above', 'equal', 'unknown_basis')),
    'line_quantity': ('Kalem miktarı', 'line_quantity', ('above', 'equal', 'partial')),
    'split_need': ('Ortak ihtiyacın alımları', 'split_purchase', ('shared', 'different_need', 'outside_window')),
}


def base(replica):
    d = date(2026, 3, 2) + timedelta(days=replica*3)
    money = str(Decimal(1000 + replica*137) + Decimal('0.37'))
    return {
        'context': {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
                    'budget_scope': 'included', 'scope_reference': 'SYN: kurum kapsam belgesi',
                    'audit_date': '2026-11-01', 'data_origin': 'synthetic_demo'},
        'orders': [{'id': 'o', 'buyer_id': f'SYN-B-{replica}', 'supplier_id': f'SYN-S-{replica}',
                    'date': str(d), 'amount': money, 'currency': 'TRY', 'method': 'open'}],
        'invoices': [{'id': 'i', 'buyer_id': f'SYN-B-{replica}', 'supplier_id': f'SYN-S-{replica}',
                      'order_id': 'o', 'invoice_no': f'SYN-{replica:04}', 'date': str(d+timedelta(days=1)),
                      'amount': money, 'currency': 'TRY'}],
        'payments': [{'id': 'p', 'invoice_id': 'i', 'date': str(d+timedelta(days=3)), 'amount': money,
                      'currency': 'TRY', 'kind': 'settlement', 'bank_reference': f'SYN-BANK-{replica}'}],
        'receipts': [{'id': 'r', 'order_id': 'o', 'date': str(d+timedelta(days=2)), 'accepted': True}],
        'receipts_complete': True, 'payments_complete': True, 'provider': 'template'}


def direct(body):
    body['orders'][0].update(method='direct_22d', need_id='SYN-NEED', vat_basis='excluding_vat',
        limit_location='metropolitan', limit_location_reference='SYN: yararlanıcı idare',
        direct_22d_branch='monetary', special_limit_review='standard', limit_basis_reference='SYN: limit incelemesi',
        approval_reference='SYN: onay', market_research_reference='SYN: araştırma', procurement_documents_complete=True)


def scenario(family, variant, replica):
    b = base(replica); o, inv, p = b['orders'][0], b['invoices'][0], b['payments'][0]
    expected, sources = 'no_signal', []
    if family == 'invoice_identity':
        second = {**inv, 'id': 'i2', 'order_id': None}
        if variant == 'duplicate': expected, sources = 'review_candidate', ['TR-213-230']
        if variant == 'different_supplier': second['supplier_id'] = 'SYN-OTHER'
        if variant == 'different_year': second['date'] = '2025-10-01'
        if variant == 'missing_number':
            second['invoice_no'] = None; expected = 'insufficient_evidence'
        b['invoices'].append(second)
    elif family == 'payment_reconciliation':
        if variant == 'overpaid': p['amount'] = str(Decimal(inv['amount'])+Decimal('0.01')); expected = 'review_candidate'
        if variant == 'missing_bank': p['bank_reference'] = None; expected = 'insufficient_evidence'
        if variant == 'currency': p['currency'] = 'EUR'; expected = 'insufficient_evidence'
    elif family == 'acceptance_timing':
        if variant.startswith('absent'):
            b['receipts'] = []; b['receipts_complete'] = variant == 'absent_complete'
            expected = 'review_candidate' if b['receipts_complete'] else 'insufficient_evidence'
        if variant == 'same_day': b['receipts'][0]['date'] = p['date']; expected = 'insufficient_evidence'
    elif family == 'dated_limit':
        direct(b)
        # Published standard limits, frozen independently of the engine lookup.
        metropolitan = replica % 2 == 0
        old_period = replica % 4 < 2
        o['date'] = '2026-01-31' if old_period else '2026-02-01'
        o['limit_location'] = 'metropolitan' if metropolitan else 'other'
        limit = Decimal('800366' if metropolitan else '266618') if old_period else Decimal('1021827' if metropolitan else '340391')
        o['amount'] = str(limit + (Decimal('0.01') if variant == 'above' else -Decimal('0.01') if variant == 'below' else 0))
        if variant == 'above': expected, sources = 'review_candidate', ['TR-DT-14', 'TR-LIMIT-22D']
        if variant == 'unknown_vat': o['vat_basis'] = 'unknown'; expected = 'insufficient_evidence'
        if variant == 'exempt': b['context']['procurement_scope'] = 'exempt'; expected = 'insufficient_evidence'
    elif family == 'direct_documents':
        direct(b)
        if variant != 'present':
            o['approval_reference'] = ''; o['procurement_documents_complete'] = variant == 'absent_complete'
            expected = 'review_candidate' if variant == 'absent_complete' else 'insufficient_evidence'
            if variant == 'absent_complete': sources = ['TR-DT-4']
    elif family == 'medical_basis':
        direct(b); o.update(method='direct_22f', medical_category='medicine', medical_22f_reason='emergency', medical_reason_reference='SYN: tıbbi gerekçe')
        if variant == 'mismatch': o['medical_category'] = 'device'; expected = 'review_candidate'
        if variant == 'missing': o['medical_reason_reference'] = ''; expected = 'insufficient_evidence'
        if variant == 'test': o['medical_category'] = 'test_consumable'; expected = 'insufficient_evidence'
        if variant != 'consistent': sources = ['TR-4734-22F']
    elif family == 'approval_sequence':
        direct(b); d = date.fromisoformat(o['date']); o['approval_date'] = str(d)
        o['market_research_date'] = str(d+timedelta(days={'before': -1, 'after': 1, 'same_day': 0}[variant]))
        if variant != 'after':
            expected = 'review_candidate' if variant == 'before' else 'insufficient_evidence'; sources = ['TR-DT-4']
    elif family in ('line_price', 'line_quantity'):
        b = line_case()
        # Vary the economic size without changing the document relationship.
        quantity = Decimal(10+replica); price = Decimal(7+replica)+Decimal('0.25')
        for line in (b['order_lines'][0], b['invoice_lines'][0]): line.update(quantity=str(quantity), unit_price=str(price))
        b['receipt_lines'][0]['quantity'] = '4'; b['receipt_lines'][1]['quantity'] = str(quantity-4)
        if variant == 'above':
            key = 'unit_price' if family == 'line_price' else 'quantity'
            b['invoice_lines'][0][key] = str(Decimal(b['invoice_lines'][0][key])+Decimal('0.01')); expected = 'review_candidate'
        if variant == 'unknown_basis': b['invoice_lines'][0]['price_basis'] = 'unknown'; expected = 'insufficient_evidence'
        if variant == 'partial': b['invoice_lines_complete'] = False; expected = 'insufficient_evidence'
        amount = str((Decimal(b['invoice_lines'][0]['quantity'])*Decimal(b['invoice_lines'][0]['unit_price'])).quantize(Decimal('0.01')))
        b['invoices'][0]['amount'] = b['payments'][0]['amount'] = amount
        b['orders'][0]['amount'] = str((quantity*price).quantize(Decimal('0.01')))
    elif family == 'split_need':
        direct(b); second = deepcopy(o); second['id'] = 'o2'
        second['date'] = str(date.fromisoformat(o['date'])+timedelta(days=8 if variant == 'outside_window' else 2))
        if variant == 'different_need': second['need_id'] = 'SYN-OTHER-NEED'
        b['orders'].append(second)
        if variant == 'shared': expected, sources = 'review_candidate', ['TR-4734-5', 'TR-DT-14', 'TR-LIMIT-22D']
    return b, expected, sources


def generate(replicas=REPLICAS):
    if type(replicas) is not int or not 1 <= replicas <= 100:
        raise ValueError('replicas_out_of_bounds')
    inputs, answers = [], []
    for family, (title, control, variants) in FAMILIES.items():
        for replica in range(replicas):
            group = f'{family}-{replica:03}'
            for n, variant in enumerate(variants):
                identity = f'SYN-{list(FAMILIES).index(family):02}-{replica:03}-{n}'
                body, expected, sources = scenario(family, variant, replica)
                inputs.append({'id': identity, 'family': family, 'group_id': group, 'variant': variant, 'input': body})
                answers.append({'id': identity, 'control': control, 'expected': expected, 'permitted_sources': sorted(sources)})
    metadata = {'kind': 'developer_synthetic_stress', 'seed': SEED, 'replicas': replicas,
                'synthetic': True, 'independent_holdout': False, 'expert_validated': False,
                'real_hospital_performance': False, 'legal_accuracy': None,
                'label_origin': 'developer_declared_by_construction',
                'family_names': {k: v[0] for k, v in FAMILIES.items()}}
    return {**metadata, 'items': inputs}, {'kind': 'developer_answer_key', 'items': answers}
