"""V6 calculations, including 1.7 batch envelopes, retain their original meaning."""
from copy import deepcopy
import json
import subprocess
import sys
from zipfile import ZipFile

from fastapi.testclient import TestClient
import pytest

from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest


@pytest.fixture(scope='module')
def v6_cases(tmp_path_factory):
    root = tmp_path_factory.mktemp('actual-v170')
    with ZipFile(history.V6_ARCHIVE) as archive:
        archive.extractall(root)
    script = '''
import json, sys
sys.path.insert(0, sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_desktop.batching import generate
from procurement_legal.scenarios import line_case
from procurement_legal.examples import examples
client = TestClient(create_app(folder=sys.argv[2]))
body = line_case()
body['invoice_lines'][0]['quantity'] = '12'
body['invoices'].append({**body['invoices'][0], 'id':'other-invoice', 'order_id':None, 'buyer_id':'other-hospital'})
body['payments'].append({**body['payments'][0], 'id':'other-payment', 'invoice_id':'other-invoice'})
cases=[]
for i in range(2):
    if i:
        body=next(e['payload'] for e in examples()['items'] if e['id']=='approval_sequence')
        body['orders']=[{**body['orders'][0], 'id':f'order-{j}', 'need_id':f'need-{j}'} for j in range(13)]
    response=client.post('/api/procurement-legal/review',json=body)
    assert response.status_code==200,response.text
    result=response.json()
    if i:
        # Exercise the frozen batch format without claiming real model calls.
        snapshot=client.app.state.sessions.get(result['review_session_id'])
        snapshot['result']['legal_reasoning']=generate('main',snapshot['result'],None,None,
            lambda batch,timeout:{'mode':'fallback','attempts':0,'failure_code':'fixture_provider_unavailable'})
        result['review_session_id']=client.app.state.sessions.put(snapshot)
    saved=client.post('/api/operator/cases',json={'session_id':result['review_session_id'],
        'expected_analysis_sha256':result['analysis_sha256'],'title':'Original V6 calculation '+str(i)})
    assert saved.status_code==200,saved.text
    cases.append(saved.json()['case'])
print(json.dumps(cases,ensure_ascii=True))
'''
    response = subprocess.run([sys.executable, '-I', '-c', script, str(root), str(root/'records')],
                              capture_output=True, encoding='ascii', cwd=root, timeout=45)
    assert response.returncode == 0, response.stderr
    cases = json.loads(response.stdout)
    assert all(c['snapshot']['result']['engine_sha256'] == history.V6_ENGINE for c in cases)
    return cases


def test_original_cross_buyer_calculation_is_not_rewritten(v6_cases):
    old = v6_cases[0]['snapshot']
    assert history.is_historical(old['result'])
    assert validate_snapshot(old) is old
    old_finding = next(f for f in old['result']['findings'] if f['control'] == 'line_acceptance')
    assert old_finding['status'] == 'insufficient_evidence'
    current = analyze(ReviewRequest.model_validate(old['input']))
    current_finding = next(f for f in current['findings'] if f['control'] == 'line_acceptance')
    assert current_finding['status'] == 'review_candidate'
    assert current['analysis_sha256'] != old['result']['analysis_sha256']


def test_original_batch_metadata_uses_frozen_v6_policy(v6_cases):
    old = v6_cases[1]['snapshot']
    meta = old['result']['legal_reasoning']['generation']
    assert meta['eligible_findings'] == 13 and meta['post_attempts'] == 0
    assert validate_snapshot(old) is old


@pytest.mark.parametrize('mutation', ['fact', 'identity', 'batch_coverage'])
def test_v6_archive_rejects_rehashed_tampering(v6_cases, mutation):
    snapshot = deepcopy(v6_cases[1]['snapshot'])
    if mutation == 'fact': snapshot['result']['facts'][0]['value'] = 'forged'
    elif mutation == 'identity': snapshot['result']['analysis_sha256'] = '0'*64
    else: snapshot['result']['legal_reasoning']['generation']['model_findings'] = 13
    with pytest.raises(ValueError): validate_snapshot(snapshot)


def test_v6_report_backup_and_restore_keep_complete_old_results(v6_cases, tmp_path):
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        for case in v6_cases:
            client.app.state.store.save(case['id'], deepcopy(case['snapshot']), case['title'])
        listing = client.get('/api/operator/cases').json()['items']
        for row in listing:
            report = client.get('/api/operator/cases/'+row['id']+'/report')
            assert report.status_code == 200 and 'Arşiv incelemesi' in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('v6.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        restored = client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']})
        assert restored.json()['added'] == 2
        expected = {case['snapshot_sha256']: case['snapshot'] for case in v6_cases}
        for row in listing:
            loaded = client.get('/api/operator/cases/'+row['id']).json()
            assert loaded['snapshot'] == expected[row['snapshot_sha256']]
            assert loaded['snapshot_sha256'] == row['snapshot_sha256']


def test_corrupt_v6_archive_cannot_validate_or_report(v6_cases, tmp_path, monkeypatch):
    bad = tmp_path/'changed.zip'
    bad.write_bytes(history.V6_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history, 'V6_ARCHIVE', bad)
    with pytest.raises(ValueError, match='integrity'):
        history.run_historical('validate', v6_cases[0]['snapshot'])
