"""Sealed 1.8/1.9 calculations retain their meaning after narrowing the exception."""
from copy import deepcopy
import json
import subprocess
import sys
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from procurement_budget.core import compute
from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.store import digest
from procurement_desktop.validation import validate_snapshot
from procurement_legal.analysis_identity import engine_fingerprint


@pytest.fixture(scope='module')
def original_case(tmp_path_factory):
    root = tmp_path_factory.mktemp('sealed-v190')
    with ZipFile(history.BUDGET_V1_ARCHIVE) as archive: archive.extractall(root)
    script = '''
import json,sys
sys.path.insert(0,sys.argv[1])
from copy import deepcopy
from datetime import date,timedelta
from fastapi.testclient import TestClient
from procurement_budget.examples import example
from procurement_desktop.app import create_app
body=example(); seed=deepcopy(body['scopes'][0]['spending'][0])
body['scopes'][0]['spending']=[{**seed,'id':f'row-{i}','transaction_key':f'ERP-{i}',
    'amount':'600000','procedure':'direct_22d','purpose':'representation',
    'spending_date':str(date(2026,9,1)+timedelta(days=i))} for i in range(20)]
with TestClient(create_app(folder=sys.argv[2])) as client:
    response=client.post('/api/operator/budgets/review',json=body)
    assert response.status_code==200,response.text
    result=response.json()
    saved=client.post('/api/operator/cases',json={'session_id':result['review_session_id'],
        'expected_analysis_sha256':result['analysis_sha256'],
        'expected_budget_sha256':result['budget_review']['review_sha256'],'title':'Synthetic original 1.9.0'})
    assert saved.status_code==200,saved.text
    print(json.dumps(saved.json()['case'],ensure_ascii=True))
'''
    response = subprocess.run([sys.executable, '-I', '-c', script, str(root), str(root/'records')],
                              capture_output=True, encoding='ascii', cwd=root, timeout=45)
    assert response.returncode == 0, response.stderr
    case = json.loads(response.stdout)
    assert case['snapshot']['result']['engine_sha256'] == history.BUDGET_V1_ENGINE
    return case


def test_old_general_representation_result_is_preserved_but_new_review_abstains(original_case):
    snapshot = original_case['snapshot']
    assert engine_fingerprint() != history.BUDGET_V1_ENGINE
    assert history.is_historical(snapshot['result'])
    assert validate_snapshot(snapshot) is snapshot
    budget = snapshot['result']['budget_review']
    assert budget['checks'][-1]['status'] == 'no_signal'
    assert 'representation_kind' not in budget['input']['scopes'][0]['spending'][0]
    assert compute(budget['input'], snapshot['result']['analysis_sha256'])['checks'][-1]['status'] == 'insufficient_evidence'


@pytest.mark.parametrize('mutation', ['qualification', 'status', 'identity'])
def test_old_snapshot_cannot_be_rehashed_to_claim_new_qualification(original_case, mutation):
    snapshot = deepcopy(original_case['snapshot']); budget = snapshot['result']['budget_review']
    if mutation == 'qualification':
        budget['input']['scopes'][0]['spending'][0]['representation_kind'] = 'subsistence'
        budget['input_sha256'] = digest(budget['input'])
    elif mutation == 'status': budget['checks'][-1]['status'] = 'review_candidate'
    else: snapshot['result']['engine_sha256'] = engine_fingerprint()
    budget['review_sha256'] = digest({k:v for k,v in budget.items() if k!='review_sha256'})
    with pytest.raises(ValueError): validate_snapshot(snapshot)


def test_old_report_backup_restore_preserve_snapshot(original_case, tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        saved, created = client.app.state.store.save(original_case['id'], deepcopy(original_case['snapshot']), original_case['title'])
        assert created
        report = client.get('/api/operator/cases/'+saved['id']+'/report')
        assert report.status_code == 200 and 'Arşiv incelemesi' in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('v190.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        restored = client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']})
        assert restored.json()['added'] == 1
        actual = client.get('/api/operator/cases/'+saved['id']).json()
        assert actual['snapshot'] == saved['snapshot']
        assert actual['snapshot_sha256'] == saved['snapshot_sha256']


def test_corrupt_v190_archive_cannot_validate(original_case, tmp_path, monkeypatch):
    bad = tmp_path/'changed.zip'; bad.write_bytes(history.BUDGET_V1_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history, 'BUDGET_V1_ARCHIVE', bad)
    with pytest.raises(ValueError, match='integrity'): history.run_historical('validate', original_case['snapshot'])
