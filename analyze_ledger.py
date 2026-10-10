"""Score complete ledger entries with fixed context-aware System 1 models."""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd

from ledger_benchmark.advanced import score_batch
from ledger_benchmark.context import with_history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--history', type=Path, help='Optional previously entered records for reference lookup; no model refitting')
    parser.add_argument('--as-of', help='Explicit retrospective audit cutoff; defaults to the latest input entry timestamp')
    parser.add_argument('--mode', choices=['balanced', 'coverage', 'precision'], default='balanced')
    parser.add_argument('--output', type=Path, default=Path('outputs/new_ledger_batch'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    bundle = joblib.load(root / 'outputs/ledger2026_advanced/models.joblib')
    read = lambda path: pd.read_csv(path, sep=None, engine='python', encoding='utf-8-sig', dtype={'posting_id': str, 'ref_id': str})
    lines = read(args.input)
    if args.history:
        bundle['context_reference'] = with_history(bundle['context_reference'], read(args.history))
    result = score_batch(lines, bundle, as_of=args.as_of, mode=args.mode)
    args.output.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output / 'documents.csv', index=False, encoding='utf-8-sig')
    summary = {'input': str(args.input.resolve()), 'documents': len(result), 'alarms': int(result.flag.sum()),
               'unresolved_reference_documents': int(result.context_ref_unknown_count.gt(0).sum()),
               'labels_used': False, 'system2_used': False, 'model': bundle['model_name'],
               'audit_as_of': result.attrs['audit_as_of'], 'operating_mode': result.attrs['operating_mode'],
               'threshold': result.attrs['threshold'], 'scope': 'publisher-ledger schema; unvalidated for another company'}
    (args.output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
