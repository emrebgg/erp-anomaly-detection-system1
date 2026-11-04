"""Run/publish phase-two experiments; serving never invokes this module."""
import argparse
from pathlib import Path
from finrca_benchmark.core import read,sha,write_once
from .common import VERSION,output,checked,verify_plan

EXPERIMENTS=['robustness','operations','speed','cartel','dataco']


def verify(root):
    root=Path(root).resolve(); out=output(root)
    reports={}
    for name in EXPERIMENTS:
        folder=out/name; verify_plan(root,folder)
        lock=read(folder/'prediction_lock.json'); checked(folder,lock['artifacts'])
        if lock['plan_sha256']!=sha(folder/'plan.json'): raise ValueError('Prediction plan mismatch')
        if (folder/'freeze.json').exists():
            freeze=read(folder/'freeze.json'); checked(folder,freeze['artifacts'])
            if lock['freeze_sha256']!=sha(folder/'freeze.json'): raise ValueError('Model freeze differs')
        for generation in (folder/'worlds').glob('*/generation.json'):
            checked(generation.parent,read(generation)['files_sha256'])
        report=read(folder/'report.json')
        if report['prediction_lock_sha256']!=sha(folder/'prediction_lock.json') or report['plan_sha256']!=sha(folder/'plan.json'):
            raise ValueError('Report provenance differs')
        reports[name]=report
    return reports


def publish(root):
    root=Path(root).resolve(); out=output(root)
    reports=verify(root); code={}; hashes={}
    for name in EXPERIMENTS:
        folder=out/name; plan=verify_plan(root,folder)
        lock=read(folder/'prediction_lock.json'); checked(folder,lock['artifacts'])
        if lock['plan_sha256']!=sha(folder/'plan.json'): raise ValueError('Prediction plan mismatch')
        code.update(plan['code_sha256'])
        for f in ['plan.json','prediction_lock.json','report.json']:
            hashes[f'{name}/{f}']=sha(folder/f)
    target=root/'docs/benchmarks'/VERSION
    target.mkdir(parents=True,exist_ok=False)
    write_once(target/'plan.json',{'version':VERSION,'code_sha256':code,'experiment_artifacts':hashes})
    write_once(target/'report.json',{'version':VERSION,'promoted':False,'experiments':reports,
        'human_annotation_status':'awaiting_independent_human_labels','fits':sum(r.get('fits',0) for r in reports.values())})
    write_once(target/'publication.json',{'version':VERSION,'metadata_sha256':{n:sha(target/n) for n in ['plan.json','report.json']}})
    return read(target/'report.json')


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('phase',choices=[*EXPERIMENTS,'publish','verify']); p.add_argument('--root',default='.')
    args=p.parse_args()
    if args.phase=='robustness':
        from .robustness import run
        result=run(args.root)
    elif args.phase in {'operations','speed'}:
        from .operations import run,speed
        result=(run if args.phase=='operations' else speed)(args.root)
    elif args.phase in {'cartel','dataco'}:
        from .external import experiment
        result=experiment(args.root,args.phase)
    elif args.phase=='verify': result=verify(args.root)
    else: result=publish(args.root)
    print('Completed',args.phase,'fits',result.get('fits',0),flush=True)
