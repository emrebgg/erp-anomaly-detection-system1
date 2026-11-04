"""Forward scenarios for typed explanations, authored before model generation.

Synthetic developer labels; not external, expert or legal truth. This producer
does not import the engine or read model answers.
"""
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal

from procurement_legal.scenarios import line_case
from procurement_legal.schemas import ReviewRequest

VARIANTS = ('quantity_order', 'quantity_acceptance', 'price', 'quantity_price',
            'approval_missing', 'research_missing', 'both_missing', 'documents_complete',
            'documents_partial', 'research_before', 'same_day', 'different_unit')


def case(variant, replica):
    if variant not in VARIANTS:
        raise ValueError('unknown_variant')
    b = line_case()
    day = date(2026, 5, 11) + timedelta(days=replica*13)
    qty = Decimal(17+replica*3) + Decimal('.5')
    price = Decimal(13+replica*7) + Decimal('.175')
    increment = Decimal('1.25') + Decimal(replica)/10
    unit = ('kutu', 'ml', 'adet', 'paket', 'kg')[replica % 5]
    o, inv, pay = b['orders'][0], b['invoices'][0], b['payments'][0]
    o.update(date=str(day), buyer_id=f'NEW-B-{replica}', supplier_id=f'NEW-S-{replica}')
    inv.update(date=str(day+timedelta(days=1)), buyer_id=o['buyer_id'], supplier_id=o['supplier_id'], invoice_no=f'NEW-{replica}-INV')
    pay['date'] = str(day+timedelta(days=4))
    for n, r in enumerate(b['receipts']):
        r['date'] = str(day+timedelta(days=n+2))
    for line in [b['order_lines'][0], b['invoice_lines'][0]]:
        line.update(quantity=str(qty), unit_price=str(price), unit=unit)
    for line, amount in zip(b['receipt_lines'], (Decimal('6.25'), qty-Decimal('6.25')), strict=True):
        line.update(unit=unit, quantity=str(amount))
    b['context']['audit_date'] = '2026-10-30'
    comparisons = []
    doc_states = None
    expected = 'review_candidate'
    control = 'line_quantity'
    if variant in ('quantity_order', 'quantity_price'):
        b['invoice_lines'][0]['quantity'] = str(qty+increment)
        comparisons.extend([{'control': 'line_quantity', 'dimension': 'quantity', 'left': str(qty+increment), 'right': str(qty), 'unit': unit},
                            {'control': 'line_acceptance', 'dimension': 'quantity', 'left': str(qty+increment), 'right': str(qty), 'unit': unit}])
    if variant == 'quantity_acceptance':
        control = 'line_acceptance'
        b['receipt_lines'][1]['quantity'] = str(qty-Decimal('6.25')-increment)
        comparisons.append({'control': control, 'dimension': 'quantity', 'left': str(qty), 'right': str(qty-increment), 'unit': unit})
    if variant in ('price', 'quantity_price'):
        control = 'line_price'
        b['invoice_lines'][0]['unit_price'] = str(price+Decimal('.625'))
        comparisons.append({'control': control, 'dimension': 'unit_price', 'left': str(price+Decimal('.625')), 'right': str(price), 'unit': 'TRY'})
    if variant in ('approval_missing', 'research_missing', 'both_missing', 'documents_complete', 'documents_partial', 'research_before', 'same_day'):
        control = 'direct_documents'
        o.update(method='direct_22d', approval_reference='NEW: onay belgesi', market_research_reference='NEW: piyasa araştırması',
                 procurement_documents_complete=True, vat_basis='excluding_vat', limit_location='metropolitan',
                 limit_location_reference='NEW: idare sınıfı', direct_22d_branch='monetary',
                 special_limit_review='standard', limit_basis_reference='NEW: inceleme dayanağı')
        if variant in ('approval_missing', 'both_missing', 'documents_partial'):
            o['approval_reference'] = ''
        if variant in ('research_missing', 'both_missing'):
            o['market_research_reference'] = ''
        if variant == 'documents_complete':
            expected = 'no_signal'
        elif variant == 'documents_partial':
            o['procurement_documents_complete'] = False
            expected = 'insufficient_evidence'
        elif variant in ('research_before', 'same_day'):
            control = 'approval_research_sequence'
            o['approval_date'] = str(day)
            o['market_research_date'] = str(day-timedelta(days=2)) if variant == 'research_before' else str(day)
            expected = 'review_candidate' if variant == 'research_before' else 'insufficient_evidence'
        doc_states = {'approval_reference': 'present' if o['approval_reference'] else 'missing_reference',
                      'research_reference': 'present' if o['market_research_reference'] else 'missing_reference',
                      'extract_complete': o['procurement_documents_complete']}
    if variant == 'different_unit':
        b['invoice_lines'][0]['unit'] = 'UYUMSUZ-BIRIM'
        expected = 'insufficient_evidence'
    o['amount'] = str((qty*price).quantize(Decimal('.01')))
    inv['amount'] = pay['amount'] = str((Decimal(b['invoice_lines'][0]['quantity'])*Decimal(b['invoice_lines'][0]['unit_price'])).quantize(Decimal('.01')))
    b = ReviewRequest.model_validate(b).model_dump(mode='json', exclude_none=True)
    return b, {'control': control, 'expected': expected, 'comparisons': comparisons,
               'document_states': doc_states, 'label_origin': 'developer_by_construction'}


def generate(replicas=5, offset=0):
    if type(replicas) is not int or not 1 <= replicas <= 5 or type(offset) is not int or not 0 <= offset <= 1:
        raise ValueError('invalid_sample_parameters')
    items, labels = [], []
    for replica in range(replicas):
        for n, variant in enumerate(VARIANTS):
            body, label = case(variant, replica+offset)
            identity = f'G{replica:02}-{n:02}'
            domain = 'documents' if variant in VARIANTS[4:11] else 'lines'
            items.append({'id': identity, 'variant': variant, 'group_id': f'{domain}-{replica:02}', 'input': body})
            labels.append({'id': identity, **label})
    return items, labels
