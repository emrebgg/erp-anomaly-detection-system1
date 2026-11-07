"""Verify frozen query coverage, arithmetic and selection without model calls."""
import argparse
from hashlib import sha256
import gzip
import json
from pathlib import Path

from payables_system2.protocol import digest
from procurement_rag.retrieval import RetrievalRequest
from research_tools.evaluate_retrieval_challenge import load_inputs, requests_for, summarize, INPUTS_SHA256

RUNS=('baseline-development','candidate-development','candidate-fields-development','baseline-reserved','candidate-fields-reserved')


def verify(folder):
    folder=Path(folder).resolve();manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name,expected in manifest.items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('retrieval_challenge_file_changed: '+name)
    plan=load_inputs();selection=json.loads((folder/'selection-before-reserved.json').read_text(encoding='utf8'))
    if selection['reserved_results_observed'] is not False or selection['inputs_sha256']!=INPUTS_SHA256:raise ValueError('selection_stage_changed')
    reports={}
    for name in RUNS:
        root=folder/name;report=json.loads((root/'report.json').read_text(encoding='utf8'))
        rows=json.loads(gzip.decompress((root/'results.json.gz').read_bytes()))
        if report['inputs_sha256']!=INPUTS_SHA256 or report['results_sha256']!=digest(rows):raise ValueError('challenge_receipts_changed')
        if report['evaluator_sha256']!=sha256((root/'evaluator.py').read_bytes()).hexdigest():raise ValueError('challenge_evaluator_changed')
        if report['retrieval_implementation_sha256']!=sha256((root/'policy.py').read_bytes()).hexdigest():raise ValueError('challenge_policy_changed')
        expected=[]
        for item in plan['items']:
            if item['partition']!=report['partition']:continue
            for variant,request in requests_for(item,plan):
                expected.append((item['id'],variant,request,item['expected_source_ids'] if variant=='positive' else []))
        actual=[(r['id'],r['variant'],r['request'],r['expected_source_ids']) for r in rows]
        if actual!=expected or report['summary']!=summarize(rows):raise ValueError('challenge_coverage_or_metrics_changed')
        for row in rows:
            result=row['result'];body={k:v for k,v in result.items() if k!='retrieval_sha256'}
            if result['request']!=RetrievalRequest.model_validate(row['request']).model_dump(mode='json') or digest(body)!=result['retrieval_sha256']:raise ValueError('retrieval_digest_changed')
        if report['expert_validated'] or report['exhaustive_relevance_labels'] or report['model_calls'] or report['combined_accuracy_computed']:raise ValueError('challenge_claim_changed')
        reports[name]=report['summary']
    candidate=folder/'candidate-fields-development/policy.py'
    if sha256(candidate.read_bytes()).hexdigest()!=selection['candidate_sha256']:raise ValueError('selected_policy_changed')
    baseline=reports['baseline-reserved'];selected=reports['candidate-fields-reserved']
    if (selected['target_hit_at_3']<baseline['target_hit_at_3'] or selected['target_mrr_at_3']<baseline['target_mrr_at_3'] or selected['gate_leak_count']):raise ValueError('reserved_gate_failed')
    return {'passed':True,'files_verified':len(manifest),'runs':reports,'reserved_gate_passed':True,'new_model_calls':0,
        'expert_validated':False,'legal_precision':None,'legal_recall':None}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);print(json.dumps(verify(p.parse_args().folder),ensure_ascii=False))
