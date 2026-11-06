"""Committee facts stay independent of signatures, payment and acceptance flags."""
from copy import deepcopy
from datetime import datetime
from io import BytesIO
import json

from openpyxl import load_workbook
from pydantic import ValidationError
import pytest

from procurement_legal.engine import analyze
from procurement_legal.explanation import payload_for
from procurement_grounding.runtime import explain
from procurement_legal.imports import HEADERS, preview
from procurement_legal.schemas import ReviewRequest
from procurement_reasoning.core import floor, packet
from procurement_desktop.validation import validate_snapshot


def case(**patch):
    receipt = {'id': 'R1', 'order_id': 'O1', 'date': '2024-06-10', 'accepted': True,
        'committee_recorded': True, 'committee_appointed_count': 3, 'committee_chair': 'yes',
        'committee_specialist': 'yes', 'committee_reserves': 'yes', 'committee_only_interim_inspectors': 'no',
        'committee_appointment_reference': 'PRIVATE-APPOINTMENT', 'committee_appointment_date': '2024-06-05',
        'committee_inspection_date': '2024-06-10', 'committee_attending_count': 3,
        'committee_attendance_reference': 'PRIVATE-ATTENDANCE', 'committee_notice_date': '2024-05-01',
        'committee_notice_reference': 'PRIVATE-NOTICE'}
    receipt.update(patch)
    return {'context': {'country': 'TR', 'institution_type': 'public_hospital', 'procurement_scope': 'included',
        'budget_scope': 'included', 'acceptance_scope': 'included', 'scope_reference': 'STATUS',
        'acceptance_scope_reference': 'GOODS-CONTRACT', 'audit_date': '2024-12-31', 'data_origin': 'synthetic_demo'},
        'orders': [{'id': 'O1', 'buyer_id': 'HOSPITAL', 'supplier_id': 'SUPPLIER', 'date': '2024-06-01',
                    'amount': '10000', 'currency': 'TRY', 'method': 'open', 'status': 'active'}],
        'receipts': [receipt]}


def run(value):
    return analyze(ReviewRequest.model_validate(value))


def states(result):
    return {r['id']: r['status'] for r in result['controls']}


@pytest.mark.parametrize('count', [0, 1, 2, 4, 6])
def test_invalid_appointed_count_is_review_candidate(count):
    result = run(case(committee_appointed_count=count, committee_attending_count=0))
    assert states(result)['goods_committee_formation'] == 'review_candidate'
    assert result['confirmed_violation_count'] is None


@pytest.mark.parametrize('count', [3, 5, 7])
def test_odd_count_and_roles_only_clear_selected_metadata(count):
    result = run(case(committee_appointed_count=count, committee_attending_count=count))
    assert states(result)['goods_committee_formation'] == 'no_signal'
    assert states(result)['goods_committee_attendance'] == 'no_signal'
    assert not [f for f in result['findings'] if f['control'].startswith('goods_committee_')]


@pytest.mark.parametrize('field,value', [('committee_chair', 'no'), ('committee_specialist', 'no'),
    ('committee_reserves', 'no'), ('committee_only_interim_inspectors', 'yes')])
def test_each_role_failure_has_its_own_grounded_facts(field, value):
    result = run(case(**{field: value}))
    assert states(result)['goods_committee_formation'] == 'review_candidate'
    entry = next(e for e in floor(result) if e['control'] == 'goods_committee_formation')
    assert entry['state'] == 'conditional_concern'
    assert {a['source_id'] for a in entry['arguments']} == {'TR-GOODS-COMMITTEE-6'}
    assert entry['arguments'][0]['source_excerpts']
    assert entry['legal_verdict'] == 'not_determined'


@pytest.mark.parametrize('count', [0, 1, 2])
def test_any_absent_member_is_a_signal_even_when_accepted(count):
    result = run(case(committee_attending_count=count))
    assert states(result)['goods_committee_attendance'] == 'review_candidate'
    entry = next(e for e in floor(result) if e['control'] == 'goods_committee_attendance')
    assert entry['state'] == 'conditional_concern'
    assert any(e['id'] == 'goods-7b' for e in entry['arguments'][0]['source_excerpts'])
    linked = {i for f in entry['facts'] for i in f['evidence_ids']}
    assert linked == {'O1', 'R1'}


def test_rejection_is_also_an_inspection_not_exempt_from_attendance():
    assert states(run(case(accepted=False, committee_attending_count=1)))['goods_committee_attendance'] == 'review_candidate'


@pytest.mark.parametrize('patch', [
    {'committee_attending_count': None}, {'committee_appointed_count': None},
    {'committee_appointed_count': 0, 'committee_attending_count': 0},
    {'committee_inspection_date': None}, {'committee_appointment_date': None},
    {'committee_attendance_reference': ''}, {'committee_appointment_reference': ''},
    {'committee_appointment_date': '2024-06-11'},
])
def test_unknown_or_unbound_attendance_is_not_zero_or_proven_absence(patch):
    value = case(committee_attending_count=1)
    value['receipts'][0].update(patch)
    assert states(run(value))['goods_committee_attendance'] == 'insufficient_evidence'


@pytest.mark.parametrize('patch', [
    {'committee_notice_date': None}, {'committee_notice_reference': ''},
    {'committee_appointment_date': None}, {'committee_appointment_reference': ''},
    {'committee_notice_date': '2005-07-21'},
])
def test_formation_requires_transition_and_appointment_evidence(patch):
    assert states(run(case(committee_chair='no', **patch)))['goods_committee_formation'] == 'insufficient_evidence'


@pytest.mark.parametrize('chair,expected', [('yes', 'no_signal'), ('no', 'review_candidate'), ('unknown', 'insufficient_evidence')])
def test_appointment_before_notice_does_not_invent_a_statutory_sequence(chair, expected):
    value = case(committee_appointment_date='2024-04-20', committee_notice_date='2024-05-01', committee_chair=chair)
    result = run(value)
    assert states(result)['goods_committee_formation'] == expected
    assert states(result)['goods_committee_attendance'] == 'no_signal'
    if expected == 'review_candidate':
        entry = next(e for e in floor(result) if e['control'] == 'goods_committee_formation')
        assert entry['state'] == 'conditional_concern'
        assert entry['arguments'][0]['applicability']['temporal_status'] == 'verified'


def test_pre_amendment_notice_explains_transition_instead_of_requesting_today_rule():
    result = run(case(committee_notice_date='2005-07-21', committee_chair='no'))
    finding = next(f for f in result['findings'] if f['control'] == 'goods_committee_formation')
    assert finding['status'] == 'insufficient_evidence'
    assert 'geçiş hükmü' in finding['observation']
    assert any('eski kuruluş kuralı' in text for text in finding['missing_information'])


def test_missing_inspection_date_has_a_specific_gap_and_no_legal_concern():
    result = run(case(committee_inspection_date=None, committee_attending_count=1))
    finding = next(f for f in result['findings'] if f['control'] == 'goods_committee_attendance')
    assert finding['status'] == 'insufficient_evidence'
    assert 'muayene tarihi bildirilmedi' in finding['observation']
    assert next(e for e in floor(result) if e['control'] == 'goods_committee_attendance')['state'] == 'insufficient_basis'


def test_reported_zero_commission_is_not_called_missing_or_full_attendance():
    result = run(case(committee_appointed_count=0, committee_attending_count=0))
    finding = next(f for f in result['findings'] if f['control'] == 'goods_committee_attendance')
    assert finding['status'] == 'insufficient_evidence' and 'sıfır bildirilmiş' in finding['observation']
    assert states(result)['goods_committee_formation'] == 'review_candidate'
    assert any(f['value'] == '0' for f in result['facts'] if f['label'] == 'Görevlendirilen aktif üye sayısı')


def test_attendance_does_not_depend_on_formation_notice_or_role_completeness():
    value = case(committee_notice_date=None, committee_chair='unknown', committee_attending_count=1)
    assert states(run(value))['goods_committee_attendance'] == 'review_candidate'
    assert states(run(value))['goods_committee_formation'] == 'insufficient_evidence'


def test_a_known_formation_failure_remains_visible_with_other_unknowns():
    assert states(run(case(committee_chair='no', committee_specialist='unknown')))['goods_committee_formation'] == 'review_candidate'


@pytest.mark.parametrize('method', ['direct_22d', 'direct_22f', 'other', 'unknown'])
def test_non_open_methods_never_receive_a_committee_violation_candidate(method):
    value = case(committee_attending_count=1)
    value['orders'][0]['method'] = method
    result = run(value)
    assert states(result)['goods_committee_attendance'] == 'insufficient_evidence'
    assert not [f for f in result['findings'] if f['control'].startswith('goods_committee_') and f['status'] == 'review_candidate']


@pytest.mark.parametrize('patch', [
    {'country': 'foreign'}, {'institution_type': 'private_company', 'budget_scope': 'exempt'},
    {'acceptance_scope': 'unknown'}, {'acceptance_scope': 'exempt'},
    {'procurement_scope': 'unknown'}, {'acceptance_scope_reference': ''},
])
def test_scope_gate_precedes_reported_absence(patch):
    value = case(committee_attending_count=1); value['context'].update(patch)
    assert states(run(value))['goods_committee_attendance'] != 'review_candidate'


def test_missing_order_and_cancelled_order_never_enter_candidates():
    value = case(committee_attending_count=1);value['orders'] = []
    assert states(run(value))['goods_committee_attendance'] == 'insufficient_evidence'
    value = case(committee_attending_count=1);value['orders'][0]['status'] = 'cancelled'
    assert not [f for f in run(value)['findings'] if f['control'].startswith('goods_committee_')]


def test_out_of_observed_source_dates_cannot_generate_legal_concern():
    value = case(committee_attending_count=1, committee_inspection_date='2026-11-02')
    value['context']['audit_date'] = '2026-11-06'
    result = run(value)
    assert states(result)['goods_committee_attendance'] == 'insufficient_evidence'
    assert all(e['state'] != 'conditional_concern' for e in floor(result) if e['control'] == 'goods_committee_attendance')


def test_old_receipt_without_opt_in_has_no_committee_controls():
    value = case(); value['receipts'][0] = {k: v for k, v in value['receipts'][0].items() if not k.startswith('committee_')}
    assert not set(states(run(value))).intersection({'goods_committee_formation', 'goods_committee_attendance'})


@pytest.mark.parametrize('patch', [{'committee_recorded': False}, {'committee_appointed_count': True},
    {'committee_appointed_count': '3'}, {'committee_attending_count': 1.5}, {'committee_attending_count': -1},
    {'committee_attending_count': 4}, {'committee_appointed_count': 200}, {'committee_chair': True},
    {'committee_appointment_reference': 'x' * 241}, {'committee_inspection_date': '2025-01-01'},
    {'committee_notice_date': datetime(2024, 5, 1)}])
def test_malformed_or_unacknowledged_committee_data_is_rejected(patch):
    with pytest.raises(ValidationError):
        ReviewRequest.model_validate(case(**patch))


def test_independent_receipts_do_not_borrow_attendance_or_role_information():
    value = case(committee_attending_count=None)
    row = deepcopy(case(committee_attending_count=1)['receipts'][0]);row['id'] = 'R2'
    value['receipts'].append(row)
    result = run(value)
    fs = [f for f in result['findings'] if f['control'] == 'goods_committee_attendance']
    assert [f['status'] for f in fs] == ['insufficient_evidence', 'review_candidate']
    assert [f['evidence_ids'] for f in result['facts'] if f['label'] == 'Bu muayeneye fiilen katılan yetkili üye sayısı'] == [['R1', 'O1'], ['R2', 'O1']]


def test_private_references_are_evidence_but_not_sent_to_model():
    result = run(case(committee_attending_count=1))
    assert 'PRIVATE-ATTENDANCE' in json.dumps(result['evidence'])
    payloads = json.dumps([payload_for(result), packet(floor(result))], ensure_ascii=False)
    assert 'PRIVATE-' not in payloads
    assert 'goods-7b' in payloads


def test_current_snapshot_recomputes_and_detects_changed_attendance():
    value = ReviewRequest.model_validate(case(committee_attending_count=1)).model_dump(mode='json')
    result = run(value); generated = explain(result, 'template')
    result['explanation'] = {'mode': 'template_only', 'claims': generated['claims'],
        'generation_method': 'bounded_evidence', 'legal_validation': False, 'semantic_validation': False}
    snapshot = {'input': value, 'result': result}
    assert validate_snapshot(snapshot) == snapshot
    corrupted = deepcopy(snapshot);corrupted['input']['receipts'][0]['committee_attending_count'] = 3
    with pytest.raises(ValueError, match='snapshot_calculation_mismatch'):
        validate_snapshot(corrupted)


def test_json_import_preserves_actual_zero_without_calling_a_model():
    value = ReviewRequest.model_validate(case(committee_attending_count=0)).model_dump(mode='json', exclude_none=True)
    parsed = preview(json.dumps(value).encode(), 'committee.json')
    assert parsed['input']['receipts'] == value['receipts']
    assert parsed['llm_called'] is False


def test_excel_import_supports_committee_headers_and_explicit_dates():
    value = ReviewRequest.model_validate(case(committee_attending_count=1)).model_dump(mode='json', exclude_none=True)
    book = load_workbook('procurement_legal/templates/satin-alma-sentetik-ornek.xlsx')
    sheet = book['Kabuller']
    for row in sheet:
        for cell in row: cell.value = None
    receipt = value['receipts'][0]
    for column, (key, v) in enumerate(receipt.items(), 1):
        sheet.cell(1, column, HEADERS.get(key, key));sheet.cell(2, column, 'Evet' if key == 'committee_recorded' else v)
    stream = BytesIO();book.save(stream);book.close()
    parsed = preview(stream.getvalue(), 'committee.xlsx')
    assert parsed['input']['receipts'] == [receipt]
