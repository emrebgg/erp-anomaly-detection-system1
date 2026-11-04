"""Freeze NEW V4 developer cases; historical V3 inputs/answers are never changed.

Expected answers below are authored explicitly, without calling the analyzer.
These are development regression cases, not independent expert annotations.
"""
from copy import deepcopy
from pathlib import Path
import hashlib
import json

from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_legal.scenarios import line_case


def build():
    base = deepcopy(next(e['payload'] for e in examples()['items'] if e['id'] == 'consistent'))
    medical = deepcopy(base)
    medical['orders'][0].update(method='direct_22f', medical_category='device',
        medical_22f_reason='emergency', medical_reason_reference='DEMO: gerekçe açıklaması')
    items, controls, policies = [], [], []

    def add(id, data, expected, policy=None):
        items.append({'id': id, 'input': ReviewRequest.model_validate(data).model_dump(mode='json', exclude_none=True)})
        controls.extend({'case_id': id, 'control': c, 'expected': s} for c, s in expected.items())
        if policy:
            c, sid, eligibility, temporal = policy
            policies.append({'case_id': id, 'control': c, 'source_id': sid, 'eligibility': eligibility, 'temporal_status': temporal})

    for id, patch, expected in [
        ('22f-device-emergency', {}, 'review_candidate'),
        ('22f-medicine-patient', {'medical_category': 'medicine', 'medical_22f_reason': 'patient_specific'}, 'review_candidate'),
        ('22f-medicine-emergency', {'medical_category': 'medicine'}, 'no_signal'),
        ('22f-prosthesis-patient', {'medical_category': 'prosthesis', 'medical_22f_reason': 'patient_specific'}, 'no_signal'),
        ('22f-unknown-product', {'medical_category': 'unknown'}, 'insufficient_evidence'),
        ('22f-missing-reference', {'medical_reason_reference': ''}, 'insufficient_evidence'),
        ('22f-test-consumable', {'medical_category': 'test_consumable'}, 'insufficient_evidence'),
    ]:
        data = deepcopy(medical); data['orders'][0].update(patch)
        add(id, data, {'medical_22f_basis': expected},
            ('medical_22f_basis', 'TR-4734-22F', 'candidate', 'verified') if expected == 'review_candidate' else None)
    for id, ctx in [('22f-exempt', {'procurement_scope': 'exempt'}), ('22f-foreign', {'country': 'foreign'}),
                    ('22f-unknown-scope', {'procurement_scope': 'unknown'})]:
        data = deepcopy(medical); data['context'].update(ctx)
        add(id, data, {'medical_22f_basis': 'insufficient_evidence'},
            ('medical_22f_basis', 'TR-4734-22F', 'unknown', 'verified') if id == '22f-unknown-scope' else None)
    data = deepcopy(medical); data['orders'][0]['date'] = '2008-12-04'
    add('22f-before-commencement', data, {'medical_22f_basis': 'insufficient_evidence'},
        ('medical_22f_basis', 'TR-4734-22F', 'candidate', 'unverified'))
    for id, approval, research, expected in [
        ('sequence-reversed', '2026-10-09', '2026-10-08', 'review_candidate'),
        ('sequence-ordered', '2026-10-08', '2026-10-09', 'no_signal'),
        ('sequence-same-day', '2026-10-08', '2026-10-08', 'insufficient_evidence'),
        ('sequence-missing-date', None, '2026-10-08', 'insufficient_evidence'),
        ('sequence-before-teblig', '2023-10-09', '2023-10-08', 'insufficient_evidence'),
    ]:
        data = deepcopy(base); data['orders'][0].update(approval_date=approval, market_research_date=research)
        add(id, data, {'approval_research_sequence': expected},
            ('approval_research_sequence', 'TR-DT-4', 'candidate', 'partial' if 'before' in id else 'verified') if id in ('sequence-reversed', 'sequence-before-teblig') else None)

    def credited(qty='2', effect='quantity_correction'):
        data = line_case(); data['payments'] = []
        data['invoice_lines'][0]['quantity'] = '12'; data['invoices'][0]['amount'] = '120'
        data['invoices'].append({**data['invoices'][0], 'id': 'ci', 'invoice_no': 'DEMO-CREDIT', 'date': '2026-10-06', 'status': 'credit', 'amount': '20'})
        data['invoice_lines'].append({**data['invoice_lines'][0], 'id': 'cl', 'invoice_id': 'ci', 'quantity': qty,
            'kind': 'credit', 'credit_for_line_id': 'il', 'credit_effect': effect})
        return data
    for id, qty, effect, credit_status, quantity_status in [
        ('credit-net-corrected', '2', 'quantity_correction', 'no_signal', 'no_signal'),
        ('credit-net-still-excess', '1', 'quantity_correction', 'no_signal', 'review_candidate'),
        ('credit-unknown-effect', '2', 'unknown', 'insufficient_evidence', 'insufficient_evidence'),
        ('credit-over-original', '13', 'quantity_correction', 'review_candidate', 'insufficient_evidence'),
    ]:
        add(id, credited(qty, effect), {'line_credit': credit_status, 'line_quantity': quantity_status})
    data = line_case()
    data['orders'].append({**data['orders'][0], 'id': 'other-order'})
    data['invoices'].append({**data['invoices'][0], 'id': 'ci', 'order_id': 'other-order', 'status': 'credit', 'invoice_no': 'DEMO-CREDIT'})
    add('credit-unrelated-header', data, {'line_quantity': 'no_signal', 'line_acceptance': 'no_signal', 'line_price': 'no_signal'})
    data = line_case()
    data['invoices'].append({**data['invoices'][0], 'id': 'ci', 'date': '2026-10-06', 'status': 'credit', 'invoice_no': 'DEMO-CREDIT'})
    add('credit-after-payment', data, {'line_acceptance': 'no_signal', 'line_quantity': 'insufficient_evidence'})
    data = line_case()
    data['receipts'].append({'id': 'future', 'order_id': 'o', 'date': '2026-10-20', 'accepted': True})
    data['receipt_lines'].append({**data['receipt_lines'][0], 'id': 'orphan', 'order_line_id': 'missing', 'receipt_id': 'future'})
    add('future-orphan-receipt', data, {'line_acceptance': 'no_signal'})
    directory = Path('procurement_legal/evaluation_cases')
    artifacts = {
        'inputs_v4_additions.json': {'synthetic': True, 'description': 'V4 developer additions; historical V3 set unchanged', 'items': items},
        'answers_v4_additions.json': {'expert_validated': False, 'independent_holdout': False, 'controls': controls, 'legal_reference_policy': policies},
    }
    for name, content in artifacts.items():
        path = directory/name
        path.write_text(json.dumps(content, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
        print(name, hashlib.sha256(path.read_bytes()).hexdigest())
    print('cases', len(items), 'controls', len(controls), 'legal_policy', len(policies))


if __name__ == '__main__':
    build()
