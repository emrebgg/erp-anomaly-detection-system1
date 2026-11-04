"""Recheck frozen published studies with their pinned pre-upgrade implementation."""
import argparse
import json
from pathlib import Path

from procurement_desktop.history import verify_research_history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    rows = []
    for kind in ('evaluation', 'study', 'grounding', 'llm'):
        result = verify_research_history(kind, args.root)
        rows.append({'study': kind, 'verified': True, 'archived': True, 'version': result['version'],
                     'cases': result.get('cases'), 'current_engine_performance': False})
        print(json.dumps(rows[-1]), flush=True)
    if args.output:
        args.output.write_text(json.dumps(rows, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
