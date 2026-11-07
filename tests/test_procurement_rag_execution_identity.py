"""Standalone source exports bind the exact pinned normalizer bytes."""
from fastapi.testclient import TestClient
import pytest

import procurement_desktop.app as app_module
from payables_system2.protocol import digest
from procurement_legal.analysis_identity import engine_fingerprint
from procurement_rag import service, rationales_v2
from procurement_rag.retrieval_v2 import normalization_identity
from research_tools.evaluate_retrieval_challenge import load_inputs, requests_for


def request():
    plan=load_inputs();item=next(i for i in plan['items'] if i['id']=='rc-limit-22d-02')
    return requests_for(item,plan)[0][1]


def test_standalone_receipt_binds_normalizer_files_and_preserves_frozen_model_policy(tmp_path):
    with TestClient(app_module.create_app(folder=tmp_path)) as client:
        response=client.post('/api/procurement-rag/retrieve',json=request())
        assert response.status_code==200,response.text
        value=response.json()
        assert value['normalizer_sha256']==service.NORMALIZER_SHA256==normalization_identity()
        assert value['retrieval_sha256']==digest({k:v for k,v in value.items() if k!='retrieval_sha256'})
        assert any(r['source_id']=='TR-LIMIT-22D' for r in value['matches'])
        assert value['model_called'] is False
    assert engine_fingerprint()=='aeb257964b9801d67ec1f3941b67f85cab4d297c9c5386034bb24943c9ec26f6'
    assert rationales_v2.policy_hash()=='51000c4d28ed39b84f089ed8b53196a3d2e27db5b60710eb98adb41bcc984982'


def test_patched_same_version_normalizer_fails_before_retrieval(tmp_path,monkeypatch):
    calls=[]
    monkeypatch.setattr(service,'normalization_identity',lambda:'a'*64)
    monkeypatch.setattr(service,'retrieve',lambda value:calls.append(value))
    with TestClient(app_module.create_app(folder=tmp_path)) as client:
        response=client.post('/api/procurement-rag/retrieve',json=request())
        assert response.status_code==503 and 'Türkçe arama bileşeni' in response.json()['detail']
    assert calls==[]


def test_launcher_rejects_modified_normalizer_before_opening_the_application(tmp_path,monkeypatch):
    from procurement_desktop.launcher import preflight
    from procurement_rag import retrieval_v2
    monkeypatch.setattr(retrieval_v2,'normalization_identity',lambda:'a'*64)
    with pytest.raises(ValueError,match='Türkçe arama bileşeni'):
        preflight(tmp_path)
