"""The actual pre-bank-fix V3 response replays with its original engine."""
from copy import deepcopy
from html import unescape
import json
from pathlib import Path

import pytest

from procurement_desktop import history
from procurement_desktop.validation import validate_snapshot
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from payables_system2.protocol import digest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def saved():
    return json.loads((ROOT / 'docs/benchmarks/erp_comprehensive_audit_v1/saved-rag-v3.json').read_text(encoding='utf-8'))['case']


def test_actual_v3_snapshot_replays_without_rewriting_model_output(saved):
    before = deepcopy(saved)
    assert digest(saved['snapshot']) == saved['snapshot_sha256']
    assert history.is_historical(saved['snapshot']['result'])
    assert validate_snapshot(saved['snapshot']) == saved['snapshot']
    assert saved == before
    html, _ = history.run_historical('report', saved)
    attempt = saved['snapshot']['result']['rag_rationales']['attempts'][0]
    assert attempt['output']['case_summary'] in unescape(html)
    assert attempt['status'] == 'llm_draft'
    assert {s['source_id'] for s in attempt['packet']['sources']} == {'TR-DT-4'}


def test_current_reanalysis_is_distinct_and_does_not_copy_old_prose(saved):
    previous = saved['snapshot']['result']
    current = analyze(ReviewRequest.model_validate(saved['snapshot']['input']))
    assert current['engine_sha256'] != previous['engine_sha256']
    assert current['analysis_sha256'] != previous['analysis_sha256']
    assert current['case_sha256'] == previous['case_sha256']
    assert 'rag_rationales' not in current


def test_v3_archive_tampering_fails_before_execution(tmp_path, monkeypatch):
    raw = history.verified_archive((history.RAG_V3_AUDIT_ENGINE, history.V7_CORPUS))
    changed = tmp_path / 'changed.zip'
    changed.write_bytes(raw + b' ')
    monkeypatch.setattr(history, 'RAG_V3_AUDIT_ARCHIVE', changed)
    with pytest.raises(ValueError, match='historical_archive_integrity'):
        history.verified_archive((history.RAG_V3_AUDIT_ENGINE, history.V7_CORPUS))
