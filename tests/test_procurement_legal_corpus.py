from copy import deepcopy
import json
import shutil

import pytest

from procurement_legal.corpus import CORPUS_DIR, Corpus, CorpusError
from procurement_legal.limits import check_limit, split_pattern
from procurement_legal.schemas import ReviewRequest
from procurement_legal.sources import catalog
from tests.test_procurement_legal import case, controls, findings, run


def standard(data=None, corpus=None):
    body = ReviewRequest.model_validate(data or case())
    corpus = corpus or Corpus()
    sources = {s['id']: s for s in catalog(corpus)}
    return check_limit(body.orders[0], body.context, corpus, sources)


def test_all_pinned_files_and_selected_excerpts_match_official_snapshot():
    c = Corpus(); summary = c.summary()
    assert summary['verified_documents'] == summary['total_documents'] == 22
    assert summary['verified_excerpts'] == 40
    assert c.resolve('TR-DT-14', '2024-02-01')['status'] == 'verified'
    assert c.resolve('TR-DT-4', '2024-01-31')['status'] == 'no_version_at_date'
    assert c.resolve('TR-KGT-22-REPEALED', '2026-10-10')['status'] == 'repealed'
    assert c.resolve('TR-KGT-22-REPEALED', '2026-11-02')['status'] == 'beyond_verification_date'
    assert c.resolve('TR-5018-33', '2026-10-10')['status'] == 'verified'
    assert c.resolve('TR-213-230', '2026-10-10')['status'] == 'verified'
    assert c.resolve('TR-213-230', '1980-12-31')['status'] == 'no_version_at_date'
    assert c.resolve('TR-213-230', '1981-01-01')['status'] == 'verified'
    assert c.resolve('TR-GOODS-ACCEPTANCE', '2026-10-10')['status'] == 'verified'


@pytest.mark.parametrize('on,location,amount', [
    ('2025-02-01', 'metropolitan', '800366.00'), ('2026-01-31', 'other', '266618.00'),
    ('2026-02-01', 'metropolitan', '1021827.00'), ('2026-10-10', 'other', '340391.00')])
def test_limits_use_transaction_date_and_beneficiary_class(on, location, amount):
    result = Corpus().limit(on, location)
    assert result['status'] == 'verified' and result['amount'] == amount
    assert len(result['document_sha256']) == 64


@pytest.mark.parametrize('on,status', [('2025-01-31', 'no_version_at_date'), ('2026-11-02', 'beyond_verification_date'), ('2027-02-01', 'no_version_at_date')])
def test_no_latest_limit_fallback_for_missing_or_future_period(on, status):
    result = Corpus().limit(on, 'other')
    assert result['status'] == status and result['amount'] is None


def test_conflicting_intervals_are_never_resolved_by_row_order():
    c = Corpus()
    row = deepcopy(c.data['limits'][-1]); row['amount'] = '99999999.00'; c.data['limits'].insert(0, row)
    assert c.limit('2026-10-10', 'other')['status'] == 'ambiguous_versions'
    v = deepcopy(c.data['provisions']['TR-DT-14']['versions'][0])
    c.data['provisions']['TR-DT-14']['versions'].append(v)
    assert c.resolve('TR-DT-14', '2026-10-10')['status'] == 'ambiguous_versions'


def test_changed_registry_is_rejected_without_adopting_new_dates(tmp_path):
    shutil.copytree(CORPUS_DIR, tmp_path/'corpus')
    path = tmp_path/'corpus/registry.json'
    data = json.loads(path.read_text(encoding='utf-8')); data['limits'][-1]['amount'] = '99999999.00'
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(CorpusError, match='registry_hash_mismatch'): Corpus(path.parent)


def test_changed_official_file_blocks_only_its_evidence_and_no_unverified_money_is_used(tmp_path):
    root = tmp_path/'corpus'; shutil.copytree(CORPUS_DIR, root)
    file = root/'limit-teblig-2026.docx'; file.write_bytes(file.read_bytes()+b'changed')
    c = Corpus(root)
    assert c.documents['kik-limit-2026']['verified'] is False
    assert c.limit('2026-10-10', 'metropolitan')['status'] == 'integrity_failed'
    assert c.limit('2026-10-10', 'metropolitan')['amount'] is None
    assert c.limit('2025-10-10', 'metropolitan')['status'] == 'verified'
    assert standard(corpus=c)['status'] == 'insufficient_evidence'


def test_verified_unrelated_excerpt_or_old_amount_cannot_authorize_a_limit():
    c = Corpus()
    c.data['limits'][-1]['excerpt_ids'] = ['4734-5p3', '4734-69']
    assert c.limit('2026-10-10', 'other')['status'] == 'integrity_failed'
    c = Corpus(); c.data['limits'][-1]['amount'] = '266618.00'
    assert c.limit('2026-10-10', 'other')['amount'] is None
    c = Corpus(); c.data['provisions']['TR-DT-14']['versions'][0]['excerpt_ids'] = ['4734-5p3']
    assert c.resolve('TR-DT-14', '2026-10-10')['status'] == 'integrity_failed'


def test_same_version_label_cannot_combine_different_beneficiary_classes():
    data = case(); first = data['orders'][0]
    data['orders'].append({**first, 'id': 'O2', 'limit_location': 'other'})
    body = ReviewRequest.model_validate(data); c = Corpus(); sources = {s['id']: s for s in catalog(c)}
    checks = {o.id: check_limit(o, body.context, c, sources) for o in body.orders}
    checks['O2']['limit']['version_id'] = checks[first['id']]['limit']['version_id']
    assert split_pattern(body.orders, checks)['status'] == 'not_comparable'


@pytest.mark.parametrize('patch', [
    {'vat_basis': 'including_vat'}, {'vat_basis': 'unknown'}, {'limit_location': 'unknown'},
    {'limit_location_reference': ''}, {'direct_22d_branch': 'representation'},
    {'direct_22d_branch': 'unknown'}, {'special_limit_review': 'special'},
    {'special_limit_review': 'unknown'}, {'limit_basis_reference': ''}, {'currency': 'EUR'}])
def test_no_comparison_without_explicit_scope_vat_and_special_rule_evidence(patch):
    data = case(); data['orders'][0].update(patch)
    # Currency mismatch is an admissible source fact for the procurement check.
    assert standard(data)['status'] == 'insufficient_evidence'


def test_equality_is_not_exceedance_and_one_cent_exceedance_is_a_review_candidate():
    data = case(); data['orders'][0]['amount'] = '1021827.00'
    assert standard(data)['above_limit'] is False
    assert not findings(run(data), 'direct_22d_limit')
    data['orders'][0]['amount'] = '1021827.01'
    f = findings(run(data), 'direct_22d_limit')[0]
    assert f['status'] == 'review_candidate' and f['legal_verdict'] == 'not_determined'
    assert all(r['applicability']['temporal_status'] == 'verified' for r in f['legal_references'])


def test_audit_date_never_selects_the_limit():
    data = case(); data['orders'][0].update(date='2026-01-31', amount='900000.00')
    assert data['context']['audit_date'] == '2026-10-31'
    checked = standard(data)
    assert checked['above_limit'] is True and checked['limit']['amount'] == '800366.00'


def test_llm_gets_only_the_transaction_periods_source_excerpts():
    from procurement_legal.explanation import payload_for
    data = case(); data['orders'][0].update(date='2026-01-31', amount='900000.00')
    payload = payload_for(run(data))
    source = next(s for s in payload['sources'] if s['id'] == 'TR-LIMIT-22D')
    assert {e['id'] for e in source['source_excerpts']} == {'limit-2025-22d', 'limit-2025-start'}
    c = Corpus()
    assert source['document_sha256'] == [c.documents['kik-limit-2025']['sha256']]


def test_split_across_limit_update_is_not_combined_against_one_limit():
    data = case(); first = data['orders'][0]; first.update(date='2026-01-31', amount='600000.00')
    data['orders'].append({**first, 'id': 'O2', 'date': '2026-02-01'})
    result = run(data); pattern = findings(result, 'split_purchase')[0]['threshold_pattern']
    assert pattern['status'] == 'not_comparable'
    assert not findings(result, 'direct_22d_limit')


def test_each_below_but_combined_above_limit_remains_an_investigation_pattern():
    data = case(); first = data['orders'][0]; first.update(amount='600000.00')
    data['orders'].append({**first, 'id': 'O2', 'date': '2026-10-13'})
    result = run(data); pattern = findings(result, 'split_purchase')[0]['threshold_pattern']
    assert pattern['status'] == 'compared' and pattern['each_at_or_below'] and pattern['combined_above']
    assert pattern['purpose_proven'] is False and pattern['legal_verdict'] == 'not_determined'


def test_private_hospital_or_unknown_scope_does_not_get_a_public_procurement_limit():
    assert standard(case('private'))['status'] == 'not_applicable'
    assert standard(case('incomplete'))['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('country,scope,expected', [
    ('foreign', 'included', 'not_applicable'), ('TR', 'exempt', 'not_applicable'),
    ('unknown', 'included', 'insufficient_evidence'), ('TR', 'unknown', 'insufficient_evidence'),
])
def test_known_exclusion_and_unknown_scope_are_distinct(country, scope, expected):
    data = case(); data['context'].update(country=country, procurement_scope=scope)
    result = standard(data)
    assert result['status'] == expected and result['limit'] is result['above_limit'] is None


def test_22f_medical_branch_is_not_treated_as_22d_limit_exceedance():
    data = case(); data['orders'][0].update(method='direct_22f', amount='99999999.00')
    assert standard(data)['status'] == 'not_applicable'
    assert not findings(run(data), 'direct_22d_limit')
    assert controls(run(data))['direct_documents'] == 'no_signal'


def test_missing_approval_or_market_research_requires_complete_extract_before_candidate():
    data = case(); data['orders'][0]['approval_reference'] = ''
    f = findings(run(data), 'direct_documents')[0]
    assert f['legal_references'][0]['source_id'] == 'TR-DT-4'
    assert f['legal_references'][0]['applicability']['temporal_status'] == 'verified'
    data['orders'][0]['procurement_documents_complete'] = False
    assert controls(run(data))['direct_documents'] == 'insufficient_evidence'
    assert not findings(run(data), 'direct_documents')


def test_no_three_offer_requirement_or_compulsory_publication_is_invented():
    result = run(case())
    assert controls(result)['direct_documents'] == 'no_signal'
    assert not findings(result, 'direct_documents')
