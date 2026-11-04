"""Immutable ablation: register, fresh calibration, fit24, new tests, lock, evaluate."""
import argparse
import importlib.metadata
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark import source
from invoice_benchmark.features import RAW_FIELDS
from joint_finance import metrics as calibration_policy
from joint_finance_v2 import core as old_core, features as extractor, pipeline as old
from portable_invoices import core as portable_core
from research_metrics import binary_metrics, top_budget_metrics
from . import core, features


def paths(root):
    root = Path(root).resolve()
    return root, root / 'outputs' / core.VERSION


def check_files(base, entries):
    base = Path(base).resolve()
    for name, expected in entries.items():
        path = (base / name).resolve()
        if not path.is_relative_to(base) or sha(path) != expected:
            raise ValueError('Frozen artifact differs: ' + name)


def prepare(root):
    root, out = paths(root)
    if (out / 'plan.json').exists():
        raise FileExistsError('Preserve registered V3 protocol')
    _, previous, _, frozen = old.locked(root)
    # The old plan binds the cached features to the ORIGINAL label/source bytes.
    # Hashing today's labels alone would not establish that provenance.
    check_files(root, read(previous / 'plan.json')['source_sha256'])
    origin, _ = source.pinned(root)
    files = [f'outputs/{old_core.VERSION}/development/{name}.parquet' for name in
             ['synb2b_original', *[f'synb2b_{s}' for s in old_core.SOURCE_TRAIN],
              *[f'finrca_{s}' for s in old_core.FIN_TRAIN]]]
    files.append('outputs/synb2b_augmented_v3/train_targets.parquet')
    files += [f'outputs/{portable_core.VERSION}/worlds/finrca_{s}/evaluation_labels.csv' for s in old_core.FIN_TRAIN]
    files += [f'outputs/{old_core.VERSION}/freeze.json', f'outputs/{old_core.VERSION}/plan.json']
    schema = read(previous / 'plan.json')['features']
    own_code = ['joint_finance_v3/' + n + '.py' for n in ['__init__', 'core', 'features', 'worlds', 'pipeline']]
    code = sorted(set([*old_core.CODE, *own_code, 'research_metrics.py', 'finrca_benchmark/source.py']))
    write_once(out / 'plan.json', {
        'version': core.VERSION, 'views': features.groups(schema), 'methods': core.methods(),
        'parameters': core.PARAMETERS, 'training_seeds': core.TRAIN_SEEDS,
        'roles': {role: core.cohorts(role) for role in ['calibration', 'test']},
        'source_sha256': {name: sha(root / name) for name in files},
        'code_sha256': {name: sha(root / name) for name in code},
        'synb2b_generator_sha256': sha(root / 'data/synb2b/raw/generate_synb2b_fraud.py'),
        'finrca_download_sha256': sha(origin / 'download_manifest_routing_v2.json'),
        'training': 'Same366750 training rows and source/cohort-balanced weights for all24 fits. Fixed300 CatBoost trees vs150 HGB iterations; equal rows/information, NOT equal wall-clock or capacity. Smaller budget than previous V2, no direct cross-test comparison.',
        'primary': 'Mean full CatBoost versus full HGB AP difference across predeclared worlds and seeds. Also full vsbase CatBoost ablation. No test-based model/seed selection.',
        'calibration': 'Four new producer worlds; one cut per fit using original joint precision>=.90 policy in every calibration world, fallback macroF1. No previous calibration reused.',
        'acceptance': 'Positive equal-world mean AP delta against full HGB AND full CatBoost P/R>=.90 in every seed/world. Separate feature ablation effects always reported. No automatic production promotion.',
        'scope': 'Same two synthetic producers, both represented in training; retrospective given-primary-record FinRCA task. NOT unseen-company, unseen-generator, real-company, whole-ledger discovery, early warning or SOTA.',
        'stress': 'Inference-only all72 new context fields setNaN and context_observed0 for full fits; features already absent in FinRCA. Not raw-input corruption or retraining.',
        'blinding': 'V2 reports known. Fresh calibration before fits; all24 models/cuts frozen before six NEW tests generated; all normal/stress predictions locked before test labels parsed. Integrity hashing sees bytes; no OS-level blinding.',
        'versions': {n: importlib.metadata.version(n) for n in ['numpy', 'pandas', 'catboost', 'scikit-learn']},
        'promoted': False})
    print('Registered24 fits and fresh calibration/test roles', flush=True)


def registered(root):
    root, out = paths(root)
    plan = read(out / 'plan.json')
    check_files(root, plan['code_sha256'])
    check_files(root, plan['source_sha256'])
    return root, out, plan


def verify_world(root, folder, role):
    _, out = paths(root)
    record = read(folder / 'generation.json')
    if record['role'] != role or record['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('World plan/role differs')
    if role == 'test' and record['freeze_sha256'] != sha(out / 'freeze.json'):
        raise ValueError('Test world precedes model freeze')
    check_files(folder, record['files_sha256'])
    return record


def generate(root, role):
    root, out, _ = registered(root)
    for kind, seed in core.cohorts(role):
        folder = out / 'worlds' / f'{kind}_{seed}'
        if (folder / 'generation.json').exists():
            verify_world(root, folder, role)
            continue
        result = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'joint_finance_v3.worlds',
                                 kind, str(seed), role, '--root', str(root)],
                                cwd=root, capture_output=True, text=True, encoding='utf8')
        (out / f'generate_{kind}_{seed}.log').write_text(result.stdout + result.stderr, encoding='utf8')
        if result.returncode:
            raise RuntimeError('World generation failed; inspect ' + str(folder))
        print(result.stdout.strip(), flush=True)


def matrix(root, out, kind, seed, role, modules):
    folder = out / 'worlds' / f'{kind}_{seed}'
    verify_world(root, folder, role)
    final_folder = out / 'matrices' / f'{kind}_{seed}'
    target = final_folder / 'features.parquet'
    if final_folder.exists():
        metadata = read(final_folder / 'matrix.json')
        if sha(target) != metadata['sha256'] or metadata['generation_sha256'] != sha(folder / 'generation.json'):
            raise ValueError('Cached world matrix differs')
        return pd.read_parquet(target), folder
    if kind == 'synb2b':
        raw = pd.read_parquet(folder / 'operational.parquet')
        if list(raw) != ['transaction_id', *RAW_FIELDS]:
            raise ValueError('Operational source whitelist differs')
        x = extractor.synb2b(raw, modules)
    else:
        x, _ = extractor.finrca(folder / 'full', read(folder / 'routes.json'), f'finrca_ledger_{seed}', modules)
    features.groups(x.columns)
    x = x.astype('float32')
    pending = final_folder.with_name(final_folder.name + '.pending-' + uuid4().hex)
    pending.mkdir(parents=True, exist_ok=False)
    target = pending / 'features.parquet'
    x.to_parquet(target)
    write_once(pending / 'matrix.json', {'sha256': sha(target), 'generation_sha256': sha(folder / 'generation.json'),
                                          'rows': len(x), 'features': len(x.columns), 'labels_used': False})
    pending.rename(final_folder)
    print('Materialized', role, kind, seed, len(x), flush=True)
    return x, folder


def targets(folder, identities):
    identities = pd.Index(identities)
    if identities.has_duplicates or identities.isna().any():
        raise ValueError('Feature/prediction identities must be unique and nonmissing')
    labels = pd.read_csv(folder / 'evaluation_labels.csv', keep_default_na=False).set_index('case_id')
    if labels.index.has_duplicates or set(labels.index) != set(identities) or not labels.y.isin([0, 1]).all():
        raise ValueError('World label identities or classes differ')
    return labels.loc[identities]


def training_data(root):
    frames, labels, groups = [], [], []
    parent = root / 'outputs' / old_core.VERSION / 'development'
    source_labels = pd.read_parquet(root / 'outputs/synb2b_augmented_v3/train_targets.parquet')
    for network in ['original', *old_core.SOURCE_TRAIN]:
        name = f'synb2b_{network}'
        x = pd.read_parquet(parent / f'{name}.parquet').astype('float32')
        selected = source_labels.loc[source_labels.network.eq(str(network))].copy()
        selected.index = selected.index.map(lambda identity: identity.split(':', 1)[1])
        if set(selected.index) != set(x.index) or selected.index.has_duplicates:
            raise ValueError('Training labels and cached features differ')
        frames.append(x)
        labels.extend(selected.loc[x.index, 'fraud_injected'].to_numpy(int))
        groups.extend([name] * len(x))
    for seed in old_core.FIN_TRAIN:
        name = f'finrca_{seed}'
        x = pd.read_parquet(parent / f'{name}.parquet').astype('float32')
        folder = root / 'outputs' / portable_core.VERSION / 'worlds' / name
        labels.extend(targets(folder, x.index).y.to_numpy(int))
        frames.append(x)
        groups.extend([name] * len(x))
    x = pd.concat(frames, ignore_index=True)
    if len(x) != 366750:
        raise ValueError('Training budget differs')
    return x, np.asarray(labels, int), old.equal_source_weights(groups)


def train(root):
    root, out, plan = registered(root)
    if (out / 'freeze.json').exists() or any((out / 'worlds' / f'{k}_{s}').exists() for k, s in core.cohorts('test')):
        raise FileExistsError('No refit after freeze/test generation')
    origin, _ = source.pinned(root)
    modules = source.modules(origin)
    frames, y_cal, cal_groups = [], [], []
    for kind, seed in core.cohorts('calibration'):
        x_cal, folder = matrix(root, out, kind, seed, 'calibration', modules)
        frames.append(x_cal)
        y_cal.extend(targets(folder, x_cal.index).y.to_numpy(int))
        cal_groups.extend([f'{kind}_{seed}'] * len(x_cal))
    cal = pd.concat(frames, ignore_index=True)
    del frames
    x, y, weights = training_data(root)
    y_cal = np.asarray(y_cal, int)
    artifacts, models = {}, {}
    (out / 'fits').mkdir(exist_ok=True)
    for name, view, learner_name, seed in core.methods():
        record_path = out / 'fits' / (name + '.json')
        filename = 'fits/' + name + ('.cbm' if learner_name == 'catboost' else '.joblib')
        if record_path.exists():
            info = read(record_path)
            if info['plan_sha256'] != sha(out / 'plan.json') or sha(out / filename) != info['model_sha256']:
                raise ValueError('Resumed fit differs')
        else:
            model = (CatBoostClassifier(**core.PARAMETERS[learner_name], random_seed=seed) if learner_name == 'catboost'
                     else HistGradientBoostingClassifier(**core.PARAMETERS[learner_name], random_state=seed))
            print('Fitting', name, len(x), len(plan['views'][view]), flush=True)
            start = time.perf_counter()
            with threadpool_limits(limits=4):
                model.fit(x.loc[:, plan['views'][view]], y, sample_weight=weights)
                fit_seconds = time.perf_counter() - start
                start = time.perf_counter()
                scores = model.predict_proba(cal.loc[:, plan['views'][view]])[:, 1]
                prediction_seconds = time.perf_counter() - start
            cut, result = calibration_policy.operating_point(y_cal, scores, cal_groups)
            if learner_name == 'catboost':
                model.save_model(out / filename)
            else:
                joblib.dump(model, out / filename)
            info = {'view': view, 'learner': learner_name, 'training_seed': seed, 'filename': filename,
                    'model_sha256': sha(out / filename), 'threshold': cut,
                    'features': plan['views'][view], 'fit_seconds': fit_seconds,
                    'calibration_prediction_seconds': prediction_seconds,
                    'calibration': result, 'plan_sha256': sha(out / 'plan.json')}
            write_once(record_path, info)
            print('Frozen fit', name, round(fit_seconds, 2), 'seconds', flush=True)
            del model
        models[name] = info
        artifacts[filename] = info['model_sha256']
        artifacts[record_path.relative_to(out).as_posix()] = sha(record_path)
    for kind, seed in core.cohorts('calibration'):
        for path in [out / 'matrices' / f'{kind}_{seed}' / n for n in ['features.parquet', 'matrix.json']]:
            artifacts[path.relative_to(out).as_posix()] = sha(path)
        artifacts[f'worlds/{kind}_{seed}/generation.json'] = sha(out / 'worlds' / f'{kind}_{seed}' / 'generation.json')
    write_once(out / 'freeze.json', {'version': core.VERSION, 'plan_sha256': sha(out / 'plan.json'),
        'models': models, 'artifacts': artifacts, 'train_rows': len(x), 'calibration_rows': len(cal), 'fits': len(models)})
    print('ALL24 models/cuts frozen; new tests may now be generated', flush=True)


def frozen(root):
    root, out, plan = registered(root)
    record = read(out / 'freeze.json')
    expected = {name for name, *_ in core.methods()}
    if record['plan_sha256'] != sha(out / 'plan.json') or set(record['models']) != expected:
        raise ValueError('Incomplete or changed freeze')
    check_files(out, record['artifacts'])
    for name, view, learner, seed in core.methods():
        info = record['models'][name]
        if info['view'] != view or info['learner'] != learner or info['training_seed'] != seed or info['features'] != plan['views'][view]:
            raise ValueError('Model definition differs from registered method')
        if record['artifacts'].get(info['filename']) != info['model_sha256'] or not np.isfinite(info['threshold']):
            raise ValueError('Model checksum/threshold missing from freeze')
    for kind, seed in core.cohorts('calibration'):
        verify_world(root, out / 'worlds' / f'{kind}_{seed}', 'calibration')
    return root, out, plan, record


def load_model(out, info):
    if sha(out / info['filename']) != info['model_sha256']:
        raise ValueError('Model bytes differ before loading')
    if info['filename'].endswith('.cbm'):
        return CatBoostClassifier().load_model(out / info['filename'])
    return joblib.load(out / info['filename'])


def predict(root):
    root, out, plan, record = frozen(root)
    if (out / 'prediction_lock.json').exists():
        raise FileExistsError('Preserve locked test predictions')
    origin, _ = source.pinned(root)
    modules = source.modules(origin)
    models = {name: load_model(out, info) for name, info in record['models'].items()}
    artifacts, timings = {}, {}
    (out / 'predictions').mkdir(exist_ok=True)
    for kind, seed in core.cohorts('test'):
        cohort = f'{kind}_{seed}'
        x, _ = matrix(root, out, kind, seed, 'test', modules)
        final_folder = out / 'predictions' / cohort
        target = final_folder / 'scores.parquet'
        if final_folder.exists():
            complete = read(final_folder / 'prediction.json')
            if complete['freeze_sha256'] != sha(out / 'freeze.json') or complete['generation_sha256'] != sha(out / 'worlds' / cohort / 'generation.json') or sha(target) != complete['sha256']:
                raise ValueError('Resumed prediction differs')
            timings[cohort] = complete['seconds']
            for path in [target, final_folder / 'prediction.json',
                         out / 'matrices' / cohort / 'features.parquet', out / 'matrices' / cohort / 'matrix.json',
                         out / 'worlds' / cohort / 'generation.json']:
                artifacts[path.relative_to(out).as_posix()] = sha(path)
            continue
        start = time.perf_counter()
        values = pd.DataFrame(index=x.index)
        absent = features.without_context(x)
        with threadpool_limits(limits=4):
            for name, info in record['models'].items():
                values[name] = models[name].predict_proba(x.loc[:, info['features']])[:, 1]
                if info['view'] == 'full':
                    values['no_context__' + name] = models[name].predict_proba(absent.loc[:, info['features']])[:, 1]
        if not np.isfinite(values.to_numpy()).all():
            raise ValueError('Nonfinite test scores')
        pending = final_folder.with_name(final_folder.name + '.pending-' + uuid4().hex)
        pending.mkdir(parents=True, exist_ok=False)
        values.to_parquet(pending / 'scores.parquet')
        timings[cohort] = time.perf_counter() - start
        write_once(pending / 'prediction.json', {'sha256': sha(pending / 'scores.parquet'),
            'freeze_sha256': sha(out / 'freeze.json'), 'generation_sha256': sha(out / 'worlds' / cohort / 'generation.json'),
            'seconds': timings[cohort]})
        pending.rename(final_folder)
        for path in [target, final_folder / 'prediction.json', out / 'matrices' / cohort / 'features.parquet', out / 'matrices' / cohort / 'matrix.json',
                     out / 'worlds' / cohort / 'generation.json']:
            artifacts[path.relative_to(out).as_posix()] = sha(path)
        print('Predicted all30 normal/stress profiles WITHOUT labels', cohort, flush=True)
    write_once(out / 'prediction_lock.json', {'artifacts': artifacts, 'freeze_sha256': sha(out / 'freeze.json'),
        'plan_sha256': sha(out / 'plan.json'), 'prediction_seconds': timings, 'test_labels_parsed': False})


def locked(root):
    root, out, plan, record = frozen(root)
    lock = read(out / 'prediction_lock.json')
    if lock['freeze_sha256'] != sha(out / 'freeze.json') or lock['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('Prediction lock binding differs')
    check_files(out, lock['artifacts'])
    for kind, seed in core.cohorts('test'):
        verify_world(root, out / 'worlds' / f'{kind}_{seed}', 'test')
    return root, out, plan, record, lock


def evaluate(root):
    root, out, plan, record, lock = locked(root)
    cohorts = []
    for kind, seed in core.cohorts('test'):
        cohort = f'{kind}_{seed}'
        values = pd.read_parquet(out / 'predictions' / cohort / 'scores.parquet')
        matrix_index = pd.read_parquet(out / 'matrices' / cohort / 'features.parquet', columns=[]).index
        if values.index.has_duplicates or not values.index.equals(matrix_index):
            raise ValueError('Prediction identities differ from input matrix')
        labels = targets(out / 'worlds' / cohort, values.index)
        y, types = labels.y.to_numpy(int), labels.type.to_numpy(str)
        if set(y) != {0, 1}:
            raise ValueError('Registered synthetic test world requires both classes')
        results = {}
        for name in values:
            model_name = name.removeprefix('no_context__')
            cut = record['models'][model_name]['threshold']
            scores = values[name].to_numpy(float)
            result = binary_metrics(y, scores, cut)
            result['budgets'] = top_budget_metrics(y, scores)
            alarm = scores >= cut
            result['by_type'] = {t: {'records': int((types == t).sum()),
                'positives': int(y[types == t].sum()), 'tp': int((alarm & (types == t) & (y == 1)).sum()),
                'fp': int((alarm & (types == t) & (y == 0)).sum())} for t in np.unique(types)}
            results[name] = result
        cohorts.append({'cohort': cohort, 'kind': kind, 'seed': seed, 'records': len(y),
                        'positives': int(y.sum()), 'methods': results})
    summaries = []
    for kind in ['synb2b', 'finrca']:
        relevant = [c for c in cohorts if c['kind'] == kind]
        for view in core.VIEWS:
            for learner in core.LEARNERS:
                names = [f'{view}_{learner}_{s}' for s in core.TRAIN_SEEDS]
                rows = [c['methods'][n] for c in relevant for n in names]
                summary = {'kind': kind, 'view': view, 'learner': learner,
                    'training_seeds': len(names), 'unique_test_records': sum(c['records'] for c in relevant),
                    'model_world_evaluations': len(rows)}
                for metric in ['precision', 'recall', 'average_precision', 'false_alarms_per_10000_negatives']:
                    vals = [r[metric] for r in rows if r[metric] is not None]
                    summary[metric] = {'mean': float(np.mean(vals)), 'min': float(np.min(vals)), 'max': float(np.max(vals))}
                summaries.append(summary)
    deltas, ablations = [], []
    for c in cohorts:
        for seed in core.TRAIN_SEEDS:
            ap = lambda n: c['methods'][n]['average_precision']
            deltas.append(ap(f'full_catboost_{seed}') - ap(f'full_hgb_{seed}'))
            ablations.append(ap(f'full_catboost_{seed}') - ap(f'base_catboost_{seed}'))
    acceptance = all(c['methods'][f'full_catboost_{seed}']['precision'] is not None and
                     c['methods'][f'full_catboost_{seed}']['precision'] >= .9 and
                     c['methods'][f'full_catboost_{seed}']['recall'] >= .9
                     for c in cohorts for seed in core.TRAIN_SEEDS) and float(np.mean(deltas)) > 0
    report = {'version': core.VERSION, 'unique_test_records': sum(c['records'] for c in cohorts),
        'train_rows': record['train_rows'], 'calibration_rows': record['calibration_rows'], 'fits': record['fits'],
        'feature_counts': {k: len(v) for k, v in plan['views'].items()}, 'training_seeds': core.TRAIN_SEEDS,
        'summary': summaries, 'cohorts': cohorts, 'models': record['models'],
        'equal_world_seed_ap_delta_vs_hgb': float(np.mean(deltas)),
        'equal_world_seed_ap_delta_full_vs_base_catboost': float(np.mean(ablations)),
        'acceptance_met': acceptance, 'promoted': False, 'scope': plan['scope'],
        'limitations': [plan['training'], plan['scope'], plan['stress'], plan['blinding'],
            'Training seeds reuse the same test cases; unique counts are NOT multiplied by3.',
            'Three worlds per source are a narrow synthetic replication; no independent company/source validation.',
            'No full-ledger discovery, legal conclusion or causal RCA claim. No SOTA claim.'],
        'plan_sha256': sha(out / 'plan.json'), 'freeze_sha256': sha(out / 'freeze.json'),
        'prediction_lock_sha256': sha(out / 'prediction_lock.json')}
    write_once(out / 'report.json', report)
    artifacts = {**record['artifacts'], **lock['artifacts']}
    artifacts.update({n: sha(out / n) for n in ['plan.json', 'freeze.json', 'prediction_lock.json', 'report.json']})
    write_once(out / 'manifest.json', {'code_sha256': plan['code_sha256'], 'artifacts': artifacts})
    published = root / 'docs/benchmarks' / core.VERSION
    published.mkdir(parents=True, exist_ok=False)
    names = ['plan.json', 'freeze.json', 'prediction_lock.json', 'report.json', 'manifest.json']
    for name in names:
        (published / name).write_bytes((out / name).read_bytes())
    write_once(published / 'publication.json', {'version': core.VERSION,
        'metadata_sha256': {n: sha(published / n) for n in names}, 'promoted': False})
    print('Evaluated. Acceptance:', acceptance, 'AP delta vsHGB:', float(np.mean(deltas)), flush=True)


def verify(root):
    root, out, _ = registered(root)
    manifest = read(out / 'manifest.json')
    check_files(root, manifest['code_sha256'])
    check_files(out, manifest['artifacts'])
    locked(root)
    return read(out / 'report.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare', 'calibration-data', 'train', 'generate', 'predict', 'evaluate', 'verify'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    if args.phase == 'calibration-data':
        generate(args.root, 'calibration')
    elif args.phase == 'generate':
        generate(args.root, 'test')
    else:
        result = globals()[args.phase](args.root)
        if args.phase == 'verify':
            print('Verified', result['version'], result['unique_test_records'], 'unique test records')
