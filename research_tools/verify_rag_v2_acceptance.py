"""Replay the 1.20 synthetic application acceptance; never contact a model."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from payables_system2.protocol import digest
from procurement_desktop.progress import summary
from procurement_desktop.validation import validate_snapshot


def verify(folder):
    folder=Path(folder).resolve();manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name,expected in manifest.items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('rag_v2_acceptance_file_changed: '+name)
    def read(name):return json.loads((folder/name).read_text(encoding='utf8'))
    saved=read('full-flow/saved-case.json');snapshot=saved['snapshot'];result=snapshot['result']
    assert saved['title'].startswith('SYNTHETIC') and snapshot['app_version']=='1.20.0'
    assert digest(snapshot)==saved['snapshot_sha256'];validate_snapshot(snapshot)
    assert read('full-flow/restored-case.json')['snapshot']==snapshot
    assert read('full-flow/reasoning_review.json')['analysis']['result']==result
    blind=read('full-flow/records_only.json');assert blind['model_outputs_hidden'] and 'analysis' not in blind
    record=result['rag_rationales'];process=result['process_rag_rationales']
    assert record['version']=='procurement_rag_rationales_v2' and process['version']=='procurement_process_rag_v1'
    attempts=record['attempts']+process['attempts']
    assert len(attempts)==7 and all(a['status']=='llm_draft' and a['attempts']==1 for a in attempts)
    assert all(a['model_identity']['provider']=='ollama' and a['model_identity']['model']=='gemma4:12b-it-q4_K_M' for a in attempts)
    assert summary(result)['drafted']==7 and summary(result)['sourceGrounded']==5 and summary(result)['factualOnly']==2
    for name in ('full-flow/summary.json','source-search/summary.json','comparison/summary.json','package-compatibility.json','old-package-compatibility.json','package-verification.json','reopen-summary.json','large-review-summary.json'):
        assert read(name)['passed'],name
    assert read('source-search/limit-paraphrase.json')['version']=='procurement_rag_retrieval_v2'
    assert any(r['source_id']=='TR-LIMIT-22D' for r in read('source-search/limit-paraphrase.json')['matches'])
    assert read('reopen-summary.json')['old_snapshot_unchanged'] and read('comparison/summary.json')['post_requests']==0
    assert read('large-review-summary.json')['post_requests']==0 and read('large-review-summary.json')['packet_bytes']>2*1024*1024
    return {'passed':True,'files_verified':len(manifest),'recorded_model_calls':7,'new_model_calls':0,'coverage':summary(result),
        'synthetic':True,'expert_validated':False,'legal_validation':False,'real_precision':None,'real_recall':None}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);print(json.dumps(verify(p.parse_args().folder),ensure_ascii=False))
