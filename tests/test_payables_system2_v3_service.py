import pandas as pd
from fastapi import FastAPI
from fastapi.testclient import TestClient
from payables_system2_v3 import service
from tests.test_payables_system2_v2_protocol import base


def test_template_mode_makes_no_provider_call_and_never_promotes_classification(tmp_path,monkeypatch):
    payload=base()
    class FakePopulation:
        def __init__(self,root):
            self.rows=pd.DataFrame([{'cohort':'finrca_1','identity':'I1','source':'finrca',
                'baseline_class':'normal','score':.2,'threshold':.8,'baseline_alarm':False}])
    def forbidden(*args,**kwargs):raise AssertionError('Template mode cannot call an LLM')
    monkeypatch.setattr(service,'Population',FakePopulation);monkeypatch.setattr(service,'Client',forbidden)
    monkeypatch.setattr(service,'Retriever',lambda:object())
    monkeypatch.setattr(service,'evidence_for',lambda *args:{'payload':payload,'canonical_records':payload['records']})
    app=FastAPI();app.include_router(service.router(tmp_path));client=TestClient(app)
    body={'cohort':'finrca_1','identity':'I1','provider':'template'}
    r=client.post('/api/payables-system2-v3/review',json=body)
    assert r.status_code==200
    result=r.json()
    assert result['reliability']['mode']=='template_only' and result['reliability']['attempts']==0
    assert result['fusion']['classification']=='normal' and result['classification_promoted'] is False
    assert result['included_in_benchmark'] is False
    assert client.post('/api/payables-system2-v3/review',json=body).json()['cached'] is True
    assert len(list((tmp_path/'outputs/payables_system2_v3/interactive').glob('*.json')))==1
    assert client.post('/api/payables-system2-v3/review',json={**body,'cohort':'../secret'}).status_code==422
