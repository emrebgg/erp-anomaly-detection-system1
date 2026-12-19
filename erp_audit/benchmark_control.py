"""Measure internal-control review signals (``erp_audit.signals_control``) on synthetic ledgers with trails.

    python -m erp_audit.benchmark_control --seeds 1401 1402 ... --out PATH

Labels come from ``synth_control.add_trail``: developer-written definitions on synthetic data, not expert labels.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

from . import signals_control
from .service import parse_ledger
from .synth import generate
from .synth_control import add_trail


def code_identity():
    root = Path(__file__).parent
    return {name: sha256((root / name).read_bytes()).hexdigest()
            for name in ('signals_control.py', 'synth_control.py', 'trail.py')}


def _rates(row):
    tp, fp, fn = row['tp'], row['fp'], row['fn']
    return {**row, 'precision': tp / (tp + fp) if tp + fp else None, 'recall': tp / (tp + fn) if tp + fn else None}


def run(seeds):
    totals = {t: {'tp': 0, 'fp': 0, 'fn': 0} for t in signals_control.TYPES}
    engine = {t: {} for t in signals_control.TYPES}
    rows = []
    started = time.time()
    for seed in seeds:
        base = generate(seed)
        raw = add_trail(base, seed)
        ledger = parse_ledger(json.dumps(raw, ensure_ascii=False).encode('utf-8'))
        t0 = time.time()
        result = signals_control.scan(ledger)
        seconds = round(time.time() - t0, 2)
        per = signals_control.score(ledger, result['signals'])
        for t, v in per.items():
            for m in totals[t]:
                totals[t][m] += v[m]
        for s in result['signals']:
            status = s['engine']['status']
            engine[s['type']][status] = engine[s['type']].get(status, 0) + 1
        rows.append({
            'seed': seed,
            'trail_rows': len(ledger['trail']),
            'by_type': result['by_type'],
            'seconds': seconds,
            'per_type': {t: _rates(v) for t, v in per.items()},
        })
    per_type = {t: _rates(v) for t, v in totals.items()}
    overall = _rates({m: sum(v[m] for v in totals.values()) for m in ('tp', 'fp', 'fn')})
    return {
        'version': signals_control.VERSION,
        'seeds': list(seeds),
        'per_type': per_type,
        'overall': overall,
        'engine_status': engine,
        'ledgers': rows,
        'seconds': round(time.time() - started, 2),
        'code_sha256': code_identity(),
        'labels': 'synth_control.add_trail (developer-written, synthetic)',
        'synthetic': True,
        'legal_validation': False,
        'semantic_validation': False,
        'generated_at': datetime.now(timezone.utc).isoformat(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', nargs='+', type=int, required=True)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    report = run(args.seeds)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('version', 'seeds', 'per_type', 'overall', 'engine_status')},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
