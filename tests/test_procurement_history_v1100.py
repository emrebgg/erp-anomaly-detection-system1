"""Original multi-provision prose remains an archive, never rewritten as v2."""
from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from research_tools.model_draft_contract_fixtures import legacy_fixtures


@pytest.fixture(scope='module')
def originals():
    rows = legacy_fixtures()
    assert len(rows) == 4
    assert all(row['result']['engine_sha256'] == history.PROVISION_LEGACY_ENGINE for row in rows)
    assert len(rows[0]['result']['model_rationales']['attempts'][0]['body']['argument_ids']) == 2
    return rows


def test_v1_prose_saved_reported_backed_up_and_restored_in_four_domains(originals, tmp_path):
    saved = []
    with TestClient(create_app(folder=tmp_path/'source')) as client:
        for row in originals:
            case = row['case']
            assert validate_snapshot(case['snapshot']) is case['snapshot']
            current, _ = client.app.state.store.save(case['id'], deepcopy(case['snapshot']), case['title'])
            saved.append(current)
            read = client.get('/api/operator/cases/'+current['id']);assert read.status_code == 200,read.text
            assert read.json()['snapshot'] == case['snapshot']
            report = client.get('/api/operator/cases/'+current['id']+'/report')
            assert report.status_code == 200 and 'Arşiv incelemesi' in report.text
            assert 'Asıl belgelerle doğrulanırsa' in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path/'target')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file':('old.gz', backup,'application/gzip')})
        assert preview.status_code == 200, preview.text
        assert client.post('/api/operator/backup/restore', json={'preview_id':preview.json()['preview_id']}).json()['added'] == 4
        for case in saved:
            restored = client.get('/api/operator/cases/'+case['id']).json()
            assert restored['snapshot'] == case['snapshot']


def test_historical_v1_body_cannot_change_independently_of_original_reply(originals):
    value = deepcopy(originals[0]['case']['snapshot'])
    value['result']['model_rationales']['attempts'][0]['body']['uncertainty'] = 'Changed explanation'
    with pytest.raises(ValueError): validate_snapshot(value)


def test_corrupt_v1100_archive_cannot_validate_old_prose(originals, tmp_path, monkeypatch):
    file = tmp_path/'changed.zip'
    file.write_bytes(history.PROVISION_LEGACY_ARCHIVE.read_bytes()+b'changed')
    monkeypatch.setattr(history,'PROVISION_LEGACY_ARCHIVE',file)
    with pytest.raises(ValueError, match='integrity'): history.run_historical('validate', originals[0]['case']['snapshot'])
