"""The actual pre-process-guard RAG and ML records keep their original engine."""
from copy import deepcopy
from html import unescape
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from procurement_desktop import history
from procurement_desktop.app import create_app
from procurement_desktop.validation import validate_snapshot
from payables_system2.protocol import digest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'docs/benchmarks/erp_comprehensive_audit_v1'


@pytest.fixture(scope='module', params=['final-saved-rag-v3.json', 'process-flow-before-guard.json'])
def saved(request):
    return json.loads((EVIDENCE / request.param).read_text(encoding='utf-8'))['case']


def test_actual_snapshot_and_report_replay_without_migration(saved):
    before = deepcopy(saved)
    assert digest(saved['snapshot']) == saved['snapshot_sha256']
    assert saved['snapshot']['result']['engine_sha256'] == history.PROCESS_GUARD_LEGACY_ENGINE
    assert history.is_historical(saved['snapshot']['result'])
    assert validate_snapshot(saved['snapshot']) == saved['snapshot']
    html, _ = history.run_historical('report', saved)
    result = saved['snapshot']['result']
    if 'rag_rationales' in result:
        assert result['rag_rationales']['attempts'][0]['output']['case_summary'] in unescape(html)
    if 'process_review' in result:
        assert 'Süreç madenciliği ve ML' in html
        assert result['process_review']['learning']['models'][0]['state'] == 'fitted'
    assert saved == before


def test_historical_record_cannot_receive_new_model_text(saved, tmp_path, monkeypatch):
    import procurement_desktop.app as app_module
    calls = []

    def never(settings):
        calls.append(settings)
        raise AssertionError('No model call on a historical engine')

    monkeypatch.setattr(app_module, 'local_model_client', never)
    result = saved['snapshot']['result']
    with TestClient(create_app(folder=tmp_path)) as client:
        token = client.app.state.sessions.put(saved['snapshot'])
        if 'process_review' in result:
            process = result['process_review']
            response = client.post('/api/operator/process-rag-rationales', json={
                'session_id': token, 'expected_analysis_sha256': result['analysis_sha256'],
                'expected_process_sha256': process['review_sha256'], 'finding_id': process['findings'][0]['id']})
        else:
            bundle = result['rag_rationales']
            response = client.post('/api/operator/rag-rationales', json={
                'session_id': token, 'expected_analysis_sha256': result['analysis_sha256'],
                'expected_rag_rationales_sha256': bundle['bundle_sha256'], 'finding_id': bundle['attempts'][0]['finding_id']})
        assert response.status_code == 409
        assert calls == []


def test_pre_process_guard_archive_is_byte_pinned(tmp_path, monkeypatch):
    raw = history.verified_archive((history.PROCESS_GUARD_LEGACY_ENGINE, history.V7_CORPUS))
    changed = tmp_path / 'changed.zip'
    changed.write_bytes(raw + b' ')
    monkeypatch.setattr(history, 'PROCESS_GUARD_LEGACY_ARCHIVE', changed)
    with pytest.raises(ValueError, match='historical_archive_integrity'):
        history.verified_archive((history.PROCESS_GUARD_LEGACY_ENGINE, history.V7_CORPUS))
