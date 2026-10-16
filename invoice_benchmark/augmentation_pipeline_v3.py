"""Separate training/calibration networks, then a single frozen fresh-seed test."""
import argparse
from datetime import datetime, timezone
import gc
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import time

import joblib
import numpy as np
import pandas as pd

from .augmentation_integrity_v3 import verify
from .augmentation_metrics_v3 import grouped_metrics, grouped_operating_point, select_candidate
from .augmentation_models_v3 import AugmentedClassifier, PARAMETERS, candidate_scores
from .augmentation_protocol_v3 import ADOPTION, CODE, FLAGS, POLICY, ROLES, require_seed, validate_roles
from .features import RAW_FIELDS, build_features
from .integrity import register, write_json
from .metrics import evaluate
from .pair_features_v2 import build_pair_features
from .pair_integrity_v2 import verify as verify_parent
from .pair_models_v2 import COLUMNS
from .pair_pipeline_v2 import topology_metrics
from .pair_protocol_v2 import GENERATOR_PATH, GENERATOR_SHA256, REPLICA_ARGS
from .pair_replication_v2 import obtain_generator
from .source import RAW_COLUMNS, SOURCE_PATH, SOURCE_SHA256, TOPOLOGIES, chronological_split, digest, load


def generate_network(root, seed, role, frozen=None):
    require_seed(seed, role, frozen)
    path = obtain_generator(root)
    spec = importlib.util.spec_from_file_location('pinned_synb2b_augmented_generator', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    args = REPLICA_ARGS
    start = datetime.strptime(args['start'], '%Y-%m-%d').replace(tzinfo=timezone.utc)
    raw = module.generate(args['n'], args['fraud_rate'], seed, args['span_days'], start)
    if (list(raw.columns) != RAW_COLUMNS or len(raw) != args['n'] or raw.transaction_id.duplicated().any()
            or raw.invoice_id.duplicated().any() or not raw.fraud_injected.isin([0, 1]).all()
            or int(raw.fraud_injected.sum()) != 1500
            or raw.fraud_topology.value_counts().to_dict() != {name: 300 for name in TOPOLOGIES}):
        raise ValueError('Augmented network schema/labels differ from declared generator')
    return raw


def features_and_evidence(raw):
    inputs = raw.loc[:, ['transaction_id', *RAW_FIELDS]].copy()
    pair, evidence = build_pair_features(inputs)
    features = build_features(inputs).join(pair).loc[:, COLUMNS]
    if not features.index.equals(evidence.index) or not features.index.equals(pd.Index(raw.transaction_id, name='transaction_id')):
        raise ValueError('Augmented network feature alignment differs')
    return features, evidence


def targets(raw, network):
    result = raw.set_index('transaction_id')[['fraud_injected', 'fraud_topology']].copy()
    result['class'] = result.fraud_topology.map({name: i + 1 for i, name in enumerate(TOPOLOGIES)}).fillna(0).astype(int)
    result['network'] = str(network)
    return result


def namespace(frame, network):
    result = frame.copy()
    result.index = pd.Index([f'{network}:{identity}' for identity in frame.index], name='transaction_id')
    return result


def materialize(root, output, seed, role, frozen=None):
    before = time.monotonic()
    raw = generate_network(root, seed, role, frozen)
    features, evidence = features_and_evidence(raw)
    folder = output / 'networks' / str(seed)
    folder.mkdir(parents=True)
    raw.to_parquet(folder / 'source.parquet', index=False)
    features.to_parquet(folder / 'features.parquet')
    if role == 'test':
        evidence.to_parquet(folder / 'pair_evidence.parquet')
    print({'stage': 'network_ready', 'role': role, 'seed': seed, 'seconds': round(time.monotonic() - before, 2)}, flush=True)
    return raw, features, folder


def assert_frozen(root, output, frozen):
    if frozen['code'] != {name: digest(root / name) for name in CODE}:
        raise ValueError('Augmentation experiment code changed after plan')
    for name, expected in {**frozen['models'], **frozen['development_files']}.items():
        if digest(output / name) != expected:
            raise ValueError('Augmentation development/model file changed after freeze')


def run(root, output=None, task_type='GPU'):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/synb2b_augmented_v3').resolve()
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Preserve incomplete augmented experiment; use another output directory')
    validate_roles()
    parent_output = root / 'outputs/synb2b_pairs_v2'
    parent = verify_parent(root, parent_output)
    parent_report = json.loads((parent_output / 'report.json').read_text(encoding='utf8'))
    obtain_generator(root)
    code = {name: digest(root / name) for name in CODE}
    source = {SOURCE_PATH: SOURCE_SHA256, GENERATOR_PATH: GENERATOR_SHA256}
    plan = {**FLAGS, 'version': 'v3', 'code': code, 'source': source, 'features': COLUMNS,
            'parameters': PARAMETERS, 'network_roles': {role: list(seeds) for role, seeds in ROLES.items()},
            'generator_arguments': REPLICA_ARGS, 'original_training_scope': 'Only original chronological first 60k; no original calibration/test rows',
            'selection_policy': POLICY, 'adoption_policy': ADOPTION, 'task_type': task_type,
            'parent_analysis_id': parent['analysis_id'], 'parent_manifest_sha256': digest(parent_output / 'manifest.json'),
            'parent_model': {'name': parent_report['selected_model'] + '.joblib',
                             'sha256': parent['artifacts'][parent_report['selected_model'] + '.joblib']},
            'history_protocol': 'Independent empty history per network; strict earlier unlabelled events, no classifier refit',
            'environment': {'python': platform.python_version(), 'system': platform.system(),
                'packages': {name: importlib.metadata.version(name) for name in ('catboost', 'pandas', 'numpy', 'scikit-learn', 'pyarrow')}}}
    output.mkdir(parents=True)
    write_json(output / 'plan.json', plan)
    original = load(root / SOURCE_PATH)
    assignment, _ = chronological_split(original)
    train_ids = assignment.index[assignment.eq('train')]
    original_features = pd.read_parquet(root / 'outputs/synb2b_v1/train_features.parquet').join(
        build_pair_features(original.loc[:, ['transaction_id', *RAW_FIELDS]])[0]).loc[train_ids, COLUMNS]
    xtrain = [namespace(original_features, 'original')]
    ytrain = [namespace(targets(original, 'original').loc[train_ids], 'original')]
    del original, original_features
    for seed in ROLES['train']:
        raw, features, _ = materialize(root, output, seed, 'train')
        xtrain.append(namespace(features, seed))
        ytrain.append(namespace(targets(raw, seed), seed))
    training, training_targets = pd.concat(xtrain), pd.concat(ytrain)
    del xtrain, ytrain, raw, features
    training.to_parquet(output / 'train_features.parquet')
    training_targets.to_parquet(output / 'train_targets.parquet')
    models = {'v2_frozen': joblib.load(parent_output / plan['parent_model']['name'])}
    for name in PARAMETERS:
        before = time.monotonic()
        target = (training_targets['class'] if name == 'aug_multiclass_d6' else
                  training_targets['class'].eq(2).astype(int) if name == 't2_specialist' else training_targets.fraud_injected)
        models[name] = AugmentedClassifier(name, task_type).fit(training, target)
        joblib.dump(models[name], output / (name + '.joblib'), compress=3)
        print({'stage': 'fit', 'model': name, 'training_records': len(training), 'seconds': round(time.monotonic() - before, 2)}, flush=True)
    train_count, train_positives = len(training), int(training_targets.fraud_injected.sum())
    del training, training_targets
    gc.collect()
    calibration_x, calibration_y = [], []
    for seed in ROLES['calibration']:
        raw, features, _ = materialize(root, output, seed, 'calibration')
        calibration_x.append(namespace(features, seed))
        calibration_y.append(namespace(targets(raw, seed), seed))
    calibration, calibration_targets = pd.concat(calibration_x), pd.concat(calibration_y)
    del calibration_x, calibration_y, raw, features
    calibration.to_parquet(output / 'calibration_features.parquet')
    calibration_targets.to_parquet(output / 'calibration_targets.parquet')
    cal_scores = candidate_scores(models, calibration)
    thresholds, calibration_metrics = {'v2_frozen': parent_report['selected_threshold']}, {}
    cal_predictions = pd.DataFrame(index=calibration.index)
    for name, scores in cal_scores.items():
        if name == 'v2_frozen':
            m = grouped_metrics(calibration_targets.fraud_injected, scores, calibration_targets.network, thresholds[name])
        else:
            thresholds[name], m = grouped_operating_point(calibration_targets.fraud_injected, scores, calibration_targets.network)
        calibration_metrics[name] = m
        cal_predictions[name + '_score'], cal_predictions[name + '_flag'] = scores, scores >= thresholds[name]
        print({'stage': 'calibration', 'model': name, 'metrics': m}, flush=True)
    selected = select_candidate(calibration_metrics)
    cal_predictions.to_parquet(output / 'calibration_predictions.parquet')
    development = [path.relative_to(output).as_posix() for path in output.rglob('*') if path.is_file() and path.suffix != '.joblib']
    frozen = {**plan, 'selected_model': selected, 'selected_threshold': thresholds[selected], 'thresholds': thresholds,
              'calibration_metrics': calibration_metrics, 'sealed_before_test_generation': True,
              'models': {name + '.joblib': digest(output / (name + '.joblib')) for name in PARAMETERS},
              'development_files': {name: digest(output / name) for name in development}}
    write_json(output / 'freeze.json', frozen)
    del calibration, calibration_targets, cal_scores, cal_predictions
    gc.collect()
    replications, all_labels, all_scores, all_raw = [], [], {name: [] for name in thresholds}, []
    for seed in ROLES['test']:
        assert_frozen(root, output, frozen)
        raw, features, folder = materialize(root, output, seed, 'test', frozen)
        scores = candidate_scores(models, features)
        predictions = pd.DataFrame(index=features.index)
        metrics = {}
        for name, values in scores.items():
            predictions[name + '_score'], predictions[name + '_flag'] = values, values >= thresholds[name]
            metrics[name] = evaluate(raw.fraud_injected, values, thresholds[name])
            all_scores[name].append(values)
        predictions.to_parquet(folder / 'predictions.parquet')
        tail, _ = chronological_split(raw.sort_values(['timestamp', 'transaction_id'], kind='stable'))
        tail_ids = tail.index[tail.eq('test')]
        indexed = raw.set_index('transaction_id')
        item = {'seed': seed, 'rows': len(raw), 'positives': int(raw.fraud_injected.sum()),
                'selected_model': selected, 'all_rows_from_cold_start': True, 'used_for_selection': False,
                'all_rows_metrics': metrics,
                'final_period_metrics': {name: evaluate(indexed.loc[tail_ids].fraud_injected,
                    predictions.loc[tail_ids, name + '_score'], thresholds[name]) for name in scores},
                'all_rows_topologies': topology_metrics(raw, predictions[selected + '_flag']),
                'baseline_topologies': topology_metrics(raw, predictions['v2_frozen_flag'])}
        write_json(folder / 'report.json', item)
        replications.append(item)
        all_labels.append(raw.fraud_injected.to_numpy())
        all_raw.append(raw[['fraud_topology', 'fraud_injected']])
        print({'stage': 'test', 'seed': seed, 'selected': metrics[selected], 'baseline': metrics['v2_frozen']}, flush=True)
    labels = np.concatenate(all_labels)
    pooled = {name: evaluate(labels, np.concatenate(values), thresholds[name]) for name, values in all_scores.items()}
    test, baseline = pooled[selected], pooled['v2_frozen']
    adoption = bool(selected != 'v2_frozen' and calibration_metrics[selected]['network_precision_gate']
        and calibration_metrics[selected]['recall'] > calibration_metrics['v2_frozen']['recall']
        and test['both_90_targets_met'] and test['recall'] > baseline['recall'])
    report = {**FLAGS, 'version': 'v3', 'dataset': parent_report['dataset'], 'evaluation_kind': 'fresh_disjoint_network_same_generator_holdout',
              'prior_test_seen': False, 'independent_test': False, 'test_networks_unseen_before_freeze': True,
              'population': {'rows': len(labels), 'positives': int(labels.sum())}, 'feature_columns': COLUMNS,
              'splits': [{'name': 'train', 'records': train_count, 'positives': train_positives, 'start': None, 'end': None},
                         {'name': 'calibration', 'records': 200000, 'positives': 3000, 'start': None, 'end': None},
                         {'name': 'fresh_test', 'records': len(labels), 'positives': int(labels.sum()), 'start': None, 'end': None}],
              'selected_model': selected, 'selected_threshold': thresholds[selected], 'test_metrics': test,
              'all_model_results': [{'name': name, 'feature_scope': 'same_74_causal_features', 'metrics': m,
                    'calibration_metrics': calibration_metrics[name], 'threshold': thresholds[name]} for name, m in pooled.items()],
              'topologies': topology_metrics(pd.concat(all_raw, ignore_index=True), np.concatenate(all_scores[selected]) >= thresholds[selected]),
              'parent_analysis_id': parent['analysis_id'], 'replications': replications, 'network_roles': plan['network_roles'],
              'adoption_gate_passed': adoption, 'adoption_policy': ADOPTION,
              'real_fraud_precision': None, 'real_fraud_recall': None, 'system2_used': False,
              'limitations': ['Tamamen aynı yayıncı üreticisinden sentetik ağlardır; gerçek şirket veya farklı üretici aktarımı ölçülmez.',
                'Önceki V1/V2 sonuçları ve üretici senaryoları geliştirme öncesinde biliniyordu. Yeni tohum ayrımı bu bilgiyi ortadan kaldırmaz.',
                'Eğitim üç, kalibrasyon iki ayrı üretilmiş ağla genişletilmiştir; test beş farklı tohumdur. Ağ sayısı sınırlıdır.',
                'Özellik geçmişi ağ içinde yalnız daha eski etiketsiz kayıtlardan oluşur; sınıflandırıcı yeniden eğitilmez.',
                'Kaynak kalem, vergi, sipariş, mal kabul, OCR veya Türk mevzuatı doğrulaması sağlamaz.',
                'T2 uzmanı senaryo etiketini yalnız eğitim hedefi olarak kullanır; normal ve diğer türler bu hedefte 0 olur.',
                'Kabul kapısı sabit adayın yayına alınmasını kabul/reddeder; testten farklı aday veya eşik seçilmez.']}
    write_json(output / 'report.json', report)
    assert_frozen(root, output, frozen)
    manifest = register(root, output, 'synb2b_augmented_v3', [SOURCE_PATH, GENERATOR_PATH], CODE)
    verify(root, output)
    print({'analysis_id': manifest['analysis_id'], 'selected_model': selected, 'test_metrics': test,
           'baseline': baseline, 'adoption_gate_passed': adoption}, flush=True)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--task-type', choices=['CPU', 'GPU'], default='GPU')
    args = parser.parse_args()
    run(Path(__file__).resolve().parents[1], args.output, args.task_type)
