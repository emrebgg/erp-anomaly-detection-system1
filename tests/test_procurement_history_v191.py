"""Old default-filled states stay historical; new intake never claims their origin."""
from copy import deepcopy
import json
import subprocess
import sys
from zipfile import ZipFile

from fastapi.testclient import TestClient
import pytest
from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.store import digest
from procurement_desktop.validation import validate_snapshot


@pytest.fixture(scope='module')
def original(tmp_path_factory):
    root = tmp_path_factory.mktemp('sealed-v191')
    with ZipFile(history.INTAKE_LEGACY_ARCHIVE) as archive: archive.extractall(root)
    script = '''
import sys,json
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_contract.examples import example
body=example();body['contracts'][0]['transfers']=[]
for r in body['contracts'][0]['increases']:r.pop('status')
with TestClient(create_app(folder=sys.argv[2])) as c:
    result=c.post('/api/operator/contracts/review',json=body)
    assert result.status_code==200,result.text
    value=result.json()
    saved=c.post('/api/operator/cases',json={'session_id':value['review_session_id'],
        'expected_analysis_sha256':value['analysis_sha256'],
        'expected_contract_sha256':value['contract_review']['review_sha256'],'title':'Synthetic original missing status'})
    assert saved.status_code==200,saved.text
    print(json.dumps({'case':saved.json()['case'],'submitted':body},ensure_ascii=True))
'''
    response = subprocess.run([sys.executable,'-I','-c',script,str(root),str(root/'records')],
                              capture_output=True,encoding='ascii',cwd=root,timeout=45)
    assert response.returncode==0,response.stderr
    value=json.loads(response.stdout)
    assert value['case']['snapshot']['result']['engine_sha256']==history.INTAKE_LEGACY_ENGINE
    return value


def test_original_default_filled_result_preserved_but_original_upload_now_rejected(original,tmp_path):
    snapshot=original['case']['snapshot']
    assert validate_snapshot(snapshot) is snapshot
    contract=snapshot['result']['contract_review']
    assert all(r['status']=='proposed' for r in contract['input']['contracts'][0]['increases'])
    assert all(c['status']=='no_signal' for c in contract['checks'])
    with TestClient(create_app(folder=tmp_path)) as c:
        assert c.post('/api/operator/contracts/review',json=original['submitted']).status_code==422


@pytest.mark.parametrize('part',['status','check','identity'])
def test_rehashed_old_default_states_cannot_change_the_original_result(original,part):
    snapshot=deepcopy(original['case']['snapshot']);contract=snapshot['result']['contract_review']
    if part=='status': contract['input']['contracts'][0]['increases'][0]['status']='approved'
    elif part=='check': contract['checks'][0]['status']='review_candidate'
    else: snapshot['result']['engine_sha256']='0'*64
    contract['review_sha256']=digest({k:v for k,v in contract.items() if k!='review_sha256'})
    with pytest.raises(ValueError):validate_snapshot(snapshot)


def test_old_report_backup_restore_preserve_states_and_display_origin_limit(original,tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        saved,_=c.app.state.store.save(original['case']['id'],deepcopy(original['case']['snapshot']),original['case']['title'])
        report=c.get('/api/operator/cases/'+saved['id']+'/report')
        assert report.status_code==200
        assert 'Arşiv incelemesi' in report.text and 'otomatik doldurulabiliyordu' in report.text
        backup=c.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as c:
        preview=c.post('/api/operator/backup/preview',files={'file':('old.gz',backup,'application/gzip')})
        assert preview.status_code==200,preview.text
        assert c.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']}).json()['added']==1
        loaded=c.get('/api/operator/cases/'+saved['id']).json()
        assert loaded['snapshot']==saved['snapshot'] and loaded['snapshot_sha256']==saved['snapshot_sha256']


def test_corrupt_v191_archive_cannot_validate(original,tmp_path,monkeypatch):
    path=tmp_path/'corrupt.zip';path.write_bytes(history.INTAKE_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history,'INTAKE_LEGACY_ARCHIVE',path)
    with pytest.raises(ValueError,match='integrity'):history.run_historical('validate',original['case']['snapshot'])
