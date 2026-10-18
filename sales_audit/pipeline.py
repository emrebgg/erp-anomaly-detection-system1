"""Register sales audit policy, fit/freeze all models and cutoffs, then evaluate."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import time

import joblib
import numpy as np
import pandas as pd

from benchmark_controls.pipeline import CODE as PARENT_CODE
from benchmark_controls.core import cutoff, operating_metrics
from general_benchmark.pipeline import write
from general_benchmark.source import digest
from literature_benchmark.pipeline import hashes
from .source import FILES, COMMIT, BASE, obtain
from .core import METHODS, PRIMARY, SEEDS, SPLIT_SEED, RAW, PROFILE, PARAMETERS, partition, fit_suite, predict, f1_cutoff
from .metrics import clustered_interval

VERSION = 'sales_audit_v1'
CODE = PARENT_CODE + ['sales_audit/' + n for n in ['__init__.py', 'source.py', 'core.py', 'metrics.py', 'pipeline.py']]


def verify(root, output):
    root, output = Path(root), Path(output)
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    for base, key in [(root, 'code_sha256'), (root, 'source_sha256'), (output, 'files_sha256')]:
        if hashes(base, manifest[key]) != manifest[key]:
            raise ValueError('Sales audit evidence differs: ' + key)
    return json.loads((output / 'report.json').read_text(encoding='utf8'))


def make_plan(root, source_audit, role_audit):
    sources = ['data/sales_audit/raw/' + name for name in FILES]
    return {'version': VERSION, 'source_commit': COMMIT, 'source_files': FILES, 'source_audit': source_audit,
        'provenance': 'Author-published DMwR2 sales reports with ok/fraud/unkn inspection labels. Company and inspection methodology undisclosed; no independently verified real-company or legal-fraud claim.',
        'cleaning': 'Only inspected ok/fraud targets; unknown NEVER negative. Collapse identical ID/Prod/Quant/Val reports with same label; exclude both ambiguous input groups BEFORE split; preserve all missing numeric fields.',
        'evaluation_unit': 'Canonical inspected sales report; no timestamp, invoice number, currency, payment, tax or legal fields.',
        'split_seed': SPLIT_SEED, 'model_seeds': SEEDS, 'role_audit': role_audit,
        'split': '60/20/20 labelled-salesperson groups, stratified by salesperson having any fraud label. Same roles for all model seeds. All raw records of training salespeople only build product context. Other salespeople NEVER enter profiles/model/imputer/rank references.',
        'profile': 'Label-free product log-unit median/MAD and quantity/value medians, minimum20 support, MADfloor.10. Uses raw training-salesperson rows, including uninspected training reports; no assumption unknown=normal. Snapshot audit, not causal/time validation.',
        'primary_method': PRIMARY, 'methods': METHODS, 'primary_point': 'calibration_max_f1',
        'feature_columns': {'raw': RAW, 'profile': PROFILE}, 'excluded_predictors': ['ID', 'Insp', 'label', 'source_row'],
        'parameters': PARAMETERS, 'selection': 'No hyperparameter or model search. Fixed profile CatBoost is primary; raw CatBoost, IsolationForest and unit deviation are controls. Calibration only chooses cutoff, never model family.',
        'thresholds': 'Primary: calibration maxF1, tie highest cutoff. Also fixed0.5 and calibration recall>=90% highest cutoff. No test cutoff selection. IF/unit scores are train empirical ranks, not fraud probabilities.',
        'engineering_target': 'Primary model, calibration-maxF1 cutoff: three-seed mean precision>=.90 and recall>=.90 on canonical inspected heldout-salesperson cohort. Report failures and per-seed stability; not company-wide validation.',
        'freeze': 'Fit and calibrate every model seed before ANY test score. Separate fit/evaluate commands. Same source holdout across three model seeds; counts never pooled across seeds.',
        'scope': 'Scores evaluate canonical INSPECTED cohort only. Nonrandom inspection selection and unknown labels prevent full401146 population precision/recall claims. Original duplicate and ambiguous counts retained.',
        'bootstrap': '1000 shared heldout-salesperson resamples across model seeds, seed20261018; conditional on fixed models/inspection cohort, not refit or population-of-companies inference.',
        'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, sources),
        'environment': {'python': platform.python_version(), 'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'pandas', 'scikit-learn', 'catboost', 'joblib', 'rdata', 'xarray']}}}


def run(root, phase):
    root = Path(root).resolve()
    output = root / 'outputs' / VERSION
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if phase == 'evaluate' and not (output / 'freeze.json').exists():
        raise ValueError('Freeze ALL sales models and cutoffs before test scoring')
    if output.exists() and any(output.iterdir()) and not (output / 'plan.json').exists():
        raise ValueError('Preserve unregistered sales audit output')
    output.mkdir(parents=True, exist_ok=True)
    frame, canonical, source_audit = obtain(root)
    roles, reference, role_audit = partition(frame, canonical)
    plan = make_plan(root, source_audit, role_audit)
    if (output / 'plan.json').exists():
        if json.loads((output / 'plan.json').read_text(encoding='utf8')) != json.loads(json.dumps(plan)):
            raise ValueError('Preserve changed sales audit plan')
    else:
        write(output / 'plan.json', plan)
    artifacts = []
    for seed in SEEDS:
        path, checkpoint = output / f'{seed}.joblib', output / f'{seed}.fit.json'
        if checkpoint.exists():
            saved = json.loads(checkpoint.read_text(encoding='utf8'))
            if digest(path) != saved['sha256']:
                raise ValueError('Sales audit fitted bundle differs')
        elif path.exists() or (output / 'freeze.json').exists():
            raise ValueError('Unregistered/missing sales audit weights')
        else:
            started = time.perf_counter()
            bundle = fit_suite(reference, roles['train'], seed)
            scores, _ = predict(bundle, roles['calibration'])
            y = roles['calibration'].label.to_numpy(int)
            thresholds = {m: {'calibration_max_f1': f1_cutoff(y, scores[m]), 'fixed_half': .5,
                'calibration_recall90': cutoff(y, scores[m])} for m in METHODS}
            bundle.update(thresholds=thresholds, role_rows={name: part.source_row.to_numpy() for name, part in roles.items()})
            joblib.dump(bundle, path)
            write(checkpoint, {'sha256': digest(path), 'seed': seed, 'fit_calibration_seconds': time.perf_counter() - started,
                'thresholds': thresholds, 'role_audit': role_audit, 'outer_test_unscored': True,
                'calibration_metrics': {point: {m: operating_metrics(y, scores[m], thresholds[m][point]) for m in METHODS}
                    for point in ['calibration_max_f1', 'fixed_half', 'calibration_recall90']}})
            print('fit_complete', seed, round(time.perf_counter() - started, 1), 's', flush=True)
        artifacts.extend([path.name, checkpoint.name])
    frozen = {'plan_sha256': digest(output / 'plan.json'), 'artifacts_sha256': hashes(output, artifacts),
        'primary_method': PRIMARY, 'primary_point': 'calibration_max_f1', 'test_scores_computed': False,
        'all_models_and_thresholds_frozen': True}
    if (output / 'freeze.json').exists():
        if json.loads((output / 'freeze.json').read_text(encoding='utf8')) != frozen:
            raise ValueError('Sales audit pretest freeze differs')
    else:
        write(output / 'freeze.json', frozen)
    if hashes(root, CODE) != plan['code_sha256'] or hashes(root, plan['source_sha256']) != plan['source_sha256']:
        raise ValueError('Sales audit code/source changed before test')
    if phase == 'fit':
        return {'version': VERSION, 'status': 'frozen_before_test', 'bundles': len(SEEDS)}
    test = roles['test']
    y = test.label.to_numpy(int)
    runs, predictions = [], []
    for seed in SEEDS:
        bundle = joblib.load(output / f'{seed}.joblib')
        for name, part in roles.items():
            if not np.array_equal(bundle['role_rows'][name], part.source_row.to_numpy()):
                raise ValueError('Sales audit source rows changed')
        scores, features = predict(bundle, test)
        metrics = {point: {m: operating_metrics(y, scores[m], bundle['thresholds'][m][point]) for m in METHODS}
            for point in ['calibration_max_f1', 'fixed_half', 'calibration_recall90']}
        values = {'y': y, 'source_row': test.source_row.to_numpy(), 'groups': test.ID.to_numpy(str), **scores}
        np.savez_compressed(output / f'{seed}.npz', **values)
        predictions.append({**values, 'threshold': bundle['thresholds'][PRIMARY]['calibration_max_f1']})
        runs.append({'seed': seed, 'metrics': metrics, 'thresholds': bundle['thresholds'],
            'test_profile_coverage': float(features.profile_known.mean())})
        if seed == SEEDS[0]:
            # Predetermined first seed, never selected by its test performance.
            cases = test[['source_row', 'ID', 'Prod', 'Quant', 'Val', 'Insp', 'label']].copy()
            cases['score'] = scores[PRIMARY]
            cases['threshold'] = bundle['thresholds'][PRIMARY]['calibration_max_f1']
            flags = cases.score.to_numpy() >= cases.threshold.to_numpy()
            cases['outcome'] = np.select([flags & (y == 1), flags & (y == 0), ~flags & (y == 1)], ['tp', 'fp', 'fn'], default='tn')
            cases['unit_value'] = np.exp(features.log_unit)
            cases['reference_unit_value'] = np.exp(features.reference_log_unit)
            cases['profile_support'] = np.expm1(features.log_product_support).round().astype(int)
            cases['unit_log_gap'] = features.unit_log_gap
            cases['unit_abs_z'] = features.unit_abs_z
            cases.to_parquet(output / 'cases.parquet', index=False)
        print('evaluate', seed, flush=True)
    mean = {point: {m: {key: float(np.mean([r['metrics'][point][m][key] for r in runs]))
        for key in ['average_precision', 'roc_auc', 'precision', 'recall', 'f1', 'review_fraction']}
        for m in METHODS} for point in ['calibration_max_f1', 'fixed_half', 'calibration_recall90']}
    report = {'version': VERSION, 'primary_method': PRIMARY, 'primary_point': 'calibration_max_f1',
        'precision_recall_target_met': bool(mean['calibration_max_f1'][PRIMARY]['precision'] >= .9 and mean['calibration_max_f1'][PRIMARY]['recall'] >= .9),
        'model_seeds': SEEDS, 'case_seed': SEEDS[0], 'source': plan['provenance'], 'source_url': BASE + 'man/sales.Rd',
        'source_audit': source_audit, 'role_audit': role_audit, 'runs': runs, 'mean_metrics': mean,
        'bootstrap': clustered_interval(predictions), 'evaluation_unit': plan['evaluation_unit'],
        'limitations': ['Company and inspection methodology undisclosed; not independently verified company-wide fraud truth.',
            'Only canonical inspected reports are evaluated. Unknowns are not negatives. Nonrandom audit selection limits population claims.',
            'No date/currency/invoice/payment/tax fields: snapshot sales audit, not full invoice/P2P or temporal validation.',
            'Same heldout salespeople/reports across model seeds; never sum cases or confusion counts across seeds.',
            'Product profiles include uninspected TRAIN-salesperson rows without assuming they are normal.',
            'Three model seeds and fixed-cohort salesperson intervals do not establish other-company or unseen-product generalization.',
            'Source-specific sales profile retrained here; existing invoice V3 weights were not transferred or changed.',
            'These holdouts become seen after scoring; future tuning must disclose reuse or use a new validation design.']}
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
    print(json.dumps(result if 'mean_metrics' not in result else {'version': result['version'], 'mean_metrics': result['mean_metrics']}, indent=2))
