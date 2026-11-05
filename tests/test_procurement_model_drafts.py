"""Transport/citation tests; fake prose is not a legal-quality benchmark."""
from copy import deepcopy
import json

import pytest
from fastapi.testclient import TestClient
from payables_system2.protocol import digest
from procurement_desktop.app import create_app
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_desktop.reasoning import reason
from procurement_reasoning import drafts


def body(example='approval_sequence'):
    return ReviewRequest.model_validate(next(e['payload'] for e in examples()['items'] if e['id'] == example)).model_dump(mode='json')


def base():
    result = analyze(ReviewRequest.model_validate(body()))
    result['legal_reasoning'] = reason(result)
    return result


def prose(context):
    value = {'case_summary': 'Bildirilen olgular, işlemin belge dayanağıyla birlikte incelenmesi gereken bir kayıt tutarsızlığı gösteriyor.',
            'rule_application': drafts.CONDITIONAL_PREFIX + 'bildirilen olguların ilgili hükümde aranan koşulla çelişmesi yönünden aykırılık şüphesi incelenebilir.',
            'uncertainty': 'Eksik aktarım veya belge bağlantısında hata bulunması sonucu değiştirebilir; asıl belgeler ile alternatif açıklamalar birlikte incelenmelidir.'}
    if context['section'] == 'tender':
        value['case_summary'] = 'Bildirilen tebliğ kayıtlarının tarih sırası, asıl onay ve bildirim belgeleriyle karşılaştırılması gereken bir tutarsızlık gösteriyor.'
    return value


class FakeClient:
    calls = []
    reply = None
    def __init__(self, settings): pass
    def verify_free(self): return {'model_digest': 'a' * 64}
    def close(self): pass
    def request(self, method, path, **kwargs):
        self.calls.append(kwargs['json'])
        context = json.loads(kwargs['json']['messages'][1]['content'])
        value = type(self).reply or json.dumps(prose(context), ensure_ascii=False)
        return {'done': True, 'done_reason': 'stop', 'message': {'content': value}, 'prompt_eval_count': 100, 'eval_count': 60}


@pytest.fixture(autouse=True)
def reset():
    FakeClient.calls = []; FakeClient.reply = None


def test_draft_captures_request_reply_and_citations_without_promoting_findings():
    result = base(); before = deepcopy(result)
    attempt = drafts.generate(result, 'main', result['findings'][0]['id'], FakeClient)
    assert attempt['mode'] == 'llm_draft' and attempt['attempts'] == 1
    assert json.loads(attempt['raw_reply']) == {k: attempt['body'][k] for k in drafts.TEXT_LIMITS}
    assert attempt['body']['fact_ids'] == [f['id'] for f in drafts.packet(result, 'main', result['findings'][0]['id'])['facts']]
    bundle = drafts.append(result, attempt)
    assert drafts.validate_bundle(bundle, result) is bundle
    assert result == before
    assert bundle['semantic_validation'] is bundle['legal_validation'] is bundle['model_origin_authenticated'] is False


@pytest.mark.parametrize('mutation', ['foreign_fact', 'missing_fact', 'foreign_argument', 'empty_question', 'numeric_prose', 'foreign_url', 'verdict', 'unconditional'])
def test_invalid_model_output_never_becomes_accepted_prose(mutation):
    result = base(); context = drafts.packet(result, 'main', result['findings'][0]['id']); value = prose(context)
    if mutation == 'foreign_fact': value['fact_ids'] = ['other-finding:fact']
    elif mutation == 'missing_fact': value.pop('case_summary')
    elif mutation == 'foreign_argument': value['argument_ids'] = ['unprovided-law']
    elif mutation == 'empty_question': value['question_ids'] = []
    elif mutation == 'numeric_prose': value['case_summary'] += ' Yanlış tutar 999 TRY olarak yazıldı.'
    elif mutation == 'foreign_url': value['uncertainty'] += ' https://example.invalid'
    elif mutation == 'verdict': value['rule_application'] = 'Bu işlem kesin olarak ihlal oluşturmaktadır; başka belge incelenmesine gerek bulunmamaktadır.'
    elif mutation == 'unconditional': value['rule_application'] = 'Bildirilen olgular ve hükmün koşulu bir arada değerlendirilmelidir; sonuç daha sonra incelenebilir.'
    FakeClient.reply = json.dumps(value)
    attempt = drafts.generate(result, 'main', context['finding_id'], FakeClient)
    assert attempt['mode'] == 'fallback' and attempt['body'] is None
    assert attempt['raw_reply'] == FakeClient.reply
    assert drafts.validate_bundle(drafts.append(result, attempt), result)


def test_duplicate_json_keys_are_rejected():
    result = base(); context = drafts.packet(result, 'main', result['findings'][0]['id'])
    raw = json.dumps(prose(context))
    FakeClient.reply = raw[:-1] + ',"case_summary":"duplicate"}'
    assert drafts.generate(result, 'main', context['finding_id'], FakeClient)['failure_code'] == 'draft_json'


def test_scope_conflict_and_unknown_sources_never_call_the_model():
    data = body('public_signals')
    data['context'].update(institution_type='private_hospital', budget_scope='exempt', procurement_scope='included')
    result = analyze(ReviewRequest.model_validate(data)); result['legal_reasoning'] = reason(result)
    finding = next(f for f in result['findings'] if f['control'] == 'split_purchase')
    with pytest.raises(ValueError, match='draft_no_eligible_basis'):
        drafts.generate(result, 'main', finding['id'], FakeClient)
    assert FakeClient.calls == []


def test_identity_context_cannot_be_promoted_to_an_aykirilik_assessment():
    result = analyze(ReviewRequest.model_validate(body('public_signals'))); result['legal_reasoning'] = reason(result)
    context = drafts.packet(result, 'main', 'A1'); assert context['state'] == 'context_only'
    with pytest.raises(ValueError, match='draft_context_promotion'):
        drafts.validate_prose(prose(context), context)


@pytest.mark.parametrize('target', ['body', 'source', 'request', 'promotion'])
def test_rehashed_bundle_must_still_match_reply_and_actual_source_context(target):
    result = base(); value = drafts.append(result, drafts.generate(result, 'main', result['findings'][0]['id'], FakeClient))
    attempt = value['attempts'][0]
    if target == 'body': attempt['body']['uncertainty'] = 'Bu metin ham model yanıtında yok; yalnız görüntülenen açıklama değiştirilmiş bulunuyor.'
    elif target == 'source': attempt['packet_sha256'] = '0' * 64
    elif target == 'request': attempt['request']['messages'][1]['content'] = '{}'
    elif target == 'promotion': value['semantic_validation'] = True
    value['bundle_sha256'] = digest({k: v for k, v in value.items() if k != 'bundle_sha256'})
    with pytest.raises(ValueError): drafts.validate_bundle(value, result)


def test_later_failed_retry_preserves_the_previous_successful_draft():
    result = base(); fid = result['findings'][0]['id']
    first = drafts.generate(result, 'main', fid, FakeClient)
    result['model_rationales'] = drafts.append(result, first)
    FakeClient.reply = '{}'
    bundle = drafts.append(result, drafts.generate(result, 'main', fid, FakeClient))
    assert len(bundle['attempts']) == 2 and drafts.latest_attempts(bundle) == [first]


@pytest.mark.parametrize('section', ['tender', 'contract', 'budget'])
def test_domain_provisions_keep_their_own_verified_scope_and_context(section):
    from importlib import import_module
    module = import_module('procurement_' + section + '.core')
    example = import_module('procurement_' + section + '.examples').example()
    result = base(); result[drafts.SECTIONS[section]] = module.assemble(example, result['analysis_sha256'])
    entry = next(e for e in result[drafts.SECTIONS[section]]['entries'] if e['state'] == 'conditional_concern')
    attempt = drafts.generate(result, section, entry['finding_id'], FakeClient)
    assert attempt['mode'] == 'llm_draft'
    assert drafts.validate_bundle(drafts.append(result, attempt), result)
    assert attempt['body']['argument_ids'] == [a['id'] for a in drafts.packet(result, section, entry['finding_id'])['arguments']]


@pytest.mark.parametrize('kind', ['no_provider', 'request_error', 'bad_shape', 'unfinished', 'oversized'])
def test_transport_failures_remain_failure_records_and_never_replace_core_findings(kind):
    from payables_system2.client import ProviderError
    class Broken(FakeClient):
        def verify_free(self):
            if kind == 'no_provider': raise ProviderError('unavailable')
            return super().verify_free()
        def request(self, *args, **kwargs):
            if kind == 'request_error': raise ProviderError('timeout')
            if kind == 'bad_shape': return []
            value = super().request(*args, **kwargs)
            if kind == 'unfinished': value['done'] = False
            if kind == 'oversized': value['message']['content'] = 'x' * (drafts.MAX_REPLY_CHARS + 1)
            return value
    result = base(); before = deepcopy(result)
    attempt = drafts.generate(result, 'main', result['findings'][0]['id'], Broken)
    assert attempt['mode'] == 'fallback' and attempt['body'] is None
    assert attempt['attempts'] == (0 if kind == 'no_provider' else 1)
    assert drafts.validate_bundle(drafts.append(result, attempt), result)
    assert result == before


def test_new_session_save_report_backup_and_restore_include_raw_model_draft(tmp_path, monkeypatch):
    monkeypatch.setattr('procurement_desktop.app.local_model_client', FakeClient)
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        r = c.post('/api/procurement-legal/review', json=body()); assert r.status_code == 200, r.text
        original = r.json()
        request = {'session_id': original['review_session_id'], 'expected_analysis_sha256': original['analysis_sha256'],
                   'section': 'main', 'finding_id': original['findings'][0]['id'],
                   'argument_id': original['legal_reasoning']['entries'][0]['arguments'][0]['id']}
        r = c.post('/api/operator/model-rationales', json=request); assert r.status_code == 200, r.text
        current = r.json(); bundle = current['model_rationales']
        assert current['review_session_id'] != original['review_session_id']
        assert current['analysis_sha256'] == original['analysis_sha256']
        assert current['findings'] == original['findings']
        saved = {'session_id': current['review_session_id'], 'expected_analysis_sha256': current['analysis_sha256'], 'title': 'SYNTHETIC model prose'}
        assert c.post('/api/operator/cases', json=saved).status_code == 409
        saved['expected_model_rationales_sha256'] = bundle['bundle_sha256']
        r = c.post('/api/operator/cases', json=saved); assert r.status_code == 200, r.text
        case = r.json()['case']; cid = case['id']
        assert c.get('/api/operator/cases/'+cid).json()['snapshot']['result']['model_rationales'] == bundle
        report = c.get('/api/operator/cases/'+cid+'/report'); assert report.status_code == 200, report.text
        context = drafts.packet(current, 'main', original['findings'][0]['id'])
        assert drafts.render_reference(bundle['attempts'][0]['body']['rule_application'], context) in report.text
        assert drafts.REFERENCE_TOKEN not in report.text
        assert 'metnin anlamı ve hukuki yeterliliği bağımsız doğrulanmadı' in report.text
        backup = c.get('/api/operator/backup').content
        old = c.post('/api/operator/cases', json={**saved, 'session_id': original['review_session_id']})
        assert old.status_code == 409
    with TestClient(create_app(folder=tmp_path/'target')) as c:
        r = c.post('/api/operator/backup/preview', files={'file': ('draft.gz', backup, 'application/gzip')})
        assert r.status_code == 200, r.text
        assert c.post('/api/operator/backup/restore', json={'preview_id': r.json()['preview_id']}).json()['added'] == 1
        assert c.get('/api/operator/cases/'+cid).json()['snapshot']['result']['model_rationales'] == bundle
