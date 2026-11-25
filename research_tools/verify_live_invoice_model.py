"""Recompute all fresh V5 scores and create one complete, unselected demo."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd

from invoice_benchmark.features import RAW_FIELDS, build_features
from invoice_benchmark.pair_features_v2 import build_pair_features
from procurement_desktop.live_invoice_model import ARTIFACT, load, scores

ROOT = Path(__file__).resolve().parents[1]


def run():
    manifest, _ = load(); reports = []
    for seed in (2026111101, 2026111102, 2026111103):
        folder = ROOT/f'output/research/research-desk-v5/fresh/{seed}'
        raw = pd.read_parquet(folder/'source.parquet')
        observable = raw.loc[:, ['transaction_id', *RAW_FIELDS]]
        started = time.perf_counter()
        features = build_features(observable).join(build_pair_features(observable)[0])
        features.to_parquet(ROOT/f'output/research/live-b2b-v1/features-{seed}.parquet')
        actual = scores(features)
        expected = pd.read_parquet(folder/'predictions.parquet')
        assert expected.case_id.tolist() == raw.transaction_id.tolist()
        diff = float(np.max(np.abs(actual-expected.past_v3.to_numpy())))
        cut = manifest['threshold']; mismatch = int(np.sum((actual >= cut) != (expected.past_v3.to_numpy() >= cut)))
        if diff > 1e-12 or mismatch:
            print(json.dumps({'seed': seed, 'maxdiff': diff, 'mismatches': mismatch}), flush=True)
            raise ValueError('Portable model score parity failed')
        y = raw.fraud_injected.to_numpy(dtype=bool); pred = actual >= cut
        report = {'seed': seed, 'records': len(raw), 'max_absolute_score_difference': diff, 'decision_mismatches': mismatch,
                  'tp': int(np.sum(pred & y)), 'fp': int(np.sum(pred & ~y)),
                  'fn': int(np.sum(~pred & y)), 'tn': int(np.sum(~pred & ~y)),
                  'elapsed_seconds': time.perf_counter()-started,
                  'input_sha256': sha256((folder/'source.parquet').read_bytes()).hexdigest()}
        reports.append(report); print(json.dumps(report), flush=True)
        if seed == 2026111101:
            # Entire first predeclared network, no outcome-based selection.
            demo = {'version': 1, 'seed': seed, 'records': json.loads(observable.to_json(orient='records', double_precision=15)),
                    'labels': dict(zip(raw.transaction_id, map(bool, y), strict=True)), 'source_input_sha256': report['input_sha256']}
            blob = gzip.compress(json.dumps(demo, separators=(',', ':'), allow_nan=False).encode(), mtime=0)
            (ARTIFACT/'demo.json.gz').write_bytes(blob)
            (ARTIFACT/'demo-manifest.json').write_text(json.dumps({'version': 1, 'records': len(raw), 'seed': seed,
                'sha256': sha256(blob).hexdigest(), 'source_input_sha256': report['input_sha256'],
                'selection': 'all rows of first predeclared V5 network', 'labels_used_as_features': False}, indent=2), encoding='utf-8')
            # JSON double precision roundtrip must retain every model decision.
            demo_frame = pd.DataFrame(demo['records'])
            roundtrip = scores(build_features(demo_frame).join(build_pair_features(demo_frame)[0]))
            if not np.allclose(actual, roundtrip, rtol=0, atol=1e-12): raise ValueError('Demo JSON roundtrip changed scores')
    result = {'version': 1, 'original_model_sha256': manifest['original_model_sha256'], 'model_sha256': manifest['model_sha256'],
              'records': sum(r['records'] for r in reports), 'networks': reports, 'fit_or_threshold_tuning_performed': False,
              'same_generator_only': True, 'independent_real_world_test': False}
    output = ROOT/'output/research/live-b2b-v1/parity.json'
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')


if __name__ == '__main__': run()
