import json

import pytest

from procurement_grounding import study
from procurement_grounding.core import reference_selection
from procurement_llm_study.core import MODEL_DIGEST, canonical, read, write


class FakeClient:
    calls = []
    def __init__(self, settings): pass
    def close(self): pass
    def verify_free(self): return {'model_digest': MODEL_DIGEST}
    def request(self, method, path, **kwargs):
        if path == '/api/version': return {'version': 'test-only-fake'}
        body = kwargs['json']; self.calls.append(body)
        payload = json.loads(body['messages'][1]['content'])
        if 'entries' in payload:
            output = reference_selection(payload)
        else:
            output = {'claims': [{'finding_id': f['id'], 'statement': 'Hesaplanan gözlem inceleme gerektiriyor. Asıl kayıtlar ve aktarımın tamlığı kontrol edilmelidir.',
                                  'fact_ids': f['fact_ids'], 'source_ids': f['source_ids']} for f in payload['findings']]}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': canonical(output)},
                'prompt_eval_count': 10, 'eval_count': 20}


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    FakeClient.calls = []
    monkeypatch.setattr(study, 'Client', FakeClient)
    study.prepare(tmp_path)
    return tmp_path


def test_new_cases_and_evidence_labels_do_not_enter_prompts(prepared):
    plan = read(prepared / 'plan.json')
    assert plan['cases'] == plan['distinct_inputs'] == 60
    assert plan['groups'] == plan['no_call_cases'] == 10
    assert plan['active_cases'] == 50
    assert plan['unique_requests'] < plan['case_generation_opportunities'] == 150
    assert all(r['control_matches'] for r in plan['preflight'])
    assert all(c['matches'] for r in plan['preflight'] for c in r['predicate_checks'])
    for request in read(prepared / 'requests.json'):
        body = canonical(request['body'])
        assert all(k not in body for k in ('label_origin', 'expected', 'G00-00', 'group_id', 'packet_sha256', 'analysis_sha256'))
    packets = read(prepared / 'packets.json')
    base = study.request_body(packets[0], 'schema_base')
    typed = study.request_body(packets[0], 'schema_typed')
    assert base['format'] == typed['format'] and base['options'] == typed['options']
    assert base['messages'][0] == typed['messages'][0]
    b, t = json.loads(base['messages'][1]['content']), json.loads(typed['messages'][1]['content'])
    t.pop('typed_evidence'); t.pop('typed_evidence_limits')
    assert b == t


def test_deduplication_preserves_every_case_without_new_observation_count(prepared):
    requests = read(prepared / 'requests.json')
    assert len({(r['arm'], r['body_sha256']) for r in requests}) == len(requests)
    assert sum(len(r['members']) for r in requests) == 150
    assert len({r['body_sha256'] for r in requests}) == len(requests)
    assignments = read(prepared / 'assignments.json')
    assert len(assignments) == 60 and sum(bool(v) for v in assignments.values()) == 50
    study.collect(prepared, FakeClient)
    assert len(FakeClient.calls) == len(requests)
    assert (prepared / 'raw_lock.json').exists() and not (prepared / 'report.json').exists()
    report = study.evaluate(prepared)
    assert report['actual_attempts'] == report['unique_requests'] == len(requests)
    assert report['primary']['unique_pairs'] == report['arms']['schema_base']['unique_requests']
    assert report['primary']['mean_difference'] == 0
    assert report['typed_template']['claims'] == 75
    assert report['typed_template']['typed_supported_claims'] == 60
    assert report['typed_template']['unclassified_claims'] == 15
    assert report['semantic_accuracy'] is report['legal_accuracy'] is report['human_readability'] is None
    assert report['expert_validated'] is report['independent_holdout'] is False
    assert study.verify(prepared)['verified']
    with pytest.raises(ValueError, match='outputs_already_locked'): study.collect(prepared, FakeClient)


def test_interrupted_unknown_attempt_not_retried_or_removed_from_denominator(prepared):
    first = read(prepared / 'requests.json')[0]
    write(prepared / 'intents' / (first['id']+'.json'), {'interrupted': True})
    study.collect(prepared, FakeClient)
    assert len(FakeClient.calls) == len(read(prepared / 'requests.json'))-1
    report = study.evaluate(prepared)
    arm = report['arms'][first['arm']]
    assert arm['contract_pass_unique'] == arm['unique_requests']-1
    assert arm['errors'] == {'interrupted_unknown_completion': 1}


def test_source_input_and_raw_tampering_are_detected(prepared):
    path = prepared / 'answers.json'; original = read(path)
    changed = list(original); changed[0] = {**changed[0], 'expected': 'changed'}
    write(path, changed)
    with pytest.raises(ValueError, match='prepared_file_changed'): study.verify_plan(prepared)
    write(path, original)
    study.collect(prepared, FakeClient); study.evaluate(prepared)
    path = next((prepared / 'responses').glob('*.json'))
    row = read(path); row['response']['message']['content'] = '{}'; write(path, row)
    with pytest.raises(ValueError, match='publication_file_changed'): study.verify(prepared)


def test_quantitative_flags_are_never_semantic_truth_labels(prepared):
    p = next(p for p in read(prepared/'packets.json') if p['typed']['entries'] and p['typed']['entries'][0]['dimension']=='quantity')
    fid = p['typed']['entries'][0]['finding_id']
    claim = {'finding_id': fid, 'statement': 'Fatura tutarı sipariş tutarını aşıyor. Kontrol ediniz.'}
    result = study.flags([claim], p)
    assert result['quantity_eligible'] == result['quantity_flags'] == 1
    assert 'accuracy' not in result and 'correct' not in result
