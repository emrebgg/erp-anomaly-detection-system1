"""Prespecified label-matched ADBench comparison. No existing experiment is modified."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import time
import warnings

import joblib
import numpy as np

from general_benchmark.pipeline import write
from general_benchmark.source import COMMIT, digest
from .source import DATASETS, PAPER_URL, PUBLISHED, obtain, split
from .models import BASELINES, METHODS, PRIMARY, PROPOSED_PARAMETERS, crossfit_folds, estimator
from .metrics import evaluate, paired_group_bootstrap

VERSION = 'adbench_supervised_literature_v1'
SEEDS = [1, 2, 3]
MODES = ['adbench_style', 'group_holdout']
CODE = ['literature_benchmark/' + n for n in ['__init__.py', 'source.py', 'models.py', 'metrics.py', 'pipeline.py']]
CODE += ['general_benchmark/core.py', 'general_benchmark/source.py', 'general_benchmark/pipeline.py']


def hashes(root, paths):
    return {name: digest(root / name) for name in paths}


def parameter_record(value):
    """Represent library missing-value sentinels without nonstandard JSON NaN."""
    if isinstance(value, dict):
        return {k: parameter_record(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [parameter_record(v) for v in value]
    if isinstance(value, float) and not np.isfinite(value):
        return str(value)
    return value


def verify(root, output):
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    for base, key in [(root, 'code_sha256'), (root, 'source_sha256'), (output, 'files_sha256')]:
        if hashes(base, manifest[key]) != manifest[key]:
            raise ValueError('Literature benchmark artifact differs: ' + key)
    return json.loads((output / 'report.json').read_text(encoding='utf8'))


def run(root, phase='all'):
    root = Path(root).resolve()
    output = root / 'outputs/adbench_supervised_literature_v1'
    if phase == 'evaluate' and not (output / 'freeze.json').exists():
        raise ValueError('Train and freeze every model before evaluation')
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()) and not (output / 'plan.json').exists():
        raise ValueError('Preserve unregistered literature experiment')
    output.mkdir(parents=True, exist_ok=True)
    source_paths = [obtain(root, name)[0].relative_to(root).as_posix() for name in DATASETS]
    baseline_parameters = parameter_record({n: estimator(n, 1).get_params() for n in BASELINES})
    plan = {'version': VERSION, 'upstream_commit': COMMIT, 'datasets': DATASETS, 'seeds': SEEDS, 'modes': MODES,
        'primary_dataset': 'fault', 'secondary_datasets': ['PageBlocks', 'Wilt'], 'primary_method': PRIMARY,
        'primary_metric': 'average_precision', 'primary_protocol': 'adbench_style',
        'supervision': '100% of outer training labels available to EVERY method; this is NOT unsupervised learning',
        'split': 'Pinned author procedure: seeds1/2/3, stratified70/30, train-only MinMax; separate exact-input-group holdout audit',
        'published_reference': {'source': PAPER_URL, 'table': 'D19', 'gamma_l': 1.0, 'values': PUBLISHED,
            'comparability': 'Same task, label budget, source and split procedure; modern libraries differ. Paper numbers are rounded, not paired predictions.'},
        'baseline_parameters_seed1': baseline_parameters, 'proposed_parameters': PROPOSED_PARAMETERS,
        'threshold': 'Fixed probability>=0.5 for every method; no label-based cutoff optimization',
        'selection': 'No hyperparameter/seed/model/threshold search; fixed stacking method; report all baselines and every dataset',
        'novelty': 'Standard cross-fitted stacking. Engineering improvement experiment, not a claimed novel algorithm or universal SOTA.',
        'compute_budget': 'Stacking uses multiple learners and 5-fold fits; higher compute than default single baselines, disclosed',
        'success_gate': 'PRIMARY fault/adbench_style mean AP exceeds strongest reproduced baseline by>=1pp, delta>0 in all seeds, paired group bootstrap95% lower>0. Secondary comparisons exploratory.',
        'bootstrap': {'repeats': 1000, 'seed': 20261017, 'unit': 'exact input group', 'baseline': 'max mean AP reselected within each resample'},
        'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, source_paths),
        'environment': {'python': platform.python_version(), 'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'scipy', 'scikit-learn', 'catboost', 'lightgbm', 'xgboost', 'joblib']}}}
    if (output / 'plan.json').exists():
        if json.loads((output / 'plan.json').read_text(encoding='utf8')) != json.loads(json.dumps(plan)):
            raise ValueError('Preserve changed literature plan')
    else:
        write(output / 'plan.json', plan)
    model_files = []
    # Finish every source/seed/protocol/model fit and bind it before first test score.
    for name in DATASETS:
        _, x, y = obtain(root, name)
        for mode in MODES:
            for seed in SEEDS:
                data = split(x, y, seed, mode)
                folds = crossfit_folds(data['train_x'], data['train_y'], data['train_groups'], seed)
                stem = f'{name}__{mode}__{seed}'
                for method in METHODS:
                    filename = f'{stem}__{method}.joblib'
                    path, checkpoint = output / filename, output / (filename + '.json')
                    if checkpoint.exists():
                        if digest(path) != json.loads(checkpoint.read_text(encoding='utf8'))['sha256']:
                            raise ValueError('Changed fitted literature model')
                    elif path.exists() or (output / 'freeze.json').exists():
                        raise ValueError('Unregistered or missing fitted literature model')
                    else:
                        started = time.monotonic()
                        model = estimator(method, seed, folds if method == PRIMARY else None)
                        with warnings.catch_warnings():
                            warnings.filterwarnings('ignore', message='X does not have valid feature names')
                            model.fit(data['train_x'], data['train_y'])
                        joblib.dump(model, path)
                        write(checkpoint, {'sha256': digest(path), 'fit_seconds': time.monotonic() - started,
                            'train_rows': len(data['train_ids']), 'outer_test_unscored': True})
                        print('fit', stem, method, round(time.monotonic() - started, 1), 's', flush=True)
                    model_files.append(filename)
    frozen = {'plan_sha256': digest(output / 'plan.json'), 'model_sha256': hashes(output, model_files), 'test_scores_computed': False,
              'selected_method': PRIMARY, 'threshold': .5}
    freeze_path = output / 'freeze.json'
    if freeze_path.exists():
        if json.loads(freeze_path.read_text(encoding='utf8')) != frozen:
            raise ValueError('Literature pre-test freeze differs')
    else:
        write(freeze_path, frozen)
    if hashes(root, CODE) != plan['code_sha256']:
        raise ValueError('Code changed before literature test')
    if phase == 'fit':
        return {'version': VERSION, 'status': 'frozen_before_test', 'model_files': len(model_files)}
    runs, predictions = [], {}
    for name in DATASETS:
        _, x, y = obtain(root, name)
        for mode in MODES:
            predictions[name, mode] = []
            for seed in SEEDS:
                data = split(x, y, seed, mode)
                stem = f'{name}__{mode}__{seed}'
                values = {'y': data['test_y'], 'source_id': data['test_ids'], 'groups': data['test_groups']}
                for method in METHODS:
                    model = joblib.load(output / f'{stem}__{method}.joblib')
                    with warnings.catch_warnings():
                        warnings.filterwarnings('ignore', message='X does not have valid feature names')
                        values[method] = model.predict_proba(data['test_x'])[:, 1]
                np.savez_compressed(output / (stem + '.npz'), **values)
                predictions[name, mode].append(values)
                runs.append({'dataset': name, 'mode': mode, 'seed': seed, 'audit': data['audit'],
                    'metrics': {m: evaluate(values['y'], values[m]) for m in METHODS}})
                print('evaluate', stem, flush=True)
    summary = []
    for name in DATASETS:
        for mode in MODES:
            selected = [r for r in runs if r['dataset'] == name and r['mode'] == mode]
            means = {m: {k: float(np.mean([r['metrics'][m][k] for r in selected])) for k in ['average_precision', 'roc_auc', 'precision', 'recall', 'f1']} for m in METHODS}
            best = max(BASELINES, key=lambda m: means[m]['average_precision'])
            deltas = [100 * (r['metrics'][PRIMARY]['average_precision'] - r['metrics'][best]['average_precision']) for r in selected]
            bootstrap = paired_group_bootstrap(predictions[name, mode])
            summary.append({'dataset': name, 'mode': mode, 'mean_metrics': means, 'strongest_reproduced_baseline': best,
                'delta_vs_strongest_reproduced_pp': 100 * (means[PRIMARY]['average_precision'] - means[best]['average_precision']),
                'per_seed_delta_vs_fixed_strongest_pp': deltas, 'bootstrap': bootstrap,
                'published_best_ap': PUBLISHED[name]['best_16'] if mode == 'adbench_style' else None,
                'delta_vs_published_best_pp': 100 * (means[PRIMARY]['average_precision'] - PUBLISHED[name]['best_16']) if mode == 'adbench_style' else None})
    primary = next(s for s in summary if s['dataset'] == 'fault' and s['mode'] == 'adbench_style')
    gate = primary['delta_vs_strongest_reproduced_pp'] >= 1 and min(primary['per_seed_delta_vs_fixed_strongest_pp']) > 0 and primary['bootstrap']['lower_pp'] > 0
    report = {'version': VERSION, 'primary_method': PRIMARY, 'primary_dataset': 'fault', 'supervision': 'fully_supervised',
        'success_gate_passed': bool(gate), 'published_comparison': plan['published_reference'], 'runs': runs, 'summary': summary,
        'limitations': ['Standard stacking is not a newly invented algorithm; more compute than single-default baselines.',
            'Published table values are rounded; library drift prevents an identical historical-runtime reproduction.',
            'Bootstrap conditions on trained models and exact-input groups; training and broader source/temporal dependencies remain.',
            'Only fault/adbench_style is confirmatory primary; all secondary datasets/protocols exploratory.',
            'These are anomaly classes from benchmark tasks, not confirmed procurement/ERP fraud or medical diagnostic validation.',
            'All labels are used for training; these results cannot be presented as unsupervised anomaly detection.',
            'After scoring, these tests are seen and must not guide undisclosed tuning.']}
    write(output / 'report.json', report)
    files = [p.name for p in output.iterdir() if p.is_file() and p.name != 'manifest.json']
    write(output / 'manifest.json', {'code_sha256': plan['code_sha256'], 'source_sha256': plan['source_sha256'], 'files_sha256': hashes(output, files)})
    return verify(root, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--phase', choices=['fit', 'evaluate', 'all'], default='all')
    args = parser.parse_args()
    report = run(args.root, args.phase)
    print(json.dumps(report if report.get('status') else {'version': report['version'], 'success_gate_passed': report['success_gate_passed'], 'summary': report['summary']}, indent=2))
