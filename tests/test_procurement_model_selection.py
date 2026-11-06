"""Benchmark controls: no paid fallback, silent repair, overwrites or success inflation."""
import json

import pytest

from procurement_reasoning import drafts
from research_tools import procurement_model_selection as study


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    monkeypatch.setattr(study, 'gpu', lambda: None)
    plan = study.prepare(tmp_path)
    return tmp_path, plan


def prose(context):
    prefix = drafts.CONTEXT_PREFIX if context['state'] == 'context_only' else drafts.CONDITIONAL_PREFIX
    return json.dumps({
        'case_summary': 'Bildirilen kayıtlardaki tutarsızlık asıl belgelerle incelenmelidir.',
        'rule_application': prefix + 'bildirilen olgular ve hükümdeki koşullar birlikte incelenmelidir.',
        'uncertainty': 'Eksik belge bağlantıları ve alternatif açıklamalar sonucu değiştirebilir.',
    }, ensure_ascii=False)


def test_real_api_contexts_include_identity_without_promoting_it(prepared):
    _, plan = prepared
    assert len(plan['cases']) == 6
    assert {c['context']['section'] for c in plan['cases']} == {'main', 'tender', 'contract', 'budget'}
    identity = next(c['context'] for c in plan['cases'] if c['id'] == 'identity_only')
    assert identity['state'] == 'context_only'
    assert identity['arguments'][0]['source_id'] == 'TR-213-230'
    assert all(not c['context']['legal_verdict_allowed'] for c in plan['cases'])


def test_locked_plan_detects_mutation_and_refuses_overwrite(prepared):
    folder, plan = prepared
    assert study.load_plan(folder) == plan
    with pytest.raises(ValueError, match='plan_already_exists'):
        study.prepare(folder)
    plan['cases'][0]['context']['observation'] = 'changed'
    study.write(folder / 'plan.json', plan)
    with pytest.raises(ValueError, match='plan_integrity'):
        study.load_plan(folder)


def test_provider_decoding_difference_keeps_same_evidence(prepared):
    context = prepared[1]['cases'][0]['context']
    _, local = study.request_for(context, 'ollama', 'local')
    _, cloud = study.request_for(context, 'evren', 'cloud')
    assert local['messages'] == cloud['messages']
    assert local['options']['seed'] == cloud['seed']
    assert local['options']['num_predict'] == cloud['max_tokens']
    assert cloud['response_format'] == {'type': 'json_object'}
    assert 'format' in local and 'format' not in cloud


@pytest.mark.parametrize('provider', ['ollama', 'evren'])
def test_truncation_and_returned_model_mismatch_never_pass(prepared, provider):
    context = prepared[1]['cases'][0]['context']
    data = {'model': 'different'}
    with pytest.raises(ValueError, match='returned_model_mismatch'):
        study.check_reply(data, provider, 'expected', context)
    model = 'expected' if provider == 'ollama' else 'deepseek-v4.1-flash'
    returned = model if provider == 'ollama' else study.EVREN_ROUTES[model]
    data = {'model': returned, 'done': True, 'done_reason': 'length',
            'choices': [{'finish_reason': 'length'}], 'usage': {'evren': {'routed_model': returned}}}
    with pytest.raises(ValueError, match='incomplete_generation'):
        study.check_reply(data, provider, model, context)


def test_completed_calls_remain_mechanical_only_and_cannot_be_repeated(prepared, monkeypatch):
    folder, plan = prepared
    class Fake:
        def __init__(self, settings):
            self.model = settings.model
            self.http = type('HTTP', (), {})()
        def verify_free(self):
            return {'local': True, 'model_digest': 'a' * 64}
        def request(self, method, path, **kwargs):
            context = json.loads(kwargs['json']['messages'][1]['content'])
            return {'model': self.model, 'done': True, 'done_reason': 'stop',
                    'message': {'content': prose(context)}, 'eval_count': 10, 'eval_duration': 1000000000}
        def close(self):
            pass
    monkeypatch.setattr(study, 'Client', Fake)
    provider, model = study.ARMS[0]
    rows = study.run(folder, provider, model)
    assert len(rows) == 6 and all(r['mechanical_pass'] for r in rows)
    stored = json.loads((folder / (provider + '-' + model.replace(':', '-')) / 'public_signals.json').read_text(encoding='utf-8'))
    assert stored['semantic_validation'] is stored['legal_validation'] is False
    assert stored['plan_sha256'] == plan['plan_sha256']
    with pytest.raises(FileExistsError):
        study.run(folder, provider, model)


def test_price_rejection_has_zero_generation_attempts_and_no_fallback(prepared, monkeypatch):
    folder, _ = prepared
    class Paid:
        def __init__(self, settings):
            pass
        def verify_free(self):
            raise ValueError('EVREN_not_free')
        def request(self, *args, **kwargs):
            pytest.fail('Generation must not be called')
        def close(self):
            pass
    monkeypatch.setattr(study, 'Client', Paid)
    rows = study.run(folder, 'evren', 'deepseek-v4.1-flash', 'private-key-path')
    assert len(rows) == 6
    assert all(r['attempts'] == 0 and not r['mechanical_pass'] for r in rows)
    assert all(r['failure_code'] == 'EVREN_not_free' for r in rows)
    assert 'private-key-path' not in '\n'.join(p.read_text(encoding='utf-8') for p in folder.rglob('*.json'))


def test_cloud_route_is_explicit_and_must_match_usage(prepared):
    context = prepared[1]['cases'][0]['context']
    route = study.EVREN_ROUTES['glm-5.3']
    data = {'model': route, 'usage': {'evren': {'routed_model': route}},
            'choices': [{'finish_reason': 'stop', 'message': {'content': prose(context)}}]}
    assert study.check_reply(data, 'evren', 'glm-5.3', context)['case_summary']
    data['usage']['evren']['routed_model'] = 'unknown/glm-5.3'
    with pytest.raises(ValueError, match='returned_model_mismatch'):
        study.check_reply(data, 'evren', 'glm-5.3', context)


def test_local_endpoint_rejects_remote_and_unknown_addresses(tmp_path):
    with pytest.raises(ValueError, match='unsupported_local_url'):
        study.prepare(tmp_path, 'https://example.com')


def test_report_never_counts_missing_calls_as_success(prepared):
    from research_tools.report_procurement_model_selection import summarize_phase
    summary, rows = summarize_phase(prepared[0])
    assert not rows
    assert all(a['recorded'] == a['original_mechanical_pass'] == a['secondary_mechanical_pass'] == 0
               for a in summary['arms'])


def test_report_rejects_changed_frozen_source(prepared):
    from research_tools.report_procurement_model_selection import summarize_phase
    folder, _ = prepared
    (folder / 'runner-frozen.py').write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match='frozen_source_integrity'):
        summarize_phase(folder)
