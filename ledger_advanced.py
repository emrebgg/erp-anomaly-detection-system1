"""Develop and evaluate the context-aware System 1 ledger prototype."""
import argparse
from pathlib import Path
from ledger_benchmark.advanced import develop, finalize, add_operating_modes, export_example


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=['develop', 'finalize', 'operating', 'examples', 'all'], default='all')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = root / 'outputs/ledger2026_advanced'
    if args.phase in ['develop', 'all']:
        develop(root, output)
    if args.phase in ['finalize', 'all']:
        finalize(root, output)
    if args.phase in ['operating', 'all']:
        add_operating_modes(output)
    if args.phase in ['examples', 'all']:
        export_example(root, output)
