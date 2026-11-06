"""Resume only explicitly missing records after a verified external interruption.

This is a declared execution deviation, not a fresh clean run. Earlier request
attempts with no saved reply may be unknowable; completed records never change.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from . import procurement_condition_study as study


def pending(folder, model, required):
    plan=study.load(folder)
    if model not in plan['models']:raise ValueError('condition_unplanned_resume_model')
    # Validate every already saved record before choosing what remains.
    study.report(folder)
    arm=study.arm_path(folder,model)
    if not arm.is_dir():raise ValueError('condition_resume_requires_existing_arm')
    missing=[c for c in plan['cases'] if not (arm/(c['id']+'.json')).exists()]
    if len(required)!=len(set(required)) or set(required)!={c['id'] for c in missing}:
        raise ValueError('condition_resume_missing_set_changed')
    if not missing:raise ValueError('condition_resume_nothing_missing')
    existing={p.name:sha256(p.read_bytes()).hexdigest() for p in arm.glob('G*.json')}
    return plan,missing,existing


def resume(folder,model,required,*,generate=None):
    folder=Path(folder);plan,missing,existing=pending(folder,model,required)
    arm=study.arm_path(folder,model)
    started=datetime.now(timezone.utc)
    receipt={'plan_sha256':plan['plan_sha256'],'model':model,'started_at':started.isoformat(),
        'deviation':'Original process handle is missing; OS process inventory and both local services were '
            'confirmed stopped on2026-11-06.16Qwen replies already saved. Only explicit missing case IDs resume.',
        'previous_unrecorded_attempt_count_known':False,'earlier_records':existing,
        'missing_case_ids':[c['id'] for c in missing],'resumer_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
        'legal_validation':False,'semantic_validation':False,'completed':False}
    receipt_path=arm/('resume-'+started.strftime('%Y%m%dT%H%M%S%f')+'.json')
    with receipt_path.open('x',encoding='utf8') as stream:json.dump(receipt,stream,ensure_ascii=False,indent=2)
    generate=generate or study.graph.generate
    for case in missing:
        path=arm/(case['id']+'.json')
        if path.exists():raise ValueError('condition_resume_output_exists')
        row=generate(case['payload'],model)
        row.update(case_id=case['id'],plan_sha256=plan['plan_sha256'])
        with path.open('x',encoding='utf8') as stream:json.dump(row,stream,ensure_ascii=False,indent=2)
        print(json.dumps({k:row.get(k) for k in ('case_id','model','mode','failure_code','elapsed_seconds')},ensure_ascii=True),flush=True)
    if any(sha256((arm/name).read_bytes()).hexdigest()!=checksum for name,checksum in existing.items()):
        raise ValueError('condition_resume_earlier_record_changed')
    study.report(folder)
    receipt.update(completed=True,finished_at=datetime.now(timezone.utc).isoformat(),earlier_records_unchanged=True)
    study.write(receipt_path,receipt)
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder',type=Path)
    parser.add_argument('--model',required=True);parser.add_argument('--case',action='append',required=True)
    args=parser.parse_args();result=resume(args.folder,args.model,args.case)
    print(json.dumps({'resume_completed':result['completed'],'earlier_records_unchanged':True,
                      'previous_unrecorded_attempt_count_known':False}))
