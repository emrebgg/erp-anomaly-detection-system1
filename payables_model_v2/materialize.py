"""Schedule unchanged registered feature extraction in isolated producer processes."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import subprocess
import sys

from finrca_benchmark import source
from . import core,pipeline


def one(root,role,kind,seed):
    root=Path(root).resolve()
    if (kind,seed) not in core.cohorts(role):raise ValueError('Unregistered materialization')
    pipeline.registered(root)
    origin,_=source.pinned(root)
    pipeline.world_frame(root,kind,seed,role,source.modules(origin))


def materialize(root,role):
    root=Path(root).resolve();pipeline.registered(root)
    def child(kind,seed):
        p=subprocess.run([sys.executable,'-X','utf8','-m','payables_model_v2.materialize',role,'--root',str(root),'--kind',kind,'--seed',str(seed)],cwd=root,capture_output=True,text=True,encoding='utf8')
        if p.returncode:raise RuntimeError(p.stdout+p.stderr)
        return p.stdout.strip()
    with ThreadPoolExecutor(max_workers=3) as executor:
        pending=[executor.submit(child,k,s) for k,s in core.cohorts(role)]
        for future in as_completed(pending):print(future.result(),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('role',choices=['calibration','test']);parser.add_argument('--root',default='.')
    parser.add_argument('--kind',choices=core.KINDS);parser.add_argument('--seed',type=int);args=parser.parse_args()
    if args.kind is not None and args.seed is not None:one(args.root,args.role,args.kind,args.seed)
    elif args.kind is None and args.seed is None:materialize(args.root,args.role)
    else:raise ValueError('Both kind and seed required together')
