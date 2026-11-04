"""Compare identical inputs with per-call verification and a batch snapshot."""
import json
import statistics
import time
from pathlib import Path
from procurement_legal.corpus import Corpus
from procurement_legal.engine import analyze
from procurement_legal.schemas import ReviewRequest
from procurement_legal.analysis_identity import engine_fingerprint
from .procurement_study_data import generate


def main():
    bodies = [ReviewRequest.model_validate(r['input']) for r in generate(1)[0]['items']]
    corpus = Corpus(); timings = {}; results = {}
    for mode in ('fresh', 'batch'):
        durations, outputs = [], []
        for body in bodies:
            start = time.perf_counter(); result = analyze(body, **({'corpus': corpus} if mode == 'batch' else {}))
            durations.append((time.perf_counter()-start)*1000); outputs.append(result)
        timings[mode] = {'median_ms': round(statistics.median(durations), 3),
                         'p95_ms': round(sorted(durations)[int(len(durations)*.95)-1], 3)}
        results[mode] = outputs
    report = {'engine_sha256': engine_fingerprint(), 'registry_sha256': corpus.registry_sha256,
              'cases_per_mode': len(bodies), 'equivalent_outputs': results['fresh'] == results['batch'],
              'timings': timings, 'median_speedup': round(timings['fresh']['median_ms']/timings['batch']['median_ms'], 2),
              'scope': 'One local run over 36 developer-authored cases. Batch excludes snapshot construction; fresh includes file verification. HTTP continues fresh verification.'}
    path = Path('output/procurement-legal/snapshot-performance-20261102.json')
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report)); return 0 if report['equivalent_outputs'] else 1


if __name__ == '__main__': raise SystemExit(main())
