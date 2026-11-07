"""Verify all three pinned development phases offline, including rejection."""
import argparse
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

from payables_system2.protocol import digest
from procurement_desktop.validation import validate_snapshot
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_process.core import analyze as analyze_process, policy_hash as process_hash
from procurement_process.examples import demo
from procurement_process.schemas import ProcessOptions
from procurement_rag.rationales import policy_hash as record_hash

POLICIES={'numeric-failure':'31c92a2fc7addb85459d37bae97165272365bec1e6e530b3bfc5d9b676757416',
          'display-values':'f6fefba7ac1fd017eb3ac48a4f178ab5ca83cea5b74f65c71aa11954f95edc23',
          'final':'65ec8281dc6e9393ab9717846e98fec1a31fa1c86db671fffce57fbb661685e7'}
RECORD_POLICY='1e7ff1260f9fa86f418f73d88c4a019a2612c9cc831582d64212d5f815dd1774'
PROCESS_POLICY='fe6802404fa78bb1140f05215dbd0fc62821dac711348e7870af8b21024193e5'
ENGINE='b360390fb4bcec7c421df5c5c7f4be942f198b3c0d80528a63498b0b567cd44e'


def load_policy(path,expected):
    if record_hash()!=RECORD_POLICY or process_hash()!=PROCESS_POLICY: raise ValueError('dependency_policy_changed')
    actual=digest({'process_rationales.py':sha256(path.read_bytes()).hexdigest(),
                   'record_rationale_policy':RECORD_POLICY,'process_policy':PROCESS_POLICY})
    if actual!=expected: raise ValueError('unrecognized_frozen_process_rag_policy')
    name='procurement_rag._frozen_'+expected
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module)
    return module


def verify(folder):
    from procurement_legal.analysis_identity import engine_fingerprint
    if engine_fingerprint()!=ENGINE:
        from research_tools.released_replay import replay_v119
        return replay_v119('research_tools.verify_procurement_process_rag',folder)
    folder=Path(folder).resolve();manifest=json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name,expected in manifest.items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest()!=expected: raise ValueError('process_rag_manifest_changed')
    phases=[]
    for name,checksum in POLICIES.items():
        current=folder/name;policy=load_policy(current/'policy.py',checksum)
        receipts=[json.loads(p.read_text(encoding='utf8')) for p in sorted(current.glob('*-attempt.json'))]
        if name=='numeric-failure':
            data=demo();body=ReviewRequest.model_validate(data['target']);result=analyze(body)
            result['process_review']=analyze_process(body,ProcessOptions.model_validate(data['options']),result['analysis_sha256'])
            attempts=[r['attempt'] for r in receipts]
            value={'version':policy.VERSION,'analysis_sha256':result['analysis_sha256'],'process_review_sha256':result['process_review']['review_sha256'],
                   'policy_sha256':checksum,'attempts':attempts,'legal_validation':False,'semantic_validation':False,'model_origin_authenticated':False}
            value['bundle_sha256']=digest(value);policy.validate_bundle(value,result)
            if len(attempts)!=1 or attempts[0]['failure_code']!='prose_number': raise ValueError('numeric_failure_changed')
        else:
            saved=json.loads((current/'saved-case.json').read_text(encoding='utf8'));snapshot=saved['snapshot'];result=snapshot['result']
            if saved['snapshot_sha256']!=digest(snapshot): raise ValueError('saved_snapshot_changed')
            # Base and process replay use the unchanged registered algorithms.
            clean=deepcopy(snapshot);clean['result'].pop('process_rag_rationales');validate_snapshot(clean)
            value=policy.validate_bundle(result['process_rag_rationales'],result)
            if json.loads((current/'surec-llm-rag-kaydi.json').read_text(encoding='utf8'))!=value: raise ValueError('process_download_changed')
            human=json.loads((current/'human-review-packet.json').read_text(encoding='utf8'))
            if human['analysis']['result']!=result or len([r for r in human['review']['findings'] if r.get('model_draft','missing') is None])!=3:
                raise ValueError('human_review_changed')
            if len(receipts)!=3 or len(value['attempts'])!=3: raise ValueError('receipt_coverage')
            attempts=value['attempts']
            if {digest(r['attempt']) for r in receipts}!={digest(r) for r in attempts}: raise ValueError('browser_attempt_changed')
        if any(r['policy_sha256']!=checksum for r in receipts): raise ValueError('receipt_policy_changed')
        phases.append({'phase':name,'receipts':len(attempts),'recorded_model_calls':sum(r['attempts'] for r in attempts),
                       'statuses':[r['status'] for r in attempts],'reasoning_modes':[r['packet'].get('reasoning_mode') for r in attempts]})
    return {'files_verified':len(manifest),'phases':phases,'new_model_calls':0,'legal_validation':False,'semantic_validation':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder',type=Path)
    print(json.dumps(verify(parser.parse_args().folder),ensure_ascii=False))
