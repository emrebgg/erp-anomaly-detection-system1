import numpy as np
import pandas as pd
import pytest
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits
from fastapi import FastAPI
from fastapi.testclient import TestClient

from finrca_benchmark.core import write_once
from payables_model import evidence
from payables_model_v2 import core,pipeline,service


def fitted(learner):
    rng=np.random.default_rng(3)
    x=pd.DataFrame(rng.normal(size=(80,3)),columns=['a','b','c'])
    y=np.tile([0,1,4,5],20)
    with threadpool_limits(limits=2):
        model=(CatBoostClassifier(iterations=4,depth=2,thread_count=2,loss_function='MultiClass',verbose=False,allow_writing_files=False)
            if learner=='catboost' else HistGradientBoostingClassifier(max_iter=4,max_leaf_nodes=3,min_samples_leaf=2,early_stopping=False))
        model.fit(x,y)
    return model,x


@pytest.mark.parametrize('learner',['catboost','hgb'])
def test_native_contributions_reconstruct_probability_and_margin(learner):
    model,x=fitted(learner)
    info={'learner':learner,'reference_medians':x.median().tolist()}
    chosen=x.iloc[[4]]
    with threadpool_limits(limits=2):p=pipeline.probabilities(model,chosen)[0]
    explanation=service.contributions(model,chosen,info,p,int(p.argmax()))
    assert explanation['additivity_error']<1e-7
    assert explanation['method']==('native_tree_shap' if learner=='catboost' else 'ordered_feature_path')
    assert abs(explanation['base_margin_difference']+sum(f['contribution'] for f in explanation['features'])-explanation['raw_margin_difference'])<1e-7
    if learner=='hgb':assert 'NOT SHAP' in explanation['limits']


def test_packet_never_reads_evaluation_answers(tmp_path,monkeypatch):
    model,x=fitted('hgb');chosen=x.iloc[[2]].copy();chosen.index=['current']
    cohort=f'synb2b_{core.SOURCE_TEST[0]}';profile='specialist_hgb'
    out=tmp_path/'outputs'/core.VERSION;folder=out/'worlds'/cohort;folder.mkdir(parents=True)
    pd.DataFrame({'transaction_id':['prior','current'],'buyer_id':['B']*2,'supplier_id':['S']*2,
        'timestamp':[1704067200,1704153600],'amount':[100.,101.],'payment_terms_days':[30]*2,
        'supplier_bank_account':['BANK']*2,'actual_class':['secret']*2}).to_parquet(folder/'operational.parquet',index=False)
    matrix=out/'matrices'/cohort;matrix.mkdir(parents=True);chosen.to_parquet(matrix/'features.parquet')
    with threadpool_limits(limits=2):p=pipeline.probabilities(model,chosen)
    pd.DataFrame(p,index=['current'],columns=[profile+'_11__'+c for c in service.CLASSES]).to_parquet(folder/'predictions.parquet')
    info={'features':list(chosen),'learner':'hgb','reference_medians':x.median().tolist(),'model_sha256':'test',
        'operating_points':{'synb2b':{'threshold':.4}}}
    write_once(out/'freeze.json',{'fits':{core.fit_name(profile,11,'synb2b'):info}})
    monkeypatch.setattr(service,'context',lambda *_:(tmp_path,out,folder,'synb2b',{'selected_profile':profile,'prediction_lock_sha256':'locked'}))
    monkeypatch.setattr(service.pipeline,'load_model',lambda *_:model)
    def forbidden(*_):raise AssertionError('Truth cannot be opened by packet')
    monkeypatch.setattr(service.pipeline.v1,'target_labels',forbidden)
    packet=service.packet(tmp_path,cohort,'current')
    evidence.assert_no_answers(packet)
    assert packet['system2_used'] is False
    assert packet['numeric_explanation']['method']=='ordered_feature_path'
    assert [r['record_id'] for r in packet['records']]==['current','prior']
    assert packet['retrieval']['complete_required_evidence_verified'] is False


def test_readonly_api_and_review_only_guard(tmp_path):
    from ledger_api.review_mode import ReviewOnlyGuard
    app=FastAPI();app.include_router(service.router(tmp_path));client=TestClient(app)
    assert client.get('/api/payables-model-v2/report').status_code==503
    assert client.get('/api/payables-model-v2/cases?outcome=not-registered').status_code==422
    assert client.get('/api/payables-model-v2/system2-packet/unknown/id').status_code==404
    assert client.post('/api/payables-model-v2/report').status_code==405
    guarded=TestClient(ReviewOnlyGuard(app,enabled=True))
    assert guarded.get('/api/payables-model-v2/report').status_code==403


def test_repaired_weighted_hgb_pipeline_handles_source_empty_columns():
    from sklearn.pipeline import Pipeline
    from payables_model_v2.preprocessing import EmptyColumnFiller
    x=pd.DataFrame({'a':np.arange(80,dtype=float),'empty':np.nan})
    y=np.tile([0,1,4,5],20)
    model=Pipeline([('empty_columns',EmptyColumnFiller()),('classifier',HistGradientBoostingClassifier(max_iter=4,min_samples_leaf=2))])
    with threadpool_limits(limits=2):
        model.fit(x,y,classifier__sample_weight=np.ones(80))
        p=pipeline.probabilities(model,x.iloc[:2])
    assert p.shape==(2,6) and np.allclose(p.sum(axis=1),1)
