from copy import deepcopy
from html import unescape
import json
from pathlib import Path

import pytest

from procurement_desktop import history

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def saved():
    return json.loads((ROOT/'docs/benchmarks/procurement_full_flow_v1/saved-case.json').read_text(encoding='utf8'))


def test_frozen_v119_validates_both_rag_bundles_and_model_without_live_provider(saved):
    original=deepcopy(saved)
    assert history.run_historical('validate',saved['snapshot']) is None
    assert saved==original
    result=saved['snapshot']['result']
    assert len(result['rag_rationales']['attempts'])==3 and len(result['process_rag_rationales']['attempts'])==4


def test_frozen_report_keeps_original_draft_and_coverage(saved):
    html,csp=history.run_historical('report',saved)
    assert '7 / 7 bulguda' in html
    assert "default-src 'none'" in csp
    for attempt in saved['snapshot']['result']['process_rag_rationales']['attempts']:
        assert attempt['output']['case_summary'] in unescape(html)


def test_frozen_v119_archive_is_byte_pinned_before_extraction(tmp_path,monkeypatch):
    raw=history.verified_archive((history.RAG_PROCESS_V119_ENGINE,history.V7_CORPUS))
    bad=tmp_path/'changed.zip';bad.write_bytes(raw+b' ')
    monkeypatch.setattr(history,'RAG_PROCESS_V119_ARCHIVE',bad)
    with pytest.raises(ValueError,match='archive_integrity'):
        history.verified_archive((history.RAG_PROCESS_V119_ENGINE,history.V7_CORPUS))


def test_unknown_registry_cannot_reuse_registered_engine(saved):
    changed=deepcopy(saved['snapshot']);changed['result']['source_verification']['registry_sha256']='0'*64
    with pytest.raises(ValueError,match='unsupported_historical_identity'):history.run_historical('validate',changed)


@pytest.mark.parametrize('relative',[
    'procurement_process_v1/saved-case.json',
    'procurement_source_refresh_v1/saved-v119.json',
])
def test_actual_v117_and_v119_snapshots_replay_without_migration(relative):
    case=json.loads((ROOT/'docs/benchmarks'/relative).read_text(encoding='utf8'))
    original=deepcopy(case)
    assert case['snapshot']['app_version'] in ('1.17.0','1.19.0')
    assert history.run_historical('validate',case['snapshot']) is None
    assert case==original
