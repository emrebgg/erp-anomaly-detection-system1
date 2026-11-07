"""Old research evidence must retain its own calculations after policy changes."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
from payables_system2.protocol import digest
from research_tools.accept_process_release import verify_rebound_process
from research_tools.released_replay import replay_v119

ROOT=Path(__file__).resolve().parents[1]


def test_rebound_process_changes_only_the_analysis_binding():
    saved=json.loads((ROOT/'docs/benchmarks/procurement_process_v1/saved-case.json').read_text(encoding='utf8'))
    recorded=saved['snapshot']['result']['process_review'];current=deepcopy(recorded)
    current['analysis_sha256']='a'*64
    current['review_sha256']=digest({k:v for k,v in current.items() if k!='review_sha256'})
    verify_rebound_process(current,recorded,'a'*64)
    wrong=deepcopy(current);wrong['findings'][0]['reason']='changed'
    wrong['review_sha256']=digest({k:v for k,v in wrong.items() if k!='review_sha256'})
    with pytest.raises(ValueError,match='calculations_changed'):verify_rebound_process(wrong,recorded,'a'*64)
    with pytest.raises(ValueError,match='binding_changed'):verify_rebound_process(current,recorded,'b'*64)


@pytest.mark.parametrize('module,folder',[
    ('research_tools.verify_procurement_process_receipt','procurement_process_v1'),
    ('research_tools.verify_procurement_process_rag','procurement_process_rag_v1'),
])
def test_released_research_replays_exact_evidence_without_new_model_calls(module,folder):
    result=replay_v119(module,ROOT/'docs/benchmarks'/folder)
    assert result['files_verified']>0
    assert result.get('new_model_calls',result.get('new_llm_calls'))==0


def test_replay_rejects_unregistered_module():
    with pytest.raises(ValueError,match='unsupported_research_replay'):replay_v119('os',ROOT)
