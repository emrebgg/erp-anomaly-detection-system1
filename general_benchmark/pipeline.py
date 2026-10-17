"""Prespecified multi-dataset comparison. python -m general_benchmark.pipeline"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import time

import joblib
import numpy as np

from .core import METHODS, PARAMETERS, PRIMARY, UnsupervisedSuite, evaluate, partitions
from .source import COMMIT, DATASETS, digest, obtain

VERSION = 'general_unsupervised_v1'
CODE = ['general_benchmark/' + name for name in ('__init__.py', 'source.py', 'core.py', 'pipeline.py')]
SEEDS = [1, 2, 3]
MODES = ['adbench_style', 'group_holdout']


def write(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(text, encoding='utf-8', newline='\n')
    temporary.replace(path)


def hashes(root, paths):
    return {str(path): digest(root / path) for path in paths}


def verify(root, output):
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    if hashes(root, manifest['code_sha256']) != manifest['code_sha256']:
        raise ValueError('Frozen general benchmark code differs')
    if hashes(root, manifest['source_sha256']) != manifest['source_sha256']:
        raise ValueError('Frozen general benchmark source differs')
    if hashes(output, manifest['files_sha256']) != manifest['files_sha256']:
        raise ValueError('Frozen general benchmark outputs differ')
    return json.loads((output / 'report.json').read_text(encoding='utf8'))


def run(root, output=None):
    root = Path(root).resolve()
    output = Path(output).resolve() if output else root / 'outputs/general_unsupervised_v1'
    if (output / 'manifest.json').exists():
        return verify(root, output)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()) and not (output / 'plan.json').exists():
        raise ValueError('Preserve unregistered benchmark directory')
    sources = [obtain(root, name)[0].relative_to(root).as_posix() for name in DATASETS]
    plan = {
        'version': VERSION, 'upstream_commit': COMMIT, 'datasets': DATASETS, 'seeds': SEEDS, 'modes': MODES,
        'methods': METHODS, 'parameters': PARAMETERS, 'primary_method': PRIMARY, 'primary_metric': 'average_precision',
        'comparison': 'Fixed rank_mean vs reproduced IsolationForest on identical rows; ALL methods and datasets reported',
        'training_labels_used': False, 'model_selection': None, 'threshold_selection': None,
        'split_labels_used': 'Source targets used for benchmark stratification/group-conflict audit only, never estimator fit',
        'budgets': 'Top 1% and 5% of each test batch; score ties ordered by source row ID; no target prevalence used',
        'protocol': '70:30 train/test, at most 10k rows per seed, train-only MinMax. Separate exact-input-group holdout audit.',
        'paper_claim': 'ADBench-inspired modern-library reproduction, not exact paper numbers or SOTA superiority',
        'inference': 'Three overlapping repeated holdouts are not independent datasets or a significance test',
        'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, sources),
        'environment': {'python': platform.python_version(), 'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'scipy', 'scikit-learn', 'joblib']}},
    }
    if (output / 'plan.json').exists():
        if json.loads((output / 'plan.json').read_text(encoding='utf8')) != json.loads(json.dumps(plan)):
            raise ValueError('Preserve different frozen benchmark plan')
    else:
        write(output / 'plan.json', plan)
    # Train and freeze ALL estimators before the first test score is calculated.
    frozen_path = output / 'freeze.json'
    bundles = []
    for name in DATASETS:
        _, x, y = obtain(root, name)
        for mode in MODES:
            for seed in SEEDS:
                stem = f'{name}__{mode}__{seed}'
                bundle_path = output / (stem + '.joblib')
                checkpoint = output / (stem + '.fit.json')
                if checkpoint.exists():
                    saved = json.loads(checkpoint.read_text(encoding='utf8'))
                    if digest(bundle_path) != saved['sha256']:
                        raise ValueError('Changed fitted checkpoint')
                elif frozen_path.exists() or bundle_path.exists():
                    raise ValueError('Unregistered/missing fitted checkpoint')
                else:
                    split = partitions(x, y, seed, mode)
                    suite = UnsupervisedSuite(seed).fit(split['train_x'])
                    joblib.dump({'suite': suite, 'train_ids': split['train_ids'], 'test_ids': split['test_ids'], 'audit': split['audit']}, bundle_path)
                    write(checkpoint, {'sha256': digest(bundle_path)})
                    print('fit', stem, flush=True)
                bundles.append(bundle_path.name)
    frozen = {'plan_sha256': digest(output / 'plan.json'), 'models_sha256': hashes(output, bundles),
              'selection': None, 'training_labels_used': False}
    if frozen_path.exists():
        if json.loads(frozen_path.read_text(encoding='utf8')) != frozen:
            raise ValueError('Fitted models differ from pre-test freeze')
    else:
        write(frozen_path, frozen)
    if hashes(root, CODE) != plan['code_sha256']:
        raise ValueError('Code changed before test')
    runs = []
    for name in DATASETS:
        _, x, y = obtain(root, name)
        for mode in MODES:
            for seed in SEEDS:
                stem = f'{name}__{mode}__{seed}'
                split = partitions(x, y, seed, mode)
                bundle = joblib.load(output / (stem + '.joblib'))
                if not np.array_equal(split['test_ids'], bundle['test_ids']) or not np.array_equal(split['train_ids'], bundle['train_ids']):
                    raise ValueError('Split differs from model freeze')
                scores = bundle['suite'].scores(split['test_x'])
                np.savez_compressed(output / (stem + '.npz'), source_id=split['test_ids'], y=split['test_y'], group=split['test_groups'], **scores)
                runs.append({'dataset': name, 'mode': mode, 'seed': seed, 'audit': split['audit'],
                    'metrics': {method: evaluate(split['test_y'], scores[method], split['test_ids']) for method in METHODS}})
                print('evaluate', stem, flush=True)
    summaries = []
    for name in DATASETS:
        for mode in MODES:
            rows = [r for r in runs if r['dataset'] == name and r['mode'] == mode]
            metrics = {m: {k: float(np.mean([r['metrics'][m][k] for r in rows])) for k in ('average_precision', 'roc_auc')} for m in METHODS}
            deltas = [r['metrics'][PRIMARY]['average_precision'] - r['metrics']['isolation_forest']['average_precision'] for r in rows]
            summaries.append({'dataset': name, 'mode': mode, 'mean_metrics': metrics,
                'primary_ap_delta_pp': float(np.mean(deltas) * 100), 'per_seed_ap_delta_pp': [d * 100 for d in deltas],
                'positive_in_all_seeds': all(d > 0 for d in deltas), 'test_label_used_to_select_winner': False})
    report = {'version': VERSION, 'primary_method': PRIMARY, 'training_labels_used': False,
        'published_result_beaten': None, 'real_hospital_fraud_performance': None,
        'limitations': [
            'Diagnostic labels are disease/anomaly classes, not hospital purchasing fraud labels.',
            'Five selected tabular datasets do not establish universal superiority or clinical performance.',
            'ADBench-style row splits can share exact inputs; group_holdout is the separate robustness check.',
            '10k row cap is for compute and comparison, not full-population operational performance.',
            'Three overlapping seeds are descriptive repeats, not independent samples or significance evidence.',
            'Rank ensemble is a standard combination, not a newly established research contribution.',
            'No labelled operating threshold is tuned. Budget P/R describes a batch review queue, not deployment precision/recall.',
        ], 'runs': runs, 'summary': summaries}
    write(output / 'report.json', report)
    files = [p.name for p in output.iterdir() if p.is_file() and p.name != 'manifest.json']
    write(output / 'manifest.json', {'code_sha256': plan['code_sha256'], 'source_sha256': plan['source_sha256'], 'files_sha256': hashes(output, sorted(files))})
    return verify(root, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--output')
    args = parser.parse_args()
    started = time.monotonic()
    report = run(args.root, args.output)
    print(json.dumps({'version': report['version'], 'seconds': time.monotonic() - started, 'summary': report['summary']}, ensure_ascii=False, indent=2))
