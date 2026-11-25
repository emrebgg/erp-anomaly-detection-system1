from copy import deepcopy
import json
import sqlite3
import threading
import time

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from procurement_desktop import live_invoices as live, invoice_workflow as flow
from procurement_desktop.invoice_workflow_store import Store
from payables_system2.client import ProviderError
from tests.test_live_invoices import record, complete


def wait_for(call, predicate, seconds=15):
    until = time.monotonic()+seconds
    while time.monotonic() < until:
        response = call()
        if response.status_code == 200 and predicate(response.json()): return response.json()
        time.sleep(.025)
    raise AssertionError(response.text)


class FakeClient:
    calls = []
    mode = 'valid'
    entered = threading.Event()
    release = threading.Event()
    def __init__(self, settings): self.settings = settings
    def verify_free(self): return {'provider': 'ollama', 'model': self.settings.model, 'model_digest': 'test-only', 'local': True, 'price': 0}
    def close(self): pass
    def request(self, method, path, **kwargs):
        body = kwargs['json']; self.calls.append(deepcopy(body))
        if self.mode == 'offline': raise ProviderError('offline')
        if self.mode == 'blocked': self.entered.set(); self.release.wait(10)
        packet = json.loads(body['messages'][-1]['content']); finding = packet['findings'][0]
        answer = {'drafts': [{'finding_id': finding['id'], 'evidence_ids': finding['evidence_ids'][:1], 'source_ids': [],
            'reasoning': 'İşlem geçmişi kaynak belgelerle incelenmelidir; dönemsel hizmet de makul bir alternatif olabilir.',
            'legal_context': 'Bu işlem için mevzuat kapsamı doğrulanamadı; hukuki sonuç çıkarılamaz.',
            'missing_information': 'Özgün fatura ve hesabın yetkilendirme belgeleri incelenmek üzere talep edilmelidir.'}]}
        if self.mode == 'wrong-evidence': answer['drafts'][0]['evidence_ids'] = ['invented']
        if self.mode == 'unsupported-law': answer['drafts'][0]['legal_context'] = '4734 kanunu madde 22 kapsamında ihlal vardır.'
        if self.mode == 'missing-info-law': answer['drafts'][0]['missing_information'] = '213 sayılı kanun md. 230 kapsamındaki sevk irsaliyesi kontrol edilmelidir.'
        if self.mode == 'kvkk-law': answer['drafts'][0]['reasoning'] = 'Bu kayıt KVKK kapsamında incelenmelidir.'
        return {'model': body['model'], 'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(answer, ensure_ascii=False)}}


@pytest.fixture
def client(tmp_path):
    FakeClient.calls = []; FakeClient.mode = 'valid'; FakeClient.entered.clear(); FakeClient.release.clear()
    app = FastAPI(); live.register(app, storage=tmp_path, model_lock=threading.Lock(), client_factory=FakeClient)
    return TestClient(app)


def prepared(client):
    source = [record('a'), record('b', amount=100.01, timestamp='2024-01-02T12:00:00Z'),
              record('c', amount=100.02, timestamp='2024-01-03T12:00:00Z')]
    identity, _ = complete(client, client.post('/api/operator/live-invoices/runs', json={'records': source}))
    assert client.post(f'/api/operator/invoice-dossiers/runs/{identity}/prepare', json={'record_ids': ['a','b','c']}).status_code == 200
    summary = wait_for(lambda: client.get(f'/api/operator/invoice-dossiers/runs/{identity}'), lambda v: v['state'] != 'preparing')
    assert summary['state'] == 'completed', summary
    return identity, f'/api/operator/invoice-dossiers/runs/{identity}'


def test_prepare_scope_no_model_call_reopen_signed_input_and_safe_report(client, tmp_path):
    identity, base = prepared(client)
    assert FakeClient.calls == []
    summary = client.get(base).json(); assert summary['dossiers'] == 3 and summary['llm_accepted'] == 0 and summary['human_complete'] == 0
    value = client.get(base+'/record?record_id=b').json(); packet = value['packet']
    assert packet['rag']['state'] == 'scope_abstention' and packet['rag']['retrieval_performed'] is False
    assert packet['rag']['matches'] == [] and all(c['state'] == 'scope_abstention' for c in packet['scope_checks'])
    assert len(packet['scope_checks']) == 6 and len(packet['inference']['features']) == 74
    assert packet['inference']['references'][0]['transaction_id'] == 'a'
    assert Store(tmp_path).get(identity, 'b') == value
    first = client.get(base+'/record?record_id=a').json()
    assert first['packet']['inference']['references'] == []
    restarted = FastAPI(); live.register(restarted, storage=tmp_path, model_lock=threading.Lock(), client_factory=FakeClient)
    reopened = TestClient(restarted)
    assert reopened.get(f'/api/operator/live-invoices/runs/{identity}').json()['status'] == 'completed'
    assert reopened.get(base+'/record?record_id=b').json() == value
    complete(reopened, reopened.post('/api/operator/live-invoices/runs', json={'records': [record('new-run')]}))
    assert reopened.get(f'/api/operator/live-invoices/runs/{identity}').json()['status'] == 'completed'
    assert reopened.get(f'/api/operator/live-invoices/runs/{identity}/record?record_id=b').status_code == 200
    assert FakeClient.calls == []
    before = value['packet']['packet_sha256']
    assert client.post(base+'/prepare', json={}).status_code == 200
    wait_for(lambda: client.get(base), lambda v: v['state'] == 'completed')
    assert client.get(base+'/record?record_id=b').json()['packet']['packet_sha256'] == before
    report = client.get(base+'/report?record_id=b'); assert report.status_code == 200 and "default-src 'none'" in report.headers['content-security-policy']
    assert 'Mevzuat ve modül kapsamı' in report.text and 'Yerel model çağrılmadı.' in report.text
    exported = client.get(base+'/export').json(); assert len(exported['records']) == 3 and exported['legal_accuracy'] is None


def test_actual_request_shape_no_evaluation_label_and_review_binds_new_response(client):
    identity, base = prepared(client)
    prior = client.get(base+'/record?record_id=b').json()
    review = {'record_id':'b','expected_revision':prior['revision'],'expected_basis_sha256':prior['review']['reviewed_explanation_sha256'],
              'reviewer':'Test inceleyen','notes':'Test only','answers':dict.fromkeys(flow.CRITERIA,'not_assessable')}
    assert client.post(base+'/review', json=review).status_code == 200
    assert client.post(base+'/review', json=review).status_code == 409
    assert client.post(base+'/drafts', json={'record_ids':['b'], 'max_items':1}).status_code == 200
    summary = wait_for(lambda: client.get(base), lambda v: v['jobs'][0]['status'] not in ('running','cancelling'))
    assert summary['llm_accepted'] == 1 and summary['human_complete'] == 0
    assert len(FakeClient.calls) == 1
    request = FakeClient.calls[0]; prompt = request['messages'][-1]['content']
    assert 'source_label' not in prompt and 'fraud_injected' not in prompt and 'outcome' not in prompt
    assert request['options']['num_ctx'] == 16384
    current = client.get(base+'/record?record_id=b').json()
    assert current['review']['status'] == 'pending' and not current['review']['reviewer']
    assert current['history'][-1]['review']['reviewer'] == 'Test inceleyen'
    receipt = current['attempts'][-1]
    assert receipt['request']['messages'][0]['content'] == request['messages'][0]['content']
    assert current['review']['reviewed_explanation_sha256'] == receipt['explanation_sha256']
    review.update(expected_revision=current['revision'], expected_basis_sha256=receipt['explanation_sha256'])
    result = client.post(base+'/review', json=review).json()
    assert result['review']['status'] == 'self_reported_form_complete' and result['review']['expert_identity_verified'] is False
    assert result['review']['legal_accuracy'] is None and result['review']['semantic_accuracy'] is None
    assert client.post(base+'/drafts', json={'record_ids':['b']}).status_code == 422


@pytest.mark.parametrize('mode', ['offline','wrong-evidence','unsupported-law','missing-info-law','kvkk-law'])
def test_failed_generations_stay_failed_and_can_retry(client, mode):
    _, base = prepared(client); FakeClient.mode = mode
    assert client.post(base+'/drafts', json={'record_ids':['b']}).status_code == 200
    result = wait_for(lambda: client.get(base), lambda v: v['jobs'][0]['status'] not in ('running','cancelling'))
    assert result['llm_accepted'] == 0 and result['llm_failed'] == 1
    saved = client.get(base+'/record?record_id=b').json()
    assert saved['attempts'][0]['state'] == 'failed' and saved['review']['status'] == 'pending'
    if mode in ('missing-info-law', 'kvkk-law'):
        assert saved['attempts'][0]['failure_code'] == 'unsupported_legal_citation'
    FakeClient.mode = 'valid'
    assert client.post(base+'/drafts', json={'record_ids':['b'],'retry_failed':True}).status_code == 200
    result = wait_for(lambda: client.get(base), lambda v: v['jobs'][0]['status'] not in ('running','cancelling'))
    assert result['llm_accepted'] == 1


def test_cancel_and_resume_do_not_recall_completed_record(client):
    _, base = prepared(client); FakeClient.mode = 'blocked'
    started = client.post(base+'/drafts', json={'max_items':3}).json()
    assert FakeClient.entered.wait(5)
    assert client.post(base+'/drafts', json={}).status_code == 429
    assert client.post('/api/operator/invoice-dossiers/jobs/'+started['id']+'/cancel', json={}).status_code == 200
    FakeClient.release.set()
    result = wait_for(lambda: client.get(base), lambda v: v['jobs'][0]['status'] == 'cancelled')
    assert result['jobs'][0]['processed'] == 1 and len(FakeClient.calls) == 1
    FakeClient.mode = 'valid'
    assert client.post(base+'/drafts', json={'max_items':3}).status_code == 200
    result = wait_for(lambda: client.get(base), lambda v: v['jobs'][0]['status'] == 'completed')
    assert result['llm_accepted'] == 3 and len(FakeClient.calls) == 3


def test_tampered_rehashed_dossier_cannot_be_loaded(client, tmp_path):
    identity, base = prepared(client)
    path = tmp_path/'live-invoices/incelemeler.sqlite3'
    with sqlite3.connect(path) as db:
        raw = db.execute('SELECT payload FROM dossiers WHERE record_id=?', ('b',)).fetchone()[0]
        value = json.loads(raw); value['packet']['observation'] = 'changed'; value['packet']['packet_sha256'] = flow.digest({k:v for k,v in value['packet'].items() if k!='packet_sha256'})
        db.execute('UPDATE dossiers SET payload=? WHERE record_id=?', (flow.canonical(value),'b'))
    assert client.get(base+'/record?record_id=b').status_code == 503
    with pytest.raises(ValueError): Store(tmp_path).get(identity,'b')


def test_corrupt_optional_store_does_not_break_live_scoring(tmp_path):
    folder = tmp_path/'live-invoices'; folder.mkdir()
    (folder/'incelemeler.sqlite3').write_bytes(b'not a database')
    app = FastAPI(); live.register(app, storage=tmp_path, client_factory=FakeClient)
    client = TestClient(app)
    assert client.get('/api/operator/live-invoices').json()['state'] == 'ready'
    assert client.get('/api/operator/invoice-dossiers').json()['available'] is False


def test_unsigned_counter_edits_cannot_promote_model_or_human_completion(client, tmp_path):
    _, base = prepared(client)
    assert client.get(base).json()['llm_accepted'] == 0
    with sqlite3.connect(tmp_path/'live-invoices/incelemeler.sqlite3') as db:
        db.execute("UPDATE dossiers SET llm_state='accepted',human_state='self_reported_form_complete' WHERE record_id='b'")
    assert client.get(base).status_code == 503
    assert client.get(base+'/records').status_code == 503
    assert client.get(base+'/record?record_id=b').status_code == 503
