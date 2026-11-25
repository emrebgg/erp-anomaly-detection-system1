from copy import deepcopy
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from payables_system2.protocol import digest
import procurement_desktop.app as app_module
from procurement_legal.corpus import Corpus
from procurement_rag import policy, rationales, rationales_v2, rationales_v3, retrieval_v2
from procurement_rag.retrieval import RetrievalRequest
from research_tools.evaluate_retrieval_challenge import load_inputs, requests_for
from research_tools.retrieval_normalization_candidate import retrieve as candidate
from tests.test_procurement_rag_rationales import FakeClient, body, result

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def reset():
    FakeClient.calls=[];FakeClient.mutation=None


def test_runtime_ranking_is_exactly_the_frozen_candidate_for_all_queries_and_gates():
    plan=load_inputs();corpus=Corpus()
    for item in plan['items']:
        for _,value in requests_for(item,plan):
            request=RetrievalRequest.model_validate(value)
            expected=candidate(request,corpus);actual=retrieval_v2.retrieve(request,corpus)
            assert actual['matches']==expected['matches']
            assert actual['excluded']==expected['excluded']
            assert actual['eligible_sources']==expected['eligible_sources']
    assert type(actual['normalization']['field_weights']['title']) is int


def test_v2_bundle_uses_v2_receipts_and_v1_prose_checks(capsys):
    corpus=Corpus();base=result(corpus);fid=base['findings'][0]['id']
    attempt=rationales_v2.generate(base,fid,FakeClient,corpus=corpus)
    assert attempt['status']=='llm_draft'
    assert attempt['packet']['version']==rationales_v2.VERSION
    assert all(r['version']==retrieval_v2.VERSION for r in attempt['packet']['retrievals'])
    bundle=rationales_v2.append(base,attempt,corpus)
    assert policy.validate_bundle(bundle,base,corpus)==bundle
    assert rationales.policy_hash()=='1e7ff1260f9fa86f418f73d88c4a019a2612c9cc831582d64212d5f815dd1774'
    wrong=deepcopy(bundle);wrong['version']=rationales.VERSION;wrong['policy_sha256']=rationales.policy_hash()
    wrong['bundle_sha256']=digest({k:v for k,v in wrong.items() if k!='bundle_sha256'})
    with pytest.raises(ValueError):policy.validate_bundle(wrong,base,corpus)


@pytest.mark.parametrize('mutation',['source','fact','question','conditional','verdict','number','duplicate','model','incomplete'])
def test_v2_preserves_failed_response_receipts_without_accepting_them(mutation):
    corpus=Corpus();base=result(corpus);FakeClient.mutation=mutation
    attempt=rationales_v2.generate(base,base['findings'][0]['id'],FakeClient,corpus=corpus)
    assert attempt['status']=='rejected' and attempt['output'] is None
    assert attempt['raw_reply'] is not None
    policy.validate_bundle(rationales_v2.append(base,attempt,corpus),base,corpus)


def test_v2_policy_rejects_rehashed_normalization_changes():
    corpus=Corpus();base=result(corpus);attempt=rationales_v2.generate(base,base['findings'][0]['id'],FakeClient,corpus=corpus)
    bundle=rationales_v2.append(base,attempt,corpus)
    row=bundle['attempts'][0];retrieval=row['packet']['retrievals'][0]
    retrieval['normalization']['field_weights']['title']=999
    retrieval['retrieval_sha256']=digest({k:v for k,v in retrieval.items() if k!='retrieval_sha256'})
    row['packet_sha256']=digest(row['packet']);bundle['bundle_sha256']=digest({k:v for k,v in bundle.items() if k!='bundle_sha256'})
    with pytest.raises(ValueError,match='rag_packet'):policy.validate_bundle(bundle,base,corpus)


def test_api_defaults_to_current_policy_and_saves_both_receipt_types(tmp_path,monkeypatch):
    monkeypatch.setattr(app_module,'local_model_client',FakeClient)
    with TestClient(app_module.create_app(folder=tmp_path)) as c:
        initial=c.post('/api/procurement-legal/review',json=body()).json()
        response=c.post('/api/operator/rag-rationales',json={'session_id':initial['review_session_id'],'expected_analysis_sha256':initial['analysis_sha256'],'finding_id':initial['findings'][0]['id']})
        assert response.status_code==200,response.text
        value=response.json();assert value['rag_rationales']['version']==rationales_v3.VERSION
        saved=c.post('/api/operator/cases',json={'session_id':value['review_session_id'],'expected_analysis_sha256':value['analysis_sha256'],'expected_rag_rationales_sha256':value['rag_rationales']['bundle_sha256'],'title':'SYNTHETIC current RAG'})
        assert saved.status_code==200,saved.text
        case=saved.json()['case'];assert c.get('/api/operator/cases/'+case['id']).json()['snapshot']==case['snapshot']
        assert c.get('/api/operator/cases/'+case['id']+'/report').status_code==200


def test_missing_normalizer_does_not_call_a_model_or_disable_record_calculations(tmp_path,monkeypatch):
    calls=[]
    def never(settings):calls.append(settings);raise AssertionError('model must not be called')
    monkeypatch.setattr(app_module,'local_model_client',never)
    monkeypatch.setattr(retrieval_v2,'TurkishStemmer',None)
    with TestClient(app_module.create_app(folder=tmp_path)) as c:
        initial=c.post('/api/procurement-legal/review',json=body());assert initial.status_code==200
        base=initial.json()
        response=c.post('/api/operator/rag-rationales',json={'session_id':base['review_session_id'],'expected_analysis_sha256':base['analysis_sha256'],'finding_id':base['findings'][0]['id']})
        assert response.status_code==503 and 'Türkçe arama bileşeni' in response.json()['detail']
        assert calls==[]


def test_historical_snapshots_remain_readable_but_cannot_receive_current_generation(tmp_path,monkeypatch):
    def never(settings):raise AssertionError('no model call on historical calculations')
    monkeypatch.setattr(app_module,'local_model_client',never)
    old=json.loads((ROOT/'docs/benchmarks/procurement_full_flow_v1/saved-case.json').read_text(encoding='utf8'))
    with TestClient(app_module.create_app(folder=tmp_path)) as c:
        token=c.app.state.sessions.put(old['snapshot']);r=old['snapshot']['result']
        response=c.post('/api/operator/rag-rationales',json={'session_id':token,'expected_analysis_sha256':r['analysis_sha256'],'expected_rag_rationales_sha256':r['rag_rationales']['bundle_sha256'],'finding_id':r['findings'][0]['id']})
        assert response.status_code==409 and 'yeniden inceleyin' in response.json()['detail']
        saved=c.post('/api/operator/cases',json={'session_id':token,'expected_analysis_sha256':r['analysis_sha256'],'expected_rag_rationales_sha256':r['rag_rationales']['bundle_sha256'],'expected_process_sha256':r['process_review']['review_sha256'],'expected_process_rag_sha256':r['process_rag_rationales']['bundle_sha256'],'title':'SYNTHETIC historical preserved'})
        assert saved.status_code==200,saved.text
        assert saved.json()['case']['snapshot']==old['snapshot']
