"""Process explanation transport/bindings; synthetic checks, no legal gold."""
from copy import deepcopy
import gzip
import json

import pytest
from fastapi.testclient import TestClient

from payables_system2.client import ProviderError
from payables_system2.protocol import digest
from procurement_desktop.app import create_app
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_process.core import analyze as process_analyze
from procurement_process.examples import demo
from procurement_process.schemas import ProcessOptions
from procurement_rag import process_rationales as policy


class FakeClient:
    calls=[]
    mutation=None
    def __init__(self,settings): pass
    def close(self): pass
    def verify_free(self):
        if self.mutation=='unavailable': raise ProviderError('unavailable')
        return {'provider':'ollama','model':policy.MODEL,'model_digest':'a'*64}
    def request(self,method,path,**kwargs):
        self.calls.append(kwargs['json']);context=json.loads(kwargs['json']['messages'][1]['content'])
        value={'case_summary':'Kaynak ERP kayıtlarındaki süreç gözlemi ve hesaplanan ölçüler asıl belgelerle birlikte incelenmelidir.',
               'connections':[],'question_ids':['Q1']}
        if context['reasoning_mode']=='source_grounded':
            value['connections']=[{'explanation':policy.record_policy.CONDITIONAL_PREFIX+'giderin gerçekleştirilmesi bakımından kayıt sırası ve asıl belge bağlantıları ayrıca incelenmelidir.',
                'fact_ids':[context['facts'][0]['id']],'source_ids':[context['sources'][0]['source_id']]}]
        if self.mutation=='legal': value['case_summary']='Bu kayıtlar mevzuata aykırıdır ve kamu zararı oluşmuştur.'
        if self.mutation=='number': value['case_summary']='Kayıtlarda 987654321 günlük süre açıkça hesaplanmış ve kayıtların birlikte incelenmesi gerekmiştir.'
        if self.mutation=='citation': value['connections']=[{'explanation':policy.record_policy.CONDITIONAL_PREFIX+'asıl belgeler incelenmelidir.','fact_ids':['foreign'],'source_ids':['foreign']}]
        return {'model':policy.MODEL,'done':True,'done_reason':'stop','message':{'content':json.dumps(value,ensure_ascii=False)}}


@pytest.fixture(autouse=True)
def reset(): FakeClient.calls=[];FakeClient.mutation=None


@pytest.fixture(scope='module')
def corpus(): return Corpus()


def target():
    data=demo()['target'];data['receipts'][0]['date']='2026-10-12'
    return data


@pytest.fixture(scope='module')
def result(corpus):
    body=ReviewRequest.model_validate(target());base=analyze(body,corpus=corpus)
    base['process_review']=process_analyze(body,ProcessOptions.model_validate(demo()['options']),base['analysis_sha256'])
    return base


def select(result,origin):
    return next(f['id'] for f in result['process_review']['findings'] if f['origin']==origin and f['status']=='review_candidate')


def test_generic_ml_and_wait_explanations_do_not_invent_a_legal_basis(result,corpus):
    for origin in ('machine_learning','process_mining'):
        fid=select(result,origin);attempt=policy.generate(result,fid,FakeClient,corpus=corpus);packet=attempt['packet']
        assert attempt['status']=='llm_draft' and packet['reasoning_mode']=='evidence_only'
        assert packet['legal_basis_status']=='unmapped_process_signal' and not packet['sources']
        assert not attempt['output']['connections'] and attempt['attempts']==1
        assert packet['process_review_sha256']==result['process_review']['review_sha256']
        assert packet['calculation']==next(f['calculation'] for f in result['process_review']['findings'] if f['id']==fid)
        assert all(f['event_ids'] for f in packet['facts'])
        assert policy.validate_bundle(policy.append(result,attempt,corpus),result,corpus)


def test_acceptance_sequence_retrieves_only_the_mapped_expenditure_provision(result,corpus):
    fid=select(result,'workflow_rule');context=policy.packet(result,fid,corpus)
    assert context['reasoning_mode']=='source_grounded' and context['legal_basis_status'] is None
    assert [s['source_id'] for s in context['sources']]==['TR-5018-33']
    assert context['transaction_dates']!=[result['context']['audit_date']]
    assert all(s['transaction_dates']==context['transaction_dates'] for s in context['sources'])
    attempt=policy.generate(result,fid,FakeClient,corpus=corpus)
    assert attempt['status']=='llm_draft'
    sent=json.loads(attempt['request']['messages'][1]['content'])
    assert 'retrievals' not in sent and 'source_gate_rejections' not in sent
    assert 'TR-5018-71' not in attempt['request']['messages'][1]['content']
    assert policy.validate_bundle(policy.append(result,attempt,corpus),result,corpus)


def test_model_may_quote_declared_display_but_not_a_truncated_threshold(result,corpus):
    context=policy.packet(result,select(result,'machine_learning'),corpus)
    score=next(f['value'] for f in context['facts'] if f['label'].startswith('ML sıra'))
    threshold=next(f['value'] for f in context['facts'] if f['label'].startswith('Ayrı kalibrasyon'))
    value={'case_summary':f'Geçmişe göre hesaplanan sıra dışılık puanı {score}, inceleme eşiği {threshold} olarak gösteriliyor.',
           'connections':[],'question_ids':['Q1']}
    assert policy.validate_prose(json.dumps(value),context)==value
    value['case_summary']='Sıra dışılık inceleme eşiği 0.5701 olarak gösteriliyor ve bu değer ayrıca incelenmelidir.'
    with pytest.raises(ValueError,match='prose_number'): policy.validate_prose(json.dumps(value),context)


@pytest.mark.parametrize('mutation',['legal','number','citation'])
@pytest.mark.parametrize('origin',['machine_learning','workflow_rule'])
def test_ungrounded_text_and_citations_are_rejected(result,corpus,mutation,origin):
    FakeClient.mutation=mutation;attempt=policy.generate(result,select(result,origin),FakeClient,corpus=corpus)
    assert attempt['status']=='rejected' and attempt['output'] is None
    assert policy.validate_bundle(policy.append(result,attempt,corpus),result,corpus)


def test_unknown_scope_keeps_factual_explanation_and_explicit_legal_limit(result,corpus):
    changed=deepcopy(result);changed['context']['budget_scope']='unknown'
    context=policy.packet(changed,select(changed,'workflow_rule'),corpus)
    assert context['reasoning_mode']=='evidence_only' and not context['sources'] and context['legal_basis_status']=='no_verified_retrieval'


@pytest.mark.parametrize('mutation',['event','calculation','mode','source','process_hash','reply'])
def test_rehashing_cannot_change_process_receipt(result,corpus,mutation):
    bundle=policy.append(result,policy.generate(result,select(result,'workflow_rule'),FakeClient,corpus=corpus),corpus)
    row=bundle['attempts'][0]
    if mutation=='event': row['packet']['events'][0]['record']['id']='foreign'
    elif mutation=='calculation': row['packet']['calculation']['first_before']='1900-01-01'
    elif mutation=='mode': row['packet']['reasoning_mode']='evidence_only'
    elif mutation=='source': row['packet']['sources'][0]['excerpts'][0]['text']='foreign'
    elif mutation=='process_hash': bundle['process_review_sha256']='b'*64
    else: row['raw_reply']+='changed'
    row['packet_sha256']=digest(row['packet']);bundle['bundle_sha256']=digest({k:v for k,v in bundle.items() if k!='bundle_sha256'})
    with pytest.raises(ValueError): policy.validate_bundle(bundle,result,corpus)


def test_capacity_abstains_without_trimming_evidence_or_calling_model(result,corpus,monkeypatch):
    monkeypatch.setattr(policy,'MAX_PACKET_BYTES',50)
    attempt=policy.generate(result,select(result,'workflow_rule'),FakeClient,corpus=corpus)
    assert attempt['status']=='abstained' and attempt['failure_code']=='packet_limit' and not FakeClient.calls


def test_unavailable_model_is_not_a_successful_factual_or_legal_explanation(result,corpus):
    FakeClient.mutation='unavailable'
    attempt=policy.generate(result,select(result,'machine_learning'),FakeClient,corpus=corpus)
    assert attempt['status']=='provider_unavailable' and attempt['attempts']==0 and attempt['output'] is None and not FakeClient.calls
    assert policy.validate_bundle(policy.append(result,attempt,corpus),result,corpus)


def test_api_immutable_sessions_save_report_backup_restore_and_recalculation(tmp_path,monkeypatch):
    monkeypatch.setattr('procurement_desktop.app.local_model_client',FakeClient)
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        initial=c.post('/api/procurement-legal/review',json=target()).json()
        options=demo()['options']|{'reference':None,'calibration_start':None}
        before=c.post('/api/operator/process-review',json=options|{'session_id':initial['review_session_id'],'expected_analysis_sha256':initial['analysis_sha256']}).json()
        req={'session_id':before['review_session_id'],'expected_analysis_sha256':before['analysis_sha256'],
            'expected_process_sha256':before['process_review']['review_sha256'],'finding_id':select(before,'workflow_rule')}
        assert c.post('/api/operator/process-rag-rationales',json=req|{'expected_process_sha256':'0'*64}).status_code==409
        response=c.post('/api/operator/process-rag-rationales',json=req);assert response.status_code==200,response.text
        current=response.json();bundle=current['process_rag_rationales']
        assert bundle['attempts'][0]['status']=='llm_draft'
        assert current['process_review']==before['process_review'] and current['findings']==before['findings']
        assert 'process_rag_rationales' not in c.app.state.sessions.get(before['review_session_id'])['result']
        save={'session_id':current['review_session_id'],'expected_analysis_sha256':current['analysis_sha256'],
              'expected_process_sha256':current['process_review']['review_sha256'],'title':'SYNTHETIC process explanation'}
        assert c.post('/api/operator/cases',json=save).status_code==409
        saved=c.post('/api/operator/cases',json=save|{'expected_process_rag_sha256':bundle['bundle_sha256']})
        assert saved.status_code==200,saved.text
        cid=saved.json()['case']['id']
        assert c.get('/api/operator/cases/'+cid).json()['snapshot']['result']['process_rag_rationales']==bundle
        report=c.get('/api/operator/cases/'+cid+'/report')
        assert report.status_code==200 and 'Süreç bulgusunun LLM açıklaması' in report.text
        assert 'Çalışan adımların kapsamı' in report.text and 'bulguda henüz yok' in report.text
        backup=c.get('/api/operator/backup').content
        changed=c.post('/api/operator/process-review',json=options|{'acceptance_before_settlement':False,'session_id':current['review_session_id'],
            'expected_analysis_sha256':current['analysis_sha256'],'expected_process_sha256':current['process_review']['review_sha256']})
        assert changed.status_code==200,changed.text
        assert 'process_rag_rationales' not in changed.json()
        assert c.app.state.sessions.get(current['review_session_id'])['result']['process_rag_rationales']==bundle
    with TestClient(create_app(folder=tmp_path/'restored')) as c:
        preview=c.post('/api/operator/backup/preview',files={'file':('backup.gz',backup,'application/gzip')})
        assert preview.status_code==200,preview.text
        assert c.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']}).status_code==200
        assert c.get('/api/operator/cases/'+cid).json()['snapshot']['result']['process_rag_rationales']==bundle
