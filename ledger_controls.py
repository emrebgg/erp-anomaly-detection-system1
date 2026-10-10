"""Freeze inspectable reference controls from H1, then evaluate reused H2."""
import argparse
from pathlib import Path
from ledger_benchmark.controls import develop
from ledger_benchmark.advanced import finalize,add_operating_modes,export_example

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=['develop','finalize','all'],default='all')
    parser.add_argument('--counterparts',action='store_true',help='Build on the counterpart model and also test the working-hours control')
    parser.add_argument('--ensemble',action='store_true',help='Same, on the averaged counterpart configurations')
    args=parser.parse_args();root=Path(__file__).resolve().parent
    parent='ledger2026_ensemble' if args.ensemble else 'ledger2026_counterparts' if args.counterparts else None
    out=root/'outputs'/(parent+'_controls' if parent else 'ledger2026_controls')
    if args.phase in ['develop','all']:
        if parent:
            develop(root,out,parent=parent,hours=True)
        else:
            develop(root,out)
    if args.phase in ['finalize','all']:
        finalize(root,out);add_operating_modes(out);export_example(root,out)
