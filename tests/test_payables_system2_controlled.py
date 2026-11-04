import copy
import json
from pathlib import Path

import httpx
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from payables_system2.protocol import canonical
from payables_system2.pipeline import read
from payables_system2_controlled import pipeline,conditions,service
from payables_system2_controlled.client import Client,Settings
from payables_system2_v3.templates import fallback_verdict
from tests.test_payables_system2_v2_protocol import base,verdict


def bundle():
    return {'payload':base(),'canonical_records':copy.deepcopy(base()['records']),
            'candidate_signals':['not_a_gold_label'],'safe_downgrade_families':[]}


def sample_row():
    return {'source':'finrca','cohort':'finrca_1','identity':'I1','baseline_class':'normal',
        'baseline_alarm':False,'available':True,'score':.2,'threshold':.8}


def test_conditions_isolate_prompt_and_prevent_primary_control_leakage():
    b=bundle();row=sample_row()
    old=conditions.payload_for(b,row,'v2_full');new=conditions.payload_for(b,row,'v3_full')
    assert old==new
    assert conditions.messages_for(old,'v2_full')[1]==conditions.messages_for(new,'v3_full')[1]
    assert conditions.messages_for(old,'v2_full')[0]!=conditions.messages_for(new,'v3_full')[0]
    primary=conditions.payload_for(b,row,'v3_primary')
    assert [r['evidence_alias'] for r in primary['records']]==['R001']
    assert primary['computed_facts']==[] and 'edge_history_available' not in canonical(primary)
    assert primary['policy_cards']==new['policy_cards'] and primary['ml_hypothesis']==new['ml_hypothesis']
    b['candidate_signals']=['different_signal']
    assert conditions.payload_for(b,row,'v3_primary')==primary
    assert b['payload']['computed_facts']


def test_syn_method_cards_do_not_instruct_absent_bank_erp_comparison():
    b=bundle();b['payload']['source']='synb2b'
    b['payload']['source_task_contract']['supported_families']=['invoice_repeat','account_matching','outside']
    p=conditions.payload_for(b,sample_row(),'v3_primary')
    assert {c['id'] for c in p['policy_cards']}=={'P001','P004','P006'}


def test_same_literal_guard_and_decoding_apply_to_both_prompts():
    identity={'provider':'ollama','model':'qwen3.5:9b-q8_0','model_digest':'fixed','price':0,'local':True}
    captures=[]
    def handle(request):
        if request.url.path=='/api/tags':
            return httpx.Response(200,json={'models':[{'name':'qwen3.5:9b-q8_0','digest':'fixed'}]})
        body=json.loads(request.content);captures.append(body)
        return httpx.Response(200,json={'done':True,'message':{'content':canonical(verdict())},
                                      'prompt_eval_count':10,'eval_count':20})
    settings=Settings('ollama','qwen3.5:9b-q8_0',None,1800)
    c=Client(settings,identity,transport=httpx.MockTransport(handle))
    try:
        a=c.infer(base(),'v2_full');b=c.infer(base(),'v3_full')
    finally:c.close()
    assert a['status']==b['status']=='validated_llm'
    assert captures[0]['format']==captures[1]['format'] and captures[0]['options']==captures[1]['options']
    assert a['audit']['checks']==b['audit']['checks']


def test_journal_recovers_only_interrupted_tail_and_rejects_duplicates(tmp_path):
    path=tmp_path/'responses.jsonl';entry={'sample_id':'s','arm':'v3_full','status':'template_fallback'}
    encoded=(json.dumps(entry)+'\n').encode();path.write_bytes(encoded+b'{"sample_id":"unfinished')
    expected={('s','v3_full'),('t','v3_full')}
    with pipeline.process_lock(tmp_path):
        assert pipeline.journal(path,expected)=={('s','v3_full'):entry}
    assert path.read_bytes()==encoded and len(list(tmp_path.glob('interrupted-tail-*.bin')))==1
    path.write_bytes(encoded+encoded)
    with pytest.raises(ValueError,match='duplicate'):pipeline.journal(path,expected)


def test_os_lock_prevents_two_workers_and_releases_without_pid_cleanup(tmp_path):
    with pipeline.process_lock(tmp_path):
        with pytest.raises(RuntimeError,match='running worker'):
            with pipeline.process_lock(tmp_path):pass
    with pipeline.process_lock(tmp_path):pass


def test_evaluation_waits_for_both_providers_retains_failures_and_checks_labels(tmp_path,monkeypatch):
    label_dir=tmp_path/'world';label_dir.mkdir();labels_file=label_dir/'evaluation_labels.csv'
    labels_file.write_text('original evaluator bytes',encoding='utf-8')
    calls={'labels':0,'infer':0}
    class FakePopulation:
        def __init__(self,root):
            self.rows=pd.DataFrame([{**sample_row(),'identity':identity,'stratum':'review'} for identity in ['I1','I2','I3']])
            self.folders={'finrca_1':label_dir};self.baseline_lock='fixed'
        def labels(self):
            calls['labels']+=1
            return {('finrca_1',identity):'invoice_repeat' for identity in ['I1','I2','I3']}
    class Probe:
        def __init__(self,settings):self.provider=settings.provider
        def verify_free(self):return {'provider':self.provider,'price':0}
        def close(self):pass
    class FakeClient:
        def __init__(self,*args):pass
        def infer(self,payload,arm):
            assert calls['labels']==0
            calls['infer']+=1
            return {'status':'template_fallback','verdict':fallback_verdict(payload),
                'audit':{'passed':False,'errors':[],'semantic_validation':False},'attempts':[],'usage':{}}
        def close(self):pass
    monkeypatch.setattr(pipeline,'Population',FakePopulation);monkeypatch.setattr(pipeline,'BaseClient',Probe)
    monkeypatch.setattr(pipeline,'Client',FakeClient);monkeypatch.setattr(pipeline,'evidence_for',lambda *args:bundle())
    pipeline.prepare(tmp_path,'test',1,10)
    with pytest.raises(FileNotFoundError):pipeline.evaluate(tmp_path,'test')
    pipeline.run(tmp_path,'test','ollama')
    before=calls['infer'];pipeline.run(tmp_path,'test','ollama');assert calls['infer']==before
    with pytest.raises(FileNotFoundError):pipeline.evaluate(tmp_path,'test')
    pipeline.run(tmp_path,'test','evren')
    assert calls['labels']==0 and calls['infer']==6
    labels_file.write_text('changed evaluator bytes',encoding='utf-8')
    with pytest.raises(ValueError,match='Evaluator file changed'):pipeline.evaluate(tmp_path,'test')
    labels_file.write_text('original evaluator bytes',encoding='utf-8')
    reports=pipeline.evaluate(tmp_path,'test');assert calls['labels']==1
    for report in reports.values():
        for result in report['sources']['finrca']['arms'].values():
            assert result['quality']['template_fallback']==1
            assert result['sample']['hybrid']['fn']==1
    pipeline.publish(tmp_path,'test');pipeline.publish(tmp_path,'test')
    assert len(service.reports(tmp_path)['reports'])==2
    assert pipeline.evaluate(tmp_path,'test')==reports and calls['labels']==1
    app=FastAPI();app.include_router(service.router(tmp_path));api=TestClient(app)
    assert api.get('/api/payables-system2-controlled/reports').status_code==200
    assert api.get('/api/payables-system2-controlled/progress').json()['runs'][0]['evaluated']
    report=reports['ollama'];sid=read(pipeline.folder_for(tmp_path,'test')/'sample.json')[0]['sample_id']
    assert api.get('/api/payables-system2-controlled/case/'+report['id']+'/'+sid+'/v3_full').status_code==200
    casefile=pipeline.folder_for(tmp_path,'test')/'ollama/cases.json';casefile.write_text('[]',encoding='utf-8')
    assert api.get('/api/payables-system2-controlled/case/'+report['id']+'/'+sid+'/v3_full').status_code==503


def test_plan_mutation_and_unsafe_names_are_rejected(tmp_path):
    for name in ['../escape','a/b','a'*71,'']:
        with pytest.raises(ValueError):pipeline.folder_for(tmp_path,name)
    source=tmp_path/'inputs.json';source.write_text('[]',encoding='utf-8')
    plan={'code_sha256':pipeline.code_hashes(),'files_sha256':{'inputs.json':pipeline.sha(source)}}
    planfile=tmp_path/'plan.json';planfile.write_text(json.dumps(plan),encoding='utf-8')
    original=planfile.read_bytes()
    (tmp_path/'freeze.json').write_text(json.dumps({'plan_sha256':pipeline.sha(planfile)}),encoding='utf-8')
    assert pipeline.check(tmp_path)==plan
    planfile.write_text(json.dumps({**plan,'changed':True}),encoding='utf-8')
    with pytest.raises(ValueError,match='plan changed'):pipeline.check(tmp_path)
    planfile.write_bytes(original);source.write_text('[1]',encoding='utf-8')
    with pytest.raises(ValueError,match='input changed'):pipeline.check(tmp_path)


def test_evren_free_guard_is_rechecked_before_repair_and_blocks_newly_paid_model(tmp_path):
    key=tmp_path/'testkey.txt';key.write_text('dummy-test-key',encoding='utf-8')
    price={'prompt_token_price':0,'completion_token_price':0,'currency':'CR','free_until':'2030-01-01'}
    identity={'provider':'evren','model':'deepseek-v4.1-flash','pricing':price,'local':False}
    calls={'models':0,'posts':0}
    def handle(request):
        if request.url.path=='/v1/terms/status':return httpx.Response(200,json={'accepted':True})
        if request.url.path=='/v1/models':
            calls['models']+=1
            pricing=price if calls['models']==1 else {**price,'completion_token_price':1}
            return httpx.Response(200,json={'data':[{'id':'deepseek-v4.1-flash','task':'chat','pricing':pricing}]})
        assert request.url.path=='/v1/chat/completions'
        calls['posts']+=1
        return httpx.Response(200,json={'choices':[{'message':{'content':'{}'},'finish_reason':'stop'}]})
    client=Client(Settings('evren','deepseek-v4.1-flash',str(key),1800),identity,transport=httpx.MockTransport(handle))
    try:result=client.infer(base(),'v3_full')
    finally:client.close()
    assert result['status']=='template_fallback' and len(result['attempts'])==2
    assert calls=={'models':2,'posts':1}


def test_live_template_has_no_llm_calls_no_promotion_and_reuses_audited_cache(tmp_path,monkeypatch):
    class FakePopulation:
        def __init__(self,root):self.rows=pd.DataFrame([sample_row()])
    def forbidden(*args,**kwargs):raise AssertionError('Read-only and template paths cannot call models')
    monkeypatch.setattr(service,'Population',FakePopulation)
    monkeypatch.setattr(service,'Retriever',lambda:object())
    monkeypatch.setattr(service,'evidence_for',lambda *args:bundle())
    monkeypatch.setattr(service,'Client',forbidden)
    monkeypatch.setattr(service,'BaseClient',forbidden)
    app=FastAPI();app.include_router(service.router(tmp_path));api=TestClient(app)
    assert api.get('/api/payables-system2-controlled/reports').json()['status']=='not_complete'
    assert api.get('/api/payables-system2-controlled/progress').json()['runs']==[]
    body={'cohort':'finrca_1','identity':'I1','provider':'template'}
    first=api.post('/api/payables-system2-controlled/review',json=body)
    assert first.status_code==200
    result=first.json()
    assert result['reliability']['mode']=='template_only' and result['reliability']['attempts']==0
    assert result['sample']['baseline_class']==result['sample']['hybrid_class']=='normal'
    assert result['classification_promoted'] is False and result['included_in_benchmark'] is False
    assert result['interactive_only'] is True
    assert api.post('/api/payables-system2-controlled/review',json=body).json()['cached'] is True
    assert len(list((tmp_path/'outputs/payables_system2_controlled_v1/interactive').glob('*.json')))==1
    assert api.post('/api/payables-system2-controlled/review',json={**body,'cohort':'../secret'}).status_code==422
