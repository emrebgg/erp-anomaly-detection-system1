import json
from pathlib import Path

import httpx
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from payables_system2 import VERSION, pipeline, service
from payables_system2.adapter import sample_population
from payables_system2.client import Client, ProviderError, Settings
from payables_system2.metrics import paired_report, summary
from payables_system2.protocol import hybrid_class, messages, validate_verdict


def payload(source='synb2b'):
    return {'source': source, 'supported_classes': ['normal', 'invoice_repeat', 'account_matching', 'outside'],
            'primary_record': {'primary_entity_type': 'invoice', 'primary_entity_id': 'I1'},
            'records': [{'table': 'transactions', 'record_id': 'I1', 'role': 'primary', 'fields': {'amount': 100}}]}


def answer(classification='invoice_repeat', identity='I1'):
    return {'classification': classification, 'evidence_refs': [{'table': 'transactions', 'record_id': identity}],
            'reason': 'Operational records support this assessment.', 'missing_information': []}


def rows():
    return pd.DataFrame([{'source': 'synb2b', 'cohort': 'synb2b_1', 'identity': str(i),
                          'score': score, 'threshold': .8, 'available': True,
                          'baseline_alarm': score >= .8,
                          'baseline_class': 'invoice_repeat' if score >= .8 else 'normal',
                          'stratum': 'alarm' if score >= .8 else 'review' if score >= .4 else 'low'}
                         for i, score in enumerate([.9, .85, .6, .55, .1, .05])])


def test_prompt_excludes_answers_and_model_output():
    content = messages(payload())
    assert len(content) == 2
    assert 'system1' not in content[1]['content']
    bad = payload()
    bad['records'][0]['fields']['ground_truth'] = 'invoice_repeat'
    with pytest.raises(ValueError): messages(bad)


def test_citation_and_modality_validation():
    assert validate_verdict(json.dumps(answer()), payload())['classification'] == 'invoice_repeat'
    with pytest.raises(ValueError): validate_verdict(json.dumps(answer(identity='HALLUCINATED')), payload())
    with pytest.raises(ValueError): validate_verdict(json.dumps(answer('payment_balance')), payload())
    empty = answer('normal'); empty['evidence_refs'] = []
    with pytest.raises(ValueError): validate_verdict(json.dumps(empty), payload())


def test_stratified_sampling_has_correct_weights_and_is_reproducible():
    frame = rows()
    chosen, cells = sample_population(frame, 3, 11)
    assert {r['stratum'] for r in chosen} == {'alarm', 'review', 'low'}
    assert all(r['inclusion_probability'] == .5 and r['weight'] == 2 for r in chosen)
    assert sum(c['sample'] for c in cells) == 3
    assert chosen == sample_population(frame, 3, 11)[0]
    with pytest.raises(ValueError): sample_population(frame, 2)


def test_hybrid_can_recover_below_threshold_and_preserves_abstentions_errors():
    row = rows().iloc[2].to_dict()
    assert row['baseline_class'] == 'normal'
    assert hybrid_class(row, {'status': 'ok', 'verdict': answer()}) == 'invoice_repeat'
    assert hybrid_class(row, {'status': 'ok', 'verdict': answer('insufficient_evidence')}) == 'normal'
    assert hybrid_class(row, {'status': 'error'}) == 'normal'
    low = rows().iloc[-1].to_dict()
    assert hybrid_class(low, {'status': 'ok', 'verdict': answer()}) == 'normal'


def test_paired_metrics_keep_failed_calls_and_positive_abstentions():
    chosen = []
    for i, (baseline, actual) in enumerate([('normal', 'invoice_repeat'), ('invoice_repeat', 'normal'), ('invoice_repeat', 'invoice_repeat')]):
        chosen.append({'sample_id': str(i), 'source': 'synb2b', 'cohort': 'c', 'identity': str(i),
                       'baseline_class': baseline, 'baseline_alarm': baseline != 'normal', 'score': .7,
                       'threshold': .8, 'available': True, 'weight': 10, 'routed': True})
    labels = {('c', str(i)): y for i, y in enumerate(['invoice_repeat', 'normal', 'invoice_repeat'])}
    responses = {'0': {'status': 'ok', 'verdict': answer()}, '1': {'status': 'ok', 'verdict': answer('normal')},
                 '2': {'status': 'error'}}
    result = paired_report(chosen, responses, labels)['synb2b']
    assert result['sample']['ml']['precision'] == .5
    assert result['sample']['ml']['recall'] == .5
    assert result['sample']['hybrid']['precision'] == result['sample']['hybrid']['recall'] == 1
    assert result['sample']['llm']['recall'] == .5
    assert result['sample']['llm']['records'] == 3
    assert result['population_estimates']['hybrid']['tp'] == 20
    assert result['technical_failures'] == 1
    assert result['changes']['recovered_targets'] == 1
    assert result['changes']['removed_false_alarms'] == 1
    with pytest.raises(ValueError): paired_report(chosen, {'0': responses['0']}, labels)


def test_scope_outside_alarms_count_as_false_positives():
    result = summary(['outside', 'invoice_repeat'], ['invoice_repeat', 'insufficient_evidence'])
    assert result['fp'] == result['fn'] == 1
    assert result['precision'] == result['recall'] == 0


def evren(tmp_path, handler):
    key_file = tmp_path/'secret.txt'
    key_file.write_text('SECRET_NOT_FOR_LOGS', encoding='utf-8')
    return Client(Settings('evren', 'model', str(key_file)), transport=httpx.MockTransport(handler))


def test_evren_never_accepts_terms_or_uses_unknown_paid_prices(tmp_path):
    calls = []
    def handler(request):
        calls.append((request.method, request.url.path))
        if request.url.path.endswith('status'): return httpx.Response(200, json={'accepted': False})
        raise AssertionError('No further request may happen before user accepts terms')
    client = evren(tmp_path, handler)
    with pytest.raises(ProviderError, match='TERMS_NOT_ACCEPTED'): client.verify_free()
    assert calls == [('GET', '/v1/terms/status')]
    client.close()


@pytest.mark.parametrize('price', [{}, {'prompt_token_price': 1, 'completion_token_price': 0},
                                    {'prompt_token_price': 0, 'completion_token_price': 0, 'free_until': '2020-01-01'}])
def test_evren_free_guard(tmp_path, price):
    def handler(request):
        if request.url.path.endswith('status'): return httpx.Response(200, json={'accepted': True})
        return httpx.Response(200, json={'data': [{'id': 'model', 'task': 'chat', 'pricing': price}]})
    client = evren(tmp_path, handler)
    with pytest.raises(ProviderError): client.verify_free()
    client.close()


def test_provider_errors_do_not_disclose_keys(tmp_path):
    client = evren(tmp_path, lambda _: httpx.Response(403, json={'error': 'SECRET_NOT_FOR_LOGS'}))
    with pytest.raises(ProviderError) as error: client.verify_free()
    assert str(error.value) == 'HTTP_403'
    assert 'SECRET' not in json.dumps(client.settings.public())
    client.close()


def test_local_client_uses_schema_and_no_api_key():
    captured = []
    def handler(request):
        captured.append(request)
        return httpx.Response(200, json={'done': True, 'done_reason': 'stop', 'model': 'local',
            'message': {'content': json.dumps(answer())}, 'prompt_eval_count': 12, 'eval_count': 20})
    client = Client(Settings('ollama', 'local'), transport=httpx.MockTransport(handler))
    response = client.infer(payload())
    body = json.loads(captured[0].content)
    assert body['think'] is False and body['format']['type'] == 'object'
    assert body['options']['num_predict'] == 700
    assert 'x-api-key' not in captured[0].headers
    assert response['usage']['input_tokens'] == 12
    client.close()


def test_full_workflow_has_no_label_read_until_after_inference_lock(tmp_path, monkeypatch):
    label_reads = []
    class FakePopulation:
        def __init__(self, root): self.rows = rows(); self.baseline_lock = 'frozen-ML'
        def payload(self, row): return payload()
        def labels(self):
            label_reads.append(True)
            return {('synb2b_1', str(i)): 'invoice_repeat' if i%2 else 'normal' for i in range(6)}
    class FakeClient:
        def verify_free(self): return {'model_digest': 'frozen-local', 'price': 0}
        def infer(self, _): return {'text': json.dumps(answer()), 'usage': {}, 'elapsed_seconds': .1}
    monkeypatch.setattr(pipeline, 'Population', FakePopulation)
    settings = Settings('ollama', 'local')
    pipeline.prepare(tmp_path, 'test', 6)
    destination = pipeline.run(tmp_path, 'test', settings, FakeClient())
    assert label_reads == [] and (destination/'inference_lock.json').exists()
    result = pipeline.evaluate(tmp_path, 'test', settings)
    assert label_reads == [True] and result['valid_answers'] == 6
    assert result['new_blind_test'] is result['population_exact_llm'] is False
    path = pipeline.publish(tmp_path, 'test', settings)
    assert path.exists() and service.reports(tmp_path)['reports'][0]['valid_answers'] == 6
    path.write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError): service.reports(tmp_path)


def test_report_endpoint_is_readonly_and_not_run_is_not_zero_success(tmp_path):
    app = FastAPI(); app.include_router(service.router(tmp_path)); client = TestClient(app)
    assert client.get('/api/payables-system2/reports').json() == {'version': VERSION, 'status': 'not_run', 'reports': []}
    assert client.post('/api/payables-system2/reports').status_code == 405


def test_frozen_plan_rejects_changed_payload(tmp_path, monkeypatch):
    class FakePopulation:
        def __init__(self, _): self.rows = rows(); self.baseline_lock = 'frozen'
        def payload(self, _): return payload()
    monkeypatch.setattr(pipeline, 'Population', FakePopulation)
    pipeline.prepare(tmp_path, 'test', 6)
    folder = pipeline.run_folder(tmp_path, 'test')
    (folder/'inputs.jsonl').write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='changed'): pipeline.check_plan(folder)
