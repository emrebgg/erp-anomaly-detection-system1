"""Run time and memory of a full ledger scan at scale (up to the 60.000-invoice upload limit).

A large ledger is built by merging synthetic hospital-years from seeds that no training, development or test
run uses (1001+). Each hospital keeps its own buyer id, so the merged ledger reads like a multi-unit institution;
record ids are already unique per seed. Every size runs in a fresh process so peak memory is not shared.

    python -m erp_audit.scale [--sizes 10000 30000 60000] [--write]
"""
import argparse
import json
try:
    import resource
except ImportError:  # Windows has no resource module; peak memory is then reported as null
    resource = None
import subprocess
import sys
import time
from pathlib import Path

def _peak_rss_mb():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1) if resource else None


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/benchmarks/erp_audit_v1/scale.json'
FIRST_SEED = 1001
TABLES = ('orders', 'invoices', 'receipts', 'payments')


def merged(target, single_buyer=False):
    from .synth import generate
    ledger, seed = None, FIRST_SEED
    while ledger is None or len(ledger['invoices']) < target:
        part = generate(seed)
        if ledger is not None and len(ledger['invoices']) + len(part['invoices']) > target:
            break  # whole hospitals only, never past the target (the upload limit at 60.000)
        if ledger is None:
            ledger = {k: v for k, v in part.items() if k != 'labels'}
            ledger['labels'] = {k: list(v) for k, v in part['labels'].items()}
        else:
            for t in TABLES:
                ledger[t] += part[t]
            for k, v in part['labels'].items():
                ledger['labels'][k] += v
        seed += 1
    ledger['seeds'] = [FIRST_SEED, seed - 1]
    if single_buyer:  # worst case for pair blocking: one buyer, so suppliers pool across hospitals
        for t in ('orders', 'invoices'):
            for row in ledger[t]:
                row['buyer_id'] = 'KURUM-1'
    return ledger


def one(target, single_buyer=False):
    from .detect import Matcher, scan, score
    from .duplicates import MAX_PAIRS, candidate_pairs
    from .legal_supplement import SupplementedCorpus
    from .service import MAX_ROWS
    started = time.time()
    ledger = merged(target, single_buyer)
    built = time.time() - started
    rss_before = _peak_rss_mb()
    matcher, corpus = Matcher(), SupplementedCorpus()
    t0 = time.time()
    pairs = len(candidate_pairs(ledger)[0])
    t1 = time.time()
    result = scan(ledger, matcher, corpus)
    scan_s = time.time() - t1
    s = score(ledger, result['alerts'])
    tp, fp, fn = (sum(v[m] for v in s.values()) for m in ('tp', 'fp', 'fn'))
    return {'target_invoices': target, 'single_buyer': single_buyer, 'seeds': ledger.pop('seeds'), **{t: len(ledger[t]) for t in TABLES},
            'within_upload_limits': all(len(ledger[t]) <= MAX_ROWS[t] for t in TABLES),
            'candidate_pairs': pairs, 'max_pairs': MAX_PAIRS, 'pairs_seconds': round(t1 - t0, 2),
            'candidates': result['candidates'], 'alerts': len(result['alerts']),
            'scan_seconds': round(scan_s, 2), 'build_seconds': round(built, 2),
            'peak_rss_mb': _peak_rss_mb(),
            'rss_after_build_mb': rss_before,
            'precision': round(tp / (tp + fp), 4) if tp + fp else None, 'recall': round(tp / (tp + fn), 4) if tp + fn else None}


def main(sizes, write):
    rows = []
    for size, single in [*((s, False) for s in sizes), (max(sizes), True)]:
        out = subprocess.run([sys.executable, '-m', 'erp_audit.scale', '--one', str(size), *(['--single-buyer'] if single else [])], cwd=ROOT,
                             capture_output=True, text=True, check=True)
        rows.append(json.loads(out.stdout.strip().splitlines()[-1]))
        print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    if write:
        import os
        import platform
        report = {'version': 'erp_audit_scale_v1', 'generated_at': time.strftime('%Y-%m-%d'),
                  'machine': {'python': platform.python_version(), 'system': platform.system(), 'cpus': os.cpu_count()},
                  'note': 'Sentetik hastane-yılları birleştirildi (tohum 1001+; eğitim/geliştirme/test tohumu değil). '
                          'Süre tek iş parçacıklı taramadır; makineye göre değişir. single_buyer satırı en kötü durumdur: bütün '
                          'hastaneler tek alıcıya yazılır, tedarikçiler havuzlanır; orada isabet anlamlı değildir (tohumlar arası çakışma).', 'rows': rows}
        OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--sizes', type=int, nargs='+', default=[10000, 30000, 60000])
    parser.add_argument('--one', type=int)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--single-buyer', action='store_true')
    args = parser.parse_args()
    if args.one:
        print(json.dumps(one(args.one, args.single_buyer)))
    else:
        main(args.sizes, args.write)
