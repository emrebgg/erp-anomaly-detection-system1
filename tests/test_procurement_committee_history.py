"""Sealed 1.13.0 inputs and current committee snapshots survive backup/reporting."""
from copy import deepcopy

from fastapi.testclient import TestClient
import pytest

from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from research_tools.model_draft_contract_fixtures import legacy_fixtures
from tests.test_procurement_committees import case


@pytest.fixture(scope='module')
def originals():
    return legacy_fixtures(committee_v4=True)


def test_original_v1130_and_new_committee_case_survive_mixed_backup(originals, tmp_path):
    assert len(originals) == 5
    saved = []
    with TestClient(create_app(folder=tmp_path / 'source')) as client:
        for row in originals:
            snapshot = row['case']['snapshot']
            assert snapshot['result']['engine_sha256'] == history.COMMITTEE_LEGACY_ENGINE
            assert snapshot['result']['version'] == 'procurement_legal_v6'
            assert all('committee_recorded' not in r for r in snapshot['input']['receipts'])
            assert validate_snapshot(snapshot) == snapshot
            current, _ = client.app.state.store.save(row['case']['id'], deepcopy(snapshot), row['case']['title'])
            assert current['snapshot'] == snapshot
            assert client.get('/api/operator/cases/' + current['id'] + '/report').status_code == 200
            saved.append(current)
        review = client.post('/api/procurement-legal/review', json=case(committee_attending_count=1))
        assert review.status_code == 200, review.text
        result = review.json()
        response = client.post('/api/operator/cases', json={'session_id': result['review_session_id'],
            'expected_analysis_sha256': result['analysis_sha256'], 'title': 'SYNTHETIC committee attendance'})
        assert response.status_code == 200, response.text
        current = response.json()['case'];saved.append(current)
        assert current['snapshot']['input']['receipts'][0]['committee_attending_count'] == 1
        assert validate_snapshot(current['snapshot']) == current['snapshot']
        report = client.get('/api/operator/cases/' + current['id'] + '/report')
        assert report.status_code == 200
        assert 'her muayenede' in report.text and '7' in report.text
        backup = client.get('/api/operator/backup').content
    with TestClient(create_app(folder=tmp_path / 'restore')) as client:
        preview = client.post('/api/operator/backup/preview', files={'file': ('mixed.gz', backup, 'application/gzip')})
        assert preview.status_code == 200, preview.text
        response = client.post('/api/operator/backup/restore', json={'preview_id': preview.json()['preview_id']})
        assert response.status_code == 200 and response.json()['added'] == 6
        for row in saved:
            assert client.get('/api/operator/cases/' + row['id']).json()['snapshot'] == row['snapshot']


def test_changed_v1130_implementation_is_rejected(originals, tmp_path, monkeypatch):
    target = tmp_path / 'changed.zip';target.write_bytes(history.COMMITTEE_LEGACY_ARCHIVE.read_bytes() + b'changed')
    monkeypatch.setattr(history, 'COMMITTEE_LEGACY_ARCHIVE', target)
    with pytest.raises(ValueError, match='integrity'):
        history.run_historical('validate', originals[0]['case']['snapshot'])
