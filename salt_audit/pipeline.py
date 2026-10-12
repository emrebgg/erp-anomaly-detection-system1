"""Frozen, unlabeled analysis of the pinned genuine SAP SALT sales release."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .features import prepare_orders
from .ingest import obtain, sha256_file
from .model import (KEYS, NAMES, NUMERIC, REVIEW_FRACTION, calibrate, fit_model,
                    flag_scores, ordering_signal, score_batches)

VERSION = 'salt_sales_profiles_v2'
CODE = ['salt_audit/ingest.py', 'salt_audit/features.py', 'salt_audit/model.py', 'salt_audit/pipeline.py']
OUTPUT_FILES = ['models.joblib', 'orders.parquet', 'scores.parquet', 'validation_scores.parquet', 'protocol.json',
                'candidates.sqlite', 'freeze.json', 'report.json', 'report.md', 'sensitivity.json',
                'expert_review_sample.csv', 'expert_review_protocol.json']


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def verify_run(root: Path, output: Path | None = None):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/salt_audit/v2')
    manifest = read_json(output / 'run_manifest.json')
    if canonical_hash({key: value for key, value in manifest.items() if key != 'manifest_id'}) != manifest['manifest_id']:
        raise ValueError('SALT analysis manifest identity mismatch')
    if sha256_file(root / 'outputs/salt_audit/source_manifest.json') != manifest['source_manifest_sha256']:
        raise ValueError('SALT source manifest changed after analysis freeze')
    if set(manifest['files']) != set(OUTPUT_FILES):
        raise ValueError('SALT analysis file set differs from the recorded protocol')
    for name, expected in manifest['files'].items():
        if sha256_file(output / name) != expected:
            raise ValueError('SALT analysis checksum mismatch: ' + name)
    for name, expected in manifest['code_sha256'].items():
        if sha256_file(root / name) != expected:
            raise ValueError('SALT analysis code changed: ' + name + '; use a new version')
    source = read_json(root / 'outputs/salt_audit/source_manifest.json')
    if source['archive_sha256'] != manifest['source_archive_sha256']:
        raise ValueError('SALT source archive identity mismatch')
    for info in source['tables'].values():
        if sha256_file(root / info['path']) != info['sha256']:
            raise ValueError('SALT source table changed: ' + info['path'])
    report = read_json(output / 'report.json')
    frozen = read_json(output / 'freeze.json')
    expected_analysis = canonical_hash({'protocol': frozen, 'scores_sha256': manifest['files']['scores.parquet']})
    if manifest['analysis_id'] != expected_analysis or manifest['experiment_id'] != expected_analysis:
        raise ValueError('SALT experiment identity differs from the frozen model and scores')
    if report['analysis_id'] != manifest['analysis_id']:
        raise ValueError('SALT report identity mismatch')
    return manifest, report


def expert_sample(orders, scores, output):
    """Probability sample from both queue and non-queue, with no manufactured labels."""
    frame = orders[['document_id', 'partition']].join(scores[['candidate']])
    frame['stratum'] = frame.partition + ' | ' + frame.candidate.map({True: 'candidate', False: 'outside_queue'})
    samples, strata = [], []
    for stratum, group in frame.groupby('stratum', sort=True):
        n, size = len(group), min(30, len(group))
        ranked = group.assign(rank=group.document_id.map(lambda key: canonical_hash({'seed': 20261012, 'stratum': stratum, 'id': key})))
        selected = ranked.sort_values(['rank', 'document_id']).head(size).drop(columns='rank').copy()
        selected['inclusion_probability'], selected['design_weight'] = size / n, n / size
        for field in ['expert_anomaly_label', 'reviewer_id', 'reviewer_notes', 'evidence_sufficient']:
            selected[field] = ''
        samples.append(selected)
        strata.append({'stratum': stratum, 'population': n, 'sample': size, 'inclusion_probability': size / n})
    result = pd.concat(samples, ignore_index=True)
    result.to_csv(output / 'expert_review_sample.csv', index=False, encoding='utf-8-sig')
    protocol = {'seed': 20261012, 'sample_size': len(result), 'strata': strata,
                'labels_available': False, 'purpose': 'Independent process/data-quality review; not confirmed fraud.',
                'instructions': ['Researcher sample contains queue status; give reviewers source evidence without model scores.',
                                 'Review queue and non-queue cases independently before population estimates.',
                                 'Use inclusion weights; unweighted balanced-sample accuracy is not population performance.',
                                 'Distinguish unusual orders, source-extraction gaps, confirmed business errors and fraud.',
                                 'Source snapshots may not provide sufficient evidence; leave labels unresolved when necessary.']}
    (output / 'expert_review_protocol.json').write_text(json.dumps(protocol, indent=2), encoding='utf-8')
    return protocol


def sensitivity_probe(test, bundle, thresholds):
    sample = test.sample(min(1000, len(test)), random_state=20261012).copy()
    original = score_batches(sample, bundle)
    scenarios = {}
    for name in ['inflated_item_count', 'changed_category_combinations']:
        changed = sample.copy()
        if name == 'inflated_item_count':
            changed['log_items'] = np.log1p((np.expm1(sample.log_items) + 1) * 20)
        elif name == 'changed_category_combinations':
            changed['SHIPPINGCONDITION'] = '<CONTROLLED_UNSEEN_CODE>'
            changed['CUSTOMERPAYMENTTERMS'] = '<CONTROLLED_UNSEEN_CODE>'
        transformed = score_batches(changed, bundle)
        base_flags = flag_scores(original, thresholds).any(axis=1)
        new_flags = flag_scores(transformed, thresholds).any(axis=1)
        scenarios[name] = {'records': len(sample), 'baseline_flagged': int(base_flags.sum()),
                           'changed_flagged': int(new_flags.sum()), 'newly_flagged': int((new_flags & ~base_flags).sum()),
                           'changed_flag_fraction': float(new_flags.mean()),
                           'median_score_delta': {key: float((transformed[key] - original[key]).median()) for key in KEYS}}
    return {'kind': 'paired_controlled_feature_interventions', 'real_precision': None, 'real_recall': None,
            'baseline_normality_confirmed': False, 'used_for_selection': False, 'scenarios': scenarios,
            'note': 'Tests fixed-model responsiveness, not real anomaly accuracy. Edits are isolated feature probes, not complete accounting documents.'}


def run(root: Path):
    root = Path(root).resolve()
    output = root / 'outputs/salt_audit/v2'
    if (output / 'run_manifest.json').is_file():
        return verify_run(root, output)[1]
    if (output / 'freeze.json').exists():
        raise ValueError('A frozen incomplete run exists. Preserve it and use a new version; no silent refitting.')
    started = time.perf_counter()
    source = obtain(root)
    output.mkdir(parents=True, exist_ok=True)
    protocol = {'model_version': VERSION, 'unit': 'complete sales order',
                'source_manifest_sha256': sha256_file(root / 'outputs/salt_audit/source_manifest.json'),
                'source_archive_sha256': source['archive_sha256'],
                'fit_period': '2018 header-creation cohort in the published completed-order snapshot',
                'validation_period': '2019 header-creation cohort; fixed review-capacity calibration only',
                'test_period': '2020 header-creation cohort; excluded from fitting/calibration, previously inspected v1 workload',
                'timestamp_semantics': 'Item creation time is copied from header time by RelBench; not event/completion time.',
                'excluded_features': ['log_span_hours', 'log_header_item_gap_hours'],
                'point_in_time_historical_master_data_available': False,
                'review_fraction_per_detector': REVIEW_FRACTION, 'threshold_comparison': 'strict_greater',
                'fit_labels_used': False, 'real_anomaly_labels_available': False,
                'isolation_forest_fit_sample_cap': 100000, 'batch_size': 25000,
                'code_sha256': {name: sha256_file(root / name) for name in CODE}}
    (output / 'protocol.json').write_text(json.dumps(protocol, indent=2), encoding='utf-8')
    print('Loading verified SAP SALT source tables', flush=True)
    tables = {name.removesuffix('.parquet'): pd.read_parquet(root / info['path']) for name, info in source['tables'].items()}
    orders, orphans = prepare_orders(tables['salesdocument'], tables['salesdocumentitem'], tables['customer'], tables['address'])
    del tables
    if len(orphans):
        orphans.to_parquet(output / 'orphan_items.parquet', index=False)
        raise ValueError('Unexpected orphan items in the pinned RelBench release; investigate before model fitting')
    partitions = {name: orders.loc[orders.partition.eq(name)].copy() for name in ['train', 'validation', 'test']}
    print('Complete-order split: ' + str({key: len(frame) for key, frame in partitions.items()}), flush=True)
    if any(len(frame) < 100 for frame in partitions.values()):
        raise ValueError('Insufficient complete orders in predeclared calendar partitions')
    bundle = fit_model(partitions['train'])
    validation_scores = score_batches(partitions['validation'], bundle)
    thresholds = calibrate(validation_scores)
    bundle['thresholds'] = thresholds
    bundle['validation_reference'] = {key: np.sort(validation_scores[key].to_numpy()) for key in KEYS}
    model_path = output / 'models.joblib'
    joblib.dump(bundle, model_path)
    validation_scores.to_parquet(output / 'validation_scores.parquet')
    frozen = {**protocol, 'thresholds': thresholds, 'model_sha256': sha256_file(model_path),
              'validation_scores_sha256': sha256_file(output / 'validation_scores.parquet')}
    (output / 'freeze.json').write_text(json.dumps(frozen, indent=2), encoding='utf-8')
    print('Model and validation thresholds frozen. Scoring all original complete orders in 25k batches.', flush=True)
    raw_scores = score_batches(orders, bundle)
    flags = flag_scores(raw_scores, thresholds)
    scores = raw_scores.copy()
    for key in KEYS:
        scores[key + '_flag'] = flags[key]
    scores['data_quality_flag'] = orders.data_quality
    scores['candidate'] = flags.any(axis=1) | orders.data_quality
    scores['score'] = ordering_signal(raw_scores, validation_scores)
    scores['document_id'] = orders.document_id
    orders.to_parquet(output / 'orders.parquet', index=False)
    scores.to_parquet(output / 'scores.parquet', index=False)
    selected = orders.loc[scores.candidate, ['document_id', 'CREATIONTIMESTAMP', 'customer_id', 'item_count', 'partition']].copy()
    selected['created'] = selected.pop('CREATIONTIMESTAMP').astype('string')
    selected['score'] = scores.loc[selected.index, 'score']
    for key in KEYS:
        selected[key] = flags.loc[selected.index, key].astype(int)
    selected['data_quality'] = orders.loc[selected.index, 'data_quality'].astype(int)
    selected['channels'] = [json.dumps([key for key in [*KEYS, 'data_quality'] if row[key]]) for _, row in selected.iterrows()]
    with sqlite3.connect(output / 'candidates.sqlite') as connection:
        selected.to_sql('candidates', connection, if_exists='fail', index=False)
        connection.execute('CREATE UNIQUE INDEX candidate_id ON candidates(document_id)')
        connection.execute('CREATE INDEX candidate_rank ON candidates(score DESC, document_id)')
        for key in [*KEYS, 'data_quality']:
            connection.execute(f'CREATE INDEX channel_{key} ON candidates({key},score DESC,document_id)')
    sensitivity = sensitivity_probe(partitions['test'], bundle, thresholds)
    (output / 'sensitivity.json').write_text(json.dumps(sensitivity, indent=2), encoding='utf-8')
    sample_protocol = expert_sample(orders, scores, output)
    partition_rows = []
    for name, group in orders.groupby('partition', sort=True):
        partition_rows.append({'name': name, 'orders': len(group), 'start': str(group.CREATIONTIMESTAMP.min()),
                               'end': str(group.available_at.max()), 'candidates': int(scores.loc[group.index, 'candidate'].sum()),
                               'by_detector': {key: int(scores.loc[group.index, key + '_flag'].sum()) for key in [*KEYS, 'data_quality']}})
    report = {'dataset': {'name': 'SAP SALT · gerçek satış siparişleri',
                          'source_url': 'https://github.com/SAP-samples/salt',
                          'license': source['provenance']['license'],
                          'description': 'SAP müşteri ERP sisteminden anonim satış tabloları; yayımlanmış RelBench dağıtımı.'},
              'population': {'orders': source['tables']['salesdocument.parquet']['rows'],
                             'items': source['tables']['salesdocumentitem.parquet']['rows'],
                             'customers': source['tables']['customer.parquet']['rows'],
                             'addresses': source['tables']['address.parquet']['rows']},
              'candidate_count': len(selected), 'source_integrity_verified': True,
              'real_precision': None, 'real_recall': None, 'labels_available': False,
              'detectors': [{'key': key, 'name': NAMES[key], 'threshold': thresholds.get(key)} for key in [*KEYS, 'data_quality']],
              'partitions': partition_rows, 'validation_policy': protocol,
              'expert_sample': {'size': sample_protocol['sample_size'], 'labels_available': False},
              'source_manifest_sha256': protocol['source_manifest_sha256'],
              'model_sha256': frozen['model_sha256'], 'model_unchanged_after_scoring': sha256_file(model_path) == frozen['model_sha256'],
              'runtime_seconds': round(time.perf_counter() - started, 2),
              'sensitivity': sensitivity,
              'limitations': ['Gerçek anomali/hile etiketi yok; aday sayısı doğrulanmış hata sayısı değildir.',
                              'Skor sabit doğrulama dağılımına göre sıralama sinyalidir; hile olasılığı değildir.',
                              'Bölümler sipariş oluşturulma yılına göredir; tamamlanmış siparişlerin yayımlanmış anlık görüntüsü kullanılır, tarihsel canlı veri değildir.',
                              'Kalem zamanı başlıktan kopyalanır; kaynakta bağımsız kalem/olay süresi yoktur. İki süre değişkeni modelden çıkarıldı.',
                              '0 gibi sayısal kodlar kategoriktir; tutar veya eksik kayıt olarak yorumlanmaz.',
                              'Sipariş büyüklüğü/çeşitliliği ve alan birliktelikleri incelenir. Fatura tutarı, vergi, iskonto, onay ve ödeme logu yoktur.',
                              'Müşteri/adres tablosu yayımlanan ana veri görüntüsüdür; sipariş anındaki ana veri sürümü bilinmez.',
                              'Tüm tamamlanmış kayıtların geriye dönük denetimi; çevrim içi erken uyarı değildir.',
                              'Tek anonim işletme; başka şirkette başarı veya hukuki/mevzuat hükmü ölçülmedi.',
                              'RelBench işlenmiş dağıtımı 2.319.540 kalem içerir; SAP makalesindeki 2.319.944 ile aynı satır sayısı değildir.']}
    # Avoid a circular hash: bind report via its hash, and assign analysis ID only in the run manifest.
    report['analysis_id'] = canonical_hash({'protocol': frozen, 'scores_sha256': sha256_file(output / 'scores.parquet')})
    text = '# Gerçek SAP satış verisi — System 1\n\n'
    text += f"{report['population']['orders']:,} satış siparişi, {report['population']['items']:,} kalem; {len(selected):,} inceleme adayı.\n\n"
    text += 'Kaynak: [SAP SALT](https://github.com/SAP-samples/salt), yayıncının duyurduğu RelBench dağıtımı. Ticari olmayan araştırma/öğretim; veri Git üzerinden dağıtılmaz.\n\n'
    text += '| Bölüm | Sipariş | Aday |\n|---|---:|---:|\n' + '\n'.join(f"| {row['name']} | {row['orders']} | {row['candidates']} |" for row in partition_rows)
    text += '\n\nHer dedektörün eşik değeri yalnız 2019 doğrulamasındaki %0,5 inceleme bütçesinden gelir; 2020 ile eşik ayarlanmaz. Gerçek precision/recall hesaplanmadı.\n\n'
    text += '\n'.join('- ' + item for item in report['limitations'])
    text += f"\n\nBağımsız inceleme için {sample_protocol['sample_size']} kayıtlık ağırlıklı örneklem hazır; karar alanları boştur.\n"
    text += '\nKontrollü özellik müdahalesi yalnız model duyarlılığıdır; gerçek hata doğruluğu değildir. Ayrıntı: sensitivity.json.\n'
    (output / 'report.md').write_text(text, encoding='utf-8')
    (output / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    # The stable experiment ID is derived without the report's self-reference.
    manifest = {'analysis_id': report['analysis_id'], 'experiment_id': report['analysis_id'],
                'source_manifest_sha256': protocol['source_manifest_sha256'],
                'source_archive_sha256': source['archive_sha256'],
                'code_sha256': protocol['code_sha256'],
                'files': {name: sha256_file(output / name) for name in OUTPUT_FILES}}
    manifest['manifest_id'] = canonical_hash(manifest)
    (output / 'run_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    if not report['model_unchanged_after_scoring']:
        raise ValueError('Frozen model changed during scoring')
    return report


if __name__ == '__main__':
    result = run(Path(__file__).resolve().parents[1])
    print(json.dumps({key: result[key] for key in ['analysis_id', 'population', 'candidate_count', 'runtime_seconds']}, indent=2))
