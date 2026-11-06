"""Small fictional procurement examples, without patients or clinical decisions."""
from copy import deepcopy
from .scenarios import line_case


def hospital_examples(base):
    medical = deepcopy(base)
    medical['orders'][0].update(method='direct_22f', medical_category='device',
        medical_22f_reason='emergency', medical_reason_reference='DEMO: bildirilen ihtiyaç açıklaması',
        approval_date='2026-10-08', market_research_date='2026-10-09')
    incomplete = deepcopy(medical)
    incomplete['orders'][0].update(medical_category='unknown', medical_22f_reason='unknown', medical_reason_reference='')
    conditions = deepcopy(medical)
    conditions['orders'][0].update(medical_category='medicine', medical_22f_reason='unknown', medical_reason_reference='',
        medical_conditions_recorded=True, medical_stocking_condition='no', medical_emergency_condition='no',
        medical_stocking_reference='SENTETİK: stok/kullanım süresi açıklaması',
        medical_emergency_reference='SENTETİK: ihtiyaç açıklaması')
    sequence = deepcopy(base)
    sequence['orders'][0].update(approval_date='2026-10-09', market_research_date='2026-10-08')
    credit = line_case()
    credit['invoice_lines'][0]['quantity'] = '12'
    credit['invoices'][0]['amount'] = '120'
    credit['payments'] = []
    credit['invoices'].append({**credit['invoices'][0], 'id': 'credit', 'invoice_no': 'DEMO-CREDIT',
                               'date': '2026-10-07', 'amount': '20', 'status': 'credit'})
    credit['invoice_lines'].append({**credit['invoice_lines'][0], 'id': 'cl', 'invoice_id': 'credit',
        'kind': 'credit', 'quantity': '2', 'credit_for_line_id': credit['invoice_lines'][0]['id'],
        'credit_effect': 'quantity_correction'})
    return [
        {'id': 'medical_22f_review', 'title': 'Hastane · 22/f ürün ve gerekçe incelemesi', 'payload': medical},
        {'id': 'medical_22f_incomplete', 'title': 'Hastane · 22/f gerekçesi eksik', 'payload': incomplete},
        {'id': 'medical_22f_conditions', 'title': 'Hastane · stoklama ve aciliyet koşulları ayrı', 'payload': conditions},
        {'id': 'approval_sequence', 'title': 'Onaydan önce fiyat araştırması', 'payload': sequence},
        {'id': 'linked_quantity_credit', 'title': 'Bağlı alacak notu · net fatura miktarı', 'payload': credit},
    ]
