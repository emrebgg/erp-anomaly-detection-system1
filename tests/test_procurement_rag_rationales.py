"""RAG packet/transport/persistence checks, not independent semantic gold."""
from copy import deepcopy
import json

import pytest
from fastapi.testclient import TestClient

from payables_system2.client import ProviderError
from payables_system2.protocol import digest
from procurement_desktop.app import create_app
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
from procurement_rag import rationales as rag


@pytest.fixture(scope='module')
def corpus():
    return Corpus()


def body(name='approval_sequence'):
    return ReviewRequest.model_validate(next(e['payload'] for e in examples()['items'] if e['id'] == name)).model_dump(mode='json')


def result(corpus, name='approval_sequence'):
    return analyze(ReviewRequest.model_validate(body(name)), corpus=corpus)


def prose(context):
    prefix = rag.CONTEXT_PREFIX if context['operation'] == 'invoice' else rag.CONDITIONAL_PREFIX
    return {'case_summary': 'Bildirilen kayıt sırası, hesaplanan bulgunun asıl belgelerle birlikte incelenmesini gerektiriyor.',
            'connections': [{'explanation': prefix + 'verilen hükmün somut olaya uygulanması için bildirilen işlem sırası ve kurum kapsamı ayrıca incelenmelidir.',
                             'fact_ids': [context['facts'][0]['id']], 'source_ids': [context['sources'][0]['source_id']]}],
            'question_ids': [context['questions'][0]['id']]}


class FakeClient:
    calls = []
    mutation = None
    def __init__(self, settings): pass
    def close(self): pass
    def verify_free(self):
        if self.mutation == 'identity': return {'model': 'other'}
        if self.mutation == 'unavailable': raise ProviderError('unavailable')
        return {'provider': 'ollama', 'model': rag.MODEL, 'model_digest': 'a' * 64}
    def request(self, method, path, **kwargs):
        self.calls.append(kwargs['json'])
        if self.mutation == 'provider_error': raise ProviderError('HTTP_500')
        context = json.loads(kwargs['json']['messages'][1]['content'])
        value = prose(context)
        if self.mutation == 'source': value['connections'][0]['source_ids'] = ['foreign-source']
        if self.mutation == 'fact': value['connections'][0]['fact_ids'] = ['foreign-fact']
        if self.mutation == 'question': value['question_ids'] = ['foreign-question']
        if self.mutation == 'conditional': value['connections'][0]['explanation'] = 'Verilen hükmün bütün koşulları sağlanmıştır; olgular kesin bir hukuk sonucunu açıkça göstermektedir.'
        if self.mutation == 'verdict': value['case_summary'] = 'Bu bulgu asıl belgeler incelenmeden de kesin olarak mevzuata aykırıdır.'
        if self.mutation == 'number': value['case_summary'] = 'Bildirilen ödeme tutarı 987654321 TL olarak kayıtlıdır ve işlem sırası ayrıca incelenmelidir.'
        raw = json.dumps(value, ensure_ascii=False)
        if self.mutation == 'duplicate': raw = raw[:-1] + ',"case_summary":"duplicate"}'
        if self.mutation == 'too_long': raw = 'x' * (rag.MAX_REPLY_CHARS + 1)
        return {'model': 'other' if self.mutation == 'model' else rag.MODEL,
                'done': self.mutation != 'incomplete', 'done_reason': 'length' if self.mutation == 'incomplete' else 'stop',
                'message': {'content': raw}, 'prompt_eval_count': 400, 'eval_count': 120}


@pytest.fixture(autouse=True)
def reset():
    FakeClient.calls = []; FakeClient.mutation = None


def test_finding_retrieval_uses_only_its_actual_facts_records_and_dates(corpus):
    base = result(corpus)
    finding = base['findings'][0]
    context = rag.packet(base, finding['id'], corpus)
    assert context['abstention_reason'] is None
    assert [f['id'] for f in context['facts']] == finding['fact_ids']
    assert {e['id'] for e in context['records']} == {e for f in context['facts'] for e in f['evidence_ids']}
    assert context['transaction_dates'] != [base['context']['audit_date']]
    assert len(context['retrievals']) == len(context['transaction_dates'])
    for source in context['sources']:
        assert source['applicability']['transaction_dates'] == context['transaction_dates']
        assert len(source['applicability']['date_resolutions']) == len(context['transaction_dates'])
        for row in context['retrievals']:
            assert any(s['source_id'] == source['source_id'] and s['version_id'] == source['version_id'] for s in row['matches'])


def test_accepted_draft_preserves_core_and_replays_receipt(corpus):
    base = result(corpus); before = deepcopy(base)
    attempt = rag.generate(base, base['findings'][0]['id'], FakeClient, corpus=corpus)
    assert attempt['status'] == 'llm_draft'
    assert attempt['output'] == prose(attempt['packet'])
    sent = json.loads(attempt['request']['messages'][1]['content'])
    assert 'retrievals' not in sent
    assert sent['sources'] == attempt['packet']['sources']
    bundle = rag.append(base, attempt, corpus)
    assert rag.validate_bundle(bundle, base, corpus) is bundle and base == before
    assert bundle['legal_validation'] is bundle['semantic_validation'] is bundle['model_origin_authenticated'] is False


@pytest.mark.parametrize(('mutation', 'failure'), [('identity', 'model_mismatch'), ('unavailable', 'provider_unavailable'),
    ('provider_error', 'provider_error'), ('model', 'model_mismatch'), ('incomplete', 'incomplete_generation'),
    ('source', 'prose_citations'), ('fact', 'prose_citations'), ('question', 'prose_citations'), ('conditional', 'prose_conditional'), ('verdict', 'prose_verdict'), ('number', 'prose_number'),
    ('duplicate', 'prose_json'), ('too_long', 'response_size')])
def test_transport_and_invalid_text_remain_explicit_non_success_records(corpus, mutation, failure):
    base = result(corpus); FakeClient.mutation = mutation
    attempt = rag.generate(base, base['findings'][0]['id'], FakeClient, corpus=corpus)
    assert attempt['failure_code'] == failure and attempt['status'] != 'llm_draft' and attempt['output'] is None
    assert rag.validate_bundle(rag.append(base, attempt, corpus), base, corpus)


def test_unknown_operation_and_unknown_scope_abstain_before_model_call(corpus):
    for name in ('line_signals', 'incomplete'):
        base = result(corpus, name)
        attempt = rag.generate(base, base['findings'][0]['id'], FakeClient, corpus=corpus)
        assert attempt['status'] == 'abstained' and attempt['request'] is None and not FakeClient.calls
        assert rag.validate_bundle(rag.append(base, attempt, corpus), base, corpus)


def test_capacity_abstention_does_not_silently_trim_evidence(corpus, monkeypatch):
    base = result(corpus); monkeypatch.setattr(rag, 'MAX_PACKET_BYTES', 500)
    attempt = rag.generate(base, base['findings'][0]['id'], FakeClient, corpus=corpus)
    assert attempt['status'] == 'abstained' and attempt['failure_code'] == 'packet_limit'
    assert 'full_packet_sha256' in attempt['packet'] and not FakeClient.calls


@pytest.mark.parametrize('mutation', ['fact', 'source', 'query', 'record', 'output', 'request', 'failure'])
def test_rehashing_cannot_rebind_foreign_context_or_hide_success(corpus, mutation):
    base = result(corpus); attempt = rag.generate(base, base['findings'][0]['id'], FakeClient, corpus=corpus)
    bundle = rag.append(base, attempt, corpus); row = bundle['attempts'][0]
    if mutation == 'fact': row['packet']['facts'][0]['value'] = 'invented'
    elif mutation == 'source': row['packet']['sources'][0]['excerpts'][0]['text'] = 'invented'
    elif mutation == 'query': row['packet']['retrievals'][0]['request']['query'] = 'invented'
    elif mutation == 'record': row['packet']['records'][0]['record']['id'] = 'invented'
    elif mutation == 'output': row['output']['case_summary'] = 'invented'
    elif mutation == 'request': row['request']['messages'][1]['content'] = '{}'
    else: row.update(status='rejected', failure_code='prose_text', output=None)
    row['packet_sha256'] = digest(row['packet']); row['request_sha256'] = digest(row['request'])
    bundle['bundle_sha256'] = digest({k: v for k, v in bundle.items() if k != 'bundle_sha256'})
    with pytest.raises(ValueError): rag.validate_bundle(bundle, base, corpus)


def test_later_failed_retry_keeps_success_visible(corpus):
    base = result(corpus); fid = base['findings'][0]['id']
    base['rag_rationales'] = rag.append(base, rag.generate(base, fid, FakeClient, corpus=corpus), corpus)
    FakeClient.mutation = 'provider_error'
    bundle = rag.append(base, rag.generate(base, fid, FakeClient, corpus=corpus), corpus)
    assert rag.latest(bundle)[0]['status'] == 'llm_draft' and len(bundle['attempts']) == 2


def test_failed_retry_notice_stays_attached_to_its_finding_in_report(corpus):
    from procurement_rag.report import fragments
    base = result(corpus, 'public_signals'); first, second = base['findings'][:2]
    base['rag_rationales'] = rag.append(base, rag.generate(base, first['id'], FakeClient, corpus=corpus), corpus)
    FakeClient.mutation = 'provider_error'
    base['rag_rationales'] = rag.append(base, rag.generate(base, first['id'], FakeClient, corpus=corpus), corpus)
    FakeClient.mutation = None
    base['rag_rationales'] = rag.append(base, rag.generate(base, second['id'], FakeClient, corpus=corpus), corpus)
    html = fragments(base)
    assert 'son denemesi başarısız' in html[0] and 'son denemesi başarısız' not in html[1]


def test_turkish_money_format_is_equivalent_without_accepting_a_different_value(corpus):
    base = result(corpus, 'public_signals')
    fid = next(f['id'] for f in base['findings'] if f['control'] == 'payment_repeat')
    context = rag.packet(base, fid, corpus); value = prose(context)
    value['case_summary'] = 'Bildirilen fatura tutarı 12.000,00 TRY ve ödeme toplamı 24.000,00 TRY olarak karşılaştırılmıştır.'
    assert rag.validate_prose(json.dumps(value), context) == value
    value['case_summary'] = value['case_summary'].replace('24.000,00', '24.001,00')
    with pytest.raises(ValueError, match='prose_number'):
        rag.validate_prose(json.dumps(value), context)


def test_turkish_calendar_date_is_equivalent_without_accepting_another_day(corpus):
    base = result(corpus, 'public_signals')
    context = rag.packet(base, base['findings'][0]['id'], corpus); value = prose(context)
    value['case_summary'] = 'Aynı fatura kimliğini taşıyan kayıtlar 12.10.2026 tarihinde düzenlenmiş görünmektedir.'
    assert rag.validate_prose(json.dumps(value), context) == value
    value['case_summary'] = value['case_summary'].replace('12.10.2026', '12.10.1900')
    with pytest.raises(ValueError, match='prose_number'):
        rag.validate_prose(json.dumps(value), context)


def test_api_save_report_backup_restore_and_foreign_finding_rejection(tmp_path, monkeypatch):
    monkeypatch.setattr('procurement_desktop.app.local_model_client', FakeClient)
    app = create_app(folder=tmp_path/'source')
    with TestClient(app) as client:
        original = client.post('/api/procurement-legal/review', json=body()).json()
        req = {'session_id': original['review_session_id'], 'expected_analysis_sha256': original['analysis_sha256'], 'finding_id': original['findings'][0]['id']}
        assert client.post('/api/operator/rag-rationales', json=req | {'finding_id': 'foreign'}).status_code == 422
        assert FakeClient.calls == []
        response = client.post('/api/operator/rag-rationales', json=req)
        assert response.status_code == 200, response.text
        current = response.json()
        assert 'rag_rationales' not in app.state.sessions.get(original['review_session_id'])['result']
        assert app.state.sessions.get(current['review_session_id'])['result']['rag_rationales'] == current['rag_rationales']
        assert current['findings'] == original['findings'] and current['analysis_sha256'] == original['analysis_sha256']
        assert current['review_session_id'] != original['review_session_id']
        save = {'session_id': current['review_session_id'], 'expected_analysis_sha256': current['analysis_sha256'], 'title': 'SYNTHETIC RAG receipt'}
        assert client.post('/api/operator/cases', json=save).status_code == 409
        save['expected_rag_rationales_sha256'] = current['rag_rationales']['bundle_sha256']
        saved = client.post('/api/operator/cases', json=save); assert saved.status_code == 200, saved.text
        case = saved.json()['case']
        reopened = client.get('/api/operator/cases/'+case['id']).json()
        assert reopened['snapshot']['result']['rag_rationales'] == current['rag_rationales']
        report = client.get('/api/operator/cases/'+case['id']+'/report')
        assert report.status_code == 200 and 'RAG ile' in report.text and 'Olgunun açıklaması' in report.text
        assert 'Temel kural gerekçesi' in report.text and 'Ayrı RAG bölümünde 1 bulguda' in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('backup.json.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        restored = client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']})
        assert restored.status_code == 200, restored.text
        assert client.get('/api/operator/cases/'+case['id']).json()['snapshot']['result']['rag_rationales'] == current['rag_rationales']
