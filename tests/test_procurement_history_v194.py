"""The last release without model-written prose retains its original snapshots."""
from copy import deepcopy
import json
import subprocess
import sys
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot


@pytest.fixture(scope='module')
def originals(tmp_path_factory):
    root = tmp_path_factory.mktemp('original-v194')
    with ZipFile(history.DRAFT_LEGACY_ARCHIVE) as archive:
        archive.extractall(root)
    script = '''
import sys,json,importlib
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
cases=[]
with TestClient(create_app(folder=sys.argv[2])) as c:
    for domain in ('main','tender','contract','payment','budget'):
        if domain=='main':
            body=ReviewRequest.model_validate(next(e['payload'] for e in examples()['items'] if e['id']=='approval_sequence')).model_dump(mode='json')
            endpoint='/api/procurement-legal/review'
        else:
            body=importlib.import_module('procurement_'+domain+'.examples').example()
            endpoint='/api/operator/'+{'tender':'tenders','contract':'contracts','payment':'payments','budget':'budgets'}[domain]+'/review'
        r=c.post(endpoint,json=body)
        assert r.status_code==200,r.text
        result=r.json()
        save={'session_id':result['review_session_id'],'expected_analysis_sha256':result['analysis_sha256'],'title':'SYNTHETIC original v194 '+domain}
        if domain!='main':save['expected_'+domain+'_sha256']=result[domain+'_review']['review_sha256']
        r=c.post('/api/operator/cases',json=save)
        assert r.status_code==200,r.text
        cases.append(r.json()['case'])
print(json.dumps(cases,ensure_ascii=True))
'''
    run = subprocess.run([sys.executable, '-I', '-c', script, str(root), str(root/'data')],
                         cwd=root, capture_output=True, encoding='utf-8', errors='replace', timeout=90)
    assert run.returncode == 0, run.stderr
    cases = json.loads(run.stdout)
    assert len(cases) == 5
    assert all(c['snapshot']['result']['engine_sha256'] == history.DRAFT_LEGACY_ENGINE for c in cases)
    return cases


def test_old_five_domains_report_backup_restore_without_rewriting(originals, tmp_path):
    saved_cases = []
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        for original in originals:
            snapshot = original['snapshot']
            assert validate_snapshot(snapshot) is snapshot
            saved, _ = c.app.state.store.save(original['id'], deepcopy(snapshot), original['title'])
            saved_cases.append(saved)
            r = c.get('/api/operator/cases/'+saved['id']+'/report')
            assert r.status_code == 200 and 'Arşiv incelemesi' in r.text
        backup = c.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'restored')) as c:
        preview = c.post('/api/operator/backup/preview', files={'file': ('v194.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        assert c.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}).json()['added'] == 5
        for original in saved_cases:
            restored = c.get('/api/operator/cases/'+original['id']).json()
            assert restored['snapshot'] == original['snapshot']


def test_old_engine_cannot_claim_a_new_model_draft(originals):
    snapshot = deepcopy(originals[0]['snapshot'])
    snapshot['result']['model_rationales'] = {}
    with pytest.raises(ValueError):
        validate_snapshot(snapshot)


def test_corrupt_original_archive_is_rejected(originals, tmp_path, monkeypatch):
    changed = tmp_path/'changed.zip'
    changed.write_bytes(history.DRAFT_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history, 'DRAFT_LEGACY_ARCHIVE', changed)
    with pytest.raises(ValueError, match='integrity'):
        history.run_historical('validate', originals[0]['snapshot'])
