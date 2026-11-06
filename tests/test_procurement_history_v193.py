"""Old legal-scope decisions stay frozen; a new review resolves them separately."""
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
def original(tmp_path_factory):
    root = tmp_path_factory.mktemp('original-v193')
    with ZipFile(history.SCOPE_LEGACY_ARCHIVE) as archive:
        archive.extractall(root)
    script = '''
import sys,json
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_legal.examples import examples
from procurement_legal.schemas import ReviewRequest
# Construct and normalize with the archived schema, so new optional fields
# are never smuggled into an old release's input contract.
body=deepcopy(next(e['payload'] for e in examples()['items'] if e['id']=='public_signals'))
body['context'].update(institution_type='private_hospital',procurement_scope='included',
    budget_scope='exempt',acceptance_scope='included',
    scope_reference='SYNTHETIC: unresolved institution classification',
    acceptance_scope_reference='SYNTHETIC: contract regime declaration')
body=ReviewRequest.model_validate(body).model_dump(mode='json')
with TestClient(create_app(folder=sys.argv[2])) as c:
    response=c.post('/api/procurement-legal/review',json=body)
    assert response.status_code==200,response.text
    result=response.json()
    response=c.post('/api/operator/cases',json={'session_id':result['review_session_id'],
        'expected_analysis_sha256':result['analysis_sha256'],'title':'SYNTHETIC original v193 scope conflict'})
    assert response.status_code==200,response.text
    print(json.dumps(response.json()['case'],ensure_ascii=True))
'''
    response = subprocess.run([sys.executable, '-X', 'utf8', '-I', '-c', script, str(root), str(root/'records')],
                              cwd=root, capture_output=True, encoding='utf8', timeout=45)
    assert response.returncode == 0, response.stderr
    case = json.loads(response.stdout)
    assert case['snapshot']['result']['engine_sha256'] == history.SCOPE_LEGACY_ENGINE
    return case


def test_old_scope_is_preserved_and_new_review_removes_model_permission(original, tmp_path):
    snapshot = original['snapshot']
    assert validate_snapshot(snapshot) is snapshot
    old_split = next(e for e in snapshot['result']['legal_reasoning']['entries'] if e['control'] == 'split_purchase')
    assert old_split['state'] == 'conditional_concern'
    with TestClient(create_app(folder=tmp_path)) as c:
        response = c.post('/api/procurement-legal/review', json=snapshot['input'])
        assert response.status_code == 200, response.text
    result = response.json()
    new_split = next(e for e in result['legal_reasoning']['entries'] if e['control'] == 'split_purchase')
    assert new_split['state'] == 'insufficient_basis'
    assert snapshot['result']['legal_reasoning']['entries'] != result['legal_reasoning']['entries']
    assert old_split['state'] == 'conditional_concern'  # Never silently rewrite saved evidence.


def test_old_report_backup_and_restore_preserve_snapshot(original, tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as c:
        saved, _ = c.app.state.store.save(original['id'], deepcopy(original['snapshot']), original['title'])
        report = c.get('/api/operator/cases/' + saved['id'] + '/report')
        assert report.status_code == 200, report.text
        assert 'Arşiv incelemesi' in report.text
        backup = c.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as c:
        preview = c.post('/api/operator/backup/preview', files={'file': ('old.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        assert c.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}).json()['added'] == 1
        restored = c.get('/api/operator/cases/' + saved['id']).json()
        assert restored['snapshot'] == original['snapshot']


def test_rehashed_historical_scope_cannot_be_rewritten(original):
    from payables_system2.protocol import digest
    snapshot = deepcopy(original['snapshot'])
    dossier = snapshot['result']['legal_reasoning']
    entry = next(e for e in dossier['entries'] if e['control'] == 'split_purchase')
    entry['state'] = 'insufficient_basis'
    dossier['dossier_sha256'] = digest({k: v for k, v in dossier.items() if k != 'dossier_sha256'})
    with pytest.raises(ValueError):
        validate_snapshot(snapshot)


def test_changed_v193_archive_is_rejected(original, tmp_path, monkeypatch):
    path = tmp_path/'changed.zip'
    path.write_bytes(history.SCOPE_LEGACY_ARCHIVE.read_bytes() + b'changed')
    monkeypatch.setattr(history, 'SCOPE_LEGACY_ARCHIVE', path)
    with pytest.raises(ValueError, match='integrity'):
        history.run_historical('validate', original['snapshot'])
