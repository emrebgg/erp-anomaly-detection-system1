"""Small, visibly synthetic cases. No patient or actual supplier data."""
from copy import deepcopy
from .committee_examples import committee_examples
from .scenarios import line_examples
from .hospital_scenarios import hospital_examples
from . import VERSION


def examples():
    base = {
        'context': {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
                    'budget_scope': 'included', 'scope_reference': 'DEMO: varsayımsal kurum kapsam belgesi',
                    'audit_date': '2026-10-31', 'data_origin': 'synthetic_demo'},
        'invoices': [{'id': 'INV-1', 'buyer_id': 'HOSPITAL-DEMO', 'supplier_id': 'SUPPLIER-DEMO',
                      'invoice_no': 'DEMO20260001', 'date': '2026-10-12', 'amount': '12000.00',
                      'currency': 'TRY', 'order_id': 'ORDER-1'}],
        'payments': [{'id': 'PAY-1', 'invoice_id': 'INV-1', 'date': '2026-10-15', 'amount': '12000.00',
                      'currency': 'TRY', 'bank_reference': 'BANK-DEMO-1', 'kind': 'settlement'}],
        'orders': [{'id': 'ORDER-1', 'buyer_id': 'HOSPITAL-DEMO', 'supplier_id': 'SUPPLIER-DEMO',
                    'date': '2026-10-10', 'amount': '12000.00', 'currency': 'TRY', 'need_id': 'NEED-DEMO',
                    'method': 'direct_22d', 'vat_basis': 'excluding_vat', 'limit_location': 'metropolitan',
                    'limit_location_reference': 'DEMO: adına alım yapılan idare büyükşehir sınırında',
                    'direct_22d_branch': 'monetary', 'special_limit_review': 'standard',
                    'limit_basis_reference': 'DEMO: standart limit ve KDV hariç tutar incelemesi',
                    'approval_reference': 'DEMO-APPROVAL-1', 'market_research_reference': 'DEMO-RESEARCH-1',
                    'procurement_documents_complete': True}],
        'receipts': [{'id': 'ACCEPT-1', 'order_id': 'ORDER-1', 'date': '2026-10-14', 'accepted': True}],
        'receipts_complete': True, 'payments_complete': True, 'provider': 'template',
    }
    risky = deepcopy(base)
    risky['invoices'].append({**base['invoices'][0], 'id': 'INV-2'})
    risky['payments'].append({**base['payments'][0], 'id': 'PAY-2', 'date': '2026-10-16', 'bank_reference': 'BANK-DEMO-2'})
    risky['receipts'] = []
    risky['orders'].append({**base['orders'][0], 'id': 'ORDER-2', 'date': '2026-10-13'})
    private = deepcopy(risky)
    private['context'].update(institution_type='private_hospital', procurement_scope='exempt', budget_scope='exempt',
                              scope_reference='DEMO: özel hastane, kamu ihale kapsamı dışında varsayımı')
    incomplete = deepcopy(base)
    incomplete['receipts'] = []
    incomplete['receipts_complete'] = False
    incomplete['payments'][0]['bank_reference'] = None
    incomplete['context'].update(procurement_scope='unknown', budget_scope='unknown', scope_reference='')
    limit = deepcopy(base)
    limit['orders'][0]['amount'] = '1100000.00'
    return {'version': VERSION, 'items': [
        {'id': 'public_signals', 'title': 'Kamu hastanesi · dört kontrol işareti', 'payload': risky},
        {'id': 'consistent', 'title': 'Eşleşen belgeler · kontrol karşılaştırması', 'payload': base},
        {'id': 'incomplete', 'title': 'Eksik belgeler · değerlendirme sınırı', 'payload': incomplete},
        {'id': 'private', 'title': 'Özel hastane · kamu mevzuatı kapsam ayrımı', 'payload': private},
        {'id': 'dated_limit', 'title': '2026 standart limitini aşan 22/d alımı', 'payload': limit},
        *line_examples(),
        *hospital_examples(base),
        *committee_examples(base),
    ]}
