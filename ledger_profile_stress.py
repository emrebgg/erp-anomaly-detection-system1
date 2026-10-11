"""Run fixed-model synthetic profile interventions without retuning."""
import argparse
import json
from pathlib import Path

from ledger_benchmark.artifacts import ALLOWED, active_output
from ledger_benchmark.profile_stress import evaluate_profile_stress


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', choices=sorted(ALLOWED), default=active_output(root).name)
    parser.add_argument('--replica-dir', type=Path, default=root / 'outputs' / 'ledger_replica_20261011')
    parser.add_argument('--tag', default='20261011')
    args = parser.parse_args()
    if not args.tag or any(char not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for char in args.tag):
        parser.error('--tag must contain only letters, digits, underscores or hyphens')
    report = evaluate_profile_stress(root, args.artifact, args.replica_dir, args.tag)
    print(json.dumps({'artifact': args.artifact, 'seed': report['seed'],
                      'no_refit': report['no_model_or_threshold_refit'],
                      'scope': report['scope']}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
