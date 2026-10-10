"""Train peer-aware ledger models; freeze before reused evaluation."""
import argparse
from pathlib import Path
from ledger_benchmark.robust import develop
from ledger_benchmark.advanced import finalize, freeze_operating_modes, add_operating_modes, export_example

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=['develop','finalize','all'],default='all')
    parser.add_argument('--relations',action='store_true')
    parser.add_argument('--counterparts',action='store_true',help='Relation features plus linked-entry attributes')
    parser.add_argument('--ensemble',action='store_true',help='Log-odds mean of the fitted counterpart configurations; trains nothing')
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    output=root/'outputs'/('ledger2026_ensemble' if args.ensemble else 'ledger2026_counterparts' if args.counterparts else 'ledger2026_relations' if args.relations else 'ledger2026_robust')
    if args.phase in ['develop','all']:
        if args.ensemble:
            from ledger_benchmark.ensemble import develop as average
            average(root,output)
        else:
            develop(root,output,relations=args.relations,counterparts=args.counterparts)
        freeze_operating_modes(output)
    if args.phase in ['finalize','all']:
        finalize(root,output)
        add_operating_modes(output)
        export_example(root,output)
