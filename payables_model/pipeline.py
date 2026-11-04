"""Register -> generate calibration -> nine fits/freeze -> new tests -> lock -> evaluate."""
import argparse
import importlib.metadata
from pathlib import Path
import subprocess
import sys
import time

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark import source
from joint_finance_v2 import core as old_core, pipeline as old, features as context_extractor
from portable_invoices import core as portable_core
from payables_pilot.core import catalog
from . import core, features, metrics

OWN_CODE = ['payables_model/' + name + '.py' for name in ['__init__', 'core', 'features', 'metrics', 'worlds', 'pipeline']]


def paths(root):
    root = Path(root).resolve()
    return root, root / 'outputs' / core.VERSION


def check_files(base, entries):
    base = Path(base).resolve()
    for name, expected in entries.items():
        path = (base / name).resolve()
        if not path.is_relative_to(base) or sha(path) != expected:
            raise ValueError('Registered file differs: ' + name)


def prepare(root):
    root, out = paths(root)
    if (out / 'plan.json').exists():
        raise FileExistsError('Preserve registered scope experiment')
    _, previous, previous_plan, previous_frozen = old.locked(root)
    check_files(root, previous_plan['source_sha256'])
    origin, _ = source.pinned(root)
    for kind, seed in core.cohorts('calibration') + core.cohorts('test'):
        if list((root / 'outputs').glob(f'*/worlds/{kind}_{seed}')):
            raise ValueError('Producer seed already used; register unused seeds before fitting')
    files = [f'outputs/{old_core.VERSION}/development/{name}.parquet' for name in
        ['synb2b_original', *[f'synb2b_{s}' for s in old_core.SOURCE_TRAIN], *[f'finrca_{s}' for s in old_core.FIN_TRAIN]]]
    files += ['outputs/synb2b_augmented_v3/train_targets.parquet', f'outputs/{old_core.VERSION}/plan.json', f'outputs/{old_core.VERSION}/freeze.json']
    files += [f'outputs/{portable_core.VERSION}/worlds/finrca_{s}/evaluation_labels.csv' for s in old_core.FIN_TRAIN]
    columns = [*previous_plan['features'], *features.LOCAL]
    code = sorted(set([*old_core.CODE, *OWN_CODE, 'payables_pilot/core.py']))
    write_once(out / 'plan.json', {'version': core.VERSION, 'candidate': core.CANDIDATE,
        'classes': core.CLASSES, 'scope_contract_sha256': catalog()['contract_sha256'],
        'fits': core.fits(), 'parameters': core.PARAMETERS, 'training_seeds': core.SEEDS,
        'features': columns, 'views': {'local': features.LOCAL, 'full': columns},
        'roles': {role: core.cohorts(role) for role in ['calibration', 'test']},
        'code_sha256': {name: sha(root / name) for name in code},
        'source_sha256': {name: sha(root / name) for name in files},
        'original_training_sources': previous_plan['source_sha256'],
        'synb2b_generator_sha256': sha(root / 'data/synb2b/raw/generate_synb2b_fraud.py'),
        'finrca_download_sha256': sha(origin / 'download_manifest_routing_v2.json'),
        'reference': {**previous_frozen['models']['joint_catboost'], 'folder': f'outputs/{old_core.VERSION}'},
        'training': 'All366750 original rows retained; six supervised classes including OUTSIDE distinct from NORMAL. Same rows/source-cohort balanced weights for nine fixed fits. Local16 versus full248; no IDs, class text, answers or evaluator metadata as features.',
        'calibration': 'Four fresh worlds. One cut per fit; maximize equal-world target recall subject to target precision>=.90 and>=5TP in EVERY world. If infeasible maximize macroF1. Normal and OUTSIDE target alarms both enter precision denominator. Ties higher precision/F1/cut as implemented in registered metrics.',
        'acceptance': 'Each context CatBoost seed/world target precision and recall>=.90; equal-world mean target AP delta versus same-input HGB>0. Context versus local ablation separately. All failures reported; no automatic production promotion.',
        'missing_evidence': 'Explicit adapter supports only invoice_repeat/account_matching on SynB2B. Unsupported raw winning class causes abstention, not NORMAL; coverage/all-positive recall reported. Target score is sum of supported target probabilities without renormalizing.',
        'scope': 'Same two synthetic producers represented in training. FinRCA primary route supplied; retrospective snapshot. No real-company, expert-validated, legal, whole-ledger or unseen-producer claim.',
        'system2': 'LLM interpretation and legislative justification are deferred. System1 handoff excludes evaluator labels, answers and causal metadata. No real-data/expert prerequisite to this bounded synthetic experiment.',
        'blinding': 'Old tests known. Fresh calibration before nine fits; all models/cuts frozen before new tests generated; all method probabilities locked before test label parsing. Hashing producer label bytes is integrity checking, not label parsing. Local process discipline, not OS-level blinding.',
        'budget': '180 CatBoost multiclass trees versus90 HGB iterations; equal rows/information for full models, not equal compute or capacity. Three seeds use identical test records, not triple sample size.',
        'versions': {name: importlib.metadata.version(name) for name in ['numpy', 'pandas', 'catboost', 'scikit-learn']}})
    print('Registered9 fits,6 classes,248 features; fresh calibration and tests', flush=True)


def registered(root):
    root, out = paths(root)
    plan = read(out / 'plan.json')
    check_files(root, plan['code_sha256'])
    check_files(root, plan['source_sha256'])
    return root, out, plan


def verify_world(root, folder, role):
    root, out, _ = registered(root)
    record = read(folder / 'generation.json')
    if record['role'] != role or record['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('World role or registration differs')
    if role == 'test' and record['freeze_sha256'] != sha(out / 'freeze.json'):
        raise ValueError('Test world predates model freeze')
    check_files(folder, record['files_sha256'])
    return record


def generate(root, role):
    root, out, _ = registered(root)
    for kind, seed in core.cohorts(role):
        folder = out / 'worlds' / f'{kind}_{seed}'
        if (folder / 'generation.json').exists():
            verify_world(root, folder, role)
            continue
        result = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'payables_model.worlds', kind, str(seed), role, '--root', str(root)],
                                cwd=root, capture_output=True, text=True, encoding='utf8')
        (out / f'generation_{kind}_{seed}.log').write_text(result.stdout + result.stderr, encoding='utf8')
        if result.returncode:
            raise RuntimeError('Generation failed; inspect retained log for ' + str(seed))
        print(result.stdout.strip(), flush=True)


def target_labels(folder, identities, kind):
    labels = pd.read_csv(folder / 'evaluation_labels.csv', keep_default_na=False).set_index('case_id')
    if labels.index.has_duplicates or set(labels.index) != set(identities) or not labels.y.isin([0, 1]).all():
        raise ValueError('Target/prediction identities differ')
    labels = labels.loc[identities]
    return metrics.labels(kind, zip(labels.y, labels.type)), labels


def world_frame(root, kind, seed, role, modules):
    root, out, plan = registered(root)
    folder = out / 'worlds' / f'{kind}_{seed}'
    verify_world(root, folder, role)
    destination = out / 'matrices' / f'{kind}_{seed}'
    path = destination / 'features.parquet'
    if (destination / 'matrix.json').exists():
        meta = read(destination / 'matrix.json')
        if meta['generation_sha256'] != sha(folder / 'generation.json') or sha(path) != meta['sha256']:
            raise ValueError('Cached matrix differs')
        return pd.read_parquet(path), folder
    if kind == 'synb2b':
        raw = pd.read_parquet(folder / 'operational.parquet')
        context = context_extractor.synb2b(raw, modules)
        local = features.syn_local(raw, context.index)
    else:
        routes = read(folder / 'routes.json')
        context, _ = context_extractor.finrca(folder / 'full', routes, f'finrca_ledger_{seed}', modules)
        local = features.fin_local(folder / 'full', routes, context.index)
    result = features.combine(context, local)
    if list(result) != plan['features']:
        raise ValueError('Feature order differs')
    destination.mkdir(parents=True, exist_ok=False)
    result.to_parquet(path)
    write_once(destination / 'matrix.json', {'sha256': sha(path), 'generation_sha256': sha(folder / 'generation.json'),
        'rows': len(result), 'features': len(result.columns), 'labels_parsed': False})
    print('Materialized', role, kind, seed, len(result), flush=True)
    return result, folder


def training_data(root):
    root, _, plan = registered(root)
    check_files(root, plan['original_training_sources'])
    old_targets = pd.read_parquet(root / 'outputs/synb2b_augmented_v3/train_targets.parquet')
    frames, targets, groups = [], [], []
    for network in ['original', *old_core.SOURCE_TRAIN]:
        name = f'synb2b_{network}'
        context = pd.read_parquet(root / f'outputs/{old_core.VERSION}/development/{name}.parquet')
        selected = old_targets.loc[old_targets.network.eq(str(network))].copy()
        selected.index = selected.index.map(lambda identity: identity.split(':', 1)[1])
        if set(selected.index) != set(context.index):
            raise ValueError('Cached training index differs')
        raw_path = root / ('data/synb2b/raw/synb2b_fraud.parquet' if network == 'original' else f'outputs/synb2b_augmented_v3/networks/{network}/source.parquet')
        raw = pd.read_parquet(raw_path)
        frames.append(features.combine(context, features.syn_local(raw, context.index)))
        selected = selected.loc[context.index]
        # The original Parquet cache stores the publisher's empty normal type as
        # NaN; normalize that representation without changing the binary label.
        targets.extend(metrics.labels('synb2b', zip(selected.fraud_injected, selected.fraud_topology.fillna(''))))
        groups.extend([name] * len(context))
    for seed in old_core.FIN_TRAIN:
        name = f'finrca_{seed}'
        context = pd.read_parquet(root / f'outputs/{old_core.VERSION}/development/{name}.parquet')
        folder = root / 'outputs' / portable_core.VERSION / 'worlds' / name
        frames.append(features.combine(context, features.fin_local(folder / 'full', read(folder / 'routes.json'), context.index)))
        targets.extend(target_labels(folder, context.index, 'finrca')[0])
        groups.extend([name] * len(context))
    x = pd.concat(frames, ignore_index=True)
    y = np.asarray(targets, int)
    if x.shape != (366750, 248) or set(y) != set(range(6)):
        raise ValueError('Training row/class budget differs')
    print('Training rows/classes', x.shape, np.bincount(y).tolist(), flush=True)
    return x, y, old.equal_source_weights(groups)


def probabilities(model, x):
    if list(model.classes_) != list(range(6)):
        raise ValueError('Frozen classifier class order differs')
    return np.asarray(model.predict_proba(x), float)


def train(root):
    root, out, plan = registered(root)
    if (out / 'freeze.json').exists():
        raise FileExistsError('No refit after freeze')
    origin, _ = source.pinned(root)
    modules = source.modules(origin)
    calibration = []
    for kind, seed in core.cohorts('calibration'):
        x, folder = world_frame(root, kind, seed, 'calibration', modules)
        y, _ = target_labels(folder, x.index, kind)
        calibration.append((kind, seed, x, y))
    x, y, weights = training_data(root)
    artifacts, fits = {}, {}
    with threadpool_limits(limits=4):
        for name, view, learner, seed in core.fits():
            metadata = out / 'fits' / (name + '.json')
            if metadata.exists():
                info = read(metadata)
                if info['plan_sha256'] != sha(out / 'plan.json') or sha(out / info['filename']) != info['model_sha256']:
                    raise ValueError('Completed fit differs')
            else:
                columns = plan['views'][view]
                parameters = {**core.PARAMETERS[learner], 'random_seed' if learner == 'catboost' else 'random_state': seed}
                model = CatBoostClassifier(**parameters) if learner == 'catboost' else HistGradientBoostingClassifier(**parameters)
                start = time.perf_counter()
                print('Fitting', name, len(columns), 'features', flush=True)
                model.fit(x[columns], y, sample_weight=weights)
                predictions = [(kind, world_seed, cy, probabilities(model, cx[columns])) for kind, world_seed, cx, cy in calibration]
                point = metrics.choose_threshold([(cy, p, np.repeat(kind, len(cy))) for kind, _, cy, p in predictions])
                filename = name + ('.cbm' if learner == 'catboost' else '.joblib')
                if (out / filename).exists():
                    raise FileExistsError('Preserve incomplete fit artifact')
                model.save_model(out / filename) if learner == 'catboost' else joblib.dump(model, out / filename)
                info = {'name': name, 'view': view, 'learner': learner, 'seed': seed, 'features': columns,
                    'filename': filename, 'model_sha256': sha(out / filename), 'plan_sha256': sha(out / 'plan.json'),
                    **point, 'seconds': time.perf_counter() - start,
                    'calibration': [{'kind': kind, 'seed': ws, 'metrics': metrics.summary(cy, p, np.repeat(kind, len(cy)), point['threshold'])}
                                    for kind, ws, cy, p in predictions]}
                write_once(metadata, info)
                print('Completed', name, 'seconds', round(info['seconds'], 1), 'calibration', point, flush=True)
                del model
            fits[name] = info
            artifacts[info['filename']] = info['model_sha256']
            artifacts[metadata.relative_to(out).as_posix()] = sha(metadata)
    artifacts.update({p.relative_to(out).as_posix(): sha(p) for p in (out / 'matrices').glob('*/*') if p.is_file()})
    write_once(out / 'freeze.json', {'version': core.VERSION, 'plan_sha256': sha(out / 'plan.json'), 'fits': fits, 'artifacts': artifacts,
        'training_rows': len(x), 'training_classes': np.bincount(y).tolist(), 'test_worlds_exist': False})
    print('Froze all9 classifiers and target thresholds before generating tests', flush=True)


def locked(root):
    root, out, plan = registered(root)
    frozen = read(out / 'freeze.json')
    if frozen['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('Model freeze plan differs')
    check_files(out, frozen['artifacts'])
    return root, out, plan, frozen


def load_model(out, info):
    if sha(out / info['filename']) != info['model_sha256']:
        raise ValueError('Classifier checksum differs')
    return CatBoostClassifier().load_model(out / info['filename']) if info['learner'] == 'catboost' else joblib.load(out / info['filename'])


def predict(root):
    root, out, plan, frozen = locked(root)
    if (out / 'prediction_lock.json').exists():
        raise FileExistsError('No repeated inference after test evaluation')
    origin, _ = source.pinned(root)
    modules = source.modules(origin)
    learners = {name: load_model(out, info) for name, info in frozen['fits'].items()}
    reference = CatBoostClassifier().load_model(root / plan['reference']['folder'] / plan['reference']['filename'])
    if sha(root / plan['reference']['folder'] / plan['reference']['filename']) != plan['reference']['model_sha256']:
        raise ValueError('Original reference differs')
    artifacts = {}
    with threadpool_limits(limits=4):
        for kind, seed in core.cohorts('test'):
            x, folder = world_frame(root, kind, seed, 'test', modules)
            result = pd.DataFrame(index=x.index)
            for name, info in frozen['fits'].items():
                values = probabilities(learners[name], x[info['features']])
                for i, label in enumerate(core.CLASSES):
                    result[name + '__' + label] = values[:, i]
            result['reference_score'] = reference.predict_proba(x[plan['features'][:232]])[:, 1]
            target = folder / 'predictions.parquet'
            if target.exists():
                raise FileExistsError('Preserve test predictions')
            result.to_parquet(target)
            artifacts[target.relative_to(out).as_posix()] = sha(target)
            matrix = out / 'matrices' / f'{kind}_{seed}' / 'features.parquet'
            artifacts[matrix.relative_to(out).as_posix()] = sha(matrix)
            artifacts[(folder / 'generation.json').relative_to(out).as_posix()] = sha(folder / 'generation.json')
            print('Predicted9 classifiers plus frozen reference WITHOUT parsing test labels', kind, seed, flush=True)
    write_once(out / 'prediction_lock.json', {'freeze_sha256': sha(out / 'freeze.json'), 'labels_parsed': False, 'artifacts': artifacts})
    print('All test probabilities locked; evaluator may now open test labels', flush=True)


def evaluate(root):
    root, out, plan, frozen = locked(root)
    lock = read(out / 'prediction_lock.json')
    if lock['freeze_sha256'] != sha(out / 'freeze.json'):
        raise ValueError('Prediction freeze differs')
    check_files(out, lock['artifacts'])
    worlds = []
    for kind, seed in core.cohorts('test'):
        folder = out / 'worlds' / f'{kind}_{seed}'
        verify_world(root, folder, 'test')
        p = pd.read_parquet(folder / 'predictions.parquet')
        y, _ = target_labels(folder, p.index, kind)
        methods = {}
        for name, info in frozen['fits'].items():
            values = p[[name + '__' + c for c in core.CLASSES]].to_numpy(float)
            methods[name] = metrics.summary(y, values, np.repeat(kind, len(y)), info['threshold'], p.index)
        ref_alarm = p.reference_score.to_numpy() >= plan['reference']['threshold']
        target = (y >= 1) & (y <= 4)
        tp = int((target & ref_alarm).sum())
        reference = {'target_precision': tp / max(1, int(ref_alarm.sum())), 'target_recall': tp / max(1, int(target.sum())),
            'target_tp': tp, 'normal_false_alarms': int(((y == 0) & ref_alarm).sum()),
            'outside_target_alarms': int(((y == 5) & ref_alarm).sum()), 'typed_prediction_available': False}
        worlds.append({'kind': kind, 'seed': seed, 'records': len(y), 'methods': methods, 'reference': reference})
    profiles = {}
    for profile, _, _ in core.PROFILES:
        profiles[profile] = {}
        for kind in ['synb2b', 'finrca']:
            values = [w['methods'][f'{profile}_{s}'] for w in worlds if w['kind'] == kind for s in core.SEEDS]
            fields = ['target_precision', 'target_recall', 'average_precision', 'typed_macro_f1', 'decision_coverage', 'normal_false_alarms', 'outside_target_alarms']
            mean = {field: float(np.mean([v[field] for v in values])) if all(v[field] is not None for v in values) else None for field in fields}
            mean['families'] = [{**{'id': family}, **{field: float(np.mean([v['families'][i][field] for v in values]))
                if all(v['families'][i][field] is not None for v in values) else None for field in ['typed_precision', 'typed_recall']}}
                for i, family in enumerate(core.TARGETS)]
            mean['capacities'] = [{'share': share, 'target_recall': float(np.mean([v['capacities'][i]['target_recall'] for v in values]))}
                for i, share in enumerate([.01, .05])]
            profiles[profile][kind] = mean
    differences = [w['methods'][f'{core.CANDIDATE}_{s}']['average_precision'] - w['methods'][f'context_hgb_{s}']['average_precision'] for w in worlds for s in core.SEEDS]
    gate = all(w['methods'][f'{core.CANDIDATE}_{s}']['target_precision'] is not None and w['methods'][f'{core.CANDIDATE}_{s}']['target_precision'] >= .9
        and w['methods'][f'{core.CANDIDATE}_{s}']['target_recall'] >= .9 for w in worlds for s in core.SEEDS)
    report = {'version': core.VERSION, 'classes': core.CLASSES, 'candidate': core.CANDIDATE, 'display_seed': 11,
        'profiles': profiles, 'worlds': worlds, 'unique_test_records': sum(w['records'] for w in worlds),
        'training_rows': frozen['training_rows'], 'fit_count': len(frozen['fits']),
        'ap_delta_vs_hgb': float(np.mean(differences)), 'target_gate_met': gate, 'acceptance_met': gate and float(np.mean(differences)) > 0,
        'synthetic': True, 'real_data_or_expert_required_for_this_experiment': False,
        'real_company_validated': False, 'legal_validation': False, 'system2_used': False, 'promoted': False,
        'model_predicts_family': True, 'scope': plan['scope'], 'blinding': plan['blinding'], 'budget': plan['budget'],
        'plan_sha256': sha(out / 'plan.json'), 'freeze_sha256': sha(out / 'freeze.json'), 'prediction_lock_sha256': sha(out / 'prediction_lock.json')}
    write_once(out / 'report.json', report)
    destination = root / 'docs/benchmarks' / core.VERSION
    for name in ['plan.json', 'freeze.json', 'prediction_lock.json', 'report.json']:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise FileExistsError('Preserve published scope experiment')
        target.write_bytes((out / name).read_bytes())
    write_once(destination / 'publication.json', {'version': core.VERSION, 'report_sha256': sha(destination / 'report.json'),
        'metadata_sha256': {name: sha(destination / name) for name in ['plan.json', 'freeze.json', 'prediction_lock.json', 'report.json']},
        'code_sha256': plan['code_sha256'], 'local_artifacts': {**lock['artifacts'], **frozen['artifacts']},
        'raw_data_redistributed': False, 'promoted': False})
    print('Published', core.VERSION, 'candidate_gate', gate, 'AP delta vs HGB', report['ap_delta_vs_hgb'], flush=True)
    return report


def verify(root):
    root = Path(root).resolve()
    folder = root / 'docs/benchmarks' / core.VERSION
    publication = read(folder / 'publication.json')
    if publication['version'] != core.VERSION:
        raise ValueError('Report version differs')
    check_files(folder, publication['metadata_sha256'])
    check_files(root, publication['code_sha256'])
    report = read(folder / 'report.json')
    if report['version'] != core.VERSION or report['classes'] != core.CLASSES or not report['model_predicts_family'] or not report['synthetic'] or report['system2_used']:
        raise ValueError('Report contract differs')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare', 'calibration', 'train', 'test', 'predict', 'evaluate', 'verify'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    if args.phase in ['calibration', 'test']:
        generate(args.root, 'calibration' if args.phase == 'calibration' else 'test')
    else:
        result = globals()[args.phase](args.root)
        if result: print(result['version'], flush=True)
