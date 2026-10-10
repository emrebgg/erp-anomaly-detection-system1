"""Evaluate the frozen model on the publisher's new-seed ledger."""
import argparse
from pathlib import Path
from ledger_benchmark.artifacts import ALLOWED, active_output
from ledger_benchmark.replication import evaluate

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact',choices=sorted(ALLOWED))
    parser.add_argument('--replica-dir',type=Path)
    parser.add_argument('--tag',help='Keep this replica as an additional seed beside the primary replication files')
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    evaluate(root,root/'outputs'/args.artifact if args.artifact else active_output(root),args.replica_dir,args.tag)
