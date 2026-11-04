from copy import deepcopy
import json

import pytest

from procurement_llm_study import pipeline
from procurement_llm_study.checks import assess, lexical_probes
from procurement_llm_study.core import MODEL_DIGEST, canonical, generate, read, schedule, write


def payload():
    return {'findings': [{'id': 'A1', 'fact_ids': ['F1', 'F2'], 'source_ids': []}]}


def draft(statement='Fatura miktarı sipariş miktarını aşıyor. Belgelerin incelenmesi gerekir.'):
    return {'claims': [{'finding_id': 'A1', 'statement': statement,
                        'fact_ids': ['F1', 'F2'], 'source_ids': []}]}


class FakeClient:
    calls = []

    def __init__(self, settings):
        pass

    def close(self):
        pass

    def verify_free(self):
        return {'model_digest': MODEL_DIGEST}

    def request(self, method, path, **kwargs):
        if path == '/api/version':
            return {'version': 'fake-for-test'}
        body = kwargs['json']
        self.calls.append(body)
        p = json.loads(body['messages'][1]['content'])
        claims = [{'finding_id': f['id'], 'statement': 'Belge verileri inceleme işareti gösteriyor. Kaynak ilişkisi ayrıca incelenmelidir.',
                   'fact_ids': f['fact_ids'], 'source_ids': f['source_ids']} for f in p['findings']]
        return {'done': True, 'done_reason': 'stop', 'message': {'content': canonical({'claims': claims})},
                'prompt_eval_count': 100, 'eval_count': 50}


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    FakeClient.calls = []
    monkeypatch.setattr(pipeline, 'Client', FakeClient)
    pipeline.prepare(tmp_path)
    return tmp_path


def test_fixed_sample_has_unique_inputs_and_labels_outside_model_boundary():
    items, answers = generate()
    assert generate() == (items, answers)
    assert len(items) == len(answers) == 48
    assert len({i['group_id'] for i in items}) == 32
    assert len({i['input_sha256'] for i in items}) == 48
    assert all('expected' not in i['input'] for i in items)
    assert all(a['label_origin'] == 'developer_declared_by_construction' for a in answers)
    assert len(schedule(items)) == 144
    assert schedule(items)[:6] == [('L00-00', 'template'), ('L00-00', 'json'), ('L00-00', 'schema'),
                                 ('L00-01', 'template'), ('L00-01', 'schema'), ('L00-01', 'json')]


def test_correct_ids_do_not_prove_correct_units_and_probe_is_explicitly_limited():
    # Intentionally wrong unit in a quantity case; the old mechanical contract passes.
    parsed = draft('Fatura tutarı sipariş tutarını aşıyor. Belge ilişkisi ayrıca incelenmelidir.')
    assert assess(canonical(parsed), payload())['contract_ok']
    result = lexical_probes(parsed['claims'][0], payload()['findings'][0], {'family': 'line_quantity', 'variant': 'above'})
    assert result['quantity_money_word'] == {'eligible': True, 'flag': True}
    parsed['claims'][0]['statement'] = 'Fatura miktarı sipariş miktarını aşıyor. Belgeler incelenmelidir.'
    assert not lexical_probes(parsed['claims'][0], payload()['findings'][0], {'family': 'line_quantity', 'variant': 'above'})['quantity_money_word']['flag']


@pytest.mark.parametrize('mutation,error', [
    ('digits', 'numeric_prose_not_allowed'), ('source', 'citation_scope_mismatch'),
    ('coverage', 'finding_coverage_mismatch'), ('verdict', 'unsupported_legal_verdict_or_reference'),
])
def test_invalid_raw_outputs_remain_rejections(mutation, error):
    value = draft()
    if mutation == 'digits': value['claims'][0]['statement'] += ' 123'
    if mutation == 'source': value['claims'][0]['source_ids'] = ['TR-5018-33']
    if mutation == 'coverage': value['claims'] = []
    if mutation == 'verdict': value['claims'][0]['statement'] = 'Bu işlem kanuna aykırıdır ve ceza gerektirir.'
    result = assess(canonical(value), payload())
    assert not result['contract_ok'] and result['error'] == error


def test_duplicate_keys_and_duplicate_claims_are_not_silently_accepted():
    assert assess('{"claims":[],"claims":[]}', payload())['error'] == 'duplicate_json_key'
    value = draft(); value['claims'] *= 2
    assert assess(canonical(value), payload())['error'] == 'finding_coverage_mismatch'


def test_template_numeric_observation_does_not_get_llm_digit_contract():
    value = draft('Fatura miktarı 11 adet, sipariş miktarı 10 adettir.')
    assert assess(canonical(value), payload(), template=True)['contract_ok']
    assert not assess(canonical(value), payload())['contract_ok']


def test_probes_report_vocabulary_without_claiming_entailment():
    finding = payload()['findings'][0]
    context = {'family': 'direct_documents', 'variant': 'absent_complete'}
    claim = draft('Onay ve piyasa araştırması belgeleri eksik. Mevzuat dayanağı doğrulanmadı.')['claims'][0]
    flags = lexical_probes(claim, finding, context)
    assert flags['research_missing_pattern']['flag']
    # Negation still matches the vocabulary probe, by predeclared design.
    assert flags['law_words_without_source']['flag']
    claim['statement'] = 'Onay belgesi eksik. Piyasa araştırması belgesi incelenmelidir.'
    assert not lexical_probes(claim, finding, context)['research_missing_pattern']['flag']
    claim['statement'] = 'Kabul yapılmamış. Tam belgeler incelenmelidir.'
    assert lexical_probes(claim, finding, {'family': 'acceptance_timing', 'variant': 'absent_partial'})['negative_acceptance_pattern']['flag']


def test_request_difference_is_only_format_and_labels_do_not_leak(prepared):
    plan = read(prepared / 'plan.json')
    packet = read(prepared / 'payloads.json')[0]
    a, b = pipeline.request_body(plan, packet, 'json'), pipeline.request_body(plan, packet, 'schema')
    assert a.pop('format') == 'json'
    assert isinstance(b.pop('format'), dict)
    assert a == b
    text = canonical(a)
    assert all(key not in text for key in ('probe_context', 'permitted_sources', 'label_origin', 'L00-00'))
    assert plan['callable_cases_per_llm_arm'] == 36
    assert plan['no_call_cases_per_llm_arm'] == 12
    assert all(c['control_matches'] for c in plan['preflight_policy'])
    changed = [c for c in plan['preflight_policy'] if not c['source_policy_matches']]
    lookup = {r['id']: r for r in read(prepared / 'inputs.json')}
    # Preserve the v1 answers, which predate the now-verified budget provision.
    assert len(changed) == 16
    assert {lookup[c['id']]['family'] for c in changed} == {'payment_reconciliation', 'acceptance_timing'}


def test_full_mock_lifecycle_has_no_call_inflation_and_verifies_every_raw_file(prepared):
    pipeline.collect(prepared, client_factory=FakeClient)
    assert len(FakeClient.calls) == 72
    assert not (prepared / 'report.json').exists()
    report = pipeline.evaluate(prepared)
    assert report['semantic_accuracy'] is report['legal_accuracy'] is report['human_readability'] is None
    assert report['expert_validated'] is report['independent_holdout'] is False
    assert report['primary_paired']['cases'] == 36
    for arm in ('json', 'schema'):
        result = report['arms'][arm]
        assert result['actual_attempts'] == result['contract_ok'] == result['active_cases'] == 36
        assert result['no_call_cases'] == 12
    assert report['arms']['template']['actual_attempts'] == 0
    assert pipeline.verify(prepared)['verified']
    path = prepared / 'responses' / 'L00-00-schema.json'
    value = read(path); value['response']['message']['content'] = '{}'; write(path, value)
    with pytest.raises(ValueError, match='publication_file_changed'):
        pipeline.verify(prepared)


def test_interrupted_intent_is_not_retried_and_counts_in_failure_denominator(prepared):
    metadata = {'started_at': 'test'}
    write(prepared / 'intents' / 'L00-00-json.json', metadata)
    pipeline.collect(prepared, client_factory=FakeClient)
    assert len(FakeClient.calls) == 71
    report = pipeline.evaluate(prepared)
    result = report['arms']['json']
    assert result['active_cases'] == 36
    assert result['contract_ok'] == 35
    assert result['actual_attempts'] == 36  # includes one attempted/unknown completion
    assert result['fallback_cases'] == 1
    assert result['errors'] == {'interrupted_unknown_completion': 1}
    assert report['primary_paired']['schema_only_pass'] == 1


def test_failure_and_truncation_not_removed_from_paired_denominator():
    rows = [{'id': str(i), 'arm': arm, 'no_call': False, 'contract_ok': good}
            for i in range(2) for arm, good in [('json', False), ('schema', True)]]
    items = [{'id': str(i), 'group_id': 'one-related-group'} for i in range(2)]
    result = pipeline.paired_difference(rows, items)
    assert result['cases'] == 2 and result['groups'] == 1 and result['difference'] == 1
    assert result['cluster_interval_95'] == [1, 1]
    assert not assess(canonical(draft()), payload(), complete=False)['contract_ok']


def test_prepared_data_change_is_rejected_and_prepare_never_overwrites(prepared):
    with pytest.raises(ValueError, match='prepare_requires_empty_directory'):
        pipeline.prepare(prepared)
    path = prepared / 'answers.json'
    value = read(path); value[0]['expected'] = 'invented'; write(path, value)
    with pytest.raises(ValueError, match='prepared_file_changed'):
        pipeline.verify_plan(prepared)
