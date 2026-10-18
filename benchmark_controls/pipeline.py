"""Fit/freeze before evaluation, immutable independent ablation and tuning controls."""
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
from general_benchmark.source import digest
from literature_benchmark.pipeline import CODE as PARENT_CODE, hashes
from literature_benchmark.source import DATASETS, obtain
from .core import GRID, MEMBERS, METHODS, PRIMARY, partition, fit_suite, predict, cutoff, operating_metrics, paired_interval
from literature_benchmark.metrics import evaluate
from literature_benchmark.models import PROPOSED_PARAMETERS

VERSION = 'adbench_controls_v1'
SEEDS = [1, 2, 3]
CODE = PARENT_CODE + ['benchmark_controls/' + n for n in ['__init__.py', 'core.py', 'pipeline.py']]


def verify(root, output):
    root, output = Path(root), Path(output)
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    for base, key in [(root, 'code_sha256'), (root, 'source_sha256'), (output, 'files_sha256')]:
        if hashes(base, manifest[key]) != manifest[key]:
            raise ValueError('Control experiment differs: ' + key)
    return json.loads((output / 'report.json').read_text(encoding='utf8'))


def make_plan(root):
    sources = [obtain(root, name)[0].relative_to(root).as_posix() for name in DATASETS]
    return {'version': VERSION, 'datasets': DATASETS, 'seeds': SEEDS, 'methods': METHODS,
        'primary_method': PRIMARY, 'primary_dataset': 'fault', 'primary_comparator': 'tuned_best',
        'primary_metric': 'average_precision', 'status': 'development; source data and outer holdouts already seen in literature V1; NOT a new confirmatory or blind test',
        'split': 'Same group_holdout outer70/30 as V1. Reserve20% of outer train input groups for calibration (seed+1000). All methods fit only remaining approx56% of source, calibrate approx14%, test approx30%. No calibration refit.',
        'supervision': 'Fully supervised; all methods use identical fit rows and inner folds; calibration labels used only for cutoffs.',
        'preprocessing': 'Raw source features; MinMax fitted inside each inner fold and final fit. SVM additionally has train-fitted StandardScaler.',
        'fixed_member_parameters': PROPOSED_PARAMETERS, 'grid_overrides': GRID,
        'selection': 'Max pooled five-fold group OOF AP on FIT rows only; first candidate wins ties. Fixed member selector and tuned family selector also use FIT OOF AP only.',
        'budget': {'per_family_base_fit_cap': 24, 'tuned_family_actual': 21, 'stack_base_fits': 24, 'stack_meta_fits': 1,
            'pooled_tuned_best_base_fits': 42, 'definition': 'Bounded estimator-fit allocation, NOT equal CPU time. Four candidates x five folds + one selected refit per tuned family. SVC internal probability fitting excluded from base-fit count. Timings include fit and OOF prediction, serial four-thread estimators. Shared fits counted per standalone path, not duplicated in actual run.'},
        'operating_points': {'fixed': .5, 'calibrated': 'Highest calibration threshold giving recall>=.90; ties all flagged. Calibration target is not a guaranteed test recall. Each method gets its own threshold; no test optimization.'},
        'stack': 'Same fixed four members for single-member ablation, equal probability mean and OOF LogisticRegression(C1) stacking; shared fitted weights and OOF predictions. No weights or variants selected on outer test.',
        'inference': 'Descriptive conditional paired group bootstrap1000 seed20261018; no confirmatory success gate or universal superiority claim. Report all three datasets, ten methods and seeds, including negatives.',
        'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, sources),
        'environment': {'python': platform.python_version(), 'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'scipy', 'scikit-learn', 'catboost', 'lightgbm', 'xgboost', 'joblib']}}}


def run(root, phase):
    root = Path(root).resolve()
    output = root / 'outputs' / VERSION
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if phase == 'evaluate' and not (output / 'freeze.json').exists():
        raise ValueError('Fit and freeze ALL controls before test scoring')
    if output.exists() and any(output.iterdir()) and not (output / 'plan.json').exists():
        raise ValueError('Preserve unregistered controls output')
    output.mkdir(parents=True, exist_ok=True)
    plan = make_plan(root)
    if (output / 'plan.json').exists():
        if json.loads((output / 'plan.json').read_text(encoding='utf8')) != json.loads(json.dumps(plan)):
            raise ValueError('Preserve changed controls plan')
    else:
        write(output / 'plan.json', plan)
    artifacts = []
    for dataset in DATASETS:
        _, x, y = obtain(root, dataset)
        for seed in SEEDS:
            stem = f'{dataset}__{seed}'
            path, checkpoint = output / (stem + '.joblib'), output / (stem + '.fit.json')
            if checkpoint.exists():
                saved = json.loads(checkpoint.read_text(encoding='utf8'))
                if digest(path) != saved['sha256']:
                    raise ValueError('Control fit checkpoint differs')
            elif path.exists() or (output / 'freeze.json').exists():
                raise ValueError('Unregistered or missing control weights')
            else:
                data = partition(x, y, seed)
                started = time.perf_counter()
                with warnings.catch_warnings():
                    warnings.filterwarnings('ignore', message='X does not have valid feature names')
                    warnings.filterwarnings('ignore', message='.*probability.*', category=FutureWarning)
                    bundle = fit_suite(data['fit_x'], data['fit_y'], data['fit_groups'], seed)
                    cal_scores = predict(bundle, data['cal_x'])
                thresholds = {m: cutoff(data['cal_y'], cal_scores[m]) for m in METHODS}
                bundle.update(thresholds=thresholds, fit_ids=data['fit_ids'], cal_ids=data['cal_ids'], test_ids=data['test_ids'])
                joblib.dump(bundle, path)
                write(checkpoint, {'sha256': digest(path), 'fit_calibration_seconds': time.perf_counter() - started,
                    'audit': data['audit'], 'selection': bundle['selection'], 'selected_member': bundle['selected_member'],
                    'selected_tuned': bundle['selected_tuned'], 'budgets': bundle['budgets'], 'union_base_fits': bundle['union_base_fits'],
                    'thresholds': thresholds, 'calibration': {m: operating_metrics(data['cal_y'], cal_scores[m], thresholds[m]) for m in METHODS},
                    'outer_test_unscored': True})
                print('fit_complete', stem, round(time.perf_counter() - started, 1), 's', flush=True)
            artifacts.extend([path.name, checkpoint.name])
    frozen = {'plan_sha256': digest(output / 'plan.json'), 'artifacts_sha256': hashes(output, artifacts),
        'all_models_and_thresholds_frozen': True, 'test_scores_computed': False, 'primary_method': PRIMARY}
    if (output / 'freeze.json').exists():
        if json.loads((output / 'freeze.json').read_text(encoding='utf8')) != frozen:
            raise ValueError('Control pretest freeze differs')
    else:
        write(output / 'freeze.json', frozen)
    if hashes(root, CODE) != plan['code_sha256'] or hashes(root, plan['source_sha256']) != plan['source_sha256']:
        raise ValueError('Control source/code changed before scoring')
    if phase == 'fit':
        return {'version': VERSION, 'status': 'frozen_before_test', 'bundles': len(DATASETS) * len(SEEDS)}
    runs, predictions = [], {}
    for dataset in DATASETS:
        _, x, y = obtain(root, dataset)
        predictions[dataset] = []
        for seed in SEEDS:
            stem = f'{dataset}__{seed}'
            bundle = joblib.load(output / (stem + '.joblib'))
            data = partition(x, y, seed)
            for key in ['fit_ids', 'cal_ids', 'test_ids']:
                if not np.array_equal(bundle[key], data[key]):
                    raise ValueError('Control row assignment differs')
            with warnings.catch_warnings():
                warnings.filterwarnings('ignore', message='X does not have valid feature names')
                scores = predict(bundle, data['test_x'])
            values = {'y': data['test_y'], 'groups': data['test_groups'], 'source_id': data['test_ids'], **scores}
            np.savez_compressed(output / (stem + '.npz'), **values)
            predictions[dataset].append(values)
            runs.append({'dataset': dataset, 'seed': seed, 'audit': data['audit'], 'selected_member': bundle['selected_member'],
                'selected_tuned': bundle['selected_tuned'], 'budgets': bundle['budgets'], 'thresholds': bundle['thresholds'],
                'fixed': {m: evaluate(data['test_y'], scores[m]) for m in METHODS},
                'calibrated': {m: operating_metrics(data['test_y'], scores[m], bundle['thresholds'][m]) for m in METHODS}})
            print('evaluate', stem, flush=True)
    summary = []
    for dataset in DATASETS:
        selected = [r for r in runs if r['dataset'] == dataset]
        means = {point: {m: {k: float(np.mean([r[point][m][k] for r in selected]))
            for k in ['average_precision', 'roc_auc', 'precision', 'recall', 'f1'] + (['review_fraction'] if point == 'calibrated' else [])}
            for m in METHODS} for point in ['fixed', 'calibrated']}
        comparisons = {}
        for other in ['selected_member', 'mean', 'tuned_cat', 'tuned_lgb', 'tuned_best']:
            comparisons[other] = {'delta_pp': 100 * (means['fixed'][PRIMARY]['average_precision'] - means['fixed'][other]['average_precision']),
                'per_seed_delta_pp': [100 * (r['fixed'][PRIMARY]['average_precision'] - r['fixed'][other]['average_precision']) for r in selected],
                'bootstrap': paired_interval(predictions[dataset], other)}
        summary.append({'dataset': dataset, 'mean_metrics': means, 'stack_comparisons': comparisons,
            'mean_budgets': {m: {k: float(np.mean([r['budgets'][m][k] for r in selected])) for k in ['base_fits', 'meta_fits', 'fit_predict_seconds']} for m in METHODS}})
    report = {'version': VERSION, 'status': plan['status'], 'primary_dataset': 'fault', 'primary_method': PRIMARY,
        'primary_comparator': 'tuned_best', 'budget': plan['budget'], 'runs': runs, 'summary': summary,
        'limitations': ['Seen source data and reused outer holdouts: descriptive development controls, not independent confirmation.',
            'Calibration groups reduce estimator-fit training size; do not compare new AP directly with published D19 or literature V1.',
            'Fit-count cap is not equal wall-clock compute; pooled tuning uses42 base fits, stack24 plus one meta fit.',
            'Cutoff target90% is calibration-only; test recall and false-positive workload may differ substantially.',
            'Fully supervised generic anomaly classes; not confirmed ERP/procurement fraud.',
            'Conditional intervals exclude refitting uncertainty and multiple-comparison correction. All negative results retained.']}
    write(output / 'report.json', report)
    files = [p.name for p in output.iterdir() if p.is_file() and p.name != 'manifest.json']
    write(output / 'manifest.json', {'code_sha256': plan['code_sha256'], 'source_sha256': plan['source_sha256'], 'files_sha256': hashes(output, files)})
    return verify(root, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--phase', choices=['fit', 'evaluate'], required=True)
    args = parser.parse_args()
    result = run(args.root, args.phase)
    print(json.dumps(result if 'summary' not in result else {'version': result['version'], 'summary': result['summary']}, indent=2))
