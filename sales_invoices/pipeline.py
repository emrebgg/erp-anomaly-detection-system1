"""Reproducible sales department prototype on the full UCI 502 snapshot."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .benchmark import run_controlled
from .detector import InvoiceDetector
from .ingest import SOURCE_PAGE, load, sha256
from .integrity import CODE, json_bytes, register, verify_run

BOUNDARIES = ('2010-12-01', '2011-09-01')


def partitions(lines: pd.DataFrame) -> dict[str, pd.DataFrame]:
    dates = lines.groupby('invoice_id', sort=False).invoice_date.agg(['min', 'max'])
    for boundary in BOUNDARIES:
        if ((dates['min'] < pd.Timestamp(boundary)) & (dates['max'] >= pd.Timestamp(boundary))).any():
            raise ValueError('Invoice crosses a chronological boundary')
    dates['partition'] = np.where(dates['min'] < pd.Timestamp(BOUNDARIES[0]), 'train',
                                  np.where(dates['min'] < pd.Timestamp(BOUNDARIES[1]), 'calibration', 'test'))
    result = {name: lines[lines.invoice_id.isin(dates.index[dates.partition == name])].copy()
              for name in ('train', 'calibration', 'test')}
    if any(frame.empty for frame in result.values()):
        raise ValueError('All chronological partitions must be nonempty')
    return result


def _save_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def run(root: Path, output: Path | None = None) -> dict:
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/sales_invoices_v1')
    if output.exists():
        if (output / 'manifest.json').exists():
            return verify_run(root, output)
        if any(output.iterdir()):
            raise ValueError('Incomplete run exists; use a new output directory, do not overwrite evidence')
    output.mkdir(parents=True, exist_ok=True)
    print('Loading pinned real sales source...', flush=True)
    lines, source = load(root)
    splits = partitions(lines)
    print({name: {'rows': len(frame), 'invoices': frame.invoice_id.nunique()}
           for name, frame in splits.items()}, flush=True)
    model = InvoiceDetector().fit(splits['train'], splits['calibration'])
    joblib.dump(model, output / 'model.joblib', compress=3)
    model_hash = sha256(output / 'model.joblib')
    plan = {
        'version': 'sales_invoices_v1', 'source_sha256': source['source_sha256'],
        'code': {path: sha256(root / path) for path in CODE},
        'model_sha256': model_hash, 'policy': model.policy,
        'partition_boundaries': list(BOUNDARIES),
        'train_used_for_context_and_if_fit': True, 'calibration_labels_used': False,
        'calibration_used_for_if_quantile_only': True, 'test_used_for_fit_or_threshold': False,
        'injections_used_for_fit_or_threshold': False, 'refit_after_test': False,
        'controlled_seed': 20261015, 'controlled_per_scenario': 80,
        'evaluation_kind': 'unlabelled_real_invoices_and_separate_controlled_changes',
    }
    _save_json(output / 'freeze.json', plan)
    print('Model and policy frozen; scoring real invoices...', flush=True)
    documents, line_frames, split_summary = [], [], []
    for name, frame in splits.items():
        docs, evidence = model.score(frame)
        docs['partition'] = name
        documents.append(docs.reset_index(drop=True))
        evidence['partition'] = name
        line_frames.append(evidence)
        split_summary.append({'name': name, 'rows': len(frame), 'invoices': len(docs),
                              'start': frame.invoice_date.min().isoformat(), 'end': frame.invoice_date.max().isoformat(),
                              'candidates': int(docs.flagged.sum()),
                              'product_context_supported_lines': int(evidence.price_history_count.ge(20).sum()),
                              'product_context_coverage': float(evidence.price_history_count.ge(20).mean())})
        print(split_summary[-1], flush=True)
    docs = pd.concat(documents, ignore_index=True)
    details = pd.concat(line_frames, ignore_index=True).sort_values(['source_sheet', 'source_row'])
    findings = Counter(finding['code'] for values in docs.loc[docs.partition == 'test', 'findings'] for finding in values)
    titles = {finding['code']: finding['title'] for values in docs.findings for finding in values}
    report = {
        'schema_version': 1,
        'dataset': {'name': 'UCI Online Retail II · gerçek satış satırları', 'source_url': SOURCE_PAGE,
                    'license': 'CC BY 4.0', 'currency': 'GBP', 'attribution': source['attribution'],
                    'description': 'Birleşik Krallık merkezli çevrim içi perakendeci; çok sayıda müşteri toptancı. 2009–2011.'},
        'population': {'rows': len(lines), 'invoices': int(lines.invoice_id.nunique()),
                       'products': int(lines.stock_code.nunique()),
                       'customers': int(lines.loc[lines.customer_id.ne(''), 'customer_id'].nunique()),
                       'cancellation_invoices': int(docs.is_cancellation.sum())},
        'partitions': split_summary, 'source': source, 'policy': model.policy,
        'candidate_count': int(docs.loc[docs.partition == 'test', 'flagged'].sum()),
        'total_candidate_count': int(docs.flagged.sum()),
        'findings_summary': [{'code': code, 'title': titles[code], 'invoices': count}
                             for code, count in findings.most_common()],
        'real_precision': None, 'real_recall': None, 'system2_used': False,
        'limitations': [
            'Kaynakta doğrulanmış anomali/hile etiketi yok; gerçek precision ve recall bilinmiyor.',
            'Bu tek şirket çevrim içi perakende verisidir; fabrika veya Türkiye satış süreçlerine genelleme doğrulanmadı.',
            'Kayıtlar fatura/iptal numarası ve kalemleridir; fatura görseli, fiş belgesi, KDV, iskonto, tahsilat ve muhasebe kaydı bulunmaz.',
            'C öneki iptal kaydıdır; negatif miktarlı iade/iptal kendi başına hile sayılmaz.',
            'Ürün fiyat ve miktar geçmişi yalnız eğitim döneminden alınır; toptan satış, fiyat değişimi ve promosyonlar inceleme uyarısı üretebilir.',
            'Eğitim dönemi skorları modelin kendi öğrenim verisidir; bağımsız performans ölçümü değildir.',
            'Skor sıralama içindir, hile olasılığı değildir. Uyarı yokluğu işlemin doğru olduğunu kanıtlamaz.',
            'Türk mevzuatı, gerçek mükerrer tahsilat, yetkisiz iskonto, eksik sevkiyat ve belge toplamı mutabakatı bu kaynakla sınanamaz.',
        ],
    }
    docs['channels_json'] = docs.channels.map(lambda value: json.dumps(value, ensure_ascii=False))
    docs['findings_json'] = docs.findings.map(lambda value: json.dumps(value, ensure_ascii=False))
    docs.drop(columns=['channels', 'findings']).to_parquet(output / 'documents.parquet', index=False)
    details.to_parquet(output / 'lines.parquet', index=False)
    _save_json(output / 'report.json', report)
    print('Scoring separate controlled changes...', flush=True)
    controlled = run_controlled(model, splits['test'], output / 'controlled')
    _save_json(output / 'controlled_report.json', controlled)
    # A reproducible stratified review invitation, never an invented label set.
    test_docs = docs.loc[docs.partition == 'test']
    samples = []
    for candidate, group in test_docs.groupby('flagged', sort=True):
        sample = group.sample(n=min(60, len(group)), random_state=20261015)
        selected = sample[['invoice_id']].copy()
        selected['stratum'] = 'candidate' if candidate else 'outside_queue'
        selected['population_in_stratum'] = len(group)
        selected['sample_in_stratum'] = len(sample)
        selected['label'] = ''
        selected['reviewer_id'] = ''
        selected['note'] = ''
        samples.append(selected)
    review = pd.concat(samples, ignore_index=True).sample(frac=1, random_state=42)
    review.to_csv(output / 'review_sample.csv', index=False)
    _save_json(output / 'review_protocol.json', {
        'version': 1, 'labels': ['anomaly', 'normal', 'uncertain', 'unassessable'],
        'sampling': 'seeded stratified 60 candidates + 60 outside queue, final period only',
        'sampling_weights_required_for_population_metrics': True,
        'reviewer_must_be_blinded_to_score_and_stratum': True,
        'independent_reviewers_required': 2, 'adjudicate_disagreements': True,
        'source_only_can_be_unassessable': True, 'labels_collected': 0,
    })
    if sha256(output / 'model.joblib') != model_hash or json_bytes(model.policy) != json_bytes(plan['policy']):
        raise ValueError('Frozen model or policy changed while scoring')
    manifest = register(root, output, source)
    verify_run(root, output)
    print({'analysis_id': manifest['analysis_id'], 'test_candidates': report['candidate_count'],
           'controlled_detection_rate': controlled['recall_on_injected_changes']}, flush=True)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    run(Path(__file__).resolve().parents[1], args.output)
