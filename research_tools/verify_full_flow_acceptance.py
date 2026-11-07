"""Replay frozen synthetic acceptance evidence offline; never call an LLM."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from payables_system2.protocol import digest
from procurement_desktop.progress import summary
from procurement_desktop.validation import validate_snapshot


def verify(folder):
    folder=folder.resolve()
    files=json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name,expected in files.items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError('acceptance_file_changed: '+name)
    def read(name): return json.loads((folder/name).read_text(encoding='utf8'))
    saved=read('saved-case.json');result=saved['snapshot']['result']
    assert saved['title'].startswith('SYNTHETIC')
    assert digest(saved['snapshot'])==saved['snapshot_sha256']
    validate_snapshot(saved['snapshot'])
    assert read('restored-case.json')['snapshot']==saved['snapshot']
    full=read('reasoning_review.json');blind=read('records_only.json')
    assert full['analysis']['result']==result
    assert blind['model_outputs_hidden'] and 'analysis' not in blind
    assert len(full['analysis']['targets'])==7
    assert not full['expert_validated'] and not blind['expert_validated']
    receipts=result['rag_rationales']['attempts']+result['process_rag_rationales']['attempts']
    assert len(receipts)==7 and all(a['status']=='llm_draft' and a['attempts']==1 for a in receipts)
    coverage=summary(result)
    assert coverage['drafted']==coverage['total']==7
    assert coverage['sourceGrounded']==5 and coverage['factualOnly']==2
    assert read('browser-summary.json')['passed']
    assert read('package-compatibility.json')['passed']
    assert read('reopen-summary.json')['old_snapshot_unchanged']
    assert read('large-review-summary.json')['post_requests']==0
    return {'passed':True,'files_verified':len(files),'snapshot_recomputed':True,
        'coverage':coverage,'recorded_model_calls':7,'new_model_calls':0,
        'synthetic':True,'legal_validation':False,'real_precision':None,'real_recall':None}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder',type=Path)
    print(json.dumps(verify(parser.parse_args().folder),ensure_ascii=False))
