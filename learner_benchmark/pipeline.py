"""Register -> fit/select -> independent calibration -> freeze -> fresh test."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import shutil
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from xgboost import XGBClassifier

from general_benchmark.pipeline import write
from general_benchmark.source import digest
from literature_benchmark.pipeline import hashes
from matched_repeat.pipeline import CODE as PARENT_CODE, verify as verify_parent, PARENT
from invoice_benchmark.augmentation_protocol_v3 import TRAIN_SEEDS, CALIBRATION_SEEDS as SELECTION_SEEDS
from invoice_benchmark.features import RAW_FIELDS, build_features
from invoice_benchmark.pair_features_v2 import build_pair_features
from invoice_benchmark.pair_protocol_v2 import GENERATOR_PATH, GENERATOR_SHA256
from invoice_benchmark.source import RAW_COLUMNS, TOPOLOGIES
from repeat_benchmark.metrics import evaluate, paired_recall
from repeat_benchmark.core import T2
from .core import VERSION, SEEDS, METHODS, CALIBRATION_SEEDS, TEST_SEEDS, POINTS, PARAMETERS, COLUMNS, text, categories, encoded, estimator, model_file, predict, operating_points

CODE = [*PARENT_CODE, *['learner_benchmark/' + f for f in ['__init__.py', 'core.py', 'pipeline.py']]]
KEYS = ['precision', 'recall', 'f1', 'average_precision', 'review_fraction']


def source_paths():
    return [GENERATOR_PATH, *[f'{PARENT}/{name}.parquet' for name in ['train_features', 'train_targets', 'calibration_features', 'calibration_targets']],
        *[f'outputs/matched_repeat_v1/{s}_control74.joblib' for s in SEEDS]]


def plan(root):
    roles = [set(TRAIN_SEEDS), set(SELECTION_SEEDS), set(CALIBRATION_SEEDS), set(TEST_SEEDS)]
    if any(roles[i] & roles[j] for i in range(len(roles)) for j in range(i)):
        raise ValueError('Learner network roles overlap')
    return {'version': VERSION, 'parent_manifest_sha256': digest(root / 'outputs/matched_repeat_v1/manifest.json'),
        'train_rows': 360000, 'selection_rows': 200000, 'independent_calibration_rows': 200000,
        'train_networks': ['original_first60000', *TRAIN_SEEDS], 'selection_networks': list(SELECTION_SEEDS),
        'calibration_seeds': CALIBRATION_SEEDS, 'test_seeds': TEST_SEEDS, 'model_seeds': SEEDS, 'methods': METHODS,
        'features': COLUMNS, 'parameters': PARAMETERS, 'points': POINTS,
        'selection': 'Highest mean AP over BOTH existing selection networks and all THREE model seeds; ties declared order catboost,lightgbm,xgboost. One shared SINGLE family. No thresholds in family selection. No refit, weighting, ensemble, early stopping or test selection.',
        'calibration': 'Generate two NEW independent calibration networks ONLY AFTER all weights and selected family frozen. Per fit: maximum pooled recall with EACH calibration network precision>=.92 and >=10TP; ties F1, precision, highest cutoff; if none feasible pooled maxF1 fallback and gate=false. Secondary highest cutoff with pooled calibration recall>=.95. Family never reselected after independent calibration.',
        'hypothesis': 'Primary is chosen family at precision92. Must be non-CatBoost; each test network seed-mean precision>=.90; macro recall>=.90; recall gain vs identically calibrated CatBoost>=1pp with conditional paired95% lower>0; T2 mean recall no lower; AP loss<=.1pp; every primary calibration fit passes92% gate. All required; no automatic production promotion or test runner-up selection.',
        'fresh_args': {'n_target': 100000, 'fraud_rate': .015, 'span_days': 540, 'start': '2024-01-01'},
        'bootstrap_resamples': 1000,
        'limits': ['All data synthetic from ONE pinned publisher generator; no real company, sales-department validation, external-generator OOD or SOTA claim.',
            'Existing V3 training and selection networks are reused development data. Independent cutoff networks and final tests have new disjoint registered seeds.',
            'Same74 features/rows,1000 boosting rounds,depth6,lr.04. Tree structure, regularization semantics and categorical splitting differ across libraries; not equal FLOPs/walltime or exactly matched capacity.',
            'CatBoost control weights reused byte-for-byte from matched study. LGBM/XGB fit CPU4 threads; no GPU contention or paid model. Train-only category levels, unseen categories become missing for LGBM/XGB.',
            'Empirical92% calibration precision buffer motivated by prior network variation, not a guarantee of90% deployment precision. Score is not calibrated fraud probability.',
            'Three model seeds share each test network; macro means never sum their confusion counts. Supplier bootstrap conditional on fixed networks/models, not population-of-companies uncertainty.',
            'Labels/topology used only as supervised targets/evaluation, IDs only for grouping/history. Every generated network resets history; strictly earlier events only. System2/LLM unused.'],
        'code_sha256': hashes(root, CODE), 'source_sha256': hashes(root, source_paths()),
        'packages': {n: importlib.metadata.version(n) for n in ['numpy', 'pandas', 'scikit-learn', 'catboost', 'lightgbm', 'xgboost', 'joblib']}}


def check(root, folder):
    verify_parent(root)
    saved = json.loads((folder / 'plan.json').read_text())
    if saved != plan(root):
        raise ValueError('Learner registration/source/code changed')
    return saved


def sealed(folder, name):
    saved = json.loads((folder / name).read_text())
    if saved['plan_sha256'] != digest(folder / 'plan.json') or hashes(folder, saved['files_sha256']) != saved['files_sha256']:
        raise ValueError('Learner weights/selection/cutoff freeze changed')
    if saved.get('selected_family') not in METHODS:
        raise ValueError('Invalid frozen learner family')
    required = {model_file(s, m) for s in SEEDS for m in METHODS}
    required.update(f'{s}_{m}.{suffix}' for s in SEEDS for m in METHODS for suffix in ['fit.json', 'selection.npz'])
    required.add('categories.json')
    if not required.issubset(saved['files_sha256']):
        raise ValueError('Incomplete nine-model freeze')
    if name == 'selection.json' and saved.get('all_models_frozen_before_independent_calibration') is not True:
        raise ValueError('Calibration requires completed selection freeze')
    if name == 'freeze.json' and saved.get('all_cutoffs_frozen_before_test_generation') is not True:
        raise ValueError('Test requires completed cutoff freeze')
    if name == 'freeze.json':
        required = {'selection.json', 'calibration.json',
            *[f'{s}_{m}.calibration.npz' for s in SEEDS for m in METHODS],
            *[f'networks/{s}/{n}' for s in CALIBRATION_SEEDS for n in ['source.parquet', 'features.parquet', 'inputs.json']]}
        if not required.issubset(saved['files_sha256']) or json.loads((folder / 'selection.json').read_text())['selected_family'] != saved['selected_family']:
            raise ValueError('Independent calibration inventory/family differs')
    return saved


def load_model(folder, seed, method):
    path = folder / model_file(seed, method)
    if method == 'xgboost':
        model = XGBClassifier(n_jobs=4, device='cpu')
        model.load_model(path)
        return model
    return joblib.load(path)


def generated(root, folder, seed, role):
    if role not in ['calibration', 'test'] or seed not in (CALIBRATION_SEEDS if role == 'calibration' else TEST_SEEDS):
        raise ValueError('Unregistered learner network role/seed')
    sealed(folder, 'selection.json' if role == 'calibration' else 'freeze.json')
    destination = folder / 'networks' / str(seed)
    inventory = destination / 'inputs.json'
    if inventory.exists():
        saved = json.loads(inventory.read_text())
        if set(saved) != {'source.parquet', 'features.parquet'} or hashes(destination, saved) != saved:
            raise ValueError('Learner generated inputs changed')
        return pd.read_parquet(destination / 'source.parquet'), pd.read_parquet(destination / 'features.parquet')
    if destination.exists() and any(destination.iterdir()):
        raise ValueError('Preserve incomplete learner inputs')
    if digest(root / GENERATOR_PATH) != GENERATOR_SHA256:
        raise ValueError('Publisher generator differs')
    spec = importlib.util.spec_from_file_location('learner_pinned_generator', root / GENERATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw = module.generate(100000, .015, seed, 540, datetime(2024, 1, 1, tzinfo=timezone.utc))
    if list(raw) != RAW_COLUMNS or len(raw) != 100000 or raw.fraud_topology.value_counts().to_dict() != {t: 300 for t in TOPOLOGIES}:
        raise ValueError('Learner generated schema/count differs')
    inputs = raw[['transaction_id', *RAW_FIELDS]]
    x = build_features(inputs).join(build_pair_features(inputs)[0])[COLUMNS]
    if not x.index.equals(pd.Index(raw.transaction_id, name='transaction_id')):
        raise ValueError('Learner fresh features misaligned')
    destination.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(destination / 'source.parquet', index=False)
    x.to_parquet(destination / 'features.parquet')
    write(inventory, hashes(destination, ['source.parquet', 'features.parquet']))
    print('generated', role, seed, flush=True)
    return raw, x


def fit_select(root, folder):
    if (folder / 'selection.json').exists():
        return sealed(folder, 'selection.json')
    if (folder / 'networks').exists():
        raise ValueError('No new networks allowed before learner selection')
    x, target, valid, valid_target = [pd.read_parquet(root / PARENT / f'{n}.parquet') for n in
        ['train_features', 'train_targets', 'calibration_features', 'calibration_targets']]
    if len(x) != 360000 or len(valid) != 200000 or not x.index.equals(target.index) or not valid.index.equals(valid_target.index):
        raise ValueError('Learner training/selection rows differ')
    levels = categories(x)
    category_path = folder / 'categories.json'
    if category_path.exists() and json.loads(category_path.read_text()) != levels:
        raise ValueError('Train-only category levels changed')
    write(category_path, levels)
    artifacts, quality = ['categories.json'], {m: [] for m in METHODS}
    for seed in SEEDS:
        for method in METHODS:
            path, meta = model_file(seed, method), f'{seed}_{method}.fit.json'
            scorefile = f'{seed}_{method}.selection.npz'
            if (folder / meta).exists():
                saved = json.loads((folder / meta).read_text())
                if digest(folder / path) != saved['model_sha256'] or digest(folder / scorefile) != saved['score_sha256']:
                    raise ValueError('Learner fitted checkpoint changed')
            elif any((folder / n).exists() for n in [path, scorefile]):
                raise ValueError('Preserve incomplete learner fit')
            else:
                started = time.perf_counter()
                if method == 'catboost':
                    shutil.copyfile(root / f'outputs/matched_repeat_v1/{seed}_control74.joblib', folder / path)
                    model = joblib.load(folder / path)
                else:
                    model = estimator(method, seed).fit(encoded(x, levels), target.fraud_injected.to_numpy(int))
                    if method == 'xgboost':
                        model.save_model(folder / path)
                    else:
                        joblib.dump(model, folder / path)
                scores = predict(model, method, valid, levels)
                np.savez_compressed(folder / scorefile, score=scores)
                per_network = {str(n): float(average_precision_score(valid_target.fraud_injected[valid_target.network.eq(str(n))], scores[valid_target.network.eq(str(n))])) for n in SELECTION_SEEDS}
                saved = {'seed': seed, 'method': method, 'train_rows': len(x), 'selection_ap': per_network,
                    'model_sha256': digest(folder / path), 'score_sha256': digest(folder / scorefile), 'fit_seconds': time.perf_counter() - started}
                write(folder / meta, saved)
                print('fitted', seed, method, 'seconds', round(saved['fit_seconds'], 1), 'selectionAP', round(np.mean(list(per_network.values())), 5), flush=True)
            quality[method].extend(saved['selection_ap'].values())
            artifacts.extend([path, meta, scorefile])
    means = {m: float(np.mean(v)) for m, v in quality.items()}
    chosen = max(METHODS, key=lambda m: (means[m], -METHODS.index(m)))
    result = {'plan_sha256': digest(folder / 'plan.json'), 'selected_family': chosen, 'mean_selection_ap': means,
        'all_models_frozen_before_independent_calibration': True, 'files_sha256': hashes(folder, artifacts)}
    write(folder / 'selection.json', result)
    return result


def calibrate(root, folder):
    selection = sealed(folder, 'selection.json')
    if (folder / 'freeze.json').exists():
        return sealed(folder, 'freeze.json')
    if any((folder / 'networks' / str(seed)).exists() for seed in TEST_SEEDS):
        raise ValueError('Test networks precede learner cutoff freeze')
    frames, targets, topology, groups, network_files = [], [], [], [], []
    for seed in CALIBRATION_SEEDS:
        raw, x = generated(root, folder, seed, 'calibration')
        frames.append(x)
        targets.append(raw.fraud_injected.to_numpy(int))
        topology.append(text(raw.fraud_topology))
        groups.append(np.repeat(str(seed), len(raw)))
        network_files.extend([f'networks/{seed}/{n}' for n in ['source.parquet', 'features.parquet', 'inputs.json']])
    x, y, top, group = pd.concat(frames), np.concatenate(targets), np.concatenate(topology), np.concatenate(groups)
    levels = json.loads((folder / 'categories.json').read_text())
    artifacts, all_metrics = [*selection['files_sha256'], 'selection.json', *network_files], {}
    for seed in SEEDS:
        all_metrics[str(seed)] = {}
        for method in METHODS:
            scores = predict(load_model(folder, seed, method), method, x, levels)
            cuts, passed = operating_points(y, scores, group)
            info = {'thresholds': cuts, 'precision92_gate': passed,
                'metrics': {point: evaluate(y, scores, threshold, top) for point, threshold in cuts.items()},
                'network_precision92': {str(n): evaluate(y[group == str(n)], scores[group == str(n)], cuts['precision92'], top[group == str(n)]) for n in CALIBRATION_SEEDS}}
            all_metrics[str(seed)][method] = info
            name = f'{seed}_{method}.calibration.npz'
            np.savez_compressed(folder / name, score=scores)
            artifacts.append(name)
    write(folder / 'calibration.json', all_metrics)
    result = {'plan_sha256': digest(folder / 'plan.json'), 'selected_family': selection['selected_family'],
        'all_cutoffs_frozen_before_test_generation': True, 'files_sha256': hashes(folder, [*artifacts, 'calibration.json'])}
    write(folder / 'freeze.json', result)
    return result


def evaluate_test(root, folder, registration):
    frozen = sealed(folder, 'freeze.json')
    chosen, cohorts, draws = frozen['selected_family'], [], []
    levels = json.loads((folder / 'categories.json').read_text())
    calibration = json.loads((folder / 'calibration.json').read_text())
    for seed in TEST_SEEDS:
        raw, x = generated(root, folder, seed, 'test')
        y, top, groups = raw.fraud_injected.to_numpy(int), text(raw.fraud_topology), text(raw.supplier_id)
        runs, pairs = [], []
        for model_seed in SEEDS:
            scores = {m: predict(load_model(folder, model_seed, m), m, x, levels) for m in METHODS}
            cuts = {m: calibration[str(model_seed)][m]['thresholds'] for m in METHODS}
            metrics = {p: {m: evaluate(y, scores[m], cuts[m][p], top) for m in METHODS} for p in POINTS}
            np.savez_compressed(folder / f'{seed}_{model_seed}.npz', source_id=text(raw.transaction_id), y=y, topology=top, groups=groups, **scores)
            runs.append({'seed': model_seed, 'metrics': metrics})
            pairs.append({'groups': groups, 'y': y, 'topology': top,
                'primary': scores[chosen] >= cuts[chosen]['precision92'], 'control': scores['catboost'] >= cuts['catboost']['precision92']})
        means = {p: {m: {k: float(np.mean([r['metrics'][p][m][k] for r in runs])) for k in KEYS} for m in METHODS} for p in POINTS}
        t2 = {p: {m: float(np.mean([r['metrics'][p][m]['per_topology'][T2]['recall'] for r in runs])) for m in METHODS} for p in POINTS}
        cohorts.append({'seed': seed, 'rows': len(raw), 'positives': int(y.sum()), 'runs': runs, 'mean_metrics': means, 't2_recall': t2})
        draws.append(pairs)
        print('evaluated', seed, flush=True)
    macro = {p: {m: {k: float(np.mean([c['mean_metrics'][p][m][k] for c in cohorts])) for k in KEYS} for m in METHODS} for p in POINTS}
    t2 = {p: {m: float(np.mean([c['t2_recall'][p][m] for c in cohorts])) for m in METHODS} for p in POINTS}
    intervals = paired_recall(draws, 1000)
    deltas = {k: 100 * (macro['precision92'][chosen][k] - macro['precision92']['catboost'][k]) for k in KEYS}
    gates = {'new_family_selected': chosen != 'catboost', 'calibration_precision92': all(calibration[str(s)][chosen]['precision92_gate'] for s in SEEDS),
        'each_network_precision90': all(c['mean_metrics']['precision92'][chosen]['precision'] >= .9 for c in cohorts),
        'macro_recall90': macro['precision92'][chosen]['recall'] >= .9, 'recall_gain1pp': deltas['recall'] >= 1.,
        'recall_interval_above_zero': intervals['recall']['low_pp'] > 0,
        't2_not_lower': t2['precision92'][chosen] >= t2['precision92']['catboost'], 'ap_loss_at_most_point1pp': deltas['average_precision'] >= -.1}
    report = {'version': VERSION, 'selected_family': chosen, 'model_seeds': SEEDS, 'train_rows': 360000,
        'selection_rows': 200000, 'independent_calibration_rows': 200000, 'cohorts': cohorts,
        'selection_ap': json.loads((folder / 'selection.json').read_text())['mean_selection_ap'], 'macro': macro, 'macro_t2_recall': t2,
        'delta_pp': deltas, 'paired_recall_delta': intervals, 'gates': gates, 'hypothesis_met': bool(all(gates.values())),
        'limits': registration['limits'], 'deployment': 'Research only. Production V3 weights/cutoff unchanged; no test runner-up selection.'}
    write(folder / 'report.json', report)
    artifacts = [p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p.name != 'manifest.json']
    write(folder / 'manifest.json', {'code_sha256': registration['code_sha256'], 'files_sha256': hashes(folder, artifacts)})
    return report


def verify(root):
    root = Path(root)
    folder = root / 'outputs' / VERSION
    registration = check(root, folder)
    sealed(folder, 'selection.json')
    frozen = sealed(folder, 'freeze.json')
    manifest = json.loads((folder / 'manifest.json').read_text())
    if manifest['code_sha256'] != registration['code_sha256'] or hashes(folder, manifest['files_sha256']) != manifest['files_sha256']:
        raise ValueError('Learner evaluation evidence changed')
    report = json.loads((folder / 'report.json').read_text())
    if report['version'] != VERSION or report['selected_family'] != frozen['selected_family'] or [c['seed'] for c in report['cohorts']] != TEST_SEEDS:
        raise ValueError('Learner reported identity differs')
    return report


def run(root, phase):
    root = Path(root).resolve()
    folder = root / 'outputs' / VERSION
    if (folder / 'manifest.json').exists():
        return verify(root)
    if phase == 'prepare':
        verify_parent(root)
        folder.mkdir(parents=True, exist_ok=True)
        registration = plan(root)
        if (folder / 'plan.json').exists() and json.loads((folder / 'plan.json').read_text()) != registration:
            raise ValueError('Preserve learner registration')
        write(folder / 'plan.json', registration)
        return {'status': 'registered_without_fit_or_new_networks'}
    registration = check(root, folder)
    if phase == 'fit':
        result = fit_select(root, folder)
        return {k: result[k] for k in ['selected_family', 'mean_selection_ap']}
    if phase == 'calibrate':
        result = calibrate(root, folder)
        return {'status': 'cutoffs_frozen_before_tests', 'selected_family': result['selected_family']}
    evaluate_test(root, folder, registration)
    return verify(root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--phase', choices=['prepare', 'fit', 'calibrate', 'evaluate'], required=True)
    args = parser.parse_args()
    result = run(args.root, args.phase)
    print(json.dumps(result if args.phase != 'evaluate' else {k: result[k] for k in ['version', 'selected_family', 'macro', 'macro_t2_recall', 'delta_pp', 'gates', 'hypothesis_met']}, indent=2))
