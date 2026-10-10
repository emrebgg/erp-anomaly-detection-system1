"""Freeze inspectable reference controls from H1, then evaluate reused H2."""
import argparse
from pathlib import Path
from ledger_benchmark.controls import develop
from ledger_benchmark.advanced import finalize,add_operating_modes,export_example

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=['develop','finalize','all'],default='all')
    args=parser.parse_args();root=Path(__file__).resolve().parent
    out=root/'outputs/ledger2026_controls'
    if args.phase in ['develop','all']:
        develop(root,out)
    if args.phase in ['finalize','all']:
        finalize(root,out);add_operating_modes(out);export_example(root,out)
