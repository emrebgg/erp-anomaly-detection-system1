"""Train/calibrate/freeze, then first final-period score on external synthetic labels."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import time

import joblib
import numpy as np
import pandas as pd

from .features import FEATURE_COLUMNS, build_features
from .integrity import register, verify, write_json
from .metrics import evaluate, operating_point, supplier_bootstrap
from .models import PARAMETERS, InvoiceClassifier
from .source import SOURCE_PATH, SOURCE_PAGE, SOURCE_SHA256, TOPOLOGIES, chronological_split, digest, load, obtain

CODE = [f'invoice_benchmark/{name}.py' for name in ('source', 'features', 'metrics', 'models', 'integrity', 'pipeline')]
LIMITATIONS = [
    'Tamamen yayıncı tarafından üretilmiş sentetik B2B fatura/ödeme ağıdır; gerçek şirket veya doğrulanmış hile başarısı değildir.',
    'Beş etiketli tür yayıncının enjeksiyon mekanizmalarıdır. Özellikler bu iş senaryolarından esinlenir; aynı üreticide yüksek sonuç başka şirkete aktarım kanıtı olmaz.',
    'Fatura toplamı, kalem miktarı, KDV, iskonto onayı ve sevkiyat alanları yoktur; bu kaynağın sonucu bu kontrolleri doğrulamaz.',
    'Özellikle 1 günlük ödeme vadesi ve belirgin banka değişimi kolay üretilmiş imzalardır. Üretici kısayolları gerçek hayata göre görevi kolaylaştırır.',
    'Aynı ağdaki alıcı/satıcılar zaman bölümlerinde tekrar görülür; bağımsız şirket veya tamamen yeni satıcı testi değildir.',
    'Geçmiş yalnız kesin olarak daha eski ham olaylarla güncellenir; kalibrasyon/testte geçmiş güncellemesi etiket veya model yeniden eğitimi içermez.',
    'Yakın mükerrer ilişkiler hedefin bir parçası olduğundan silinmez; geçmiş kaynak işlem daha önceki dönemde bulunabilir.',
    'Model skoru kalibre edilmiş hile olasılığı değildir. Eşik ve aday seçimi yalnız kalibrasyonda yapılır; doğrulama sonuçları seçim nedeniyle iyimser olabilir.',
    'Supplier bootstrap yalnız sabit modelin örnekleme değişkenliğini özetler; ortak alıcı etkisi, farklı şirket ve model seçimi belirsizliği kapsanmaz.',
]


def choose(results):
    def key(name):
        row = results[name]
        return (row['both_90_targets_met'], row['precision'] is not None and row['precision'] >= .9,
                row['recall'] or 0 if row['precision'] is not None and row['precision'] >= .9 else row['f1'] or 0,
                row['f1'] or 0, row['average_precision'] or 0, name)
    return max(results, key=key)


def run(root, output=None, task_type='GPU'):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/synb2b_v1').resolve()
    if (output / 'manifest.json').exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Preserve unfinished invoice experiment; select a new output directory')
    source = obtain(root)
    frame = load(source)
    assignment, split_summary = chronological_split(frame)
    plan = {'version': 'v1', 'dataset': 'synb2b_v1', 'code': {name: digest(root / name) for name in CODE},
            'source': {SOURCE_PATH: SOURCE_SHA256}, 'parameters': PARAMETERS, 'task_type': task_type,
            'features': list(FEATURE_COLUMNS), 'classifier_fit_train_only': True,
            'selection_calibration_only': True, 'test_used_for_selection': False, 'strict_past_history': True,
            'split_summary': split_summary,
            'selection_policy': 'Per-model calibration precision >=0.90 with >=10 TP: maximize recall, then F1/precision/cutoff; fallback maxF1. Choose both P/R>=.90 first, then precision gate/recall/F1/AP. No refit.',
            'environment': {'python': platform.python_version(), 'system': platform.system(),
                            'packages': {name: importlib.metadata.version(name) for name in ('numpy', 'pandas', 'scikit-learn', 'catboost', 'pyarrow')}}}
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / 'plan.json', plan)
    print('SynB2B split preflight: ' + str(split_summary), flush=True)
    # Projection is explicit. Labels, source age, row-order IDs, and topology
    # annotations cannot reach the streaming feature builder.
    predictors = ['transaction_id', 'timestamp', 'buyer_id', 'supplier_id', 'amount', 'payment_terms_days',
                  'supplier_bank_account', 'supplier_category', 'buyer_country']
    started = time.monotonic()
    features = build_features(frame[predictors].copy())
    if features.index.tolist() != frame.transaction_id.tolist() or list(features.columns) != list(FEATURE_COLUMNS):
        raise ValueError('Invoice feature alignment or allowlist changed')
    labels = frame.set_index('transaction_id').fraud_injected
    ids = {name: assignment.index[assignment.eq(name)] for name in ('train', 'calibration', 'test')}
    features.loc[ids['train']].to_parquet(output / 'train_features.parquet')
    features.loc[ids['calibration']].to_parquet(output / 'calibration_features.parquet')
    assignment.to_frame().to_parquet(output / 'splits.parquet')
    print(f'Causal invoice features ready: {len(features)} rows, {len(features.columns)} predictors, {time.monotonic()-started:.1f}s', flush=True)
    calibration_predictions = pd.DataFrame(index=ids['calibration'])
    calibration_results, thresholds, durations = {}, {}, {}
    for name in PARAMETERS:
        before = time.monotonic()
        model = InvoiceClassifier(name, task_type).fit(features.loc[ids['train']], labels.loc[ids['train']])
        scores = model.scores(features.loc[ids['calibration']])
        threshold, result = operating_point(labels.loc[ids['calibration']], scores)
        thresholds[name], calibration_results[name] = threshold, result
        calibration_predictions[name + '_score'] = scores
        calibration_predictions[name + '_flag'] = scores >= threshold
        joblib.dump(model, output / (name + '.joblib'), compress=3)
        durations[name] = time.monotonic() - before
        print({'model': name, 'calibration': result, 'seconds': round(durations[name], 2)}, flush=True)
    selected = choose(calibration_results)
    calibration_predictions.to_parquet(output / 'calibration_predictions.parquet')
    frozen = {**plan, 'selected_model': selected, 'selected_threshold': thresholds[selected],
              'thresholds': thresholds, 'calibration_results': calibration_results,
              'models': {name + '.joblib': digest(output / (name + '.joblib')) for name in PARAMETERS},
              'development_files': {name: digest(output / name) for name in ('train_features.parquet', 'calibration_features.parquet', 'splits.parquet', 'calibration_predictions.parquet')}}
    write_json(output / 'freeze.json', frozen)
    if plan['code'] != {name: digest(root / name) for name in CODE}:
        raise ValueError('Invoice experiment code changed before freeze')
    print('Model and cutoffs frozen. First final-period predictions now begin.', flush=True)
    test_x, test_y = features.loc[ids['test']], labels.loc[ids['test']]
    events = frame.set_index('transaction_id').loc[ids['test']]
    predictions = pd.DataFrame(index=ids['test'])
    all_results = []
    for name in PARAMETERS:
        model = joblib.load(output / (name + '.joblib'))
        scores = model.scores(test_x)
        predictions[name + '_score'], predictions[name + '_flag'] = scores, scores >= thresholds[name]
        all_results.append({'name': name, 'feature_scope': 'row_only' if name == 'row_catboost' else 'strict_past_history',
                            'metrics': evaluate(test_y, scores, thresholds[name]),
                            'calibration_metrics': calibration_results[name], 'threshold': thresholds[name],
                            'training_seconds': durations[name]})
    primary_scores = predictions[selected + '_score']
    primary_flags = predictions[selected + '_flag']
    primary = evaluate(test_y, primary_scores, thresholds[selected])
    primary['supplier_cluster_intervals95'] = supplier_bootstrap(test_y, primary_flags, events.supplier_id)
    topologies = []
    for code in TOPOLOGIES:
        mask = events.fraud_topology.eq(code)
        tp, count = int(primary_flags[mask].sum()), int(mask.sum())
        topologies.append({'code': code, 'positives': count, 'tp': tp, 'fn': count - tp,
                           'recall': tp / count if count else None})
    predictions.to_parquet(output / 'predictions.parquet')
    test_x.to_parquet(output / 'features.parquet')
    events.to_parquet(output / 'events.parquet')
    report = {'version': 'v1', 'dataset': {'name': 'SynB2B-Fraud · yayıncı etiketli sentetik fatura/ödeme ağı',
               'source_url': SOURCE_PAGE, 'doi': '10.5281/zenodo.21668281', 'license': 'CC BY 4.0', 'synthetic': True,
               'attribution': 'Abhishek Sharma (2026), SynB2B-Fraud v1.0'},
              'population': {'rows': len(frame), 'positives': int(labels.sum())}, 'splits': split_summary['partitions'],
              'split_audit': split_summary, 'selected_model': selected, 'selected_threshold': thresholds[selected],
              'test_metrics': primary, 'all_model_results': all_results, 'topologies': topologies,
              'feature_columns': list(FEATURE_COLUMNS), 'labels_origin': 'publisher_injected_synthetic_topologies',
              'evaluation_kind': 'external_publisher_labelled_synthetic_temporal_holdout',
              'test_used_for_selection': False, 'real_fraud_precision': None, 'real_fraud_recall': None,
              'system2_used': False, 'limitations': LIMITATIONS}
    write_json(output / 'report.json', report)
    if plan['code'] != {name: digest(root / name) for name in CODE}:
        raise ValueError('Invoice benchmark code changed after freeze')
    for name, wanted in frozen['models'].items():
        if digest(output / name) != wanted:
            raise ValueError('Invoice model changed after freeze')
    manifest = register(root, output, 'synb2b_v1', [SOURCE_PATH], CODE)
    verify(root, output)
    print({'analysis_id': manifest['analysis_id'], 'selected_model': selected, 'test_metrics': primary}, flush=True)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--task-type', choices=['CPU', 'GPU'], default='GPU')
    args = parser.parse_args()
    run(Path(__file__).resolve().parents[1], args.output, args.task_type)
