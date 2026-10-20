"""Register -> calibration data -> fit/freeze -> NEW tests -> predict -> evaluate."""
import argparse
from pathlib import Path
import subprocess
import sys
import importlib.metadata

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark import source
from invoice_benchmark.metrics import evaluate as binary_metrics
from portable_invoices import core as portable_core, features as history, pipeline as portable
from . import core, features
from joint_finance import metrics, pipeline as previous, core as previous_core


def paths(root):
    base = Path(root).resolve()
    return base, base / 'outputs' / core.VERSION


def code(root, record):
    for name, checksum in record['code_sha256'].items():
        if sha(root / name) != checksum:
            raise ValueError('Joint registered code differs: ' + name)


def prepare(root):
    root, out = paths(root)
    if (out / 'plan.json').exists():
        raise FileExistsError('Preserve joint plan')
    origin, download = source.pinned(root); modules = source.modules(origin)
    portable.verify(root)
    previous.verify(root)
    inputs = ['data/synb2b/raw/synb2b_fraud.parquet', 'outputs/synb2b_augmented_v3/train_targets.parquet',
        *[f'outputs/synb2b_augmented_v3/networks/{s}/source.parquet' for s in core.SOURCE_TRAIN + core.SOURCE_CAL]]
    for seed in core.FIN_TRAIN:
        folder = root / f'outputs/{portable_core.VERSION}/worlds/finrca_{seed}'
        portable.verify_world(folder, read(folder.parents[1] / 'freeze.json'))
        inputs += [p.relative_to(root).as_posix() for p in folder.rglob('*') if p.is_file() and
                   (p.name in ['generation.json', 'routes.json', 'evaluation_labels.csv'] or p.parent.name == 'full')]
    for seed in core.FIN_CAL:
        folder = root / 'outputs' / previous_core.VERSION / 'worlds' / f'finrca_{seed}'
        previous.verify_world(root, folder, 'calibration')
        inputs += [p.relative_to(root).as_posix() for p in folder.rglob('*') if p.is_file() and
                   (p.name in ['generation.json', 'routes.json', 'evaluation_labels.csv'] or p.parent.name == 'full')]
    inputs += ['outputs/joint_finance_v1/freeze.json', 'outputs/joint_finance_v1/plan.json',
               'outputs/joint_finance_v1/joint_catboost.cbm', 'outputs/joint_finance_v1/joint_hgb.joblib']
    plan = {'version': core.VERSION, 'candidate': core.CANDIDATE, 'methods': core.METHODS, 'parameters': core.PARAMETERS,
        'features': features.columns(modules), 'relational_feature_definitions': [f.serializable() for f in features.registry(modules)],
        'history_features': history.COLUMNS, 'code_sha256': {name: sha(root / name) for name in core.CODE},
        'source_sha256': {name: sha(root / name) for name in inputs},
        'finrca_download_sha256': sha(origin / 'download_manifest_routing_v2.json'),
        'synb2b_generator_sha256': sha(root / 'data/synb2b/raw/generate_synb2b_fraud.py'),
        'roles': {'source_train': core.SOURCE_TRAIN, 'source_calibration': core.SOURCE_CAL, 'finrca_train': core.FIN_TRAIN,
                  'finrca_calibration': core.FIN_CAL, 'source_test': core.SOURCE_TEST, 'finrca_test': core.FIN_TEST},
        'training': 'One fit per method on same366750 rows, same232 features and same weights. Syn360000; Fin6750. No model/source routing. Four source train cohorts share half total training weight; three Fin cohorts share other half. No search or seed selection.',
        'calibration': 'One threshold per method, never per source. Max equal-world mean recall subject to precision>=.90 and >=10TP in EACH of4 calibration worlds. Ties: meanF1, meanPrecision, higher cut. If infeasible: maximum equal-world meanF1, meanRecall, meanPrecision, higher cut.',
        'success': 'Candidate precision>=.90 and recall>=.90 in EACH of6 new test worlds; no cases discarded. Separately report paired equal-world AP delta versus same-input strong HGB; >=.01 is an ambitious comparative target, not SOTA.',
        'evidence': 'V1 159 features plus72 numeric past-only bank/transaction/pair context features and context_observed. Syn has observed context; Fin context remains NaN because historical bank-at-invoice data is not certified. No categorical codes, IDs, labels or notes as predictors. No audit_log parsed by feature code; integrity hashing reads all pinned file bytes.',
        'missingness': 'Flat source has all117 relation values NaN, observed=0; unobserved relations never coded as failed joins. Fin rows observed=1, snapshot absences follow published definitions. Noninvoice routes have missing invoice history, not fabricated invoice. Missingness can identify source; no source-ID feature is used.',
        'scope': 'Retrospective conditional case detection. Multi-source binary task: Syn injected fraud topology, Fin any reconciliation failure. Both synthetic. Whole-ledger discovery, causal root cause, early warning, real companies and unseen-source transfer are NOT established.',
        'blinding': 'V1 results known. Exactly same training rows, calibration worlds, learner parameters, weights and threshold policy as V1. Calibration has been reused across development; this is not independently fresh calibration. ALL6 fresh tests generated only after models and cuts frozen; all method predictions locked before ANY test labels parsed. No OS-level access sandbox.',
        'baseline': 'Frozen V1 Cat and HGB also scored on these same fresh tests. This is a numeric-context ablation with unchanged fitting budget; no posttest selection. Fixed HistGradientBoosting on identical inputs/rows/weights and calibration policy.300 iterations/31 leaves vs Cat1000/depth6: compute not equal. Frozen41-feature source-only invoice model is a diagnostic reference with unsupported-case abstentions, not same-information ablation.',
        'promoted': False, 'versions': {n: importlib.metadata.version(n) for n in ['numpy', 'pandas', 'catboost', 'scikit-learn']}}
    if len(plan['features']) != 232:
        raise ValueError('Joint feature count differs')
    write_once(out / 'plan.json', plan)
    print('Registered', core.VERSION, len(plan['features']), flush=True)


def generate(root, role):
    if role != 'test':
        raise ValueError('V2 reuses the pinned V1 calibration worlds; no new calibration generation')
    root, out = paths(root); plan = read(out / 'plan.json'); code(root, plan)
    if (out / 'prediction_lock.json').exists():
        raise FileExistsError('No new data after test predictions locked')
    requests = [('finrca', s) for s in core.FIN_CAL] if role == 'calibration' else [('synb2b', s) for s in core.SOURCE_TEST] + [('finrca', s) for s in core.FIN_TEST]
    for kind, seed in requests:
        result = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'joint_finance_v2.worlds', kind, str(seed), role, '--root', str(root)],
            cwd=root, capture_output=True, text=True, encoding='utf8')
        (out / f'generate_{kind}_{seed}.log').write_text(result.stdout + result.stderr, encoding='utf8')
        if result.returncode:
            raise RuntimeError('Generation failed; preserve log ' + str(seed))
        print(result.stdout.strip(), flush=True)


def verify_world(root, folder, role):
    _, out = paths(root); record = read(folder / 'generation.json')
    if role == 'old_training':
        portable.verify_world(folder, {})
    else:
        if record['role'] != role or record['plan_sha256'] != sha(out / 'plan.json'):
            raise ValueError('Joint world role/plan differs')
        if role == 'test' and record['freeze_sha256'] != sha(out / 'freeze.json'):
            raise ValueError('Joint test predates model freeze')
        for name, checksum in record['files_sha256'].items():
            path = (folder / name).resolve()
            if not path.is_relative_to(folder.resolve()) or sha(path) != checksum:
                raise ValueError('Joint world source bytes differ: ' + name)


def fin_frame(root, seed, role, modules):
    folder = root / 'outputs' / (portable_core.VERSION if role == 'old_training' else previous_core.VERSION if role == 'calibration' else core.VERSION) / 'worlds' / f'finrca_{seed}'
    if role == 'calibration':
        previous.verify_world(root, folder, role)
    else:
        verify_world(root, folder, role)
    x, audit = features.finrca(folder / 'full', read(folder / 'routes.json'), f'finrca_ledger_{seed}', modules)
    return x, folder, audit


def targets(folder, identities):
    y = pd.read_csv(folder / 'evaluation_labels.csv', keep_default_na=False).set_index('case_id')
    if y.index.has_duplicates or set(y.index) != set(identities):
        raise ValueError('Joint labels and feature cases differ')
    return y.loc[identities]


def save_features(out, name, x, audit=None):
    path = out / 'development' / (name + '.parquet'); path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError('Preserve joint development matrix')
    x.to_parquet(path)
    if audit is not None:
        write_once(path.with_suffix('.audit.json'), audit)
    return path


def equal_source_weights(groups):
    groups = np.asarray(groups, str)
    domains = np.asarray(['finrca' if g.startswith('finrca_') else 'synb2b' for g in groups])
    weights = np.empty(len(groups), float)
    for domain in np.unique(domains):
        names = np.unique(groups[domains == domain])
        for name in names:
            mask = groups == name
            weights[mask] = len(groups) / (len(np.unique(domains)) * len(names) * mask.sum())
    return weights


def train(root):
    root, out = paths(root); plan = read(out / 'plan.json'); code(root, plan)
    if (out / 'freeze.json').exists() or any((out / 'worlds' / f'finrca_{s}').exists() for s in core.FIN_TEST):
        raise FileExistsError('No joint refit after model/test freeze')
    for name, checksum in plan['source_sha256'].items():
        if sha(root / name) != checksum:
            raise ValueError('Joint development source differs: ' + name)
    origin, _ = source.pinned(root); modules = source.modules(origin)
    old_targets = pd.read_parquet(root / 'outputs/synb2b_augmented_v3/train_targets.parquet')
    train_x, train_y, groups, development = [], [], [], {}
    for seed in ['original', *core.SOURCE_TRAIN]:
        selected = old_targets.loc[old_targets.network.eq(str(seed))]
        ids = [i.split(':', 1)[1] for i in selected.index]
        raw = pd.read_parquet(root / 'data/synb2b/raw/synb2b_fraud.parquet') if seed == 'original' else pd.read_parquet(root / f'outputs/synb2b_augmented_v3/networks/{seed}/source.parquet')
        raw = raw.set_index('transaction_id', drop=False).loc[ids].reset_index(drop=True)
        x = features.synb2b(raw, modules)
        if x.index.tolist() != ids:
            raise ValueError('Source train alignment differs')
        name = f'synb2b_{seed}'; path = save_features(out, name, x)
        development[path.relative_to(out).as_posix()] = sha(path)
        train_x.append(x); train_y.extend(selected.fraud_injected.to_numpy(int)); groups.extend([name] * len(x))
        print('Prepared training', name, len(x), flush=True)
    for seed in core.FIN_TRAIN:
        x, folder, audit = fin_frame(root, seed, 'old_training', modules)
        path = save_features(out, f'finrca_{seed}', x, audit)
        development[path.relative_to(out).as_posix()] = sha(path)
        development[path.with_suffix('.audit.json').relative_to(out).as_posix()] = sha(path.with_suffix('.audit.json'))
        train_x.append(x); train_y.extend(targets(folder, x.index).y.to_numpy(int)); groups.extend([f'finrca_{seed}'] * len(x))
        print('Prepared training', 'finrca', seed, len(x), flush=True)
    calibration, labels, cal_groups = [], [], []
    for seed in core.SOURCE_CAL:
        raw = pd.read_parquet(root / f'outputs/synb2b_augmented_v3/networks/{seed}/source.parquet')
        x = features.synb2b(raw, modules); path = save_features(out, f'cal_synb2b_{seed}', x)
        development[path.relative_to(out).as_posix()] = sha(path)
        calibration.append(x); labels.extend(raw.fraud_injected.to_numpy(int)); cal_groups.extend([f'synb2b_{seed}'] * len(x))
        print('Prepared calibration', 'synb2b', seed, len(x), flush=True)
    for seed in core.FIN_CAL:
        x, folder, audit = fin_frame(root, seed, 'calibration', modules)
        path = save_features(out, f'cal_finrca_{seed}', x, audit)
        development[path.relative_to(out).as_posix()] = sha(path)
        development[path.with_suffix('.audit.json').relative_to(out).as_posix()] = sha(path.with_suffix('.audit.json'))
        # Reused calibration source hashes are pinned in plan.source_sha256.
        calibration.append(x); labels.extend(targets(folder, x.index).y.to_numpy(int)); cal_groups.extend([f'finrca_{seed}'] * len(x))
        print('Prepared calibration', 'finrca', seed, len(x), flush=True)
    x, y, cal = pd.concat(train_x, ignore_index=True), np.asarray(train_y, int), pd.concat(calibration, ignore_index=True)
    if len(x) != 366750 or len(cal) != 204500 or list(x) != plan['features']:
        raise ValueError('Unexpected joint data budget/schema')
    weights = equal_source_weights(groups)
    del train_x, calibration
    models = {}
    with threadpool_limits(limits=4):
        for method in core.METHODS:
            print('Fitting once', method, len(x), len(x.columns), flush=True)
            learner = CatBoostClassifier(**core.PARAMETERS[method]) if method == 'joint_catboost' else HistGradientBoostingClassifier(**core.PARAMETERS[method])
            learner.fit(x, y, sample_weight=weights)
            scores = learner.predict_proba(cal)[:, 1]
            threshold, result = metrics.operating_point(labels, scores, cal_groups)
            filename = method + ('.cbm' if method == 'joint_catboost' else '.joblib')
            if method == 'joint_catboost': learner.save_model(out / filename)
            else: joblib.dump(learner, out / filename)
            development[filename] = sha(out / filename)
            models[method] = {'filename': filename, 'model_sha256': sha(out / filename), 'threshold': threshold, 'fit_count': 1, 'calibration': result}
            print('Frozen method', method, threshold, result['macro_precision'], result['macro_recall'], flush=True)
    old = read(root / 'outputs' / previous_core.VERSION / 'freeze.json')
    prior = {name: {**item, 'model_path': f'outputs/{previous_core.VERSION}/' + item['filename']} for name, item in old['models'].items()}
    # Original invoice-only classifier remains an immutable diagnostic comparator.
    ref = read(root / 'outputs' / portable_core.VERSION / 'freeze.json')
    reference_path = f'outputs/{portable_core.VERSION}/model.cbm'
    if sha(root / reference_path) != ref['model_sha256']:
        raise ValueError('Invoice-only reference changed')
    write_once(out / 'freeze.json', {'version': core.VERSION, 'plan_sha256': sha(out / 'plan.json'), 'models': models,
        'artifacts': development, 'train_rows': len(x), 'source_train_rows': 360000, 'finrca_train_rows': 6750,
        'calibration_rows': len(cal), 'training_weight_policy': 'Half per source, equal within source cohorts; mean sample weight1.',
        'candidate': core.CANDIDATE, 'previous_models': prior, 'reference': {'model_path': reference_path, 'model_sha256': ref['model_sha256'], 'threshold': ref['threshold']}})
    print('Both models and global thresholds frozen; no test worlds yet', flush=True)


def locked(root):
    root, out = paths(root); plan, frozen = read(out / 'plan.json'), read(out / 'freeze.json')
    code(root, plan)
    if frozen['plan_sha256'] != sha(out / 'plan.json'):
        raise ValueError('Joint freeze plan differs')
    for name, checksum in frozen['artifacts'].items():
        if sha(out / name) != checksum:
            raise ValueError('Joint frozen model/development differs: ' + name)
    if sha(root / frozen['reference']['model_path']) != frozen['reference']['model_sha256']:
        raise ValueError('Frozen reference differs')
    for item in frozen['previous_models'].values():
        if sha(root / item['model_path']) != item['model_sha256']:
            raise ValueError('Previous joint classifier changed')
    return root, out, plan, frozen


def load_model(out, info):
    return CatBoostClassifier().load_model(out / info['filename']) if info['filename'].endswith('.cbm') else joblib.load(out / info['filename'])


def predict(root):
    root, out, plan, frozen = locked(root)
    if (out / 'prediction_lock.json').exists():
        raise FileExistsError('No joint reprediction after test labels opened')
    origin, _ = source.pinned(root); modules = source.modules(origin)
    learners = {name: load_model(out, info) for name, info in frozen['models'].items()}
    ref = CatBoostClassifier().load_model(root / frozen['reference']['model_path'])
    old_learners = {name: load_model(root / 'outputs' / previous_core.VERSION, item) for name, item in frozen['previous_models'].items()}
    artifacts = {}
    with threadpool_limits(limits=4):
        for kind, seeds in [('synb2b', core.SOURCE_TEST), ('finrca', core.FIN_TEST)]:
            for seed in seeds:
                folder = out / 'worlds' / f'{kind}_{seed}'; verify_world(root, folder, 'test')
                if kind == 'synb2b':
                    x = features.synb2b(pd.read_parquet(folder / 'operational.parquet'), modules)
                    audit = {'relations_observed': False, 'target_labels_used': False}
                else:
                    x, _, audit = fin_frame(root, seed, 'test', modules)
                path = folder / 'features.parquet'; x.to_parquet(path)
                write_once(folder / 'access_audit.json', audit)
                predictions = {name: learner.predict_proba(x)[:, 1] for name, learner in learners.items()}
                old_x = x[previous.features.columns(modules)]
                predictions.update({'v1_' + name: learner.predict_proba(old_x)[:, 1] for name, learner in old_learners.items()})
                hx = x[['history__' + c for c in history.COLUMNS]].rename(columns=lambda c: c.removeprefix('history__'))
                supported = hx.notna().all(axis=1)
                ref_scores = pd.Series(np.nan, index=x.index)
                if supported.any(): ref_scores.loc[supported] = ref.predict_proba(hx.loc[supported], thread_count=4)[:, 1]
                predictions['invoice_only_reference'] = ref_scores.to_numpy()
                routes = read(folder / 'routes.json')
                if [r['case_id'] for r in routes] != x.index.tolist():
                    raise ValueError('Joint prediction/routing alignment differs')
                rows = []
                info = {**frozen['models'], **{'v1_' + name: item for name, item in frozen['previous_models'].items()}, 'invoice_only_reference': frozen['reference']}
                for i, route in enumerate(routes):
                    values = {}
                    for method, scores in predictions.items():
                        s = float(scores[i]); exists = np.isfinite(s)
                        values[method] = {'score': s if exists else None, 'alarm': bool(s >= info[method]['threshold']) if exists else None}
                    rows.append({**route, 'predictions': values})
                write_once(folder / 'predictions.json', {'version': core.VERSION,
                    'models': {name: {'model_sha256': item['model_sha256'], 'threshold': item['threshold']} for name, item in info.items()}, 'rows': rows})
                for name in ['generation.json', 'features.parquet', 'access_audit.json', 'predictions.json']:
                    artifacts[(folder / name).relative_to(out).as_posix()] = sha(folder / name)
                print('Predicted ALL methods without labels', kind, seed, len(x), flush=True)
    write_once(out / 'prediction_lock.json', {'freeze_sha256': sha(out / 'freeze.json'), 'target_labels_used': False, 'artifacts': artifacts})


def evaluate(root):
    root, out, plan, frozen = locked(root); lock = read(out / 'prediction_lock.json')
    if lock['freeze_sha256'] != sha(out / 'freeze.json'):
        raise ValueError('Joint prediction lock differs')
    for name, checksum in lock['artifacts'].items():
        if sha(out / name) != checksum:
            raise ValueError('Joint frozen prediction differs')
    cohorts = []
    for kind, seeds in [('synb2b', core.SOURCE_TEST), ('finrca', core.FIN_TEST)]:
        for seed in seeds:
            folder = out / 'worlds' / f'{kind}_{seed}'
            verify_world(root, folder, 'test')  # Includes raw label SHA BEFORE parsing.
            prediction = read(folder / 'predictions.json'); identities = [r['case_id'] for r in prediction['rows']]
            truth = targets(folder, identities); y = truth.y.to_numpy(int)
            results = {}
            for method, info in prediction['models'].items():
                values = np.asarray([r['predictions'][method]['score'] if r['predictions'][method]['score'] is not None else np.nan for r in prediction['rows']], float)
                scored = np.isfinite(values)
                m = binary_metrics(y[scored], values[scored], info['threshold'])
                types = []
                for label in sorted(set(truth.type)):
                    selected = truth.type.to_numpy() == label
                    alarm = scored & (values >= info['threshold'])
                    types.append({'type': str(label) or 'NO_FAILURE', 'cases': int(selected.sum()), 'positives': int(y[selected].sum()),
                        'scored': int((scored & selected).sum()), 'alarms': int((alarm & selected).sum()),
                        'tp': int((alarm & selected & (y == 1)).sum()), 'fp': int((alarm & selected & (y == 0)).sum())})
                results[method] = {**info, 'metrics': m, 'scored_cases': int(scored.sum()), 'abstained_cases': int((~scored).sum()),
                    'positive_abstentions': int(y[~scored].sum()), 'all_positive_case_detection': m['tp'] / max(1, int(y.sum())), 'by_type': types}
            cohorts.append({'kind': kind, 'seed': seed, 'cases': len(y), 'positives': int(y.sum()), 'methods': results})
    candidate = [c['methods'][core.CANDIDATE] for c in cohorts]
    success = all(c['metrics']['precision'] is not None and c['metrics']['precision'] >= .9 and c['metrics']['recall'] >= .9
                  and c['all_positive_case_detection'] >= .9 and c['abstained_cases'] == 0 for c in candidate)
    differences = [c['methods'][core.CANDIDATE]['metrics']['average_precision'] - c['methods']['joint_hgb']['metrics']['average_precision'] for c in cohorts]
    previous_deltas = {kind: {metric: float(np.mean([c['methods'][core.CANDIDATE]['metrics'][metric] - c['methods']['v1_joint_catboost']['metrics'][metric] for c in cohorts if c['kind'] == kind])) for metric in ['precision', 'recall', 'average_precision']} for kind in ['synb2b', 'finrca']}
    report = {'version': core.VERSION, 'candidate': core.CANDIDATE, 'features': plan['features'], 'models': frozen['models'],
        'reference': frozen['reference'], 'previous_models': frozen['previous_models'], 'train_rows': frozen['train_rows'], 'source_train_rows': 360000, 'finrca_train_rows': 6750,
        'source_test_cases': sum(c['cases'] for c in cohorts if c['kind'] == 'synb2b'),
        'finrca_test_cases': sum(c['cases'] for c in cohorts if c['kind'] == 'finrca'), 'cohorts': cohorts,
        'success': success, 'paired_delta_vs_v1': previous_deltas, 'equal_world_ap_delta_vs_hgb': float(np.mean(differences)), 'world_ap_differences': differences,
        'comparison_target_met': float(np.mean(differences)) >= .01, 'promoted': False,
        'scope': plan['scope'], 'evidence': plan['evidence'], 'missingness': plan['missingness'], 'blinding': plan['blinding'],
        'limitations': ['Both generators synthetic; this is multi-source fitting, NOT unseen-source transfer.',
            'Fin primary record supplied by benchmark; conditional case task, not full ledger discovery.',
            'Snapshot reconciliation values are not certified historically available; not prospective/early detection.',
            'Source missingness reveals evidence availability and can identify generator. Raw monetary features remain in original currency units.',
            'Training/test IDs may repeat across worlds but are never predictor values. Worlds, not shared-vendor splits, define separation.',
            'One fit per method; uncertainty across training seeds unmeasured. Baseline and candidate compute budgets differ.',
            'Operational discrepancy detection is not causal RCA or legal proof. No real-company success or SOTA established.'],
        'plan_sha256': sha(out / 'plan.json'), 'freeze_sha256': sha(out / 'freeze.json'), 'prediction_lock_sha256': sha(out / 'prediction_lock.json')}
    write_once(out / 'report.json', report)
    write_once(out / 'manifest.json', {'code_sha256': plan['code_sha256'], 'artifacts': {
        name: sha(out / name) for name in ['plan.json', 'freeze.json', 'prediction_lock.json', 'report.json', *lock['artifacts'], *frozen['artifacts']]}})
    print('Joint candidate gate:', success, 'meanAP delta vs HGB:', report['equal_world_ap_delta_vs_hgb'], flush=True)


def verify(root):
    root, out = paths(root); manifest = read(out / 'manifest.json'); code(root, manifest)
    for name, checksum in manifest['artifacts'].items():
        path = (out / name).resolve()
        if not path.is_relative_to(out) or sha(path) != checksum:
            raise ValueError('Joint published artifact differs: ' + name)
    plan = read(out / 'plan.json')
    for name, checksum in plan['source_sha256'].items():
        if sha(root / name) != checksum:
            raise ValueError('V2 pinned development/reference differs: ' + name)
    result = read(out / 'report.json')
    for c in result['cohorts']:
        verify_world(root, out / 'worlds' / f"{c['kind']}_{c['seed']}", 'test')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare', 'calibration-data', 'train', 'generate', 'predict', 'evaluate', 'verify'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    if args.phase == 'calibration-data': generate(args.root, 'calibration')
    elif args.phase == 'generate': generate(args.root, 'test')
    else:
        result = globals()[args.phase](args.root)
        if args.phase == 'verify': print(result['version'], result['success'])
