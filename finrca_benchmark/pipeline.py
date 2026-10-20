"""Separate prepare, train, predict and evaluate phases; no test-driven retuning."""
import argparse
import importlib.metadata
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from threadpoolctl import threadpool_limits

from . import core, source


def paths(root):
    root = Path(root).resolve()
    return root, root / 'outputs' / core.VERSION


def verify_code(root, record):
    for name, checksum in record['code_sha256'].items():
        if core.sha(root / name) != checksum:
            raise ValueError('Frozen comparison code differs: ' + name)


def prepare(root):
    root, out = paths(root)
    if (out / 'plan.json').exists():
        raise FileExistsError('Preserve prior FinRCA registration')
    folder, download = source.pinned(root)
    modules = source.modules(folder)
    snapshot = modules['data'].FinancialSnapshot(folder / 'data/benchmark/full')
    tables = source.audit_tables(snapshot, modules['schema'])
    routed = source.routes(folder / 'data/benchmark', modules['data'].load_routes)
    routing = source.routing_audit(snapshot, routed)
    # Observed vendor may differ from the generator's original group after an
    # injection. Preserve actual overlaps and define the purged secondary view.
    out.mkdir(parents=True, exist_ok=True)
    features = {}
    for split in core.SPLITS:
        print('Extracting whitelisted features:', split, len(routed[split]), flush=True)
        frame = modules['features'].extract_frame(snapshot, routed[split])
        path = out / (split + '.parquet')
        if path.exists():
            raise FileExistsError('Preserve features ' + split)
        frame.to_parquet(path, index=False)
        features[path.name] = core.sha(path)
    audit = snapshot.audit()
    if audit['status'] != 'PASS':
        raise ValueError('Publisher operational feature audit failed')
    core.write_once(out / 'routes.json', routed)
    registry = modules['registry']
    plan = {'version': core.VERSION, 'source': core.SOURCE, 'source_commit': core.COMMIT,
            'download_manifest_sha256': core.sha(folder / 'download_manifest_routing_v2.json'),
            'source_files': download['files'], 'code_sha256': {p: core.sha(root / p) for p in core.CODE},
            'feature_files': features, 'routes_sha256': core.sha(out / 'routes.json'),
            'classes': list(registry.CLASSES), 'features': [f.serializable() for f in registry.FEATURES],
            'categorical_features': list(registry.CATEGORICAL_FEATURE_NAMES),
            'numeric_features': list(registry.NUMERIC_FEATURE_NAMES), 'as_of': registry.AS_OF_DATE,
            'seeds': core.SEEDS, 'catboost_grid': core.CAT_GRID, 'catboost_learning_rate': .05,
            'catboost_l2_leaf_reg': 3, 'catboost_auto_class_weights': 'Balanced',
            'selection_seed': 314159, 'primary_metric': '16-class macro F1',
            'selection': 'Validation macro F1, weighted F1, lowest FPR, candidate ID. Deterministic ties replace publisher timing tie-break.',
            'decision': 'Argmax of 16-class probabilities, no test-selected threshold. Binary alarm iff prediction != NO_FAILURE.',
            'training': 'Train only. Train-only publisher numeric imputation/scaling/one-hot for baseline; native categorical CatBoost.',
            'baseline': 'Local re-run of all 22 published LR/RF/HGB candidates; selected on validation only. Not an exact environment reproduction.',
            'target': 'CatBoost mean test macro F1 gain >=1 percentage point; both binary precision and recall >=.90. Challenge reported separately. Secondary direct-vendor-purged binary views fixed before labels.',
            'selection_blinding': 'Public aggregate baseline report was already known. Individual held-out labels are not used for selection. Routing parser reads question JSON but discards expected answers before features.',
            'scope': 'Synthetic routed reconciliation cases, shared operational snapshot, 15 error types plus legitimate exceptions. Not a whole-ledger discovery or real-company fraud trial.',
            'tables': tables, 'routing_audit': routing, 'source_access_audit': audit,
            'versions': {p: importlib.metadata.version(p) for p in ['numpy', 'pandas', 'scikit-learn', 'catboost']}}
    core.write_once(out / 'plan.json', plan)
    print('Registered', core.VERSION, flush=True)


def feature_frame(out, plan, split):
    name = split + '.parquet'
    if core.sha(out / name) != plan['feature_files'][name]:
        raise ValueError('Feature checksum differs')
    frame = pd.read_parquet(out / name)
    expected = ['case_id'] + [f['name'] for f in plan['features']]
    if list(frame) != expected or frame.case_id.duplicated().any():
        raise ValueError('Feature registry or identities differ')
    return frame


def labels(root, out, split, identities):
    if split not in core.SPLITS:
        raise ValueError('Unknown split')
    # Held-out labels only after predictions for BOTH splits and ALL models exist.
    if split in ['test', 'challenge_test']:
        record = core.read(out / 'prediction_lock.json')
        verify_artifacts(out, record)
    folder = root / 'data/finrca/raw' / core.COMMIT
    name = 'data/benchmark/' + split + '/failure_manifest.csv'
    plan = core.read(out / 'plan.json')
    if core.sha(folder / name) != plan['source_files'][name]['sha256']:
        raise ValueError('Label source differs')
    frame = pd.read_csv(folder / name, usecols=['case_id', 'failure_type'])[['case_id', 'failure_type']]
    values = core.align_labels(frame, identities)
    if not set(values).issubset(plan['classes']):
        raise ValueError('Unknown failure label')
    return values


def cat_model(parameters, cats, seed):
    return CatBoostClassifier(**parameters, learning_rate=.05, l2_leaf_reg=3, auto_class_weights='Balanced',
                             loss_function='MultiClass', random_seed=seed, thread_count=4, verbose=False,
                             allow_writing_files=False, cat_features=cats, task_type='CPU')


def verify_artifacts(out, record):
    for name, checksum in record['artifacts'].items():
        path = (out / name).resolve()
        if not path.is_relative_to(out.resolve()) or core.sha(path) != checksum:
            raise ValueError('Frozen artifact differs: ' + name)


def train(root):
    root, out = paths(root)
    if (out / 'freeze.json').exists() or (out / 'prediction_lock.json').exists():
        raise FileExistsError('No refit after freeze')
    plan = core.read(out / 'plan.json')
    verify_code(root, plan)
    folder, _ = source.pinned(root)
    modules = source.modules(folder)
    train_frame, val_frame = [feature_frame(out, plan, s) for s in ['train', 'validation']]
    ytrain, yval = [labels(root, out, s, f.case_id.tolist()) for s, f in [('train', train_frame), ('validation', val_frame)]]
    xtrain, xval = [f.drop(columns='case_id') for f in [train_frame, val_frame]]
    preprocessor = modules['modeling'].build_preprocessor()
    a, b = preprocessor.fit_transform(xtrain), preprocessor.transform(xval)
    results = []
    with threadpool_limits(limits=4):
        for candidate, family, parameters in modules['modeling'].candidate_configurations():
            model = modules['modeling'].construct_estimator(family, parameters)
            model.fit(a, ytrain)
            result = {'candidate': candidate, 'method': 'publisher_ml', 'family': family, 'parameters': parameters,
                      'metrics': core.metrics(yval, model.predict(b), plan['classes'])}
            results.append(result)
            print(candidate, round(result['metrics']['macro_f1'], 6), flush=True)
        for i, parameters in enumerate(core.CAT_GRID):
            model = cat_model(parameters, plan['categorical_features'], 314159).fit(xtrain, ytrain)
            result = {'candidate': f'catboost_{i:02d}', 'method': 'catboost', 'parameters': parameters,
                      'metrics': core.metrics(yval, model.predict(xval).ravel(), plan['classes'])}
            results.append(result)
            print(result['candidate'], round(result['metrics']['macro_f1'], 6), flush=True)
        selected = {method: min([r for r in results if r['method'] == method], key=core.rank) for method in core.METHODS}
        artifacts = {}
        joblib.dump(preprocessor, out / 'preprocessor.joblib')
        artifacts['preprocessor.joblib'] = core.sha(out / 'preprocessor.joblib')
        for seed in core.SEEDS:
            for method in core.METHODS:
                chosen = selected[method]
                if method == 'catboost':
                    model = cat_model(chosen['parameters'], plan['categorical_features'], seed).fit(xtrain, ytrain)
                    name = f'{method}_{seed}.cbm'
                    model.save_model(out / name)
                else:
                    parameters = {**chosen['parameters'], 'random_state': seed}
                    model = modules['modeling'].construct_estimator(chosen['family'], parameters).fit(a, ytrain)
                    name = f'{method}_{seed}.joblib'
                    joblib.dump(model, out / name)
                artifacts[name] = core.sha(out / name)
                print('Locked model', method, seed, flush=True)
    core.write_once(out / 'validation.json', {'candidates': results, 'selected': selected})
    artifacts['validation.json'] = core.sha(out / 'validation.json')
    core.write_once(out / 'freeze.json', {'version': core.VERSION, 'plan_sha256': core.sha(out / 'plan.json'),
                                         'selected': selected, 'artifacts': artifacts})


def locked(root):
    root, out = paths(root)
    plan, freeze = core.read(out / 'plan.json'), core.read(out / 'freeze.json')
    verify_code(root, plan)
    if core.sha(out / 'plan.json') != freeze['plan_sha256']:
        raise ValueError('Registration differs from freeze')
    verify_artifacts(out, freeze)
    return root, out, plan, freeze


def predict(root):
    root, out, plan, freeze = locked(root)
    if (out / 'prediction_lock.json').exists():
        raise FileExistsError('No reprediction after labels opened')
    preprocessor = joblib.load(out / 'preprocessor.joblib')
    artifacts = {}
    with threadpool_limits(limits=4):
        for split in ['test', 'challenge_test']:
            frame = feature_frame(out, plan, split)
            x = frame.drop(columns='case_id')
            transformed = preprocessor.transform(x)
            for seed in core.SEEDS:
                for method in core.METHODS:
                    if method == 'catboost':
                        model = CatBoostClassifier().load_model(out / f'{method}_{seed}.cbm')
                        predicted = model.predict(x, thread_count=4).ravel().astype(str)
                        probability = model.predict_proba(x, thread_count=4)
                    else:
                        model = joblib.load(out / f'{method}_{seed}.joblib')
                        predicted, probability = model.predict(transformed), model.predict_proba(transformed)
                    normal_index = list(model.classes_).index(core.NORMAL)
                    name = f'{split}_{method}_{seed}.npz'
                    if (out / name).exists():
                        raise FileExistsError('Preserve prediction ' + name)
                    np.savez_compressed(out / name, case_id=frame.case_id.to_numpy(str), predicted=np.asarray(predicted, str),
                                        anomaly_score=1 - probability[:, normal_index], probabilities=probability,
                                        classes=np.asarray(model.classes_, str))
                    artifacts[name] = core.sha(out / name)
    core.write_once(out / 'prediction_lock.json', {'freeze_sha256': core.sha(out / 'freeze.json'), 'artifacts': artifacts,
                                                  'labels_opened_for_predictions': False})
    print('Both held-out splits predicted before label evaluation', flush=True)


def evaluate(root):
    root, out, plan, freeze = locked(root)
    prediction_lock = core.read(out / 'prediction_lock.json')
    if prediction_lock['freeze_sha256'] != core.sha(out / 'freeze.json'):
        raise ValueError('Prediction freeze differs')
    verify_artifacts(out, prediction_lock)
    runs, summary = [], {}
    for split in ['test', 'challenge_test']:
        identities = feature_frame(out, plan, split).case_id.to_numpy(str)
        y = labels(root, out, split, identities.tolist())
        for seed in core.SEEDS:
            for method in core.METHODS:
                with np.load(out / f'{split}_{method}_{seed}.npz', allow_pickle=False) as saved:
                    if not np.array_equal(identities, saved['case_id']):
                        raise ValueError('Prediction row identities differ')
                    m = core.metrics(y, saved['predicted'], plan['classes'])
                    eligible = set(plan['routing_audit']['direct_vendor_purged_case_ids'][split])
                    mask = np.asarray([identity in eligible for identity in identities])
                    purged = core.metrics(y[mask], saved['predicted'][mask], plan['classes'])
                    binary_keys = ['rows', 'positives', 'tp', 'fp', 'fn', 'tn', 'binary_precision', 'binary_recall', 'binary_f1', 'false_positive_rate']
                runs.append({'split': split, 'method': method, 'seed': seed, 'metrics': m,
                             'direct_vendor_purged': {k: purged[k] for k in binary_keys}})
        summary[split] = {}
        for method in core.METHODS:
            rows = [r['metrics'] for r in runs if r['split'] == split and r['method'] == method]
            summary[split][method] = {k: float(np.mean([r[k] for r in rows])) for k in rows[0] if k != 'per_class'}
    delta = 100 * (summary['test']['catboost']['macro_f1'] - summary['test']['publisher_ml']['macro_f1'])
    report = {'version': core.VERSION, 'source': plan['source'], 'source_commit': core.COMMIT,
              'scope': plan['scope'], 'selection_blinding': plan['selection_blinding'], 'baseline': plan['baseline'],
              'seeds': core.SEEDS, 'primary_metric': plan['primary_metric'], 'routing_audit': plan['routing_audit'],
              'tables': plan['tables'], 'feature_count': len(plan['features']),
              'selected': {k: {a: b for a, b in v.items() if a != 'metrics'} for k, v in freeze['selected'].items()},
              'runs': runs, 'summary': summary, 'primary_macro_f1_delta_pp': delta,
              'success': {'macro_f1_gain_at_least_1pp': delta >= 1,
                          'test_precision90': summary['test']['catboost']['binary_precision'] >= .9,
                          'test_recall90': summary['test']['catboost']['binary_recall'] >= .9},
              'limitations': ['Synthetic routed cases; not real-company fraud or full-ledger discovery.',
                             'Three training seeds share the same test cases; they are not three independent datasets.',
                             'Same published features isolate learner effects, not a novel root-cause reasoning method.',
                             'Source aggregate baseline results known before registration; local individual held-out labels withheld until prediction lock.',
                             'Shared retrospective snapshot as of 2026-06-30; observed direct vendor overlaps exist. Not an independent-company or online temporal evaluation.',
                             'No test-selected threshold, no post-test model promotion. Baseline environment and tie-break differ from publisher.'],
              'versions': plan['versions'], 'plan_sha256': core.sha(out / 'plan.json'),
              'freeze_sha256': core.sha(out / 'freeze.json'), 'prediction_lock_sha256': core.sha(out / 'prediction_lock.json')}
    core.write_once(out / 'report.json', report)
    manifest = {'version': core.VERSION, 'code_sha256': plan['code_sha256'],
                'artifacts': {name: core.sha(out / name) for name in ['plan.json', 'freeze.json', 'prediction_lock.json', 'report.json',
                              'routes.json', *plan['feature_files'], *freeze['artifacts'], *prediction_lock['artifacts']]}}
    core.write_once(out / 'manifest.json', manifest)
    print('Primary macro F1 delta (percentage points):', delta, flush=True)


def verify(root):
    root, out = paths(root)
    manifest = core.read(out / 'manifest.json')
    verify_code(root, manifest)
    verify_artifacts(out, manifest)
    return core.read(out / 'report.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare', 'train', 'predict', 'evaluate', 'verify'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    result = globals()[args.phase](args.root)
    if args.phase == 'verify':
        print(result['summary'])
