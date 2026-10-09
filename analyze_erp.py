"""Use fixed System 1 models on a label-free, complete-document CSV batch."""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from erp_benchmark.inference import infer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, default=Path('outputs/new_batch'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        frame = pd.read_csv(args.input, dtype=str, encoding='utf-8-sig')
    except UnicodeDecodeError:
        frame = pd.read_csv(args.input, dtype=str, encoding='latin1')
    bundle = joblib.load(root / 'outputs/erpsim_advanced/models.joblib')
    result = infer(bundle, frame)
    args.output.mkdir(parents=True, exist_ok=True)
    result['rows'].to_csv(args.output / 'rows.csv', index=False, encoding='utf-8-sig')
    result['documents'].to_csv(args.output / 'documents.csv', index=False, encoding='utf-8-sig')
    summary = {'input': str(args.input.resolve()), 'rows': len(result['rows']),
               'documents': len(result['documents']), 'row_alarms': int(result['rows'].row_flag.sum()),
               'document_alarms': int(result['documents'].flag.sum()),
               'thresholds': result['thresholds'], 'system2_used': False,
               'labels_used': False, 'model_scope': 'ERPsim-shaped complete document snapshots'}
    (args.output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
