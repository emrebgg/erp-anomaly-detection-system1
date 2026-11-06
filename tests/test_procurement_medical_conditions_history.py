"""Original1.12.1 snapshots survive new optional medical condition fields."""
from copy import deepcopy
import json

import pytest
from fastapi.testclient import TestClient

from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from procurement_legal.schemas import ReviewRequest
from research_tools.model_draft_contract_fixtures import legacy_fixtures
from tests.test_procurement_medical_conditions import independent


@pytest.fixture(scope='module')
def originals():return legacy_fixtures(gemma_v4=True)


def test_original_v1121_inputs_and_drafts_survive_reports_and_backup(originals,tmp_path):
    assert len(originals)==5
    saved=[]
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        for row in originals:
            case=row['case'];snapshot=case['snapshot']
            assert row['result']['engine_sha256']==history.CONDITION_INTAKE_LEGACY_ENGINE
            assert row['result']['model_rationales']['version']=='procurement_model_drafts_v4'
            assert all('medical_conditions_recorded' not in order for order in snapshot['input']['orders'])
            assert validate_snapshot(snapshot)==snapshot
            current,_=client.app.state.store.save(case['id'],deepcopy(snapshot),case['title'])
            assert current['snapshot']==snapshot;saved.append(current)
            assert client.get('/api/operator/cases/'+current['id']+'/report').status_code==200
        backup=client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'restore')) as client:
        preview=client.post('/api/operator/backup/preview',files={'file':('old.gz',backup,'application/gzip')})
        assert preview.status_code==200,preview.text
        assert client.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']}).json()['added']==5
        for case in saved:assert client.get('/api/operator/cases/'+case['id']).json()['snapshot']==case['snapshot']


def test_corrupt_v1121_implementation_is_rejected(originals,tmp_path,monkeypatch):
    path=tmp_path/'bad.zip';path.write_bytes(history.CONDITION_INTAKE_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history,'CONDITION_INTAKE_LEGACY_ARCHIVE',path)
    with pytest.raises(ValueError,match='integrity'):history.run_historical('validate',originals[0]['case']['snapshot'])


def test_new_condition_fields_are_saved_reported_and_protected_from_tamper(tmp_path):
    with TestClient(create_app(folder=tmp_path)) as client:
        payload=ReviewRequest.model_validate(independent('no','no')).model_dump(mode='json')
        response=client.post('/api/procurement-legal/review',json=payload)
        assert response.status_code==200,response.text
        result=response.json()
        request={'session_id':result['review_session_id'],'expected_analysis_sha256':result['analysis_sha256'],'title':'SYNTHETIC independent medical conditions'}
        response=client.post('/api/operator/cases',json=request);assert response.status_code==200,response.text
        case=response.json()['case'];snapshot=case['snapshot']
        assert snapshot['input']['orders'][0]['medical_stocking_condition']=='no'
        assert snapshot['input']['orders'][0]['medical_emergency_condition']=='no'
        report=client.get('/api/operator/cases/'+case['id']+'/report');assert report.status_code==200
        assert 'Karşılanmadığı bildirilmiş' in report.text and 'ikisinin de karşılanmadığı bildirilmiş' in report.text
        altered=deepcopy(snapshot);altered['input']['orders'][0]['medical_stocking_condition']='yes'
        with pytest.raises(ValueError):validate_snapshot(altered)
