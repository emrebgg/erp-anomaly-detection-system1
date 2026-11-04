import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from payables_system2_v2 import experiment,service
from payables_system2_v2.retrieval import Retriever
from payables_system2_v2.client import Settings
from tests.test_payables_system2_v2_retrieval import write_tables


def test_effective_account_uses_historical_value_before_future_change(tmp_path):
    values={'invoices':[{'invoice_id':'I','vendor_id':'V','invoice_number':'N','invoice_total':'10','currency':'EUR','invoice_date':'2026-01-01'}],
      'payments':[{'payment_id':'P','vendor_id':'V','payment_amount':'10','payment_currency':'EUR','payment_date':'2026-01-02','bank_account_id':'OLD','reference_number':'REF'}],
      'payment_allocations':[{'payment_id':'P','invoice_id':'I','allocated_amount':'10'}],
      'vendors':[{'vendor_id':'V','bank_account_token':'NEW'}],
      'vendor_change_log':[{'change_id':'C','vendor_id':'V','field_changed':'bank_account_token','old_value':'OLD','new_value':'NEW','changed_at':'2026-02-01'}]}
    write_tables(tmp_path,values)
    b=Retriever().financial(tmp_path,{'primary_entity_type':'payment','primary_entity_id':'P'})
    fact=next(f for f in b['payload']['computed_facts'] if f['kind']=='payment_account_at_date')
    assert fact['value']['matches_observed_effective_account'] is True
    assert 'payment_account_conflict' not in b['candidate_signals']


def test_no_provider_calls_on_readonly_results_and_invalid_review_inputs(tmp_path):
    app=FastAPI();app.include_router(service.router(tmp_path));client=TestClient(app)
    r=client.get('/api/payables-system2-v2/reports')
    assert r.status_code==200 and r.json()['status']=='not_run'
    assert client.post('/api/payables-system2-v2/review',json={'cohort':'../../secret','identity':'x','provider':'evren'}).status_code==422
    assert client.get('/api/payables-system2-v2/case/unknown/id').status_code==404
    assert client.get('/api/payables-system2-v2/cases',params={'report_id':'../escape'}).status_code==404


def test_blind_input_has_no_ml_hypothesis_and_assisted_keeps_truth_out():
    bundle={'payload':{'records':[]}}
    row={'baseline_class':'normal','score':.2,'threshold':.8,'baseline_alarm':False,'actual_class':'invoice_repeat'}
    assert 'ml_hypothesis' not in experiment.inference_payload(bundle,row,'blind')
    assisted=experiment.inference_payload(bundle,row,'assisted')
    assert assisted['ml_hypothesis']['predicted_class']=='normal'
    assert 'actual_class' not in json.dumps(assisted)


def test_experiment_names_are_bounded_to_own_output_directory(tmp_path):
    with pytest.raises(ValueError):experiment.folder_for(tmp_path,'../escape')
    assert experiment.folder_for(tmp_path,'safe').is_relative_to(tmp_path.resolve())


def test_locked_workflow_retains_failures_and_serves_cited_cases(tmp_path,monkeypatch):
    from tests.test_payables_system2_v2_protocol import base,verdict
    from payables_system2.pipeline import write,sha
    from payables_system2_v2 import VERSION
    from payables_system2_v2.metrics import evaluate_cases
    folder=experiment.folder_for(tmp_path,'test-run');folder.mkdir(parents=True)
    row={'sample_id':'case1','source':'finrca','cohort':'finrca_1','identity':'I1',
         'baseline_class':'normal','baseline_alarm':False,'available':True,'score':0.2,'threshold':0.8,'weight':2.0}
    payload=base();bundle={'sample_id':'case1','payload':payload,'canonical_records':[],
                         'candidate_signals':[],'safe_downgrade_families':[]}
    write(folder/'sample.json',[row]);(folder/'inputs.jsonl').write_text(json.dumps(bundle)+'\n',encoding='utf-8')
    plan={'code_sha256':experiment.hashes(),'dependency_sha256':experiment.dependency_hashes(),
          'sample_sha256':sha(folder/'sample.json'),'inputs_sha256':sha(folder/'inputs.jsonl'),
          'baseline_prediction_lock':'frozen','role':'record_holdout','record_disjoint_from_v1':True,
          'sampling_frame_records':2,'sampling_cells':[],'limits':['synthetic']}
    write(folder/'plan.json',plan)
    settings=Settings('ollama','qwen3.5:9b-q8_0',None,1800)
    class FakeClient:
        def __init__(self,settings):pass
        def verify_free(self):return {'model':'fixed','price':0}
        def infer(self,p):return {'text':json.dumps(verdict()),'usage':{'input_tokens':20,'output_tokens':30}}
        def close(self):pass
    class FakePopulation:
        baseline_lock='frozen'
        def __init__(self,root):pass
        def labels(self):
            assert (folder/experiment.variant(settings,'blind')/'inference_lock.json').exists()
            return {('finrca_1','I1'):'invoice_repeat'}
    monkeypatch.setattr(experiment,'Client',FakeClient);monkeypatch.setattr(experiment,'Population',FakePopulation)
    with pytest.raises(FileNotFoundError):experiment.evaluate(tmp_path,'test-run',settings,'blind')
    experiment.run(tmp_path,'test-run',settings,'blind')
    report=experiment.evaluate(tmp_path,'test-run',settings,'blind')
    assert report['sample_size']==1 and report['sources']['finrca']['sample']['ml']['fn']==1
    experiment.publish(tmp_path,'test-run',settings,'blind')
    app=FastAPI();app.include_router(service.router(tmp_path));client=TestClient(app)
    result=client.get('/api/payables-system2-v2/reports').json()
    assert result['version']==VERSION and len(result['reports'])==1
    selected=client.get('/api/payables-system2-v2/cases',params={'report_id':report['id'],'source':'finrca'}).json()
    assert selected['rows'][0]['sample_id']=='case1'
    detail=client.get('/api/payables-system2-v2/case/'+report['id']+'/case1').json()
    assert detail['verdict']['claims'][0]['fact_ids']==['F001']
    failed={'case1':{'status':'error','verdict':None,'error_type':'ProviderError'}}
    sources,cases=evaluate_cases([row],{'case1':bundle},failed,{('finrca_1','I1'):'invoice_repeat'})
    assert sources['finrca']['sample']['hybrid']['fn']==1
    assert sources['finrca']['explanation_quality']['technical_failures']==1 and len(cases)==1
