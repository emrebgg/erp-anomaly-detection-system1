"""Preserve old reference wording while a new review reports the evaluated scope."""
from copy import deepcopy
from hashlib import sha256
import json
import subprocess
import sys
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.store import digest
from procurement_desktop.validation import validate_snapshot
from procurement_payment.core import packet
from tests.test_procurement_payment_scope_message import mixed_bank_case


@pytest.fixture(scope='module')
def original(tmp_path_factory):
    root=tmp_path_factory.mktemp('original-v192')
    with ZipFile(history.LINKAGE_LEGACY_ARCHIVE) as archive:archive.extractall(root)
    body=mixed_bank_case();(root/'input.json').write_text(json.dumps(body),encoding='utf-8')
    script='''
import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_payment.core import packet
from procurement_desktop.store import digest
body=json.loads((Path(sys.argv[1])/'input.json').read_text(encoding='utf-8'))
with TestClient(create_app(folder=sys.argv[2])) as c:
    r=c.post('/api/operator/payments/review',json=body)
    assert r.status_code==200,r.text
    result=r.json()
    saved=c.post('/api/operator/cases',json={'session_id':result['review_session_id'],
        'expected_analysis_sha256':result['analysis_sha256'],
        'expected_payment_sha256':result['payment_review']['review_sha256'],'title':'Synthetic mixed bank scope, original 1.9.2'})
    assert saved.status_code==200,saved.text
    print(json.dumps({'case':saved.json()['case'],'submitted':body,'packet_sha256':digest(packet(result['payment_review']['entries']))},ensure_ascii=True))
'''
    response=subprocess.run([sys.executable,'-I','-c',script,str(root),str(root/'records')],cwd=root,capture_output=True,encoding='ascii',timeout=45)
    assert response.returncode==0,response.stderr
    value=json.loads(response.stdout)
    assert value['case']['snapshot']['result']['engine_sha256']==history.LINKAGE_LEGACY_ENGINE
    return value


def test_old_snapshot_preserved_and_new_review_only_changes_the_scope_claim(original,tmp_path):
    old=original['case']['snapshot'];assert validate_snapshot(old) is old
    prior=old['result']['payment_review']
    check=next(c for c in prior['checks'] if c['control']=='shared_reference')
    assert check['status']=='no_signal' and 'bu kontrolün dışında' not in check['observation']
    with TestClient(create_app(folder=tmp_path)) as client:
        r=client.post('/api/operator/payments/review',json=original['submitted']);assert r.status_code==200,r.text
    current=r.json()['payment_review']
    now=next(c for c in current['checks'] if c['control']=='shared_reference')
    assert now['status']==check['status'] and '1 hareket bu kontrolün dışında' in now['observation']
    assert [(c['id'],c['status']) for c in current['checks']]==[(c['id'],c['status']) for c in prior['checks']]
    assert current['entries']==prior['entries']
    assert digest(packet(current['entries']))==original['packet_sha256']


@pytest.mark.parametrize('part',['observation','status','identity'])
def test_rehashed_historical_scope_cannot_be_rewritten(original,part):
    snapshot=deepcopy(original['case']['snapshot']);value=snapshot['result']['payment_review']
    check=next(c for c in value['checks'] if c['control']=='shared_reference')
    if part=='observation':check['observation']='Only evaluated bank movements reconciled'
    elif part=='status':check['status']='review_candidate'
    else:snapshot['result']['engine_sha256']='0'*64
    value['review_sha256']=digest({k:v for k,v in value.items() if k!='review_sha256'})
    with pytest.raises(ValueError):validate_snapshot(snapshot)


def test_v192_report_backup_restore_keep_snapshot_without_false_default_state_notice(original,tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        saved,_=c.app.state.store.save(original['case']['id'],deepcopy(original['case']['snapshot']),original['case']['title'])
        r=c.get('/api/operator/cases/'+saved['id']+'/report');assert r.status_code==200
        assert 'Arşiv incelemesi' in r.text and 'otomatik doldurulabiliyordu' not in r.text
        backup=c.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as c:
        preview=c.post('/api/operator/backup/preview',files={'file':('old.gz',backup,'application/gzip')});assert preview.status_code==200,preview.text
        assert c.post('/api/operator/backup/restore',json={'preview_id':preview.json()['preview_id']}).json()['added']==1
        restored=c.get('/api/operator/cases/'+saved['id']).json()
        assert restored['snapshot']==saved['snapshot'] and restored['snapshot_sha256']==saved['snapshot_sha256']


def test_corrupt_v192_archive_cannot_validate(original,tmp_path,monkeypatch):
    path=tmp_path/'changed.zip';path.write_bytes(history.LINKAGE_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history,'LINKAGE_LEGACY_ARCHIVE',path)
    with pytest.raises(ValueError,match='integrity'):history.run_historical('validate',original['case']['snapshot'])
