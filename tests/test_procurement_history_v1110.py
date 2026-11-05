"""Original V2 snapshots keep their pre-fix request and report."""
from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from research_tools.model_draft_contract_fixtures import legacy_fixtures


@pytest.fixture(scope='module')
def originals():
    return legacy_fixtures(provision_v2=True)


def test_original_v2_backup_roundtrip_and_reports_in_four_domains(originals, tmp_path):
    assert len(originals) == 4
    saved = []
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        for row in originals:
            case = row['case']
            assert row['result']['engine_sha256'] == history.PROVISION_V2_LEGACY_ENGINE
            assert validate_snapshot(case['snapshot']) == case['snapshot']
            current, _ = client.app.state.store.save(case['id'], deepcopy(case['snapshot']), case['title'])
            saved.append(current)
            assert current['snapshot'] == case['snapshot']
            assert client.get('/api/operator/cases/'+current['id']+'/report').status_code == 200
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'restored')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('old.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        assert client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']}).json()['added'] == 4
        for case in saved:
            assert client.get('/api/operator/cases/'+case['id']).json()['snapshot'] == case['snapshot']


def test_corrupt_v1110_archive_cannot_validate_original_v2(originals, tmp_path, monkeypatch):
    path = tmp_path/'changed.zip'
    path.write_bytes(history.PROVISION_V2_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history, 'PROVISION_V2_LEGACY_ARCHIVE', path)
    with pytest.raises(ValueError, match='integrity'):
        history.run_historical('validate', originals[0]['case']['snapshot'])
