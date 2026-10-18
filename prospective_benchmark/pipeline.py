"""Register fixed policy on new sources; fit and freeze ALL bundles before test scoring."""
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

from benchmark_controls.pipeline import CODE as PARENT_CODE
from benchmark_controls.core import cutoff, operating_metrics
from general_benchmark.pipeline import write
from general_benchmark.source import COMMIT, digest
from literature_benchmark.pipeline import hashes, parameter_record
from literature_benchmark.metrics import evaluate
from literature_benchmark.models import estimator, BASELINES as FAMILIES, PROPOSED_PARAMETERS
from .source import DATASETS, obtain
from .core import BASELINES, MEMBERS, METHODS, PRIMARY, SPLIT_SEED, partition, fit_suite, predict, baseline_bootstrap

VERSION = 'adbench_prospective_v1'
SEEDS = [1, 2, 3]
CODE = PARENT_CODE + ['prospective_benchmark/' + n for n in ['__init__.py', 'source.py', 'core.py', 'pipeline.py']]


def verify(root, output):
    root, output = Path(root), Path(output)
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    for base, key in [(root, 'code_sha256'), (root, 'source_sha256'), (output, 'files_sha256')]:
        if hashes(base, manifest[key]) != manifest[key]:
            raise ValueError('Prospective evidence differs: ' + key)
    return json.loads((output / 'report.json').read_text(encoding='utf8'))


def make_plan(root):
    paths = [obtain(root, name)[0].relative_to(root).as_posix() for name in DATASETS]
    return {'version': VERSION, 'upstream_commit': COMMIT, 'datasets': DATASETS, 'model_seeds': SEEDS,
        'split_seed': SPLIT_SEED, 'methods': METHODS, 'primary_method': PRIMARY,
        'source_status': 'Not used in previous project experiments; selected before fitting/scoring. Models/policy fixed from prior development sources. Labels used for stratification; not an air-gapped evaluator.',
        'selection_rationale': 'Radar, scanned digits, pen digits and email features. Landsat rejected because same source family as previously used satimage-2. Digit tasks related; no independence across domains claimed.',
        'split': 'One fixed grouped70/30 outer holdout per source; reserve20% of outer train groups for calibration. Approx56/14/30. SAME fit/cal/test rows across model seeds; no row-count pooling across seeds. No sample cap on these four sources.',
        'supervision': 'Fully supervised. Every method receives identical fit labels; separate calibration labels choose cutoffs only. Test labels used only for evaluation after all bundles frozen.',
        'primary_policy': 'Max pooled 5-fold exact-input-group OOF AP among four fixed members; first listed member wins ties. No calibration/test family choice. Ensemble comparisons are fixed secondary controls, not alternate winning submissions.',
        'parameters': PROPOSED_PARAMETERS, 'default_parameters_seed1': parameter_record({n: estimator(n, 1).get_params() for n in FAMILIES}),
        'preprocessing': 'Each fold and final fit has its own MinMax; SVM member adds StandardScaler. Defaults use author-wrapper configurations under current libraries, all with fold-safe transforms.',
        'operating_points': 'Probability0.5 and separately highest calibration cutoff achieving recall>=90%; ties all positive. No guaranteed test recall; no post-test adjustment.',
        'budget': 'Per model seed/source: 24 shared member fits +1 meta +5 single-default fits =29 base and1 meta. Not compute-matched to a default single learner. Selected member reported workflow cost24; optimized deployment would require20 OOF +1 refit. SVC internal probability fits excluded; actual timings retained.',
        'primary_comparison': 'Equal-weight mean across all four tasks of primary meanAP minus strongest meanAP among five reproduced defaults on same rows. Baseline reselected within each conditional paired bootstrap resample.',
        'success_gate': 'Macro AP gain>=1 percentage point, positive gain on every task, conditional paired group bootstrap95% lower>0. Fixed engineering check, not universal SOTA, not a new algorithm or direct published-table comparison.',
        'bootstrap': {'repeats': 1000, 'seed': 20261018, 'unit': 'exact input group; common across model seeds; independent weights per fixed task'},
        'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, paths),
        'environment': {'python': platform.python_version(), 'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'scipy', 'scikit-learn', 'catboost', 'lightgbm', 'xgboost', 'joblib']}}}


def run(root, phase):
    root = Path(root).resolve()
    output = root / 'outputs' / VERSION
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if phase == 'evaluate' and not (output / 'freeze.json').exists():
        raise ValueError('Freeze ALL prospective bundles before scoring')
    if output.exists() and any(output.iterdir()) and not (output / 'plan.json').exists():
        raise ValueError('Preserve unregistered prospective output')
    output.mkdir(parents=True, exist_ok=True)
    plan = make_plan(root)
    if (output / 'plan.json').exists():
        if json.loads((output / 'plan.json').read_text(encoding='utf8')) != json.loads(json.dumps(plan)):
            raise ValueError('Preserve changed prospective plan')
    else:
        write(output / 'plan.json', plan)
    artifacts = []
    for name in DATASETS:
        _, x, y = obtain(root, name)
        data = partition(x, y)
        for seed in SEEDS:
            stem = f'{name}__{seed}'
            path, checkpoint = output / (stem + '.joblib'), output / (stem + '.fit.json')
            if checkpoint.exists():
                saved = json.loads(checkpoint.read_text(encoding='utf8'))
                if digest(path) != saved['sha256']:
                    raise ValueError('Prospective fitted model differs')
            elif path.exists() or (output / 'freeze.json').exists():
                raise ValueError('Unregistered/missing prospective fitted model')
            else:
                started = time.perf_counter()
                with warnings.catch_warnings():
                    warnings.filterwarnings('ignore', message='X does not have valid feature names')
                    warnings.filterwarnings('ignore', message='.*probability.*', category=FutureWarning)
                    bundle = fit_suite(data['fit_x'], data['fit_y'], data['fit_groups'], seed)
                    scores = predict(bundle, data['cal_x'])
                thresholds = {m: cutoff(data['cal_y'], scores[m]) for m in METHODS}
                bundle.update(thresholds=thresholds, fit_ids=data['fit_ids'], cal_ids=data['cal_ids'], test_ids=data['test_ids'])
                joblib.dump(bundle, path)
                write(checkpoint, {'sha256': digest(path), 'fit_calibration_seconds': time.perf_counter() - started,
                    'chosen': bundle['chosen'], 'selection': bundle['selection'], 'budgets': bundle['budgets'],
                    'union_base_fits': bundle['union_base_fits'], 'meta_fits': 1, 'audit': data['audit'],
                    'thresholds': thresholds, 'calibration': {m: operating_metrics(data['cal_y'], scores[m], thresholds[m]) for m in METHODS},
                    'outer_test_unscored': True})
                print('fit_complete', stem, round(time.perf_counter() - started, 1), 's', flush=True)
            artifacts.extend([path.name, checkpoint.name])
    frozen = {'plan_sha256': digest(output / 'plan.json'), 'artifacts_sha256': hashes(output, artifacts),
        'primary_policy': PRIMARY, 'all_models_and_thresholds_frozen': True, 'test_scores_computed': False}
    if (output / 'freeze.json').exists():
        if json.loads((output / 'freeze.json').read_text(encoding='utf8')) != frozen:
            raise ValueError('Prospective pretest freeze differs')
    else:
        write(output / 'freeze.json', frozen)
    if hashes(root, CODE) != plan['code_sha256'] or hashes(root, plan['source_sha256']) != plan['source_sha256']:
        raise ValueError('Prospective code/source changed before scoring')
    if phase == 'fit':
        return {'version': VERSION, 'status': 'frozen_before_test', 'bundles': len(DATASETS) * len(SEEDS)}
    runs, predictions = [], {}
    for name in DATASETS:
        _, x, y = obtain(root, name)
        data, predictions[name] = partition(x, y), []
        for seed in SEEDS:
            stem = f'{name}__{seed}'
            bundle = joblib.load(output / (stem + '.joblib'))
            for key in ['fit_ids', 'cal_ids', 'test_ids']:
                if not np.array_equal(bundle[key], data[key]):
                    raise ValueError('Prospective row assignment changed')
            with warnings.catch_warnings():
                warnings.filterwarnings('ignore', message='X does not have valid feature names')
                scores = predict(bundle, data['test_x'])
            values = {'y': data['test_y'], 'groups': data['test_groups'], 'source_id': data['test_ids'], **scores}
            np.savez_compressed(output / (stem + '.npz'), **values)
            predictions[name].append(values)
            runs.append({'dataset': name, 'seed': seed, 'audit': data['audit'], 'chosen': bundle['chosen'],
                'budgets': bundle['budgets'], 'thresholds': bundle['thresholds'],
                'fixed': {m: evaluate(data['test_y'], scores[m]) for m in METHODS},
                'calibrated': {m: operating_metrics(data['test_y'], scores[m], bundle['thresholds'][m]) for m in METHODS}})
            print('evaluate', stem, flush=True)
    summary = []
    for name in DATASETS:
        selected = [r for r in runs if r['dataset'] == name]
        means = {point: {m: {k: float(np.mean([r[point][m][k] for r in selected]))
            for k in ['average_precision', 'roc_auc', 'precision', 'recall', 'f1'] + (['review_fraction'] if point == 'calibrated' else [])}
            for m in METHODS} for point in ['fixed', 'calibrated']}
        best = max(BASELINES, key=lambda n: means['fixed'][n]['average_precision'])
        summary.append({'dataset': name, 'mean_metrics': means, 'strongest_default': best,
            'delta_vs_strongest_default_pp': 100 * (means['fixed'][PRIMARY]['average_precision'] - means['fixed'][best]['average_precision']),
            'mean_budgets': {m: {k: float(np.mean([r['budgets'][m][k] for r in selected])) for k in ['base_fits', 'meta_fits', 'fit_predict_seconds']} for m in METHODS}})
    delta = float(np.mean([s['delta_vs_strongest_default_pp'] for s in summary]))
    interval = baseline_bootstrap(predictions)
    gate = delta >= 1 and all(s['delta_vs_strongest_default_pp'] > 0 for s in summary) and interval['lower_pp'] > 0
    report = {'version': VERSION, 'primary_method': PRIMARY, 'evaluation_status': 'first_project_evaluation_on_these_sources',
        'model_seeds': SEEDS, 'split_seed': SPLIT_SEED, 'runs': runs, 'summary': summary,
        'macro_delta_pp': delta, 'macro_bootstrap': interval, 'success_gate_passed': bool(gate),
        'limitations': ['Four preselected fixed tasks only; two digit tasks related; no universal or population-of-tasks superiority.',
            'Same heldout records across three model seeds: do not sum record counts or treat seeds as independent tests.',
            'Small minority calibration cohorts can make recall thresholds unstable; test precision/recall are not guaranteed.',
            'Compared against reproduced default families on same fit rows, not identical published D19 splits or historical runtime.',
            'Selected policy uses extra OOF computation; default single-family comparisons are not compute-matched.',
            'Generic fully supervised benchmark classes, not confirmed ERP/procurement fraud or unsupervised performance.',
            'After this scoring, these holdouts are seen; further development needs explicit disclosure/new source or heldout design.']}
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
    print(json.dumps(result if 'summary' not in result else {'version': result['version'], 'macro_delta_pp': result['macro_delta_pp'], 'success_gate_passed': result['success_gate_passed']}, indent=2))
