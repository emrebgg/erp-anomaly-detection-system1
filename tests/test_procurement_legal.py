"""Operational counterexamples and legal applicability are tested independently."""
from copy import deepcopy
from datetime import datetime

import pytest
from pydantic import ValidationError

from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_legal.sources import catalog


def case(name='consistent'):
    return deepcopy(next(e['payload'] for e in examples()['items'] if e['id'] == name))


def run(data):
    return analyze(ReviewRequest.model_validate(data))


def controls(result):
    return {c['id']: c['status'] for c in result['controls']}


def findings(result, control):
    return [f for f in result['findings'] if f['control'] == control]


def test_consistent_case_has_no_signal_without_claiming_compliance():
    result = run(case())
    assert set(controls(result).values()) == {'no_signal'}
    assert result['findings'] == []
    assert result['legal_validation'] is False and result['included_in_benchmark'] is False
    assert result['confirmed_violation_count'] is None and result['real_precision'] is None


def test_four_signals_are_grounded_in_records_and_never_legal_verdicts():
    result = run(case('public_signals'))
    assert {controls(result)[c] for c in ('invoice_repeat', 'payment_repeat', 'acceptance_before_payment', 'split_purchase')} == {'review_candidate'}
    assert controls(result)['direct_22d_limit'] == 'no_signal'
    evidence = {r['id'] for r in result['evidence']}
    facts = {f['id'] for f in result['facts']}
    for fact in result['facts']:
        assert fact['evidence_ids'] and set(fact['evidence_ids']) <= evidence
    for finding in result['findings']:
        assert set(finding['fact_ids']) <= facts and finding['legal_verdict'] == 'not_determined'
        for ref in finding['legal_references']:
            assert ref['applicability']['eligibility'] == 'candidate'
            assert ref['applicability']['temporal_status'] == ('verified' if ref['source_id'] in ('TR-213-230', 'TR-4734-5', 'TR-DT-14', 'TR-LIMIT-22D', 'TR-5018-33', 'TR-5018-71') else 'unverified')
            assert ref['applicability']['legal_conclusion_allowed'] is False


@pytest.mark.parametrize('field,value', [('supplier_id', 'OTHER'), ('buyer_id', 'OTHER'), ('invoice_no', 'OTHER'), ('date', '2025-10-12')])
def test_invoice_identity_is_not_just_equal_amount(field, value):
    data = case()
    data['invoices'].append({**data['invoices'][0], 'id': 'OTHER', field: value, 'order_id': None})
    assert not findings(run(data), 'invoice_repeat')


def test_missing_invoice_number_is_not_normal():
    data = case(); data['invoices'][0]['invoice_no'] = None
    assert controls(run(data))['invoice_repeat'] == 'insufficient_evidence'


def test_cancelled_invoice_is_not_duplicate_identity():
    data = case(); data['invoices'].append({**data['invoices'][0], 'id': 'OTHER', 'status': 'cancelled'})
    assert not findings(run(data), 'invoice_repeat')


@pytest.mark.parametrize('reference', [None, 'BANK-DEMO-1'])
def test_duplicate_or_missing_bank_reference_is_not_separate_cash(reference):
    data = case(); data['payments'].append({**data['payments'][0], 'id': 'P2', 'bank_reference': reference})
    result = run(data)
    assert controls(result)['payment_repeat'] == 'insufficient_evidence'
    assert all(f['status'] == 'insufficient_evidence' for f in findings(result, 'payment_repeat'))


def test_legitimate_installments_are_not_duplicate_payments():
    data = case(); data['payments'][0]['amount'] = '6000.00'
    data['payments'].append({**data['payments'][0], 'id': 'P2', 'bank_reference': 'BANK-DEMO-2'})
    assert not findings(run(data), 'payment_repeat')


def test_single_overpayment_is_detected_with_decimal_precision():
    data = case(); data['payments'][0]['amount'] = '12000.01'
    result = run(data)
    assert findings(result, 'payment_repeat')[0]['status'] == 'review_candidate'
    assert '12000.01 TRY' in {f['value'] for f in result['facts']}


def test_incomplete_payment_history_prevents_no_signal():
    data = case(); data['payments_complete'] = False
    assert controls(run(data))['payment_repeat'] == 'insufficient_evidence'


@pytest.mark.parametrize('change', ['currency', 'orphan', 'reversal'])
def test_currency_orphan_and_reversed_payment_need_mutual_evidence(change):
    data = case('public_signals')
    if change == 'currency': data['payments'][0]['currency'] = 'EUR'
    if change == 'orphan': data['payments'][0]['invoice_id'] = 'NOT-PRESENT'
    if change == 'reversal': data['payments'].append({**data['payments'][0], 'id': 'REV', 'status': 'reversed'})
    result = run(data)
    assert any(f['status'] == 'insufficient_evidence' for f in findings(result, 'payment_repeat'))
    assert not any(f['status'] == 'review_candidate' for f in findings(result, 'payment_repeat'))


def test_receipt_absence_only_counts_in_complete_extract():
    data = case(); data['receipts'] = []
    assert findings(run(data), 'acceptance_before_payment')[0]['status'] == 'review_candidate'
    data['receipts_complete'] = False
    assert findings(run(data), 'acceptance_before_payment')[0]['status'] == 'insufficient_evidence'


def test_late_or_rejected_acceptance_does_not_clear_earlier_payment():
    for change in ({'date': '2026-10-16'}, {'accepted': False}):
        data = case(); data['receipts'][0].update(change)
        assert findings(run(data), 'acceptance_before_payment')[0]['status'] == 'review_candidate'


def test_same_day_acceptance_cannot_prove_payment_order_without_times():
    data = case(); data['receipts'][0]['date'] = data['payments'][0]['date']
    result = run(data)
    assert findings(result, 'acceptance_before_payment')[0]['status'] == 'insufficient_evidence'
    assert controls(result)['acceptance_before_payment'] == 'insufficient_evidence'


@pytest.mark.parametrize('change', ['advance', 'unknown', 'cancelled_order'])
def test_advance_unknown_kind_and_cancelled_order_are_not_regular_settlement(change):
    data = case(); data['receipts'] = []
    if change == 'cancelled_order': data['orders'][0]['status'] = 'cancelled'
    else: data['payments'][0]['kind'] = change
    assert findings(run(data), 'acceptance_before_payment')[0]['status'] == 'insufficient_evidence'


def test_same_need_across_suppliers_triggers_with_explicit_standard_threshold():
    data = case(); data['orders'].append({**data['orders'][0], 'id': 'O2', 'supplier_id': 'OTHER', 'date': '2026-10-17'})
    result = run(data)
    assert findings(result, 'split_purchase')
    assert result['method']['monetary_threshold_applied'] is True
    assert result['method']['window_is_legal_deadline'] is False


@pytest.mark.parametrize('patch', [{'need_id': 'OTHER'}, {'buyer_id': 'OTHER'}, {'currency': 'EUR'}, {'date': '2026-10-18'}, {'method': 'direct_22f'}, {'status': 'cancelled'}])
def test_split_control_respects_needs_currency_window_method_and_cancellation(patch):
    data = case(); data['orders'].append({**data['orders'][0], 'id': 'O2', **patch})
    assert not findings(run(data), 'split_purchase')


def test_unknown_scope_and_foreign_records_never_become_turkish_legal_conclusions():
    for country, expected in [('TR', 'unknown'), ('foreign', 'out_of_scope'), ('unknown', 'unknown')]:
        data = case('public_signals'); data['context'].update(country=country, scope_reference='')
        result = run(data)
        for f in result['findings']:
            for r in f['legal_references']:
                if r['source_id'] != 'TR-213-230' or country != 'TR': assert r['applicability']['eligibility'] == expected
                assert r['applicability']['legal_conclusion_allowed'] is False


def test_private_hospital_keeps_signals_without_public_law_applicability():
    result = run(case('private'))
    assert {controls(result)[c] for c in ('invoice_repeat', 'payment_repeat', 'acceptance_before_payment', 'split_purchase')} == {'review_candidate'}
    assert controls(result)['direct_22d_limit'] == 'insufficient_evidence'
    for f in result['findings']:
        for r in f['legal_references']:
            if r['source_id'] != 'TR-213-230': assert r['applicability']['eligibility'] == 'out_of_scope'


def test_source_hashes_are_stable_card_hashes_not_document_hashes():
    a = catalog(); b = catalog()
    assert a == b and all(len(c['card_sha256']) == 64 for c in a)
    assert all(len(c['document_sha256']) == 64 for c in a)
    assert {c['id'] for c in a if c['temporal_validation']} == {'TR-213-230', 'TR-GOODS-ACCEPTANCE', 'TR-GOODS-COMMITTEE-6', 'TR-GOODS-COMMITTEE-7B', 'TR-4734-5', 'TR-4734-22F', 'TR-DT-4', 'TR-DT-14', 'TR-LIMIT-22D', 'TR-5018-33', 'TR-5018-71'}
    a[0]['summary'] = 'changed'; assert catalog() == b


@pytest.mark.parametrize('mutation', ['future', 'datetime', 'bool_money', 'nan', 'precision', 'duplicate_id', 'unknown_field', 'cross_supplier', 'too_many', 'private_budget'])
def test_invalid_and_ambiguous_input_is_rejected(mutation):
    data = case()
    if mutation == 'future': data['payments'][0]['date'] = '2026-11-01'
    if mutation == 'datetime': data['context']['audit_date'] = datetime(2026, 10, 31)
    if mutation == 'bool_money': data['invoices'][0]['amount'] = True
    if mutation == 'nan': data['invoices'][0]['amount'] = 'NaN'
    if mutation == 'precision': data['invoices'][0]['amount'] = '12000.001'
    if mutation == 'duplicate_id': data['invoices'] *= 2
    if mutation == 'unknown_field': data['actual_fraud'] = True
    if mutation == 'cross_supplier': data['orders'][0]['supplier_id'] = 'OTHER'
    if mutation == 'too_many': data['invoices'] = [{**data['invoices'][0], 'id': str(i)} for i in range(201)]
    if mutation == 'private_budget': data['context']['institution_type'] = 'private_hospital'
    with pytest.raises(ValidationError): ReviewRequest.model_validate(data)
