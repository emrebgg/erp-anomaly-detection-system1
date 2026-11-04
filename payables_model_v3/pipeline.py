"""Six new fits; paired feature ablation against verified unchanged V2 models."""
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
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark import source
from joint_finance_v2 import core as training_core, features as extractor
from payables_model import core as v1_core, pipeline as v1, features as local
from payables_model_v2 import core as v2_core, pipeline as v2
from payables_model_v2.preprocessing import EmptyColumnFiller
from . import core, features, metrics

CLASSES = v1_core.CLASSES
OWN_CODE = ['payables_model_v3/' + n + '.py' for n in ['__init__', 'core', 'features', 'metrics', 'worlds', 'pipeline']]


def paths(root):
    root = Path(root).resolve()
    return root, root / 'outputs' / core.VERSION


def control(root, profile, seed, kind='synb2b'):
    if profile == 'v1_hgb_fixed':
        info = read(root / 'outputs/payables_model_v1/freeze.json')['fits'][f'context_hgb_{seed}'].copy()
        folder = root / 'outputs/payables_model_v1'
    else:
        learner = 'hgb' if profile.endswith('hgb') else 'catboost'
        name = v2_core.fit_name('specialist_' + learner, seed, kind)
        info = read(root / 'outputs/payables_model_v2/freeze.json')['fits'][name].copy()
        folder = root / 'outputs/payables_model_v2'
        if profile in ['v2_catboost_fixed', 'retained_v2']:
            info['threshold'] = info['operating_points'][kind]['threshold']
    info['path'] = (folder / info['filename']).relative_to(root).as_posix()
    return info


def load(root, info):
    path = Path(root) / info['path']
    if sha(path) != info['model_sha256']:
        raise ValueError('Model differs from registered bytes')
    return CatBoostClassifier().load_model(path) if info['learner'] == 'catboost' else joblib.load(path)


def prepare(root):
    root, out = paths(root)
    if (out / 'plan.json').exists():
        raise FileExistsError('Preserve V3 registration')
    v2.verify(root)
    _, previous, old_plan = v2.registered(root)
    v2.locked(root)
    for kind, seed in core.cohorts('calibration') + core.cohorts('test'):
        if list((root / 'outputs').glob(f'*/worlds/{kind}_{seed}')):
            raise ValueError('V3 needs unused role seeds')
    inputs = {**old_plan['source_sha256']}
    for p in [previous / 'plan.json', previous / 'freeze.json', previous / 'report.json']:
        inputs[p.relative_to(root).as_posix()] = sha(p)
    for seed in v2_core.SOURCE_CAL:
        for p in [previous / 'worlds' / f'synb2b_{seed}' / n for n in ['generation.json', 'operational.parquet', 'evaluation_labels.csv']]:
            inputs[p.relative_to(root).as_posix()] = sha(p)
        p = previous / 'matrices' / f'synb2b_{seed}' / 'features.parquet'
        inputs[p.relative_to(root).as_posix()] = sha(p)
    reused = {}
    for seed in core.SEEDS:
        for name, kind in [('base_catboost', 'synb2b'), ('base_hgb', 'synb2b'), ('v1_hgb_fixed', 'synb2b'), ('retained_v2', 'finrca')]:
            info = control(root, name, seed, kind)
            inputs[info['path']] = info['model_sha256']
            reused[f'{name}_{seed}'] = info
    write_once(out / 'plan.json', {
        'version': core.VERSION, 'classes': CLASSES, 'profiles': core.PROFILES,
        'parameters': core.PARAMETERS, 'new_fits': list(core.fits()), 'reused': reused,
        'base_features': old_plan['features'], 'new_features': features.COLUMNS,
        'features': [*old_plan['features'], *features.COLUMNS],
        'code_sha256': {**old_plan['code_sha256'], **{n: sha(root / n) for n in OWN_CODE}},
        'source_sha256': inputs, 'synb2b_generator_sha256': old_plan['synb2b_generator_sha256'],
        'finrca_download_sha256': old_plan['finrca_download_sha256'],
        'roles': {r: core.cohorts(r) for r in ['calibration', 'test']},
        'development_seeds': v2_core.SOURCE_CAL,
        'training': 'Identical360000 SynB2B rows, order, normalized cohort weights and seeds as V2 source specialists. Six new fits: one16-feature block x two learners x three seeds. Reuse matching V2 base models without refit. FinRCA selected V2 CatBoost unchanged, including threshold; no new financial fit or features.',
        'features_rule': 'Strict timestamp < current;90-day history,last21 distinct times;7-day same-bank/terms candidates. Numeric features only. No labels, answers, future rows, identifier spelling/order, or generator mutations. Event-time recomputation, not arrival-time online validation. One block-level ablation, no attribution to individual columns.',
        'selection': 'After all six fits, select one of four SynB2B profiles by mean invoice_repeat AP across three KNOWN V2 calibration worlds and three training seeds; tie targetAP then fixed profile order (bases first). V1 HGB fixed strong reference is not a tuning candidate. No refit.',
        'calibration': 'Generate three fresh SynB2B worlds only after selection. Same .92 target precision and>=10TP in EVERY world; maximize mean target recall, otherwise predeclared macroF1 fallback, as unchanged V2 metrics. Calibrate base and added-block arms equally. Also display original V2 and V1 HGB with their original fixed thresholds. Not probability calibration.',
        'budget': 'CatBoost600 depth6 trees or HGB200 iterations, same parameters within each paired feature ablation. Six NEW source fits and12 unique reused models (six SynB2B base,three FinRCA,three V1 shared HGB). Different learners and old shared HGB have different capacity/training information; no equal-compute claim.',
        'acceptance': 'All required: selected is added-block arm; source mean target P/R>=.90; SynB2B typed repeat R>=.80; selected vs matching base repeatAP paired95% lower>0 and targetAP delta>=0; selected typed repeatR vs fixed strong V1 HGB paired95% lower>0. Separate evidence criterion is positive paired repeatAP lower bound for each learner. All arms and failures published; no production promotion.',
        'uncertainty': 'Three training seeds averaged within each world before paired10000-draw world bootstrap. Five fresh test worlds per source; intervals conditional on fixed synthetic producers, not independent companies. Unique511250 test records, not three times that.',
        'blinding': 'Known V1/V2 tests remain known. Model/profile/every cut frozen before fresh tests generated; all methods predictions locked before label parsing. Local process discipline, not external/OS blinding.',
        'error_analysis': 'Display seed11 only: fixed same-context candidate age bins unknown,0-1,1-3,3-7 days. Positive typed recall and negative false alarms, no post-test tuning. Normal alarms per1000 and1%/5% full-universe review capacity.',
        'limits': 'Synthetic same producers; FinRCA supplied primary routes and retrospective snapshot. No real/expert/legal/whole-ERP/unseen-producer validation. Syn history is strictly past-only but full FinRCA adapter retains its existing retrospective information setting. System2 deferred; no mobile work.',
        'versions': {n: importlib.metadata.version(n) for n in ['numpy', 'pandas', 'catboost', 'scikit-learn']},
    })
    print('Registered V3: six new fits, paired feature block, fresh roles closed', flush=True)


def registered(root):
    root, out = paths(root)
    plan = read(out / 'plan.json')
    v1.check_files(root, plan['code_sha256'])
    v1.check_files(root, plan['source_sha256'])
    return root, out, plan


def augment(base, raw):
    extra = features.build(raw)
    if set(extra.index) != set(base.index):
        raise ValueError('Sequence and base identities differ')
    return base.join(extra.loc[base.index])


def training(root):
    root, out, _ = registered(root)
    destination = out / 'training.parquet'
    metadata = out / 'training.json'
    if metadata.exists():
        record = read(metadata)
        if sha(destination) != record['sha256']:
            raise ValueError('Training cache differs')
        frame = pd.read_parquet(destination)
        return frame.drop(columns=['_target', '_weight']), frame._target.to_numpy(int), frame._weight.to_numpy(float)
    x, y, weights = v1.training_data(root)
    extras = []
    for network in ['original', *training_core.SOURCE_TRAIN]:
        base = pd.read_parquet(root / f'outputs/joint_finance_v2/development/synb2b_{network}.parquet')
        path = root / ('data/synb2b/raw/synb2b_fraud.parquet' if network == 'original' else f'outputs/synb2b_augmented_v3/networks/{network}/source.parquet')
        extras.append(features.build(pd.read_parquet(path)).loc[base.index])
    x = pd.concat([x.iloc[:360000].reset_index(drop=True), pd.concat(extras, ignore_index=True)], axis=1)
    y, weights = y[:360000], weights[:360000]
    weights = weights / weights.mean()
    if x.shape != (360000, 264) or set(y) != {0, 1, 4, 5}:
        raise ValueError('SynB2B paired training budget differs')
    x.assign(_target=y, _weight=weights).to_parquet(destination)
    write_once(metadata, {'sha256': sha(destination), 'rows': len(x), 'columns': list(x), 'plan_sha256': sha(out / 'plan.json')})
    return x, y, weights


def development(root):
    values = []
    for seed in v2_core.SOURCE_CAL:
        folder = Path(root) / 'outputs/payables_model_v2/worlds' / f'synb2b_{seed}'
        base = pd.read_parquet(Path(root) / 'outputs/payables_model_v2/matrices' / f'synb2b_{seed}' / 'features.parquet')
        x = augment(base, pd.read_parquet(folder / 'operational.parquet'))
        y, _ = v1.target_labels(folder, x.index, 'synb2b')
        values.append((seed, x, y))
    return values


def train(root, worker_seed=None):
    root, out, plan = registered(root)
    if (out / 'selection.json').exists() or (out / 'freeze.json').exists():
        raise FileExistsError('No fit after selection')
    if not (out / 'training.json').exists():
        raise ValueError('Materialize one shared training cache before workers')
    x, y, weights = training(root)
    dev = development(root)
    with threadpool_limits(limits=4):
        for name, learner, seed in core.fits():
            if worker_seed is not None and seed != worker_seed:
                continue
            metadata = out / 'fits' / (name + '.json')
            if metadata.exists():
                info = read(metadata)
                if info['plan_sha256'] != sha(out / 'plan.json'):
                    raise ValueError('Completed fit registration differs')
                load(root, info)
                continue
            params = {**core.PARAMETERS[learner], 'random_seed' if learner == 'catboost' else 'random_state': seed}
            model = CatBoostClassifier(**params) if learner == 'catboost' else Pipeline([
                ('empty_columns', EmptyColumnFiller()), ('classifier', HistGradientBoostingClassifier(**params))])
            print('Fitting', name, flush=True)
            started = time.perf_counter()
            model.fit(x, y, **{'sample_weight' if learner == 'catboost' else 'classifier__sample_weight': weights})
            path = out / (name + ('.cbm' if learner == 'catboost' else '.joblib'))
            if path.exists():
                raise FileExistsError('Preserve partial model')
            model.save_model(path) if learner == 'catboost' else joblib.dump(model, path)
            scores = []
            for world_seed, cx, cy in dev:
                p = v2.probabilities(model, cx)
                m = metrics.summary(cy, p, 'synb2b', .5)
                scores.append({'seed': world_seed, 'repeat_ap': m['families'][0]['average_precision'], 'target_ap': m['average_precision']})
            write_once(metadata, {'name': name, 'learner': learner, 'seed': seed, 'parameters': params,
                'features': list(x), 'classes': list(map(int, model.classes_)), 'training_rows': len(x),
                'path': path.relative_to(root).as_posix(), 'model_sha256': sha(path), 'plan_sha256': sha(out / 'plan.json'),
                'reference_medians': [float(v) if np.isfinite(v) else None for v in x.median()],
                'development': scores, 'seconds': time.perf_counter() - started})
            print('Completed', name, scores, flush=True)


def select(root):
    root, out, plan = registered(root)
    if (out / 'selection.json').exists():
        raise FileExistsError('Preserve selection')
    for name, _, _ in core.fits():
        info = read(out / 'fits' / (name + '.json'))
        if info['plan_sha256'] != sha(out / 'plan.json'):
            raise ValueError('Incomplete fixed search')
        load(root, info)
    dev, candidates = development(root), []
    with threadpool_limits(limits=4):
        for profile in core.PROFILES:
            scores = []
            for seed in core.SEEDS:
                info = control(root, profile, seed) if profile.startswith('base_') else read(out / 'fits' / f'{profile}_{seed}.json')
                model = load(root, info)
                for world_seed, x, y in dev:
                    m = metrics.summary(y, v2.probabilities(model, x[info['features']]), 'synb2b', .5)
                    scores.append({'seed': seed, 'world': world_seed, 'repeat_ap': m['families'][0]['average_precision'], 'target_ap': m['average_precision']})
            candidates.append({'profile': profile, 'repeat_ap': float(np.mean([v['repeat_ap'] for v in scores])),
                               'target_ap': float(np.mean([v['target_ap'] for v in scores])), 'scores': scores})
    winner = max(candidates, key=lambda v: (v['repeat_ap'], v['target_ap'], -core.PROFILES.index(v['profile'])))
    write_once(out / 'selection.json', {'selected_profile': winner['profile'], 'candidates': candidates, 'plan_sha256': sha(out / 'plan.json')})
    print('Selected on known development only', winner['profile'], flush=True)


def verify_world(root, folder, role):
    _, out, _ = registered(root)
    record = read(folder / 'generation.json')
    if record['role'] != role or record['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('World registration differs')
    if role == 'test' and record['freeze_sha256'] != sha(out / 'freeze.json'):
        raise ValueError('Test must follow freeze')
    v1.check_files(folder, record['files_sha256'])


def generate(root, role):
    root, out, _ = registered(root)
    for kind, seed in core.cohorts(role):
        folder = out / 'worlds' / f'{kind}_{seed}'
        if folder.exists():
            verify_world(root, folder, role)
            continue
        p = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'payables_model_v3.worlds', kind, str(seed), role, '--root', str(root)],
                           cwd=root, capture_output=True, text=True, encoding='utf8')
        (out / f'generation_{kind}_{seed}.log').write_text(p.stdout + p.stderr, encoding='utf8')
        if p.returncode:
            raise RuntimeError('Producer failed; retained log')
        print(p.stdout.strip(), flush=True)


def world_frame(root, kind, seed, role, modules):
    root, out, plan = registered(root)
    if (kind, seed) not in core.cohorts(role):
        raise ValueError('Unregistered materialization')
    folder = out / 'worlds' / f'{kind}_{seed}'
    verify_world(root, folder, role)
    destination = out / 'matrices' / f'{kind}_{seed}'
    path = destination / 'features.parquet'
    if (destination / 'matrix.json').exists():
        meta = read(destination / 'matrix.json')
        if sha(path) != meta['sha256'] or sha(folder / 'generation.json') != meta['generation_sha256']:
            raise ValueError('Materialized inputs differ')
        return pd.read_parquet(path), folder
    if kind == 'synb2b':
        raw = pd.read_parquet(folder / 'operational.parquet')
        base = local.combine(extractor.synb2b(raw, modules), local.syn_local(raw, raw.transaction_id.astype(str)))
        x = augment(base, raw)
    else:
        routes = read(folder / 'routes.json')
        context, _ = extractor.finrca(folder / 'full', routes, f'finrca_ledger_{seed}', modules)
        x = local.combine(context, local.fin_local(folder / 'full', routes, context.index))
    if list(x) != plan['features' if kind == 'synb2b' else 'base_features']:
        raise ValueError('V3 matrix schema differs')
    destination.mkdir(parents=True, exist_ok=False)
    x.to_parquet(path)
    write_once(destination / 'matrix.json', {'sha256': sha(path), 'generation_sha256': sha(folder / 'generation.json'), 'labels_parsed': False, 'rows': len(x)})
    print('Materialized', role, kind, seed, flush=True)
    return x, folder


def calibrate(root):
    root, out, plan = registered(root)
    if (out / 'freeze.json').exists():
        raise FileExistsError('No recalibration')
    selection = read(out / 'selection.json')
    if selection['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('Selection registration differs')
    origin, _ = source.pinned(root)
    modules = source.modules(origin)
    worlds = []
    for kind, seed in core.cohorts('calibration'):
        x, folder = world_frame(root, kind, seed, 'calibration', modules)
        y, _ = v1.target_labels(folder, x.index, kind)
        worlds.append((x, y))
    fits, artifacts = {}, {}
    with threadpool_limits(limits=4):
        for profile in [*core.PROFILES, 'v1_hgb_fixed', 'v2_catboost_fixed', 'retained_v2']:
            for seed in core.SEEDS:
                info = read(out / 'fits' / f'{profile}_{seed}.json') if profile.startswith('rhythm_') else control(root, profile, seed, 'finrca' if profile == 'retained_v2' else 'synb2b')
                if profile in core.PROFILES:
                    model = load(root, info)
                    info['operating_point'] = metrics.threshold([(y, v2.probabilities(model, x[info['features']]), np.repeat('synb2b', len(y))) for x, y in worlds])
                    info['threshold'] = info['operating_point']['threshold']
                fits[f'{profile}_{seed}'] = info
                artifacts[info['path']] = info['model_sha256']
                print('Frozen threshold', profile, seed, info['threshold'], flush=True)
    artifacts[(out / 'selection.json').relative_to(root).as_posix()] = sha(out / 'selection.json')
    for path in [out / 'training.json', out / 'training.parquet', *sorted((out / 'fits').glob('*.json'))]:
        artifacts[path.relative_to(root).as_posix()] = sha(path)
    write_once(out / 'freeze.json', {'version': core.VERSION, 'plan_sha256': sha(out / 'plan.json'),
        'selected_profile': selection['selected_profile'], 'fits': fits, 'artifacts': artifacts, 'test_worlds_exist': False})
    print('All models, selection and thresholds frozen before tests', flush=True)


def locked(root):
    root, out, plan = registered(root)
    frozen = read(out / 'freeze.json')
    if frozen['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('Frozen plan differs')
    v1.check_files(root, frozen['artifacts'])
    return root, out, plan, frozen


def predict(root):
    root, out, _, frozen = locked(root)
    if (out / 'prediction_lock.json').exists():
        raise FileExistsError('No repeated final prediction')
    origin, _ = source.pinned(root)
    modules = source.modules(origin)
    models = {name: load(root, info) for name, info in frozen['fits'].items()}
    artifacts = {}
    with threadpool_limits(limits=4):
        for kind, seed in core.cohorts('test'):
            x, folder = world_frame(root, kind, seed, 'test', modules)
            result = pd.DataFrame(index=x.index)
            for name, info in frozen['fits'].items():
                if name.startswith('retained_v2') != (kind == 'finrca'):
                    continue
                p = v2.probabilities(models[name], x[info['features']])
                result = pd.concat([result, pd.DataFrame(p, index=x.index, columns=[name + '__' + c for c in CLASSES])], axis=1)
            path = folder / 'predictions.parquet'
            if path.exists():
                raise FileExistsError('Preserve partial predictions')
            result.to_parquet(path)
            for p in [path, out / 'matrices' / f'{kind}_{seed}' / 'features.parquet', folder / 'generation.json']:
                artifacts[p.relative_to(out).as_posix()] = sha(p)
            print('Locked predictions without label parsing', kind, seed, flush=True)
    write_once(out / 'prediction_lock.json', {'freeze_sha256': sha(out / 'freeze.json'), 'artifacts': artifacts})


def field(metric, name):
    return metric['families'][0]['typed_recall' if name == 'repeat_recall' else 'average_precision'] if name.startswith('repeat_') else metric[name]


def evaluate(root):
    root, out, _, frozen = locked(root)
    lock = read(out / 'prediction_lock.json')
    if lock['freeze_sha256'] != sha(out / 'freeze.json'):
        raise ValueError('Prediction lock differs')
    v1.check_files(out, lock['artifacts'])
    worlds = []
    for kind, seed in core.cohorts('test'):
        folder = out / 'worlds' / f'{kind}_{seed}'
        verify_world(root, folder, 'test')
        p = pd.read_parquet(folder / 'predictions.parquet')
        y, _ = v1.target_labels(folder, p.index, kind)
        methods = {}
        for name, info in frozen['fits'].items():
            if name.startswith('retained_v2') != (kind == 'finrca'):
                continue
            methods[name] = metrics.summary(y, p[[name + '__' + c for c in CLASSES]].to_numpy(float), kind, info['threshold'], p.index)
        worlds.append({'kind': kind, 'seed': seed, 'records': len(y), 'methods': methods})
    names = [*core.PROFILES, 'v1_hgb_fixed', 'v2_catboost_fixed']
    profiles = {name: metrics.mean([w['methods'][f'{name}_{s}'] for w in worlds if w['kind'] == 'synb2b' for s in core.SEEDS]) for name in names}
    profiles['retained_v2'] = metrics.mean([w['methods'][f'retained_v2_{s}'] for w in worlds if w['kind'] == 'finrca' for s in core.SEEDS])
    selected = frozen['selected_profile']
    def deltas(a, b):
        return {f: metrics.interval([float(np.mean([field(w['methods'][f'{a}_{s}'], f) - field(w['methods'][f'{b}_{s}'], f) for s in core.SEEDS]))
                                     for w in worlds if w['kind'] == 'synb2b']) for f in ['target_precision', 'target_recall', 'average_precision', 'repeat_ap', 'repeat_recall']}
    ablations = {learner: deltas('rhythm_' + learner, 'base_' + learner) for learner in ['catboost', 'hgb']}
    strong = deltas(selected, 'v1_hgb_fixed')
    previous = deltas(selected, 'v2_catboost_fixed')
    syn, fin = profiles[selected], profiles['retained_v2']
    added = selected.startswith('rhythm_')
    positive_block = added and ablations[selected.removeprefix('rhythm_')]['repeat_ap']['low'] > 0
    acceptance = bool(added and positive_block and all(m['target_precision'] is not None and m['target_precision'] >= .90 and m['target_recall'] >= .90 for m in [syn, fin])
                      and syn['families'][0]['typed_recall'] >= .80 and ablations[selected.removeprefix('rhythm_')]['average_precision']['mean'] >= 0 and strong['repeat_recall']['low'] > 0)
    report = {'version': core.VERSION, 'selected_profile': selected, 'profiles': profiles, 'worlds': worlds,
        'selection': read(out / 'selection.json'), 'feature_ablations': ablations, 'paired_vs_strong_v1_hgb': strong, 'paired_vs_fixed_v2': previous,
        'acceptance_met': acceptance, 'feature_block_supported': {k: v['repeat_ap']['low'] > 0 for k, v in ablations.items()},
        'new_fit_count': 6, 'unique_reused_models': 12, 'syn_training_rows': 360000,
        'unique_test_records': sum(w['records'] for w in worlds), 'calibration_records': 300000,
        'display_seed': 11, 'synthetic': True, 'model_predicts_family': True, 'promoted': False,
        'system2_used': False, 'mobile_work': False, 'legal_validation': False, 'real_company_validated': False,
        'plan_sha256': sha(out / 'plan.json'), 'freeze_sha256': sha(out / 'freeze.json'), 'prediction_lock_sha256': sha(out / 'prediction_lock.json')}
    write_once(out / 'report.json', report)
    destination = root / 'docs/benchmarks' / core.VERSION
    for name in ['plan.json', 'selection.json', 'freeze.json', 'prediction_lock.json', 'report.json']:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise FileExistsError('Preserve V3 publication')
        target.write_bytes((out / name).read_bytes())
    write_once(destination / 'publication.json', {'version': core.VERSION,
        'metadata_sha256': {n: sha(destination / n) for n in ['plan.json', 'selection.json', 'freeze.json', 'prediction_lock.json', 'report.json']},
        'code_sha256': read(out / 'plan.json')['code_sha256'], 'model_artifacts_root': frozen['artifacts'],
        'local_artifacts': lock['artifacts'], 'raw_data_redistributed': False})
    print('Published V3', selected, 'acceptance', acceptance, flush=True)
    return report


def verify(root):
    root = Path(root).resolve()
    folder = root / 'docs/benchmarks' / core.VERSION
    pub = read(folder / 'publication.json')
    v1.check_files(folder, pub['metadata_sha256'])
    v1.check_files(root, pub['code_sha256'])
    report = read(folder / 'report.json')
    if report['version'] != core.VERSION or not report['synthetic'] or report['system2_used'] or report['promoted']:
        raise ValueError('V3 publication contract differs')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare', 'training', 'train', 'select', 'calibration', 'calibrate', 'test', 'predict', 'evaluate', 'verify'])
    parser.add_argument('--root', default='.')
    parser.add_argument('--worker-seed', type=int, choices=core.SEEDS)
    args = parser.parse_args()
    if args.phase in ['calibration', 'test']:
        generate(args.root, args.phase)
    elif args.phase == 'train':
        train(args.root, args.worker_seed)
    else:
        result = globals()[args.phase](args.root)
        if args.phase in ['evaluate', 'verify']:
            print(result['version'], flush=True)
