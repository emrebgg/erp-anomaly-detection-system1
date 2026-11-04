from copy import deepcopy
import json
import shutil

import pytest
from pydantic import ValidationError

from procurement_legal.corpus import Corpus, CORPUS_DIR
from procurement_legal.explanation import payload_for
from procurement_legal.medical_controls import evaluate_medical
from procurement_legal.schemas import ReviewRequest
from procurement_legal.sources import catalog
from tests.test_procurement_legal import case, run, controls, findings


def medical(category='medicine', reason='emergency'):
    data = case()
    data['orders'][0].update(method='direct_22f', medical_category=category,
        medical_22f_reason=reason, medical_reason_reference='CONFIDENTIAL-REFERENCE')
    return data


@pytest.mark.parametrize('category,reason', [
    ('medicine', 'emergency'), ('blood_product', 'non_stockable'),
    ('orthosis', 'patient_specific'), ('prosthesis', 'patient_specific'), ('medical_consumable', 'patient_specific')])
def test_22f_matching_metadata_is_no_signal_without_legal_approval(category, reason):
    result = run(medical(category, reason))
    assert controls(result)['medical_22f_basis'] == 'no_signal'
    assert result['confirmed_violation_count'] is None and result['legal_validation'] is False


@pytest.mark.parametrize('category,reason', [
    ('unknown', 'emergency'), ('mixed', 'patient_specific'), ('medicine', 'unknown'),
    ('medicine', 'other'), ('test_consumable', 'emergency'), ('device', 'test_consumable')])
def test_unknown_or_interpretive_metadata_requires_expert_evidence(category, reason):
    result = run(medical(category, reason))
    assert controls(result)['medical_22f_basis'] == 'insufficient_evidence'
    assert findings(result, 'medical_22f_basis')[0]['missing_information']


@pytest.mark.parametrize('category,reason', [('device', 'emergency'), ('non_medical', 'non_stockable'), ('medicine', 'patient_specific')])
def test_explicit_mismatch_is_review_candidate_with_dated_source(category, reason):
    result = run(medical(category, reason)); finding = findings(result, 'medical_22f_basis')[0]
    assert finding['status'] == 'review_candidate' and finding['legal_verdict'] == 'not_determined'
    ref = finding['legal_references'][0]
    assert ref['source_id'] == 'TR-4734-22F' and ref['applicability']['temporal_status'] == 'verified'
    assert ref['connection'] and finding['fact_ids']
    payload = payload_for(result)
    assert 'CONFIDENTIAL-REFERENCE' not in json.dumps(payload)
    assert {s['id'] for s in payload['sources']} == {'TR-4734-22F'}


def test_missing_reference_is_not_treated_as_a_new_mandatory_document():
    data = medical(); data['orders'][0]['medical_reason_reference'] = ''
    assert controls(run(data))['medical_22f_basis'] == 'insufficient_evidence'


@pytest.mark.parametrize('context', [{'country': 'foreign'}, {'procurement_scope': 'exempt'}, {'procurement_scope': 'unknown'}])
def test_22f_scope_gate_never_creates_unsupported_candidate(context):
    data = medical('device'); data['context'].update(context)
    result = run(data)
    assert controls(result)['medical_22f_basis'] == 'insufficient_evidence'
    assert not any(s['id'] == 'TR-4734-22F' for s in payload_for(result)['sources'])
    if 'unknown' not in context.values():
        assert not findings(result, 'medical_22f_basis')


def test_cancelled_and_non22f_orders_do_not_receive_medical_control():
    data = medical(); data['orders'][0]['status'] = 'cancelled'
    assert 'medical_22f_basis' not in controls(run(data))
    assert 'medical_22f_basis' not in controls(run(case()))


@pytest.mark.parametrize('approval,research,status', [
    ('2026-10-08', '2026-10-09', 'no_signal'),
    ('2026-10-09', '2026-10-08', 'review_candidate'),
    ('2026-10-08', '2026-10-08', 'insufficient_evidence'),
    (None, '2026-10-08', 'insufficient_evidence')])
def test_document_sequence_uses_days_and_never_invents_hours(approval, research, status):
    data = case(); data['orders'][0].update(approval_date=approval, market_research_date=research)
    assert controls(run(data))['approval_research_sequence'] == status


def test_missing_document_reference_and_unverified_dates_abstain():
    data = case(); order = data['orders'][0]
    order.update(approval_date='2026-10-08', market_research_date='2026-10-09', approval_reference='')
    assert controls(run(data))['approval_research_sequence'] == 'insufficient_evidence'
    order.update(approval_reference='demo', approval_date='2023-10-08', market_research_date='2023-10-09')
    assert controls(run(data))['approval_research_sequence'] == 'insufficient_evidence'


@pytest.mark.parametrize('field,value', [('approval_date','2026-11-01'), ('market_research_date','2026-10-09T12:00:00')])
def test_future_document_and_timestamp_rejected(field, value):
    data = case(); data['orders'][0][field] = value
    with pytest.raises(ValidationError): ReviewRequest.model_validate(data)


def test_22f_commencement_is_publication_not_acceptance_or_other_articles_delay():
    c = Corpus()
    for day in ('2008-11-20', '2008-12-04'):
        assert c.resolve('TR-4734-22F', day)['status'] == 'no_version_at_date'
    resolved = c.resolve('TR-4734-22F', '2008-12-05')
    assert resolved['status'] == 'verified' and len(resolved['document_sha256']) == 2
    assert set(resolved['excerpt_ids']) == {'4734-22f', '5812-publication', '5812-8f', '5812-35'}
    assert '5/12/2008' in c.excerpts['5812-publication']['text']
    assert c.resolve('TR-4734-22F', '2026-11-02')['status'] == 'beyond_verification_date'
    c.data['provisions']['TR-4734-22F']['versions'][0]['excerpt_ids'] = ['4734-5p3', '5812-35']
    assert c.resolve('TR-4734-22F', '2026-10-01')['status'] == 'integrity_failed'


def test_corrupted_5812_blocks_medical_rule_and_llm_grounding(tmp_path, monkeypatch):
    root = tmp_path/'corpus'; shutil.copytree(CORPUS_DIR, root)
    p = root/'tbmm-5812.pdf'; p.write_bytes(p.read_bytes()+b'changed')
    corpus = Corpus(root); body = ReviewRequest.model_validate(medical('device'))
    snapshot = deepcopy(body.model_dump())
    checks = evaluate_medical(body, corpus, {s['id']: s for s in catalog(corpus)})
    assert checks[0]['status'] == 'insufficient_evidence'
    assert corpus.resolve('TR-4734-22F', '2026-10-10')['status'] == 'integrity_failed'
    assert body.model_dump() == snapshot
    monkeypatch.setattr('procurement_legal.engine.Corpus', lambda: corpus)
    result = run(medical('device'))
    assert not any(s['id'] == 'TR-4734-22F' for s in payload_for(result)['sources'])
