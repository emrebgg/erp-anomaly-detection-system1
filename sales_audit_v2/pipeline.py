"""Train-only OOF model selection and a frozen, disclosed V1 holdout comparison."""
from __future__ import annotations

import argparse
import importlib.metadata
import hashlib
import json
from pathlib import Path
import platform
import time

import joblib
import numpy as np
import pandas as pd

from benchmark_controls.core import cutoff, operating_metrics
from general_benchmark.pipeline import write
from general_benchmark.source import digest
from literature_benchmark.pipeline import hashes
from sales_audit.source import obtain
from sales_audit.core import partition, f1_cutoff
from sales_audit.pipeline import CODE as PARENT_CODE, verify
from sales_audit.metrics import clustered_interval
from .context import COLUMNS, PARAMETERS as CONTEXT_PARAMETERS
from .core import PRIMARY, METHODS, CANDIDATES, SEEDS, POINTS, PARAMETERS, fit_models, predict, choose, selection_folds, precision_cutoff
from .metrics import paired_interval

VERSION = 'sales_audit_v2'
CODE = PARENT_CODE + ['sales_audit_v2/' + name for name in ['__init__.py', 'context.py', 'core.py', 'metrics.py', 'pipeline.py']]


def make_plan(root, baseline, source_audit, role_audit):
    original = json.loads((root / 'outputs/sales_audit_v1/plan.json').read_text(encoding='utf8'))
    sources = list(original['source_sha256']) + ['outputs/sales_audit_v1/manifest.json'] + [f'outputs/sales_audit_v1/{s}.joblib' for s in SEEDS]
    return {'version': VERSION, 'evaluation_status': 'development_comparison_on_already_seen_v1_holdout',
        'source_commit': original['source_commit'], 'source_audit': source_audit, 'role_audit': role_audit,
        'provenance': original['provenance'], 'cleaning': original['cleaning'], 'scope': original['scope'],
        'roles': 'Identical V1 salesperson-disjoint train/calibration/test. No V1 test record/label enters fitting, OOF selection, profiles or cutoff calculation. V2 design is informed by V1 results; test is NOT independent blind evidence.',
        'features': COLUMNS, 'context_parameters': CONTEXT_PARAMETERS,
        'context': 'V1 profile plus train-only per-product midrank percentiles, IQR, 5/95% tails, nearest/k-neighbor log-unit radii; support>=5. Quantity quartile-conditioned unit median/MAD requires support>=10. Low support is explicit; no global product price substitution. Unknown labels are never negatives.',
        'primary_method': PRIMARY, 'primary_point': 'calibration_max_f1', 'methods': METHODS, 'candidates': CANDIDATES,
        'selection': 'One shared seed11, three StratifiedGroupKFold training-salesperson folds. Refit ALL reference distributions and all five learners inside each fold using only fold-training salespeople. Choose highest concatenated OOF AP among five SINGLE learners, ties declared candidate order. Means are secondary and never candidates.',
        'parameters': PARAMETERS, 'model_seeds': SEEDS, 'points': POINTS,
        'thresholds': 'Only original calibration labels: maxF1 (highest tied cutoff), fixed0.5, highest cutoff giving recall>=90%, lowest cutoff with precision>=90% (no feasible -> nextafter1; no alerts). No threshold or family selection from test.',
        'budget': {'selection_base_fits': 15, 'final_new_base_fits': 12, 'reused_v1_catboost_models': 6},
        'baseline': 'All V1 raw/profile CatBoost final weights reused byte-for-byte; same source rows and each baseline calibration policy. For paired primary comparison preserve ORIGINAL V1 F1 cutoffs. Retrained profile CatBoost occurs only in OOF folds.',
        'engineering_target': 'Mean selected-single precision>=.90 and recall>=.90 at calibration maxF1 on reused holdout. Publish failure, per-seed values and paired gains/losses; not a blind or company-wide gate.',
        'freeze': 'Register code/plan before selection/training; fit+calibrate all seeds then freeze. Separate evaluate phase scores the reused test only after all models, chosen family and cutoffs are fixed. Same test across seeds, never pool counts.',
        'bootstrap': '1000 common salesperson draws, conditional on fixed models and inspected cohort; paired differences vs V1. No refit/selection/inspection selection/product/company inference.',
        'case_seed': SEEDS[0], 'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, sources),
        'environment': {'python': platform.python_version(), 'packages': {name: importlib.metadata.version(name)
            for name in ['numpy', 'pandas', 'scikit-learn', 'catboost', 'lightgbm', 'joblib']}}}


def fit_selection(output, reference, train):
    path = output / 'selection.json'
    if path.exists():
        saved = json.loads(path.read_text(encoding='utf8'))
        if hashes(output, saved['files_sha256']) != saved['files_sha256']:
            raise ValueError('Sales V2 selection evidence changed')
        return saved
    oof = {name: np.full(len(train), np.nan) for name in CANDIDATES + ['mean_boosting', 'mean_all']}
    fold_ids, audits, artifacts = np.full(len(train), -1), [], []
    for fold, (fit, valid) in enumerate(selection_folds(train)):
        fit_rows, valid_rows = train.iloc[fit], train.iloc[valid]
        fit_people = set(fit_rows.ID)
        if fit_people & set(valid_rows.ID):
            raise ValueError('OOF salesperson leakage')
        fold_reference = reference.loc[reference.ID.isin(fit_people)]
        audit = {'fold': fold, 'train_rows': len(fit), 'validation_rows': len(valid),
            'validation_positives': int(valid_rows.label.sum()), 'reference_rows': len(fold_reference),
            'shared_salespeople': 0, 'train_source_rows_sha256': hashlib.sha256(fit_rows.source_row.to_numpy().tobytes()).hexdigest(),
            'validation_source_rows_sha256': hashlib.sha256(valid_rows.source_row.to_numpy().tobytes()).hexdigest()}
        model, checkpoint = output / f'oof-{fold}.joblib', output / f'oof-{fold}.fit.json'
        if checkpoint.exists():
            previous = json.loads(checkpoint.read_text(encoding='utf8'))
            if previous['audit'] != audit or digest(model) != previous['sha256']:
                raise ValueError('OOF checkpoint differs')
            bundle = joblib.load(model)
        elif model.exists():
            raise ValueError('Preserve unregistered OOF weights')
        else:
            started = time.perf_counter()
            bundle = fit_models(fold_reference, fit_rows, PARAMETERS['selection_seed'])
            bundle['role_rows'] = {'fit': fit_rows.source_row.to_numpy(), 'valid': valid_rows.source_row.to_numpy()}
            joblib.dump(bundle, model)
            write(checkpoint, {'sha256': digest(model), 'audit': audit, 'seconds': time.perf_counter() - started, 'test_unscored': True})
        scores, _ = predict(bundle, valid_rows)
        for name in oof:
            oof[name][valid] = scores[name]
        fold_ids[valid] = fold
        audits.append(audit)
        artifacts.extend([model.name, checkpoint.name])
        print('selection_fold', fold, 'done', flush=True)
    if any(not np.isfinite(x).all() for x in oof.values()) or (fold_ids < 0).any():
        raise ValueError('Incomplete OOF selection')
    chosen, ap = choose(oof, train.label.to_numpy())
    if (output / 'oof.npz').exists():
        raise ValueError('Preserve unregistered OOF scores')
    np.savez_compressed(output / 'oof.npz', y=train.label.to_numpy(), source_row=train.source_row.to_numpy(),
        groups=train.ID.to_numpy(str), fold=fold_ids, **oof)
    artifacts.append('oof.npz')
    saved = {'chosen': chosen, 'oof_ap': ap, 'folds': audits, 'base_fits': 15, 'test_unscored': True,
        'files_sha256': hashes(output, artifacts)}
    write(path, saved)
    print('selected', chosen, ap, flush=True)
    return saved


def thresholds(y, scores):
    return {name: {'calibration_max_f1': f1_cutoff(y, values), 'fixed_half': .5,
        'calibration_recall90': cutoff(y, values), 'calibration_precision90': precision_cutoff(y, values)} for name, values in scores.items()}


def run(root, phase):
    root = Path(root).resolve()
    output = root / 'outputs' / VERSION
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if phase == 'evaluate' and not (output / 'freeze.json').exists():
        raise ValueError('Freeze ALL V2 sales models before evaluation')
    baseline = verify(root, root / 'outputs/sales_audit_v1')
    frame, canonical, source_audit = obtain(root)
    roles, reference, role_audit = partition(frame, canonical)
    plan = make_plan(root, baseline, source_audit, role_audit)
    registered = root / 'docs/benchmarks' / VERSION / 'plan.json'
    if not registered.exists() or json.loads(registered.read_text(encoding='utf8')) != json.loads(json.dumps(plan)):
        raise ValueError('Register matching V2 plan before training')
    output.mkdir(parents=True, exist_ok=True)
    if (output / 'plan.json').exists():
        if json.loads((output / 'plan.json').read_text(encoding='utf8')) != json.loads(json.dumps(plan)):
            raise ValueError('Preserve changed V2 plan')
    elif any(output.iterdir()):
        raise ValueError('Preserve unregistered V2 output')
    else:
        write(output / 'plan.json', plan)
    selection = fit_selection(output, reference, roles['train'])
    artifacts = list(selection['files_sha256']) + ['selection.json']
    for seed in SEEDS:
        model, checkpoint = output / f'{seed}.joblib', output / f'{seed}.fit.json'
        if checkpoint.exists():
            saved = json.loads(checkpoint.read_text(encoding='utf8'))
            if saved['chosen'] != selection['chosen'] or digest(model) != saved['sha256']:
                raise ValueError('V2 fitted bundle changed')
        elif model.exists() or (output / 'freeze.json').exists():
            raise ValueError('Preserve incomplete V2 weights')
        else:
            started = time.perf_counter()
            legacy = joblib.load(root / f'outputs/sales_audit_v1/{seed}.joblib')
            for name, part in roles.items():
                if not np.array_equal(legacy['role_rows'][name], part.source_row.to_numpy()):
                    raise ValueError('Baseline roles differ')
            bundle = fit_models(reference, roles['train'], seed, legacy)
            scores, _ = predict(bundle, roles['calibration'], selection['chosen'])
            cuts = thresholds(roles['calibration'].label.to_numpy(), scores)
            bundle.update(chosen=selection['chosen'], thresholds=cuts,
                baseline_threshold=legacy['thresholds']['profile_catboost']['calibration_max_f1'],
                role_rows=legacy['role_rows'])
            joblib.dump(bundle, model)
            write(checkpoint, {'sha256': digest(model), 'seed': seed, 'chosen': selection['chosen'], 'thresholds': cuts,
                'baseline_threshold': bundle['baseline_threshold'], 'new_base_fits': 4, 'reused_v1_models': 2,
                'seconds': time.perf_counter() - started, 'test_unscored': True,
                'calibration_metrics': {point: {m: operating_metrics(roles['calibration'].label.to_numpy(), scores[m], cuts[m][point]) for m in METHODS} for point in POINTS}})
            print('fit_complete', seed, round(time.perf_counter() - started, 1), 's', flush=True)
        artifacts.extend([model.name, checkpoint.name])
    frozen = {'plan_sha256': digest(output / 'plan.json'), 'artifacts_sha256': hashes(output, artifacts),
        'chosen': selection['chosen'], 'primary_method': PRIMARY, 'primary_point': 'calibration_max_f1',
        'all_models_and_thresholds_frozen': True, 'v2_test_scores_computed': False, 'v1_test_previously_seen': True}
    if (output / 'freeze.json').exists():
        if json.loads((output / 'freeze.json').read_text(encoding='utf8')) != frozen:
            raise ValueError('V2 freeze differs')
    else:
        write(output / 'freeze.json', frozen)
    if hashes(root, CODE) != plan['code_sha256'] or hashes(root, plan['source_sha256']) != plan['source_sha256']:
        raise ValueError('V2 source or code changed before scoring')
    if phase == 'fit':
        return {'version': VERSION, 'status': 'frozen_before_reused_test', 'chosen': selection['chosen']}
    test, runs, predictions = roles['test'], [], []
    y = test.label.to_numpy()
    for seed in SEEDS:
        bundle = joblib.load(output / f'{seed}.joblib')
        scores, features = predict(bundle, test, selection['chosen'])
        for name, part in roles.items():
            if not np.array_equal(bundle['role_rows'][name], part.source_row.to_numpy()):
                raise ValueError('V2 evaluation roles differ')
        metrics = {point: {m: operating_metrics(y, scores[m], bundle['thresholds'][m][point]) for m in METHODS} for point in POINTS}
        old_run = next(row for row in baseline['runs'] if row['seed'] == seed)
        for point in ['calibration_max_f1', 'fixed_half', 'calibration_recall90']:
            if metrics[point]['profile_catboost'] != old_run['metrics'][point]['profile_catboost']:
                raise ValueError('Original V1 baseline predictions or thresholds changed')
        old = scores['profile_catboost'] >= bundle['baseline_threshold']
        current = scores[PRIMARY] >= bundle['thresholds'][PRIMARY]['calibration_max_f1']
        changes = {name: int(mask.sum()) for name, mask in {
            'new_tp': current & ~old & (y == 1), 'lost_tp': ~current & old & (y == 1),
            'new_fp': current & ~old & (y == 0), 'removed_fp': ~current & old & (y == 0)}.items()}
        values = {'y': y, 'source_row': test.source_row.to_numpy(), 'groups': test.ID.to_numpy(str), **scores}
        np.savez_compressed(output / f'{seed}.npz', **values)
        predictions.append({**values, 'threshold': bundle['thresholds'][PRIMARY]['calibration_max_f1'], 'baseline_threshold': bundle['baseline_threshold']})
        runs.append({'seed': seed, 'chosen': selection['chosen'], 'thresholds': bundle['thresholds'], 'metrics': metrics,
            'changes_vs_v1': changes, 'test_profile_coverage': float(features.distribution_known.mean())})
        if seed == SEEDS[0]:
            cases = test[['source_row', 'ID', 'Prod', 'Quant', 'Val', 'Insp', 'label']].copy()
            cases['score'], cases['threshold'] = scores[PRIMARY], bundle['thresholds'][PRIMARY]['calibration_max_f1']
            cases['outcome'] = np.select([current & (y == 1), current & (y == 0), ~current & (y == 1)], ['tp', 'fp', 'fn'], default='tn')
            cases['previous_score'], cases['previous_threshold'] = scores['profile_catboost'], bundle['baseline_threshold']
            cases['change'] = np.select([current & ~old & (y == 1), ~current & old & (y == 1), current & ~old & (y == 0), ~current & old & (y == 0)], ['new_tp', 'lost_tp', 'new_fp', 'removed_fp'], default='same')
            profiles = bundle['context'].products
            cases['unit_value'] = np.exp(features.log_unit)
            cases['reference_unit_value'] = np.exp(test.Prod.map({name: p['median'] for name, p in profiles.items()}))
            cases['profile_support'] = np.expm1(features.log_distribution_support).round().astype(int)
            cases['unit_abs_z'] = features.unit_iqr_z.abs()
            cases['conditional_reference_unit_value'] = np.exp(features.log_unit - features.conditional_unit_gap)
            cases.to_parquet(output / 'cases.parquet', index=False)
        print('evaluate', seed, flush=True)
    mean = {point: {m: {key: float(np.mean([r['metrics'][point][m][key] for r in runs]))
        for key in ['average_precision', 'roc_auc', 'precision', 'recall', 'f1', 'review_fraction']} for m in METHODS} for point in POINTS}
    main = mean['calibration_max_f1'][PRIMARY]
    previous = baseline['mean_metrics']['calibration_max_f1']['profile_catboost']
    report = {'version': VERSION, 'evaluation_status': plan['evaluation_status'], 'primary_method': PRIMARY,
        'primary_point': 'calibration_max_f1', 'selection': selection, 'model_seeds': SEEDS, 'case_seed': SEEDS[0],
        'source': plan['provenance'], 'source_url': baseline['source_url'], 'source_audit': source_audit, 'role_audit': role_audit,
        'precision_recall_target_met': bool(main['precision'] >= .9 and main['recall'] >= .9),
        'runs': runs, 'mean_metrics': mean, 'evaluation_unit': baseline['evaluation_unit'],
        'comparison_vs_v1': {'baseline_version': 'sales_audit_v1', 'same_test_rows': True, 'independent_blind': False,
            'mean_delta_pp': {key: 100 * (main[key] - previous[key]) for key in ['precision', 'recall', 'f1', 'average_precision']},
            'bootstrap': paired_interval(predictions)},
        'bootstrap': clustered_interval([{**r, 'profile_catboost': r[PRIMARY]} for r in predictions]),
        'limitations': baseline['limitations'] + ['V2 design follows seen V1 errors; this is a development comparison, NOT a new independent blind test.',
            'OOF AP selects one family on training groups only; it is an optimistic selection statistic, not the final generalization estimate.',
            'Low-support product distributions and quantity bins remain uncertain; context alone is not fraud evidence.']}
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
    print(json.dumps(result if 'mean_metrics' not in result else {'version': VERSION, 'chosen': result['selection']['chosen'], 'mean_metrics': result['mean_metrics'], 'comparison_vs_v1': result['comparison_vs_v1']}, indent=2))
