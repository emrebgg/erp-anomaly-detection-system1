"""Register, train/freeze six fits, THEN generate three independent networks."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import time

import joblib
import numpy as np
import pandas as pd

from general_benchmark.pipeline import write
from general_benchmark.source import digest
from literature_benchmark.pipeline import hashes
from invoice_benchmark.augmentation_integrity_v3 import verify as verify_parent
from invoice_benchmark.augmentation_protocol_v3 import CODE as V3_CODE, TRAIN_SEEDS, CALIBRATION_SEEDS
from invoice_benchmark.augmentation_metrics_v3 import grouped_operating_point
from invoice_benchmark.features import RAW_FIELDS, build_features
from invoice_benchmark.pair_features_v2 import build_pair_features
from invoice_benchmark.pair_models_v2 import COLUMNS
from invoice_benchmark.pair_protocol_v2 import GENERATOR_PATH, GENERATOR_SHA256
from invoice_benchmark.source import load, SOURCE_PATH, RAW_COLUMNS, TOPOLOGIES
from repeat_benchmark.features import build
from repeat_benchmark.metrics import evaluate, paired_recall
from repeat_benchmark.pipeline import CODE as REPEAT_CODE
from repeat_benchmark.core import T2
from .core import VERSION, SEEDS, FRESH_SEEDS, METHODS, PRIMARY, ALL_COLUMNS, PARAMETERS, text, fit, predict, validate_roles

CODE = list(dict.fromkeys([*V3_CODE, *REPEAT_CODE, 'invoice_benchmark/augmentation_metrics_v3.py',
    *['matched_repeat/' + name for name in ['__init__.py', 'core.py', 'pipeline.py']]]))
KEYS = ['precision', 'recall', 'f1', 'average_precision', 'review_fraction']
PARENT = 'outputs/synb2b_augmented_v3'


def input_paths():
    return [SOURCE_PATH, GENERATOR_PATH, *[f'{PARENT}/{name}.parquet' for name in
        ['train_features', 'train_targets', 'calibration_features', 'calibration_targets']],
        *[f'{PARENT}/networks/{seed}/source.parquet' for seed in [*TRAIN_SEEDS, *CALIBRATION_SEEDS]]]


def prepare_features(root, folder):
    """Build each network separately; original history stops at train row60000."""
    if all((folder / f'{role}_features.parquet').exists() for role in ['train', 'calibration']):
        return
    if any((folder / f'{role}_features.parquet').exists() for role in ['train', 'calibration']):
        raise ValueError('Preserve incomplete matched features')
    for role, seeds in [('train', TRAIN_SEEDS), ('calibration', CALIBRATION_SEEDS)]:
        extra = []
        for network in (['original'] if role == 'train' else []) + list(seeds):
            raw = load(root / SOURCE_PATH).iloc[:60000] if network == 'original' else pd.read_parquet(root / PARENT / 'networks' / str(network) / 'source.parquet')
            x = build(raw[['transaction_id', *RAW_FIELDS]])
            x.index = pd.Index([f'{network}:{i}' for i in x.index], name='transaction_id')
            extra.append(x)
        old = pd.read_parquet(root / PARENT / f'{role}_features.parquet')
        added = pd.concat(extra)
        if not old.index.equals(added.index) or not old.index.is_unique:
            raise ValueError('Matched extra feature alignment differs')
        x = old.join(added)[ALL_COLUMNS]
        if x.isna().any().any():
            raise ValueError('Missing matched features')
        x.to_parquet(folder / f'{role}_features.parquet')
        print('prepared', role, x.shape, flush=True)


def plan(root, folder):
    validate_roles(TRAIN_SEEDS, CALIBRATION_SEEDS)
    return {'version': VERSION, 'parent_manifest_sha256': digest(root / PARENT / 'manifest.json'),
        'train_rows': 360000, 'calibration_rows': 200000, 'train_networks': ['original_first60000', *TRAIN_SEEDS],
        'calibration_networks': list(CALIBRATION_SEEDS), 'fresh_seeds': FRESH_SEEDS, 'model_seeds': SEEDS,
        'methods': METHODS, 'primary': PRIMARY, 'parameters': PARAMETERS,
        'features': {'control74': COLUMNS, 'repeat90': ALL_COLUMNS},
        'cutoff_policy': 'Identical V3 grouped_operating_point: maximize pooled recall subject to EACH calibration network precision>=.90 and >=10TP; ties F1, precision, highest threshold. If none eligible, pooled maxF1 fallback. Each fit gets its own calibration-only cutoff. No class weighting, specialist, early stopping, family selection or refit.',
        'hypothesis': 'Primary repeat90: every fresh network three-model-seed mean precision>=.90, macro recall>=.90, T2 recall gain vs control74>=3pp with conditional paired95% lower>0, AP loss<=1pp, and every primary calibration fit passes its precision gate. All required. No test runner-up selection or automatic production promotion.',
        'fresh_args': {'n_target': 100000, 'fraud_rate': .015, 'span_days': 540, 'start': '2024-01-01'},
        'fresh_requires_freeze': True, 'bootstrap_resamples': 1000,
        'limits': ['Reuse of established V3 training and calibration networks is development; all six fits/cutoffs freeze BEFORE generating three new test networks.',
            'Same publisher synthetic generator. Fresh seeds are not real companies, external-generator OOD or proof of real fraud accuracy.',
            'Both learners share training rows, GPU backend, tree count/depth/rate, seeds and calibration policy; only 16 strictly past repeat features differ. GPU training is not bitwise deterministic; stored fitted weights are immutable.',
            'Macro averages equally weight three networks and three model seeds. They share test rows: no pooling of counts across model seeds.',
            'Paired supplier bootstrap is conditional on these fixed networks/models; no population-of-companies interval. Cutoff policy has empirical precision constraints, no guaranteed deployment precision.',
            'Source injection topology and labels are evaluation targets only. Transaction/buyer/supplier IDs are grouping keys, never predictors. Every network history resets. No LLM/System2.'],
        'source_sha256': hashes(root, input_paths()), 'code_sha256': hashes(root, CODE),
        'prepared_sha256': hashes(folder, ['train_features.parquet', 'calibration_features.parquet']),
        'packages': {name: importlib.metadata.version(name) for name in ['numpy', 'pandas', 'scikit-learn', 'catboost', 'joblib']}}


def check(root, folder):
    verify_parent(root)
    saved = json.loads((folder / 'plan.json').read_text(encoding='utf8'))
    if saved != plan(root, folder):
        raise ValueError('Matched registration/source/code/prepared features changed')
    return saved


def freeze_check(folder):
    saved = json.loads((folder / 'freeze.json').read_text(encoding='utf8'))
    required = {f'{seed}_{method}.{ext}' for seed in SEEDS for method in METHODS for ext in ['joblib', 'fit.json', 'calibration.npz']}
    if (saved.get('all_six_models_frozen_before_test_generation') is not True
            or saved['plan_sha256'] != digest(folder / 'plan.json')
            or set(saved['files_sha256']) != required
            or hashes(folder, saved['files_sha256']) != saved['files_sha256']):
        raise ValueError('Matched pretest freeze incomplete or changed')
    return saved


def verify(root):
    root = Path(root)
    folder = root / 'outputs' / VERSION
    registration = check(root, folder)
    freeze_check(folder)
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    if manifest['code_sha256'] != registration['code_sha256'] or hashes(folder, manifest['files_sha256']) != manifest['files_sha256']:
        raise ValueError('Matched model/evaluation evidence changed')
    report = json.loads((folder / 'report.json').read_text(encoding='utf8'))
    if report['version'] != VERSION or report['primary'] != PRIMARY or [c['seed'] for c in report['cohorts']] != FRESH_SEEDS:
        raise ValueError('Matched reported identity differs')
    return report


def fresh(root, folder, seed):
    freeze_check(folder)
    if seed not in FRESH_SEEDS:
        raise ValueError('Unregistered matched test seed')
    destination = folder / 'networks' / str(seed)
    inventory = destination / 'inputs.json'
    if inventory.exists():
        saved = json.loads(inventory.read_text(encoding='utf8'))
        if set(saved) != {'source.parquet', 'features.parquet'} or hashes(destination, saved) != saved:
            raise ValueError('Matched fresh inputs changed')
        return pd.read_parquet(destination / 'source.parquet'), pd.read_parquet(destination / 'features.parquet')
    if destination.exists() and any(destination.iterdir()):
        raise ValueError('Preserve incomplete matched test inputs')
    if digest(root / GENERATOR_PATH) != GENERATOR_SHA256:
        raise ValueError('Publisher generator differs')
    spec = importlib.util.spec_from_file_location('matched_pinned_generator', root / GENERATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw = module.generate(100000, .015, seed, 540, datetime(2024, 1, 1, tzinfo=timezone.utc))
    if list(raw) != RAW_COLUMNS or len(raw) != 100000 or raw.fraud_topology.value_counts().to_dict() != {t: 300 for t in TOPOLOGIES}:
        raise ValueError('Matched publisher source schema/count differs')
    inputs = raw[['transaction_id', *RAW_FIELDS]]
    x = build_features(inputs).join(build_pair_features(inputs)[0])[COLUMNS].join(build(inputs))
    if not x.index.equals(pd.Index(raw.transaction_id, name='transaction_id')):
        raise ValueError('Matched fresh row order differs')
    destination.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(destination / 'source.parquet', index=False)
    x.to_parquet(destination / 'features.parquet')
    write(inventory, hashes(destination, ['source.parquet', 'features.parquet']))
    return raw, x


def score_cohort(folder, seed, raw, x):
    y, topology, groups = raw.fraud_injected.to_numpy(int), text(raw.fraud_topology), text(raw.supplier_id)
    runs, pairs = [], []
    for model_seed in SEEDS:
        metrics, scores, cuts = {}, {}, {}
        for method in METHODS:
            base = f'{model_seed}_{method}'
            cutoff = json.loads((folder / f'{base}.fit.json').read_text())['threshold']
            values = predict(joblib.load(folder / f'{base}.joblib'), x, method)
            scores[method], cuts[method] = values, cutoff
            metrics[method] = evaluate(y, values, cutoff, topology)
        np.savez_compressed(folder / f'{seed}_{model_seed}.npz', source_id=text(raw.transaction_id), groups=groups, y=y, topology=topology, **scores)
        runs.append({'seed': model_seed, 'metrics': metrics})
        pairs.append({'groups': groups, 'y': y, 'topology': topology,
            'primary': scores[PRIMARY] >= cuts[PRIMARY], 'control': scores['control74'] >= cuts['control74']})
    means = {m: {k: float(np.mean([r['metrics'][m][k] for r in runs])) for k in KEYS} for m in METHODS}
    t2 = {m: float(np.mean([r['metrics'][m]['per_topology'][T2]['recall'] for r in runs])) for m in METHODS}
    return {'seed': seed, 'rows': len(raw), 'positives': int(y.sum()), 'runs': runs, 'mean_metrics': means, 't2_recall': t2}, pairs


def run(root, phase):
    root = Path(root).resolve()
    folder = root / 'outputs' / VERSION
    if (folder / 'manifest.json').exists():
        return verify(root)
    if phase == 'prepare':
        verify_parent(root)
        folder.mkdir(parents=True, exist_ok=True)
        prepare_features(root, folder)
        registration = plan(root, folder)
        if (folder / 'plan.json').exists() and json.loads((folder / 'plan.json').read_text()) != registration:
            raise ValueError('Preserve matched registration')
        write(folder / 'plan.json', registration)
        return {'status': 'registered_without_fitting', 'train_rows': registration['train_rows']}
    registration = check(root, folder)
    if phase == 'fit':
        if (folder / 'networks').exists():
            raise ValueError('Test inputs must not exist before freeze')
        x, cal = [pd.read_parquet(folder / f'{role}_features.parquet') for role in ['train', 'calibration']]
        target, cal_target = [pd.read_parquet(root / PARENT / f'{role}_targets.parquet') for role in ['train', 'calibration']]
        if len(x) != 360000 or len(cal) != 200000 or not x.index.equals(target.index) or not cal.index.equals(cal_target.index):
            raise ValueError('Matched training/calibration rows differ')
        artifacts = []
        for seed in SEEDS:
            for method in METHODS:
                base = f'{seed}_{method}'
                names = [base + ext for ext in ['.joblib', '.fit.json', '.calibration.npz']]
                if (folder / names[1]).exists():
                    saved = json.loads((folder / names[1]).read_text())
                    if saved['model_sha256'] != digest(folder / names[0]) or saved['scores_sha256'] != digest(folder / names[2]):
                        raise ValueError('Matched fit checkpoint differs')
                elif any((folder / name).exists() for name in names) or (folder / 'freeze.json').exists():
                    raise ValueError('Preserve incomplete matched fit')
                else:
                    started = time.perf_counter()
                    model = fit(x, target.fraud_injected.to_numpy(int), method, seed)
                    values = predict(model, cal, method)
                    cutoff, calibration = grouped_operating_point(cal_target.fraud_injected.to_numpy(int), values, text(cal_target.network))
                    joblib.dump(model, folder / names[0])
                    np.savez_compressed(folder / names[2], score=values)
                    saved = {'seed': seed, 'method': method, 'train_rows': len(x), 'threshold': cutoff,
                        'calibration': calibration, 'fit_seconds': time.perf_counter() - started,
                        'model_sha256': digest(folder / names[0]), 'scores_sha256': digest(folder / names[2])}
                    write(folder / names[1], saved)
                    print('fit', seed, method, 'seconds', round(saved['fit_seconds'], 1),
                        'calP/R', round(calibration['precision'], 4), round(calibration['recall'], 4), flush=True)
                artifacts.extend(names)
        frozen = {'plan_sha256': digest(folder / 'plan.json'), 'files_sha256': hashes(folder, artifacts),
            'all_six_models_frozen_before_test_generation': True, 'test_generated': False, 'test_scored': False}
        if (folder / 'freeze.json').exists() and json.loads((folder / 'freeze.json').read_text()) != frozen:
            raise ValueError('Matched freeze differs')
        write(folder / 'freeze.json', frozen)
        return {'status': 'all_six_models_and_cutoffs_frozen'}
    freeze_check(folder)
    cohorts, draws = [], []
    for seed in FRESH_SEEDS:
        raw, x = fresh(root, folder, seed)
        cohort, pairs = score_cohort(folder, seed, raw, x)
        cohorts.append(cohort)
        draws.append(pairs)
        print('evaluated', seed, flush=True)
    intervals = paired_recall(draws, registration['bootstrap_resamples'])
    macro = {m: {k: float(np.mean([c['mean_metrics'][m][k] for c in cohorts])) for k in KEYS} for m in METHODS}
    t2 = {m: float(np.mean([c['t2_recall'][m] for c in cohorts])) for m in METHODS}
    deltas = {k: 100 * (macro[PRIMARY][k] - macro['control74'][k]) for k in KEYS}
    t2_delta = 100 * (t2[PRIMARY] - t2['control74'])
    gates = {'calibration_precision': all(json.loads((folder / f'{s}_{PRIMARY}.fit.json').read_text())['calibration']['network_precision_gate'] for s in SEEDS),
        'each_network_precision90': all(c['mean_metrics'][PRIMARY]['precision'] >= .90 for c in cohorts),
        'macro_recall90': macro[PRIMARY]['recall'] >= .90, 't2_gain3pp': t2_delta >= 3.,
        't2_interval_above_zero': intervals['t2_recall']['low_pp'] > 0, 'ap_loss_at_most1pp': deltas['average_precision'] >= -1.}
    report = {'version': VERSION, 'primary': PRIMARY, 'methods': METHODS, 'model_seeds': SEEDS, 'train_rows': 360000,
        'parameters': PARAMETERS, 'calibration_rows': 200000, 'cohorts': cohorts, 'macro': macro, 'macro_t2_recall': t2,
        'delta_pp': deltas, 't2_delta_pp': t2_delta, 'paired_recall_delta': intervals,
        'gates': gates, 'hypothesis_met': bool(all(gates.values())), 'limits': registration['limits'],
        'deployment': 'Research only; existing V3 production model and threshold unchanged. No test-based runner-up selection.'}
    write(folder / 'report.json', report)
    artifacts = [p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p.name != 'manifest.json']
    write(folder / 'manifest.json', {'code_sha256': registration['code_sha256'], 'files_sha256': hashes(folder, artifacts)})
    return verify(root)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    parser.add_argument('--phase', choices=['prepare', 'fit', 'evaluate'], required=True)
    args = parser.parse_args()
    result = run(args.root, args.phase)
    print(json.dumps(result if args.phase != 'evaluate' else {k: result[k] for k in
        ['version', 'macro', 'macro_t2_recall', 'delta_pp', 't2_delta_pp', 'paired_recall_delta', 'gates', 'hypothesis_met']}, indent=2))
