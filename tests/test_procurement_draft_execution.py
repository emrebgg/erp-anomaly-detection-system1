"""Decoder regressions and explicit local execution profiles; no quality score."""
from copy import deepcopy
import re

import pytest
from fastapi.testclient import TestClient
from payables_system2.protocol import digest
from procurement_desktop.app import create_app
from procurement_reasoning import drafts
from tests.test_procurement_model_drafts import FakeClient, base, body


@pytest.mark.parametrize('state', ['conditional_concern', 'context_only'])
def test_decoder_cannot_swallow_a_json_boundary_or_an_extra_note(state):
    context = {'state': state}
    properties = drafts.schema(context)['properties']
    prefix = drafts.CONDITIONAL_PREFIX if state == 'conditional_concern' else drafts.CONTEXT_PREFIX
    for field, schema in properties.items():
        text = (prefix if field == 'rule_application' else '') + 'Türkçe olgular ve eksik belgeler ayrıca incelenir.'
        assert re.fullmatch(schema['pattern'], text)
        for suffix in ['"', '\\', '\n', '\r', '\t', '\x00', '\x1f', '\"}\n**Not:** Bir başka cevap.']:
            assert not re.fullmatch(schema['pattern'], text+suffix)
        assert not re.fullmatch(schema['pattern'], text+'a'*schema['maxLength'])
        assert not re.fullmatch(schema['pattern'], '')


@pytest.mark.parametrize('profile,timeout', [('standard', 90), ('memory_saver', 240)])
def test_selected_profile_is_the_exact_sent_and_saved_request(profile, timeout):
    class Observed(FakeClient):
        def __init__(self, settings):
            assert settings.timeout == timeout
        def request(self, method, path, **kwargs):
            assert kwargs['timeout'] == timeout
            return super().request(method, path, **kwargs)
    result = base()
    attempt = drafts.generate(result, 'main', result['findings'][0]['id'], Observed, execution_profile=profile)
    assert attempt['mode'] == 'llm_draft'
    assert attempt['request'] == Observed.calls[-1]
    assert ('num_gpu' in attempt['request']['options']) == (profile == 'memory_saver')
    if profile == 'memory_saver':
        assert attempt['request']['keep_alive'] == 0
        assert attempt['request']['options']['num_gpu'] == 16
    bundle = drafts.append(result, attempt)
    assert drafts.validate_bundle(bundle, result) == bundle
    changed = deepcopy(bundle)
    request = changed['attempts'][0]['request']
    request['options']['num_gpu'] = 999
    changed['attempts'][0]['request_sha256'] = digest(request)
    changed['bundle_sha256'] = digest({k: v for k, v in changed.items() if k != 'bundle_sha256'})
    with pytest.raises(ValueError, match='draft_source_binding'):
        drafts.validate_bundle(changed, result)


def test_api_profile_choice_saves_and_reopens_without_changing_facts(tmp_path, monkeypatch):
    monkeypatch.setattr('procurement_desktop.app.local_model_client', FakeClient)
    with TestClient(create_app(folder=tmp_path)) as client:
        before = client.post('/api/procurement-legal/review', json=body()).json()
        entry = before['legal_reasoning']['entries'][0]
        request = {'session_id': before['review_session_id'], 'expected_analysis_sha256': before['analysis_sha256'],
                   'section': 'main', 'finding_id': entry['finding_id'], 'argument_id': entry['arguments'][0]['id'],
                   'execution_profile': 'memory_saver'}
        invalid = client.post('/api/operator/model-rationales', json={**request, 'execution_profile': 'arbitrary'})
        assert invalid.status_code == 422
        response = client.post('/api/operator/model-rationales', json=request)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result['analysis_sha256'] == before['analysis_sha256']
        assert result['findings'] == before['findings']
        assert result['model_rationales']['attempts'][0]['request']['options']['num_gpu'] == 16
        response = client.post('/api/operator/cases', json={'session_id': result['review_session_id'],
            'expected_analysis_sha256': result['analysis_sha256'],
            'expected_model_rationales_sha256': result['model_rationales']['bundle_sha256'], 'title': 'SYNTHETIC memory profile'})
        assert response.status_code == 200, response.text
        case = response.json()['case']
        assert client.get('/api/operator/cases/'+case['id']).json()['snapshot'] == case['snapshot']
        assert client.get('/api/operator/cases/'+case['id']+'/report').status_code == 200
