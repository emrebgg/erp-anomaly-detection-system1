"""Actual pre-upgrade calculations must survive, without accepting rehashed edits."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
from zipfile import ZipFile

from fastapi.testclient import TestClient
import pytest

from procurement_desktop.app import create_app
from procurement_desktop.history import ARCHIVE, LEGACY_ENGINE, is_historical, run_historical
from procurement_desktop.store import digest
from procurement_desktop.validation import validate_snapshot


@pytest.fixture(scope='module')
def old_case(tmp_path_factory):
    root = tmp_path_factory.mktemp('actual-v143')
    with ZipFile(ARCHIVE) as archive: archive.extractall(root)
    script = '''
import json, sys
sys.path.insert(0, sys.argv[1])
from fastapi.testclient import TestClient
from procurement_desktop.app import create_app
from procurement_legal.examples import examples
client = TestClient(create_app(folder=sys.argv[2]))
body = next(e['payload'] for e in examples()['items'] if e['id'] == 'public_signals')
review = client.post('/api/procurement-legal/review', json=body)
assert review.status_code == 200, review.text
value = review.json()
saved = client.post('/api/operator/cases', json={'session_id': value['review_session_id'], 'expected_analysis_sha256': value['analysis_sha256'], 'title': 'Gerçek eski sürüm kaydı'})
assert saved.status_code == 200, saved.text
print(json.dumps(saved.json()['case'], ensure_ascii=True))
'''
    response = subprocess.run([sys.executable, '-I', '-c', script, str(root), str(root / 'records')],
                              capture_output=True, encoding='ascii', cwd=root, timeout=45)
    assert response.returncode == 0, response.stderr
    case = json.loads(response.stdout)
    assert case['snapshot']['result']['engine_sha256'] == LEGACY_ENGINE
    return case


def test_real_old_calculation_is_verified_by_pinned_old_engine(old_case):
    snapshot = deepcopy(old_case['snapshot'])
    assert is_historical(snapshot['result'])
    assert validate_snapshot(snapshot) is snapshot
    source = next(s for s in snapshot['result']['sources'] if s['id'] == 'TR-5018-33')
    assert source['temporal_validation'] is False


@pytest.mark.parametrize('snapshot', [None, [], {'result': None}, {'result': {'source_verification': []}},
    {'result': {'engine_sha256': [], 'source_verification': {'registry_sha256': {}}}}])
def test_malformed_historical_values_fail_cleanly(snapshot):
    from procurement_desktop.history import validate_historical_batch
    with pytest.raises(ValueError): run_historical('validate', snapshot)
    with pytest.raises(ValueError): validate_historical_batch([snapshot])


@pytest.mark.parametrize('mutation', ['input', 'fact', 'claim', 'legal_dossier', 'identity'])
def test_rehash_does_not_legitimize_modified_historical_results(old_case, mutation):
    snapshot = deepcopy(old_case['snapshot']); result = snapshot['result']
    if mutation == 'input': snapshot['input']['invoices'][0]['amount'] = '99999.00'
    elif mutation == 'fact': result['facts'][0]['value'] = '99'
    elif mutation == 'claim': result['explanation']['claims'][0]['statement'] = 'Kesin ihlal doğrulandı.'
    elif mutation == 'legal_dossier': result['legal_reasoning']['entries'][0]['state'] = 'conditional_concern'
    else: result['engine_sha256'] = '0' * 64
    # The outer checksum is intentionally irrelevant: old input and old rules bind.
    assert len(digest(snapshot)) == 64
    with pytest.raises(ValueError): validate_snapshot(snapshot)


def test_old_case_report_backup_and_restore_keep_old_law_and_identifiers(old_case, tmp_path):
    with TestClient(create_app(folder=tmp_path / 'source')) as client:
        case, _ = client.app.state.store.save(str(uuid4()), deepcopy(old_case['snapshot']), old_case['title'])
        opened = client.get('/api/operator/cases/' + case['id'])
        assert opened.status_code == 200 and opened.json()['current_compatible'] is False
        report = client.get('/api/operator/cases/' + case['id'] + '/report')
        assert report.status_code == 200 and 'Arşiv incelemesi' in report.text
        assert 'https://mevzuat.adalet.gov.tr/mevzuat/102938' not in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path / 'target')) as other:
        preview = other.post('/api/operator/backup/preview', files={'file': ('old.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        assert other.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}).json()['added'] == 1
        restored = other.get('/api/operator/cases/' + case['id']).json()
        assert restored['snapshot'] == old_case['snapshot']
        assert restored['snapshot_sha256'] == case['snapshot_sha256']


def test_archive_corruption_or_absence_cannot_bypass_historical_validation(old_case, tmp_path, monkeypatch):
    path = tmp_path / 'changed.zip'; path.write_bytes(ARCHIVE.read_bytes() + b'changed')
    monkeypatch.setattr('procurement_desktop.history.ARCHIVE', path)
    with pytest.raises(ValueError, match='integrity'): run_historical('validate', old_case['snapshot'])
    monkeypatch.setattr('procurement_desktop.history.ARCHIVE', tmp_path / 'missing.zip')
    with pytest.raises(ValueError, match='unavailable'): run_historical('validate', old_case['snapshot'])


def test_legacy_backup_is_validated_in_one_batch_before_any_restore(old_case, tmp_path, monkeypatch):
    from procurement_desktop import history
    source = TestClient(create_app(folder=tmp_path / 'source'))
    for title in ('Old A', 'Old B'):
        source.app.state.store.save(str(uuid4()), deepcopy(old_case['snapshot']), title)
    raw = source.get('/api/operator/backup').content
    calls = []; original = history._execute
    def record(action, value):
        calls.append((action, len(value) if isinstance(value, list) else 1))
        return original(action, value)
    monkeypatch.setattr(history, '_execute', record)
    target = TestClient(create_app(folder=tmp_path / 'target'))
    response = target.post('/api/operator/backup/preview', files={'file': ('old.gz', raw, 'application/gzip')})
    assert response.status_code == 200, response.text
    assert calls == [('validate_many', 2)]
    assert target.get('/api/operator/cases').json()['total'] == 0

    data = json.loads(gzip.decompress(raw))
    row = data['cases'][1]['case']; snapshot = json.loads(row['snapshot'])
    snapshot['result']['facts'][0]['value'] = 'forged'
    row['snapshot'] = json.dumps(snapshot); row['snapshot_sha256'] = digest(snapshot)
    bad = target.post('/api/operator/backup/preview', files={'file': ('changed.gz', gzip.compress(json.dumps(data).encode()), 'application/gzip')})
    assert bad.status_code == 422
    assert target.get('/api/operator/cases').json()['total'] == 0
