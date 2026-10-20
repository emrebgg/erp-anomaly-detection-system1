"""Single source-only fit; freeze, fresh independent generators, predict, evaluate."""
import argparse
import importlib.metadata
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier

from finrca_benchmark.core import read, sha, write_once
from finrca_benchmark.source import pinned
from invoice_benchmark.augmentation_metrics_v3 import grouped_operating_point
from invoice_benchmark.metrics import evaluate as binary_metrics
from . import adapters, core, features, schema


def paths(root):
    root = Path(root).resolve()
    return root, root / 'outputs' / core.VERSION


def unchanged(root, record):
    for name, checksum in record['code_sha256'].items():
        if sha(root / name) != checksum:
            raise ValueError('Portable registered code differs: ' + name)


def prepare(root):
    root, out = paths(root)
    if (out / 'plan.json').exists():
        raise FileExistsError('Preserve portable registration')
    finrca, _ = pinned(root)
    parent = root / 'outputs/synb2b_augmented_v3'
    sources = ['data/synb2b/raw/synb2b_fraud.parquet', 'outputs/synb2b_augmented_v3/train_targets.parquet',
               *[f'outputs/synb2b_augmented_v3/networks/{s}/source.parquet' for s in core.TRAIN_NETWORKS + core.CALIBRATION_NETWORKS]]
    plan = {'version': core.VERSION, 'schema_version': schema.VERSION, 'canonical_fields': schema.FIELDS,
        'features': features.COLUMNS, 'parameters': core.PARAMETERS,
        'code_sha256': {name: sha(root / name) for name in core.CODE},
        'source_sha256': {name: sha(root / name) for name in sources},
        'synb2b_generator_sha256': sha(root / 'data/synb2b/raw/generate_synb2b_fraud.py'),
        'finrca_download_sha256': sha(finrca / 'download_manifest_routing_v2.json'),
        'source_training': 'Original first60k plus three100k source-only networks. Exactly one CatBoost fit; no target labels, no tuning search.',
        'threshold_policy': 'Maximize source calibration recall with precision>=.90 and >=10TP in EACH of two source calibration networks; declared pooled maxF1 fallback. No target calibration.',
        'source_test_seeds': core.SOURCE_TEST_SEEDS, 'target_seeds': core.TARGET_SEEDS,
        'primary': 'Frozen source model and threshold applied unchanged to every cohort. Target-case coverage, scored P/R/F1 and detected positives divided by ALL target positives including abstentions.',
        'success': 'Each of3 target worlds has scored precision>=.90, scored recall>=.90 and total positive-case detection coverage>=.90. Failure preserved; existing V3 not automatically replaced.',
        'mapping': {'synb2b': 'Input-only timestamp/buyer/supplier/amount/terms; NOMINAL currency because source has no explicit currency.',
                    'finrca': 'Invoice created_at, vendor_id, currency, invoice_total and parsed NET terms. Explicit synthetic ledger owner namespace. No vendor-country/type/bank substitutions.',
                    'timezone': 'Naive FinRCA synthetic timestamps interpreted as UTC; retrospective snapshot values, not verified historical event-time availability.',
                    'currency': 'Currency-isolated history; no FX conversion. Only amount ratios/counts/days, no absolute monetary predictors.'},
        'coverage': 'Every labeled case retained. Only invoice-primary routes with a valid positive invoice get a score. Other cases abstain, never silently normal. All15 source error types reported after evaluation, not used to choose cases.',
        'blinding': 'Public FinRCA seed42 results known. New source and target worlds generated only after freeze. Producer constructs sealed labels; detector reads only canonical invoice data and 3-key case routing until ALL cohorts predicted.',
        'scope': 'Cross-generator transfer between synthetic datasets with different label semantics (fraud topology vs reconciliation error). Not real-company fraud generalization or full ERP coverage.',
        'versions': {name: importlib.metadata.version(name) for name in ['numpy', 'pandas', 'catboost', 'scikit-learn']}}
    write_once(out / 'plan.json', plan)
    print('Registered', core.VERSION, len(features.COLUMNS), 'features', flush=True)


def source_frame(root, seed):
    path = root / f'outputs/synb2b_augmented_v3/networks/{seed}/source.parquet'
    return pd.read_parquet(path)


def train(root):
    root, out = paths(root)
    if (out / 'freeze.json').exists() or (out / 'worlds').exists():
        raise FileExistsError('No refitting after freeze or target generation')
    plan = read(out / 'plan.json')
    unchanged(root, plan)
    for name, checksum in plan['source_sha256'].items():
        if sha(root / name) != checksum:
            raise ValueError('Source training/calibration data differs')
    target = pd.read_parquet(root / 'outputs/synb2b_augmented_v3/train_targets.parquet')
    training, ys = [], []
    for name in ['original', *core.TRAIN_NETWORKS]:
        part = target.loc[target.network.eq(str(name))]
        identities = [identity.split(':', 1)[1] for identity in part.index]
        raw = pd.read_parquet(root / 'data/synb2b/raw/synb2b_fraud.parquet') if name == 'original' else source_frame(root, name)
        indexed = raw.set_index('transaction_id', drop=False)
        # Select original train rows BEFORE computing history; no original holdout input.
        raw = indexed.loc[identities].reset_index(drop=True)
        canonical = adapters.synb2b(raw)
        x = features.build(canonical)
        if x.index.tolist() != identities or len(part) != len(x):
            raise ValueError('Source training alignment differs')
        training.append(x)
        ys.append(part.fraud_injected.to_numpy(int))
        print('Prepared train', name, len(x), flush=True)
    xtrain, ytrain = pd.concat(training, ignore_index=True), np.concatenate(ys)
    if len(xtrain) != 360000:
        raise ValueError('Expected exactly360k source training events')
    model = CatBoostClassifier(**core.PARAMETERS).fit(xtrain, ytrain)
    model.save_model(out / 'model.cbm')
    del xtrain, training
    labels, scores, groups = [], [], []
    for seed in core.CALIBRATION_NETWORKS:
        raw = source_frame(root, seed)
        x = features.build(adapters.synb2b(raw))
        s = model.predict_proba(x, thread_count=4)[:, 1]
        labels.extend(raw.fraud_injected.astype(int).tolist())
        scores.extend(s.tolist())
        groups.extend([str(seed)] * len(raw))
        print('Prepared source calibration', seed, flush=True)
    threshold, calibration = grouped_operating_point(np.asarray(labels), np.asarray(scores), np.asarray(groups))
    frozen = {'version': core.VERSION, 'plan_sha256': sha(out / 'plan.json'), 'model_sha256': sha(out / 'model.cbm'),
        'threshold': float(threshold), 'calibration': calibration, 'fit_count': 1, 'fit_rows': len(ytrain),
        'target_training_rows': 0, 'target_calibration_rows': 0, 'model_parameters': model.get_all_params()}
    write_once(out / 'freeze.json', frozen)
    print('Frozen single model', frozen['model_sha256'], 'threshold', threshold, flush=True)


def locked(root):
    root, out = paths(root)
    plan, frozen = read(out / 'plan.json'), read(out / 'freeze.json')
    unchanged(root, plan)
    if sha(out / 'plan.json') != frozen['plan_sha256'] or sha(out / 'model.cbm') != frozen['model_sha256'] or frozen['fit_count'] != 1:
        raise ValueError('Single frozen model identity differs')
    return root, out, plan, frozen


def generate(root):
    root, out, _, _ = locked(root)
    if (out / 'prediction_lock.json').exists():
        raise FileExistsError('No generation after prediction lock')
    for kind, seeds in [('synb2b', core.SOURCE_TEST_SEEDS), ('finrca', core.TARGET_SEEDS)]:
        for seed in seeds:
            folder = out / 'worlds' / f'{kind}_{seed}'
            if folder.exists():
                raise FileExistsError('Preserve generated world ' + folder.name)
            result = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'portable_invoices.generate_world', kind, str(seed), '--root', str(root)],
                                    cwd=root, capture_output=True, text=True, encoding='utf8')
            (out / f'generate_{kind}_{seed}.log').write_text(result.stdout + result.stderr, encoding='utf8')
            if result.returncode:
                raise RuntimeError('Generation failed; preserve log: ' + str(seed))
            print(result.stdout.strip(), flush=True)


def verify_world(folder, frozen):
    record = read(folder / 'generation.json')
    if record['freeze_sha256'] != sha(folder.parents[1] / 'freeze.json'):
        raise ValueError('World generated against different freeze')
    for name, checksum in record['files_sha256'].items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()) or sha(path) != checksum:
            raise ValueError('Generated source bytes differ')


def predict(root):
    root, out, plan, frozen = locked(root)
    if (out / 'prediction_lock.json').exists():
        raise FileExistsError('No reprediction after target labels opened')
    model = CatBoostClassifier().load_model(out / 'model.cbm')
    artifacts = {}
    for kind, seeds in [('synb2b', core.SOURCE_TEST_SEEDS), ('finrca', core.TARGET_SEEDS)]:
        for seed in seeds:
            folder = out / 'worlds' / f'{kind}_{seed}'
            verify_world(folder, frozen)
            if kind == 'synb2b':
                events, rejected = pd.read_parquet(folder / 'events.parquet'), {}
            else:
                events, rejected = adapters.finrca(pd.read_csv(folder / 'full/invoices.csv', dtype=str, keep_default_na=False), f'finrca_ledger_{seed}')
                events.to_parquet(folder / 'events.parquet', index=False)
            x = features.build(events)
            x.to_parquet(folder / 'features.parquet')
            s = pd.Series(model.predict_proba(x, thread_count=4)[:, 1], index=x.index)
            routes = read(folder / 'routes.json')
            if len({r['case_id'] for r in routes}) != len(routes) or any(set(r) != {'case_id', 'primary_entity_type', 'primary_entity_id'} for r in routes):
                raise ValueError('Invalid or unwhitelisted target routing')
            predictions = []
            for route in routes:
                identity = route['primary_entity_id']
                supported = route['primary_entity_type'].lower() == 'invoice' and identity in s.index
                score = float(s.loc[identity]) if supported else None
                predictions.append({**route, 'score': score, 'alarm': score >= frozen['threshold'] if supported else None,
                    'abstention': None if supported else rejected.get(identity, 'no_invoice_primary_event')})
            write_once(folder / 'predictions.json', {'version': core.VERSION, 'model_sha256': frozen['model_sha256'],
                'threshold': frozen['threshold'], 'rows': predictions, 'rejected_invoice_events': rejected})
            for name in ['generation.json', 'events.parquet', 'features.parquet', 'predictions.json']:
                path = folder / name
                artifacts[path.relative_to(out).as_posix()] = sha(path)
            print('Predicted without label input', kind, seed, len(predictions), flush=True)
    write_once(out / 'prediction_lock.json', {'freeze_sha256': sha(out / 'freeze.json'), 'artifacts': artifacts,
                                             'target_labels_used_for_prediction': False})


def evaluate(root):
    root, out, plan, frozen = locked(root)
    prediction_lock = read(out / 'prediction_lock.json')
    if prediction_lock['freeze_sha256'] != sha(out / 'freeze.json'):
        raise ValueError('Prediction lock differs')
    for name, checksum in prediction_lock['artifacts'].items():
        if sha(out / name) != checksum:
            raise ValueError('Predictions differ before evaluation')
    cohorts = []
    for kind, seeds in [('synb2b', core.SOURCE_TEST_SEEDS), ('finrca', core.TARGET_SEEDS)]:
        for seed in seeds:
            folder = out / 'worlds' / f'{kind}_{seed}'
            labels = pd.read_csv(folder / 'evaluation_labels.csv', keep_default_na=False).set_index('case_id')
            predictions = pd.DataFrame(read(folder / 'predictions.json')['rows']).set_index('case_id')
            if not labels.index.is_unique or set(labels.index) != set(predictions.index):
                raise ValueError('Evaluation cases differ from frozen inference cases')
            data = predictions.join(labels)
            supported = data.score.notna()
            y, score = data.loc[supported, 'y'].to_numpy(int), data.loc[supported, 'score'].to_numpy(float)
            m = binary_metrics(y, score, frozen['threshold'])
            actual_positives = int(data.y.sum())
            all_case_recall = m['tp'] / max(1, actual_positives)
            by_type = []
            for name, group in data.groupby('type', dropna=False):
                by_type.append({'type': str(name) or 'NO_FAILURE', 'cases': len(group), 'scored': int(group.score.notna().sum()),
                    'alarms': int(group.alarm.fillna(False).sum()), 'abstained': int(group.score.isna().sum())})
            cohorts.append({'kind': kind, 'seed': seed, 'model_sha256': frozen['model_sha256'], 'threshold': frozen['threshold'],
                'cases': len(data), 'scored_cases': int(supported.sum()), 'abstained_cases': int((~supported).sum()),
                'positive_cases': actual_positives, 'positive_abstentions': int(data.loc[~supported, 'y'].sum()),
                'case_coverage': float(supported.mean()), 'all_positive_case_detection': all_case_recall,
                'scored_metrics': m, 'by_type': by_type})
    report = {'version': core.VERSION, 'schema_version': schema.VERSION, 'model_sha256': frozen['model_sha256'],
        'threshold': frozen['threshold'], 'fit_count': 1, 'source_training_rows': 360000,
        'target_training_rows': 0, 'target_calibration_rows': 0, 'features': features.COLUMNS,
        'calibration': frozen['calibration'], 'cohorts': cohorts, 'scope': plan['scope'], 'mapping': plan['mapping'],
        'success': all(c['scored_metrics']['precision'] is not None and c['scored_metrics']['precision'] >= .9
                       and c['scored_metrics']['recall'] is not None and c['scored_metrics']['recall'] >= .9
                       and c['all_positive_case_detection'] >= .9 for c in cohorts if c['kind'] == 'finrca'),
        'limitations': ['All datasets synthetic; new seeds from two different generators, not real companies.',
            'Different target semantics: injected fraud topology vs reconciliation error. No pooled cross-dataset precision.',
            'Retrospective FinRCA snapshot. Invoice issue/creation time ordering does not establish historical field availability.',
            'Invoice-primary case routing is supplied by benchmark. Payment/GL/bank-primary cases abstain and remain in coverage denominators.',
            'No PO/approval/GL/payment/bank facts. Broad ERP error recognition cannot be inferred from an invoice-history score.'],
        'plan_sha256': sha(out / 'plan.json'), 'freeze_sha256': sha(out / 'freeze.json'), 'prediction_lock_sha256': sha(out / 'prediction_lock.json')}
    write_once(out / 'report.json', report)
    write_once(out / 'manifest.json', {'code_sha256': plan['code_sha256'], 'artifacts': {
        name: sha(out / name) for name in ['plan.json', 'freeze.json', 'model.cbm', 'prediction_lock.json', 'report.json', *prediction_lock['artifacts']]}})
    print('Cross-source success gate:', report['success'], flush=True)


def verify(root):
    root, out = paths(root)
    record = read(out / 'manifest.json')
    unchanged(root, record)
    for name, checksum in record['artifacts'].items():
        path = (out / name).resolve()
        if not path.is_relative_to(out) or sha(path) != checksum:
            raise ValueError('Portable artifact differs: ' + name)
    return read(out / 'report.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['prepare', 'train', 'generate', 'predict', 'evaluate', 'verify'])
    parser.add_argument('--root', default='.')
    args = parser.parse_args()
    result = globals()[args.phase](args.root)
    if args.phase == 'verify':
        print(result['model_sha256'], result['success'])
