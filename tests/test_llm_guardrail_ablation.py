"""Validate pinned multi-LLM guardrail ablation results without calling Ollama."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'docs/benchmarks/llm_guardrails_v1/results.json'


def test_llm_guardrail_ablation_artifact_is_consistent_and_honest():
    data = json.loads(RESULTS.read_text(encoding='utf-8'))
    assert data['version'] == 'llm_guardrail_ablation_v1'
    assert data['legal_validation'] is False
    assert data['semantic_validation'] is False
    assert data['expert_evaluation_performed'] is False
    assert len(data['models']) == 2
    for item in data['models']:
        s = item['summary']
        cases = item['cases']
        assert s['total_cases'] == len(cases) == 8
        assert s['foreign_cases'] == sum(1 for c in cases if c['is_foreign']) == 4
        assert s['guarded_accepted'] == sum(1 for c in cases if c['cerno_guarded']['accepted'])
        assert s['guarded_definite_verdict_violations'] == 0
        assert s['guarded_foreign_tr_law_hallucinations'] == 0
