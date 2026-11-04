from copy import deepcopy
import gzip
import json
import subprocess
import sys
from uuid import uuid4
from zipfile import ZipFile
import pytest
from fastapi.testclient import TestClient
from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from tests.test_procurement_history import old_case as v4_case


@pytest.fixture(scope='module')
def v5_case(tmp_path_factory):
    root = tmp_path_factory.mktemp('real-v150')
    with ZipFile(history.V5_ARCHIVE) as archive: archive.extractall(root)
    script = '''
import sys,json
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_legal.examples import examples
c=TestClient(create_app(folder=sys.argv[2]))
body=next(e['payload'] for e in examples()['items'] if e['id']=='public_signals')
r=c.post('/api/procurement-legal/review',json=body); assert r.status_code==200,r.text
value=r.json()
s=c.post('/api/operator/cases',json={'session_id':value['review_session_id'],'expected_analysis_sha256':value['analysis_sha256'],'title':'Actual stable V5'})
assert s.status_code==200,s.text
print(json.dumps(s.json()['case'],ensure_ascii=True))
'''
    child = subprocess.run([sys.executable, '-I', '-c', script, str(root), str(root/'records')],
                           capture_output=True, encoding='ascii', cwd=root, timeout=45)
    assert child.returncode == 0, child.stderr
    case = json.loads(child.stdout)
    assert case['snapshot']['result']['engine_sha256'] == history.V5_ENGINE
    return case


def test_v5_is_recomputed_with_its_own_pinned_sources(v5_case):
    assert history.is_historical(v5_case['snapshot']['result'])
    assert validate_snapshot(deepcopy(v5_case['snapshot']))
    assert 'TR-5018-71' not in [s['id'] for s in v5_case['snapshot']['result']['sources']]


@pytest.mark.parametrize('change', ['fact', 'input', 'dossier', 'identity'])
def test_modified_v5_cannot_be_legitimized_by_its_known_identity(v5_case, change):
    snapshot = deepcopy(v5_case['snapshot'])
    if change == 'fact': snapshot['result']['facts'][0]['value'] = 'forged'
    elif change == 'input': snapshot['input']['invoices'][0]['amount'] = '99999.00'
    elif change == 'dossier': snapshot['result']['legal_reasoning']['entries'][0]['state'] = 'no_legal_basis'
    else: snapshot['result']['source_verification']['registry_sha256'] = history.LEGACY_CORPUS
    with pytest.raises(ValueError): validate_snapshot(snapshot)


def test_backup_with_both_old_engines_restores_without_new_law(v4_case, v5_case, tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as source:
        saved = [source.app.state.store.save(str(uuid4()), deepcopy(case['snapshot']), case['title'])[0] for case in (v4_case, v5_case)]
        backup = source.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as target:
        p = target.post('/api/operator/backup/preview', files={'file': ('mixed.gz', backup, 'application/gzip')})
        assert p.status_code == 200, p.text
        assert target.post('/api/operator/backup/restore', json={'preview_id': p.json()['preview_id']}).json()['added'] == 2
        for old in saved:
            opened = target.get('/api/operator/cases/'+old['id'])
            assert opened.status_code == 200 and opened.json()['snapshot_sha256'] == old['snapshot_sha256']
            report = target.get('/api/operator/cases/'+old['id']+'/report')
            assert report.status_code == 200 and 'Arşiv incelemesi' in report.text
            assert 'Kamu zararı koşulları' not in report.text


def test_bad_identity_is_rejected_before_any_batch_execution(v4_case, v5_case, monkeypatch):
    bad = deepcopy(v5_case['snapshot']); bad['result']['engine_sha256'] = '0'*64
    calls=[]; monkeypatch.setattr(history,'_execute',lambda *args:calls.append(args))
    with pytest.raises(ValueError): history.validate_historical_batch([v4_case['snapshot'],v5_case['snapshot'],bad])
    assert calls == []


def test_v5_archive_corruption_is_not_hidden_by_v4_archive(v5_case,tmp_path,monkeypatch):
    bad = tmp_path/'changed.zip'; bad.write_bytes(history.V5_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history,'V5_ARCHIVE',bad)
    with pytest.raises(ValueError,match='integrity'): validate_snapshot(v5_case['snapshot'])
