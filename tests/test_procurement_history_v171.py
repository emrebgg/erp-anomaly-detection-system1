"""The last V6 patch is verified by its own sealed engine after adding annual budgets."""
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
from procurement_legal.analysis_identity import engine_fingerprint


@pytest.fixture(scope='module')
def original_cases(tmp_path_factory):
    root = tmp_path_factory.mktemp('original-v171')
    with ZipFile(history.V6_PATCH_ARCHIVE) as archive:
        archive.extractall(root)
    script = '''
import json, sys
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_desktop.batching import generate
from procurement_legal.scenarios import line_case
from procurement_legal.examples import examples
client=TestClient(create_app(folder=sys.argv[2]))
body=line_case()
body['invoice_lines'][0]['quantity']='12'
body['invoices'].append({**body['invoices'][0],'id':'other-invoice','order_id':None,'buyer_id':'other-hospital'})
body['payments'].append({**body['payments'][0],'id':'other-payment','invoice_id':'other-invoice'})
cases=[]
for i in range(2):
    if i:
        body=next(e['payload'] for e in examples()['items'] if e['id']=='approval_sequence')
        body['orders']=[{**body['orders'][0],'id':f'order-{j}','need_id':f'need-{j}'} for j in range(13)]
    response=client.post('/api/procurement-legal/review',json=body)
    assert response.status_code==200,response.text
    result=response.json()
    if i:
        snapshot=client.app.state.sessions.get(result['review_session_id'])
        snapshot['result']['legal_reasoning']=generate('main',snapshot['result'],None,None,
            lambda batch,timeout:{'mode':'fallback','attempts':0,'failure_code':'fixture_provider_unavailable'})
        result['review_session_id']=client.app.state.sessions.put(snapshot)
    saved=client.post('/api/operator/cases',json={'session_id':result['review_session_id'],
        'expected_analysis_sha256':result['analysis_sha256'],'title':'Original 1.7.1 '+str(i)})
    assert saved.status_code==200,saved.text
    cases.append(saved.json()['case'])
print(json.dumps(cases,ensure_ascii=True))
'''
    response = subprocess.run([sys.executable, '-I', '-c', script, str(root), str(root/'records')],
                              capture_output=True, encoding='ascii', cwd=root, timeout=45)
    assert response.returncode == 0, response.stderr
    cases = json.loads(response.stdout)
    assert all(c['snapshot']['result']['engine_sha256'] == history.V6_PATCH_ENGINE for c in cases)
    return cases


def test_v171_original_meaning_and_batch_metadata_survive(original_cases):
    assert engine_fingerprint() != history.V6_PATCH_ENGINE
    for case in original_cases:
        snapshot = case['snapshot']
        assert history.is_historical(snapshot['result'])
        assert validate_snapshot(snapshot) is snapshot
    result = original_cases[0]['snapshot']['result']
    assert next(f for f in result['findings'] if f['control'] == 'line_acceptance')['status'] == 'review_candidate'
    generation = original_cases[1]['snapshot']['result']['legal_reasoning']['generation']
    assert generation['eligible_findings'] == 13 and generation['post_attempts'] == 0


@pytest.mark.parametrize('part', ['fact', 'engine', 'batch'])
def test_v171_rehashed_tampering_fails(original_cases, part):
    snapshot = deepcopy(original_cases[1]['snapshot'])
    if part == 'fact': snapshot['result']['facts'][0]['value'] = 'forged'
    elif part == 'engine': snapshot['result']['engine_sha256'] = engine_fingerprint()
    else: snapshot['result']['legal_reasoning']['generation']['model_findings'] = 13
    with pytest.raises(ValueError): validate_snapshot(snapshot)


def test_v171_report_backup_restore_keep_original_snapshot(original_cases, tmp_path):
    saved_cases = []
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        for case in original_cases:
            saved, created = client.app.state.store.save(case['id'], deepcopy(case['snapshot']), case['title'])
            assert created
            saved_cases.append(saved)
            report = client.get('/api/operator/cases/'+saved['id']+'/report')
            assert report.status_code == 200 and 'Arşiv incelemesi' in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('v171.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        restored = client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']})
        assert restored.json()['added'] == len(original_cases)
        for case in saved_cases:
            actual = client.get('/api/operator/cases/'+case['id']).json()
            assert actual['snapshot'] == case['snapshot']
            assert actual['snapshot_sha256'] == case['snapshot_sha256']


def test_corrupted_v171_archive_cannot_validate(original_cases, tmp_path, monkeypatch):
    bad = tmp_path/'changed.zip'
    bad.write_bytes(history.V6_PATCH_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history, 'V6_PATCH_ARCHIVE', bad)
    with pytest.raises(ValueError, match='integrity'):
        history.run_historical('validate', original_cases[0]['snapshot'])
