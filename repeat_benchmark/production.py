"""Post-hoc diagnostic of the PREVIOUSLY frozen production V3; no selection."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from general_benchmark.pipeline import write
from general_benchmark.source import digest
from literature_benchmark.pipeline import hashes
from invoice_benchmark.augmentation_integrity_v3 import verify as verify_v3
from invoice_benchmark.pair_models_v2 import COLUMNS
from .pipeline import verify as verify_repeat, text_values
from .core import FRESH_SEEDS, T2
from .metrics import evaluate

VERSION = 'repeat_production_reference_v1'
CODE = ['repeat_benchmark/production.py']


def plan(root):
    verify_repeat(root)
    parent = root / 'outputs/synb2b_augmented_v3'
    verify_v3(root, parent)
    report = json.loads((parent / 'report.json').read_text(encoding='utf8'))
    if report['selected_model'] != 'aug_catboost_d6':
        raise ValueError('No alternative production model selection')
    return {'version': VERSION, 'repeat_parent_sha256': digest(root / 'outputs/repeat_benchmark_v1/manifest.json'),
        'production_parent_sha256': digest(parent / 'manifest.json'), 'selected_model': report['selected_model'],
        'threshold': report['selected_threshold'], 'model_sha256': digest(parent / (report['selected_model'] + '.joblib')),
        'fresh_seeds': FRESH_SEEDS, 'training_rows': 360000, 'model_repeats': 1,
        'scope': 'POST-HOC SUPPLEMENT decided after repeatV1 results were seen. Production V3 weights and threshold predate these generated networks; NO retrain, threshold search or candidate selection. ONE already selected model on all three networks. Training360000 vs repeat50000, so NOT matched capacity/training comparison. Same generator, not real companies/OOD; repeat gate remains failed.',
        'code_sha256': hashes(root, CODE)}


def verify(root):
    root = Path(root)
    folder = root / 'outputs' / VERSION
    registration = plan(root)
    if json.loads((folder / 'plan.json').read_text(encoding='utf8')) != registration:
        raise ValueError('Production reference registration changed')
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    if manifest['plan_sha256'] != digest(folder / 'plan.json') or hashes(folder, manifest['files_sha256']) != manifest['files_sha256']:
        raise ValueError('Production reference evidence changed')
    report = json.loads((folder / 'report.json').read_text(encoding='utf8'))
    if report['version'] != VERSION or report['selected_model'] != registration['selected_model'] or report['threshold'] != registration['threshold']:
        raise ValueError('Production reference identity changed')
    return report


def run(root, phase):
    root = Path(root).resolve()
    folder = root / 'outputs' / VERSION
    if (folder / 'manifest.json').exists():
        return verify(root)
    registration = plan(root)
    if phase == 'prepare':
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / 'plan.json').exists() and json.loads((folder / 'plan.json').read_text()) != registration:
            raise ValueError('Preserve production reference plan')
        write(folder / 'plan.json', registration)
        return registration
    if json.loads((folder / 'plan.json').read_text()) != registration:
        raise ValueError('Register production reference before scoring')
    model = joblib.load(root / 'outputs/synb2b_augmented_v3' / (registration['selected_model'] + '.joblib'))
    networks = []
    for seed in FRESH_SEEDS:
        parent = root / 'outputs/repeat_benchmark_v1/networks' / str(seed)
        raw = pd.read_parquet(parent / 'source.parquet')
        x = pd.read_parquet(parent / 'features.parquet')[COLUMNS]
        if not np.array_equal(x.index, raw.transaction_id.to_numpy()):
            raise ValueError('Production reference rows misaligned')
        score = model.scores(x)
        y, topology = raw.fraud_injected.to_numpy(int), text_values(raw.fraud_topology)
        metrics = evaluate(y, score, registration['threshold'], topology)
        np.savez_compressed(folder / f'{seed}.npz', source_id=raw.transaction_id.to_numpy(dtype=object).astype(str), y=y, topology=topology, score=score)
        networks.append({'seed': seed, 'rows': len(raw), 'metrics': metrics})
    keys = ['precision', 'recall', 'f1', 'average_precision', 'review_fraction']
    report = {**registration, 'networks': networks,
        'mean_metrics': {key: float(np.mean([row['metrics'][key] for row in networks])) for key in keys},
        'mean_t2_recall': float(np.mean([row['metrics']['per_topology'][T2]['recall'] for row in networks])),
        'counts': {key: sum(row['metrics'][key] for row in networks) for key in ['tp', 'fp', 'fn', 'tn']}}
    write(folder / 'report.json', report)
    write(folder / 'manifest.json', {'plan_sha256': digest(folder / 'plan.json'),
        'files_sha256': hashes(folder, ['plan.json', 'report.json', *[f'{seed}.npz' for seed in FRESH_SEEDS]])})
    return verify(root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--phase', choices=['prepare', 'evaluate'], required=True)
    args = parser.parse_args()
    result = run(args.root, args.phase)
    print(json.dumps(result if args.phase == 'prepare' else {key: result[key] for key in ['version', 'mean_metrics', 'mean_t2_recall', 'counts']}, indent=2))
