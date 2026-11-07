"""Replay the pinned synthetic process receipt; never calls an LLM."""
import argparse
from hashlib import sha256
import importlib
import importlib.util
import json
from pathlib import Path
import sys

from payables_system2.protocol import canonical, digest
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest

POLICY = 'fe6802404fa78bb1140f05215dbd0fc62821dac711348e7870af8b21024193e5'
ENGINE = 'b360390fb4bcec7c421df5c5c7f4be942f198b3c0d80528a63498b0b567cd44e'


def verify(folder):
    from procurement_legal.analysis_identity import engine_fingerprint
    if engine_fingerprint()!=ENGINE:
        from research_tools.released_replay import replay_v119
        return replay_v119('research_tools.verify_procurement_process_receipt',folder)
    folder=Path(folder).resolve()
    files=json.loads((folder/'manifest.json').read_text(encoding='utf8'))['files']
    for name, expected in files.items():
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError('receipt_manifest_changed')
    source=folder/'policy'
    hashes={name:sha256((source/name).read_bytes()).hexdigest() for name in ('__init__.py','schemas.py','core.py','learning.py')}
    if digest(hashes)!=POLICY: raise ValueError('unrecognized_frozen_process_policy')
    alias='_pinned_process_'+POLICY
    spec=importlib.util.spec_from_file_location(alias,source/'__init__.py',submodule_search_locations=[str(source)])
    module=importlib.util.module_from_spec(spec);sys.modules[alias]=module;spec.loader.exec_module(module)
    core=importlib.import_module(alias+'.core')
    case=json.loads((folder/'saved-case.json').read_text(encoding='utf8'));snapshot=case['snapshot'];result=snapshot['result']
    if case['snapshot_sha256']!=digest(snapshot): raise ValueError('saved_snapshot_changed')
    expected=analyze(ReviewRequest.model_validate(snapshot['input']))
    if expected['engine_sha256']!=ENGINE: raise ValueError('base_engine_changed')
    if any(canonical(result.get(k))!=canonical(value) for k,value in expected.items()): raise ValueError('base_analysis_changed')
    value=core.validate_review(result['process_review'],snapshot['input'],result['analysis_sha256'])
    if json.loads((folder/'surec-model-kayitlari.json').read_text(encoding='utf8'))!=value: raise ValueError('download_changed')
    response=json.loads((folder/'review-result.json').read_text(encoding='utf8'))
    if {k:v for k,v in response.items() if k!='review_session_id'}!=result: raise ValueError('browser_save_changed')
    summary=json.loads((folder/'browser-summary.json').read_text(encoding='utf8'))
    model=value['learning']['models'][0]
    if (summary.get('passed') is not True or summary['train']!=len(model['train_process_ids'])
            or summary['calibration']!=len(model['calibration_process_ids']) or summary['findings']!=len(value['findings'])):
        raise ValueError('browser_summary_changed')
    return {'files_verified':len(files),'base_analysis_verified':True,'process_review_recomputed':True,
            'model':model['state'],'train':summary['train'],'calibration':summary['calibration'],
            'findings':summary['findings'],'independent_accuracy_measured':False,'legal_validation':False,'new_llm_calls':0}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder',type=Path)
    print(json.dumps(verify(parser.parse_args().folder),ensure_ascii=False))
