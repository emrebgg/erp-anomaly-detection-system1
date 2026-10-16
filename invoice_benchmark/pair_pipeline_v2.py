"""Pair-context development on seen data, then fixed-model fresh-seed robustness."""
import argparse
import gc
import importlib.metadata
import json
from pathlib import Path
import platform
import time

import joblib
import numpy as np
import pandas as pd

from .features import FEATURE_COLUMNS, RAW_FIELDS, build_features
from .integrity import register, verify as verify_parent, write_json
from .metrics import evaluate, operating_point, supplier_bootstrap
from .pair_features_v2 import PAIR_COLUMNS, build_pair_features
from .pair_integrity_v2 import verify
from .pair_models_v2 import COLUMNS, PARAMETERS, PairClassifier
from .pair_protocol_v2 import CODE, GENERATOR_PATH, GENERATOR_SHA256, REPLICA_ARGS, SEEDS
from .pair_replication_v2 import generate, obtain_generator
from .pipeline import LIMITATIONS, choose
from .source import SOURCE_PATH, SOURCE_SHA256, TOPOLOGIES, chronological_split, digest, load

PROTOCOL = {'prior_test_seen': True, 'independent_test': False, 'classifier_fit_train_only': True,
            'selection_calibration_only': True, 'replicas_used_for_selection': False,
            'strict_past_history': True, 'replicas_generated_after_freeze': True}


def predictors(frame):
    return frame.loc[:, ['transaction_id', *RAW_FIELDS]].copy()


def topology_metrics(frame, flags):
    rows = []
    for name in TOPOLOGIES:
        mask = frame.fraud_topology.eq(name).fillna(False).to_numpy(dtype=bool)
        selected = np.asarray(flags, dtype=bool)[mask]
        rows.append({'code': name, 'positives': int(mask.sum()), 'tp': int(selected.sum()),
                     'fn': int((~selected).sum()), 'recall': float(selected.mean()) if len(selected) else None})
    return rows


def score_all(frame, features, models, thresholds):
    result, metrics = pd.DataFrame(index=features.index), {}
    labels = frame.set_index('transaction_id').loc[features.index].fraud_injected.to_numpy()
    for name, model in models.items():
        values = model.scores(features)
        result[name + '_score'], result[name + '_flag'] = values, values >= thresholds[name]
        metrics[name] = evaluate(labels, values, thresholds[name])
    return result, metrics


def run(root, output=None, task_type='GPU'):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/synb2b_pairs_v2').resolve()
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Preserve incomplete pair-context experiment; use another output directory')
    parent_output = root / 'outputs/synb2b_v1'
    parent = verify_parent(root, parent_output)
    parent_report = json.loads((parent_output / 'report.json').read_text(encoding='utf8'))
    parent_freeze = json.loads((parent_output / 'freeze.json').read_text(encoding='utf8'))
    obtain_generator(root)
    frame = load(root / SOURCE_PATH)
    assignment, split_audit = chronological_split(frame)
    code = {name: digest(root / name) for name in CODE}
    sources = {SOURCE_PATH: SOURCE_SHA256, GENERATOR_PATH: GENERATOR_SHA256}
    parent_model_name = parent_report['selected_model'] + '.joblib'
    plan = {**PROTOCOL, 'version': 'v2', 'code': code, 'source': sources, 'features': COLUMNS,
            'parameters': PARAMETERS, 'task_type': task_type, 'parent_analysis_id': parent['analysis_id'],
            'parent_manifest_sha256': digest(parent_output / 'manifest.json'),
            'parent_model': {'name': parent_model_name, 'sha256': parent['artifacts'][parent_model_name]},
            'replica_seeds': list(SEEDS), 'replica_arguments': REPLICA_ARGS,
            'replica_scope': 'fresh synthetic networks, same publisher generator; all rows from cold start and final 20% reported',
            'split_audit': split_audit, 'environment': {'python': platform.python_version(), 'system': platform.system(),
                'packages': {name: importlib.metadata.version(name) for name in ('numpy', 'pandas', 'scikit-learn', 'catboost', 'pyarrow')}},
            'selection_policy': parent_freeze['selection_policy'],
            'target_policy': 'binary fraud_injected; multiclass candidate uses topology only as training target'}
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / 'plan.json', plan)
    started = time.monotonic()
    pair, evidence = build_pair_features(predictors(frame))
    base = pd.concat([pd.read_parquet(parent_output / name) for name in (
        'train_features.parquet', 'calibration_features.parquet', 'features.parquet')]).loc[frame.transaction_id, FEATURE_COLUMNS]
    features = base.join(pair).loc[:, COLUMNS]
    if not features.index.equals(pair.index) or features.index.duplicated().any():
        raise ValueError('Pair-context feature alignment changed')
    labels = frame.set_index('transaction_id').fraud_injected
    classes = frame.set_index('transaction_id').fraud_topology.map({name: index + 1 for index, name in enumerate(TOPOLOGIES)}).fillna(0).astype(int)
    ids = {name: assignment.index[assignment.eq(name)] for name in ('train', 'calibration', 'test')}
    print({'stage': 'features_ready', 'rows': len(features), 'features': len(COLUMNS), 'seconds': round(time.monotonic() - started, 2)}, flush=True)
    models = {'v1_frozen': joblib.load(parent_output / parent_model_name)}
    thresholds = {'v1_frozen': parent_report['selected_threshold']}
    for name in PARAMETERS:
        before = time.monotonic()
        target = classes if name == 'pair_multiclass_d6' else labels
        models[name] = PairClassifier(name, task_type).fit(features.loc[ids['train']], target.loc[ids['train']])
        joblib.dump(models[name], output / (name + '.joblib'), compress=3)
        print({'stage': 'fit', 'model': name, 'seconds': round(time.monotonic() - before, 2)}, flush=True)
    calibration, calibration_metrics = pd.DataFrame(index=ids['calibration']), {}
    for name, model in models.items():
        values = model.scores(features.loc[ids['calibration']])
        if name != 'v1_frozen':
            thresholds[name], calibration_metrics[name] = operating_point(labels.loc[ids['calibration']], values)
        else:
            calibration_metrics[name] = evaluate(labels.loc[ids['calibration']], values, thresholds[name])
        calibration[name + '_score'], calibration[name + '_flag'] = values, values >= thresholds[name]
        print({'stage': 'calibration', 'model': name, 'metrics': calibration_metrics[name]}, flush=True)
    selected = choose(calibration_metrics)
    calibration.to_parquet(output / 'calibration_predictions.parquet')
    features.loc[ids['train']].to_parquet(output / 'train_features.parquet')
    features.loc[ids['calibration']].to_parquet(output / 'calibration_features.parquet')
    frozen = {**plan, 'selected_model': selected, 'selected_threshold': thresholds[selected], 'thresholds': thresholds,
              'calibration_results': calibration_metrics,
              'models': {name + '.joblib': digest(output / (name + '.joblib')) for name in PARAMETERS},
              'development_files': {name: digest(output / name) for name in ('plan.json', 'train_features.parquet',
                  'calibration_features.parquet', 'calibration_predictions.parquet')}}
    write_json(output / 'freeze.json', frozen)
    print({'stage': 'frozen_before_seen_test_and_fresh_generation', 'selected': selected}, flush=True)
    if code != {name: digest(root / name) for name in CODE}:
        raise ValueError('Pair-context code changed before scoring')
    predictions, test_results = score_all(frame, features.loc[ids['test']], models, thresholds)
    predictions.to_parquet(output / 'predictions.parquet')
    features.loc[ids['test']].to_parquet(output / 'features.parquet')
    evidence.loc[ids['test']].to_parquet(output / 'pair_evidence.parquet')
    final = frame.set_index('transaction_id').loc[ids['test']].reset_index()
    primary = {**test_results[selected], 'supplier_cluster_intervals95': supplier_bootstrap(
        final.fraud_injected, predictions[selected + '_flag'], final.supplier_id)}
    replications = []
    for seed in SEEDS:
        before = time.monotonic()
        replica = generate(root, seed)
        folder = output / 'replicas' / str(seed)
        folder.mkdir(parents=True)
        replica.to_parquet(folder / 'source.parquet', index=False)
        raw = predictors(replica)
        replica_pairs, _ = build_pair_features(raw)
        replica_features = build_features(raw).join(replica_pairs).loc[:, COLUMNS]
        replica_predictions, replica_metrics = score_all(replica, replica_features, models, thresholds)
        replica_features.to_parquet(folder / 'features.parquet')
        replica_predictions.to_parquet(folder / 'predictions.parquet')
        replica_split, _ = chronological_split(replica)
        tail_ids = replica_split.index[replica_split.eq('test')]
        indexed = replica.set_index('transaction_id')
        tail_metrics = {name: evaluate(indexed.loc[tail_ids].fraud_injected,
                                       replica_predictions.loc[tail_ids, name + '_score'], thresholds[name]) for name in models}
        item = {'seed': seed, 'rows': len(replica), 'positives': int(replica.fraud_injected.sum()),
                'source_sha256': digest(folder / 'source.parquet'), 'all_rows_metrics': replica_metrics,
                'final_period_metrics': tail_metrics, 'selected_model': selected,
                'all_rows_topologies': topology_metrics(replica, replica_predictions[selected + '_flag']),
                'baseline_topologies': topology_metrics(replica, replica_predictions['v1_frozen_flag']),
                'all_rows_from_cold_start': True, 'used_for_selection': False}
        write_json(folder / 'report.json', item)
        replications.append(item)
        print({'stage': 'replica', 'seed': seed, 'selected': replica_metrics[selected],
               'baseline': replica_metrics['v1_frozen'], 'seconds': round(time.monotonic() - before, 2)}, flush=True)
        del replica_features, replica_predictions, replica_pairs, raw
        gc.collect()
    all_results = [{'name': name, 'feature_scope': 'frozen_v1_52' if name == 'v1_frozen' else 'past_only_pair_context_74',
                    'metrics': test_results[name], 'calibration_metrics': calibration_metrics[name],
                    'threshold': thresholds[name]} for name in models]
    report = {**PROTOCOL, 'version': 'v2', 'dataset': parent_report['dataset'], 'evaluation_kind': 'seen_test_development_and_fresh_same_generator_robustness',
              'population': parent_report['population'], 'splits': parent_report['splits'], 'feature_columns': COLUMNS,
              'selected_model': selected, 'selected_threshold': thresholds[selected], 'test_metrics': primary,
              'all_model_results': all_results, 'topologies': topology_metrics(final, predictions[selected + '_flag']),
              'parent_analysis_id': parent['analysis_id'], 'replications': replications,
              'real_fraud_precision': None, 'real_fraud_recall': None, 'system2_used': False,
              'limitations': [*LIMITATIONS, 'V2 özellikleri v1 hataları görüldükten sonra geliştirildi. Aynı son 20.000 kayıt yeni kör test değildir.',
                              'Beş yeni tohum aynı üreticinin sentetik ağlarıdır; yeni şirket veya gerçek hile doğrulaması değildir.',
                              'Yeni ağların tüm kayıtları soğuk başlangıçtan ve son %20 dönemi ayrı raporlanır. Modeller/eşikler bu ağlar görülmeden sabitlenir.']}
    write_json(output / 'report.json', report)
    if code != {name: digest(root / name) for name in CODE}:
        raise ValueError('Pair-context code changed after freeze')
    for name, expected in {**frozen['models'], **frozen['development_files']}.items():
        if digest(output / name) != expected:
            raise ValueError('Pair-context model changed after freeze')
    manifest = register(root, output, 'synb2b_pairs_v2', [SOURCE_PATH, GENERATOR_PATH], CODE)
    verify(root, output)
    print({'analysis_id': manifest['analysis_id'], 'selected_model': selected, 'seen_test_metrics': primary}, flush=True)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--task-type', choices=['CPU', 'GPU'], default='GPU')
    args = parser.parse_args()
    run(Path(__file__).resolve().parents[1], args.output, args.task_type)
