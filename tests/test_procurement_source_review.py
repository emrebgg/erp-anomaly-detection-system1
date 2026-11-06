"""Quote integrity tests, not source entailment or legal-accuracy labels."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import pytest

from payables_system2.protocol import canonical, digest
from procurement_reasoning import drafts
from research_tools import procurement_source_review as reviewer
from research_tools import procurement_source_review_study as study
from research_tools import audit_procurement_source_review as audit_tool

PLAN = Path(__file__).resolve().parents[1]/'docs/benchmarks/source_consistency_review_v1/plan.json'


@pytest.fixture
def payload():
    return study.read(PLAN)['items'][0]['payload']


def checked(payload):
    evidence = payload['evidence'][0]
    return {field: {'verdict': 'supported', 'draft_quote': payload['draft'][field],
                    'evidence': [{'evidence_id': evidence['id'], 'quote': evidence['text']}],
                    'reason': 'Bu bağlantı yalnız taşıma sözleşmesi testidir; model doğruluğu puanı değildir.'}
            for field in reviewer.FIELDS}


def test_all_controls_demonstrate_the_gap_and_do_not_leak_their_expected_role():
    plan = study.read(PLAN)
    assert len(plan['items']) == 18
    assert len([r for r in plan['items'] if r['variant'] == 'authored_error']) == 6
    for item in plan['items']:
        encoded = canonical(item['payload'])
        assert all(key not in encoded for key in ('authored_supported','authored_error','target_field','expected_verdict'))
        assert item['payload_sha256'] == digest(item['payload'])
        assert {e['kind'] for e in item['payload']['evidence']} >= {'official_excerpt','derived_application','calculated_fact'}
        # Reconstruct the production packet from the same six real API contexts.
    for case in study.contexts():
        good = study.supported(case['id']); bad, _ = study.mutation(case['id'], good)
        assert drafts.validate_prose(good, case['context'])
        assert drafts.validate_prose(bad, case['context'])


@pytest.mark.parametrize('mutation', ['missing_field','partial_claim','invented_quote','wrong_id','empty_evidence','duplicate_quote'])
def test_every_decision_requires_the_complete_claim_and_real_quotes(payload, mutation):
    value = checked(payload); field = reviewer.FIELDS[0]
    if mutation == 'missing_field':
        value.pop(field)
    elif mutation == 'partial_claim':
        value[field]['draft_quote'] = value[field]['draft_quote'][:20]
    elif mutation == 'invented_quote':
        value[field]['evidence'][0]['quote'] = 'Bu alıntı hiçbir kaynakta yer almamaktadır.'
    elif mutation == 'wrong_id':
        value[field]['evidence'][0]['evidence_id'] = 'another-case:source'
    elif mutation == 'empty_evidence':
        value[field]['evidence'] = []
    else:
        value[field]['evidence'] *= 2
    with pytest.raises(ValueError):
        reviewer.validate(json.dumps(value), payload)


def test_duplicate_json_key_is_not_silently_overwritten(payload):
    raw = json.dumps(checked(payload))
    with pytest.raises(ValueError, match='review_duplicate_key'):
        reviewer.validate(raw[:-1]+',"case_summary":{}}', payload)


def test_a_quote_link_is_mechanical_not_a_semantic_or_legal_pass(payload):
    assert reviewer.validate(json.dumps(checked(payload)), payload)
    class Fake:
        calls = []
        def __init__(self, settings):
            self.settings = settings
        def verify_free(self):
            return {'local': True, 'model_digest': 'a'*64}
        def request(self, method, path, **kwargs):
            self.calls.append(kwargs['json'])
            return {'model': self.settings.model, 'done': True, 'done_reason': 'stop',
                    'message': {'content': json.dumps(checked(payload))}}
        def close(self):
            pass
    row = reviewer.review(payload, *reviewer.ARMS[0], client_factory=Fake)
    assert row['mode'] == 'no_objection_reported' and row['attempts'] == 1
    assert row['legal_validation'] is row['semantic_validation'] is False
    assert json.loads(Fake.calls[0]['messages'][1]['content']) == payload


def test_free_verification_failure_prevents_generation(payload):
    class Paid:
        def __init__(self, settings):
            pass
        def verify_free(self):
            raise ValueError('not_verified_free')
        def request(self, *args, **kwargs):
            pytest.fail('No request allowed after failed free check')
        def close(self):
            pass
    result = reviewer.review(payload, *reviewer.ARMS[1], key_file='private-key-path', client_factory=Paid)
    assert result['attempts'] == 0 and result['mode'] == 'unavailable'
    assert 'private-key-path' not in canonical(result)


@pytest.mark.parametrize('provider,model,data', [
    ('ollama','gemma4:12b-it-q4_K_M',{'model':'another','done':True,'done_reason':'stop'}),
    ('ollama','gemma4:12b-it-q4_K_M',{'model':'gemma4:12b-it-q4_K_M','done':True,'done_reason':'length'}),
    ('evren','deepseek-v4.1-flash',{'model':'auto','choices':[{'finish_reason':'stop'}]}),
])
def test_model_switch_or_truncation_is_never_a_review(provider, model, data):
    with pytest.raises(ValueError):
        reviewer.reply_from(data, provider, model)


def test_tampered_plan_and_absent_calls_cannot_be_scored_as_success(tmp_path):
    plan = study.read(PLAN)
    study.write(tmp_path/'plan.json', plan)
    result = study.report(tmp_path)
    assert all(a['recorded_items'] == a['generation_attempts'] == 0 and not a['preliminary_gate_met'] for a in result['arms'])
    plan['items'][0]['payload']['draft']['case_summary'] = 'changed'
    study.write(tmp_path/'plan.json', plan)
    with pytest.raises(ValueError, match='review_plan_integrity'):
        study.report(tmp_path)


def test_published_real_responses_replay_offline_without_promoting_model_claims(monkeypatch):
    def no_network(*args, **kwargs):
        pytest.fail('Replaying recorded evidence must not contact a model')
    monkeypatch.setattr(reviewer, 'Client', no_network)
    folder = PLAN.parent
    assert study.report(folder) == study.read(folder/'results.json')
    audited = audit_tool.audit(folder)
    assert audited == study.read(folder/'audit.json')
    assert audited['records_audited'] == audited['generation_attempts'] == 36
    assert audited['api_calls_by_audit'] == audited['retries'] == audited['repairs'] == 0
    assert all(not a['preliminary_gate_met'] for a in study.read(folder/'results.json')['arms'])


@pytest.mark.parametrize('change,error', [
    ('request_seed', 'review_request_differs_from_plan'),
    ('failed_checks', 'review_failure_counted_as_judgment'),
    ('failed_raw', 'review_raw_response_changed'),
    ('missing_record', 'review_incomplete_or_extra_records'),
    ('paid_route', 'review_free_route'),
    ('frozen_code', 'review_frozen_file_changed'),
    ('missing_response', 'review_received_response_required'),
])
def test_completed_experiment_audit_rejects_relabelled_or_unbound_evidence(tmp_path, change, error):
    folder = tmp_path/'evidence'
    shutil.copytree(PLAN.parent, folder)
    path = folder/'ollama-gemma4-12b-it-q4_K_M/D001.json'
    row = study.read(path)
    if change == 'request_seed':
        row['request']['options']['seed'] += 1
        # Updating a row's self-hash does not make it a preregistered request.
        row['request_sha256'] = digest(row['request'])
        study.write(path, row)
    elif change == 'failed_checks':
        row['checks'] = study.read(path.with_name('D002.json'))['checks']
        study.write(path, row)
    elif change == 'failed_raw':
        row['raw_reply'] += ' '
        study.write(path, row)
    elif change == 'missing_record':
        path.unlink()
    elif change == 'paid_route':
        path = folder/'evren-deepseek-v4.1-flash/D001.json'
        row = study.read(path)
        row['verified_identity']['pricing']['prompt_token_price'] = 1.0
        study.write(path, row)
    elif change == 'missing_response':
        row.pop('response')
        row.pop('raw_reply')
        study.write(path, row)
    else:
        (folder/'reviewer-frozen.py').write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match=error):
        audit_tool.audit(folder)
