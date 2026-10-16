"""Fixed price-context candidates; calibration-only workload, seen-period development."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

import joblib
import pandas as pd

from .ingest import sha256
from .integrity_v2 import verify_run as verify_parent
from .integrity_v3 import CODE, register, verify_run
from .pipeline_v2 import pack, unpack, write_json
from .price_benchmark_v3 import old_scenarios, paired_prices
from .price_calibration_v3 import InvoicePriceCalibration, enrich_documents
from .price_levels_v3 import SupportedPriceLevels
from .price_quantiles_v3 import ConditionalPriceQuantiles

BUDGETS = (0.005, 0.01, 0.02, 0.05)
PRIMARY = 'supported_levels'


def run(root, output=None, task_type='GPU'):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/sales_invoices_v3').resolve()
    if (output / 'manifest.json').exists():
        return verify_run(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Incomplete v3 run exists; preserve it and select another output')
    parent_output = root / 'outputs/sales_invoices_v2'
    parent = verify_parent(root, parent_output)
    lines = pd.read_parquet(parent_output / 'lines.parquet')
    baseline = unpack(pd.read_parquet(parent_output / 'documents.parquet'))
    train = lines[lines.partition.eq('train')]
    calibration_lines = lines[lines.partition.eq('calibration')]
    calibration_docs = baseline[baseline.partition.eq('calibration')]
    print('Fitting fixed price candidates on training invoices only...', flush=True)
    models = {'supported_levels': SupportedPriceLevels().fit(train),
              'conditional_quantiles': ConditionalPriceQuantiles(task_type=task_type).fit(train)}
    print('Calibrating incremental capacity from unflagged calibration invoices...', flush=True)
    calibrations, initial_scores = {}, {}
    for name, model in models.items():
        scores = model.score_lines(calibration_lines)
        initial_scores[name] = scores
        calibrations[name] = {budget: InvoicePriceCalibration(budget).fit(scores, calibration_docs)
                              for budget in BUDGETS}
    output.mkdir(parents=True, exist_ok=True)
    for filename in ('model.joblib', 'guardrails.joblib'):
        shutil.copyfile(parent_output / filename, output / filename)
    joblib.dump({'models': models, 'calibrations': calibrations}, output / 'price_models.joblib', compress=3)
    inherited = json.loads((parent_output / 'report.json').read_text(encoding='utf-8'))
    price_policy = {'primary_model': PRIMARY, 'primary_budget': 0.01,
                    'selection': 'Primary supported levels and 1% incremental calibration budget declared before this run; no test or injection selection',
                    'sensitivity_budgets': list(BUDGETS),
                    'models': {name: model.policy for name, model in models.items()},
                    'calibration': {name: {str(b): c.policy for b, c in values.items()}
                                    for name, values in calibrations.items()}}
    policy = {**inherited['policy'], 'price_context': price_policy}
    freeze = {'version': 'v3', 'parent_analysis_id': parent['analysis_id'], 'policy': policy,
              'code': {path: sha256(root / path) for path in CODE},
              **{name + '_sha256': sha256(output / name)
                 for name in ('model.joblib', 'guardrails.joblib', 'price_models.joblib')},
              'prior_test_seen': True, 'independent_test': False, 'base_model_refitted': False,
              'price_models_fit_training_only': True, 'thresholds_calibration_only': True,
              'model_selected_using_test': False, 'primary_budget': 0.01, 'primary_model': PRIMARY,
              'controlled_selection_seed': 20261016, 'paired_price_sources': 80,
              'paired_price_factors': [0.2, 1 / 3, 0.5, 2 / 3, 0.8, 1.25, 1.5, 2, 3, 5]}
    write_json(output / 'freeze.json', freeze)
    print('Models and capacity cutoffs frozen; now scoring the previously seen final period...', flush=True)
    original_scores, primary_lines, experiment_models = {}, None, []
    for name, model in models.items():
        frames = [model.score_lines(lines[lines.partition.eq('train')]), initial_scores[name],
                  model.score_lines(lines[lines.partition.eq('test')])]
        scores = pd.concat(frames, ignore_index=True)
        scores.to_parquet(output / f'price_scores_{name}.parquet', index=False)
        original_scores[name] = {budget: calibration.score(scores)
                                 for budget, calibration in calibrations[name].items()}
        if name == PRIMARY:
            primary_lines = original_scores[name][0.01]
        coverage = []
        for partition in ('train', 'calibration', 'test'):
            source = lines[lines.partition.eq(partition)]
            scored = scores[scores.row_id.isin(source.row_id)]
            coverage.append({'partition': partition, 'rows': len(scored),
                             'supported_lines': int(scored.price_supported.sum()),
                             'coverage': float(scored.price_supported.mean())})
        experiment_models.append({'name': name, 'title': 'Tekrarlanan ürün/miktar fiyat seviyeleri' if name == PRIMARY else 'CatBoost koşullu fiyat aralığı',
                                  'primary': name == PRIMARY, 'policy': model.policy,
                                  'coverage': coverage, 'operating_points': []})
    # Join by immutable source row ID, never positional assumptions between partitions.
    augmented = lines.merge(primary_lines.drop(columns='invoice_id'), on='row_id', validate='one_to_one', sort=False)
    augmented.to_parquet(output / 'lines.parquet', index=False)
    documents = enrich_documents(baseline, primary_lines)
    pack(documents).to_parquet(output / 'documents.parquet', index=False)
    controlled, outcomes = old_scenarios(models, calibrations, lines, original_scores, parent_output, output)
    paired, checks = paired_prices(models, calibrations, lines, output)
    for item in experiment_models:
        name = item['name']
        for budget in BUDGETS:
            context = InvoicePriceCalibration.documents(original_scores[name][budget])
            flags = original_scores[name][budget].groupby('invoice_id').price_context_flag.any()
            summary = baseline[['invoice_id', 'partition', 'flagged']].merge(context, on='invoice_id', validate='one_to_one')
            summary['price_alert'] = summary.invoice_id.map(flags)
            eligible_cal = summary.partition.eq('calibration') & ~summary.flagged & summary.price_supported_line_count.gt(0)
            test = summary.partition.eq('test')
            source_changes = pd.read_parquet(parent_output / 'controlled/changes.parquet')
            subtle = source_changes[source_changes.scenario.eq('subtle_price_up')]
            item['operating_points'].append({'budget': budget,
                'calibration_supported_invoices': int(eligible_cal.sum()),
                'calibration_new_alerts': int(summary.loc[eligible_cal, 'price_alert'].sum()),
                'test_supported_invoices': int((test & summary.price_supported_line_count.gt(0)).sum()),
                'test_price_alerts': int(summary.loc[test, 'price_alert'].sum()),
                'test_new_candidates': int((test & ~summary.flagged & summary.price_alert).sum()),
                'subtle_price_new_hits': int(sum(outcomes[(name, budget)][identity] for identity in subtle.synthetic_invoice_id)),
                'subtle_price_cases': len(subtle),
                'by_line_count': [{'bucket': bucket, 'invoices': len(group), 'price_alerts': int(group.price_alert.sum())}
                                  for bucket, group in summary[test].groupby('price_count_bucket', sort=False)]})
    current, old = documents[documents.partition.eq('test')], baseline[baseline.partition.eq('test')]
    new_ids, old_ids = set(current.loc[current.flagged, 'invoice_id']), set(old.loc[old.flagged, 'invoice_id'])
    controlled.update(control_invoices=len(current), alerted_controls=len(new_ids),
                      control_alert_rate=len(new_ids) / len(current))
    limitations = ['Önceden görülen son dönem üzerindeki geliştirme karşılaştırması; yeni kör test değildir.',
                   'Kalibrasyon bütçesi etiketlenmemiş ek inceleme yüküdür; yanlış pozitif oranı değildir. Zamanla kayabilir.',
                   'Gerçek doğrulanmış etiket yok; gerçek precision/recall hesaplanamaz.',
                   'Eğitimde desteklenen fiyat seviyeleri geçerli fiyat değişimini, iskonto veya promosyonu kapsamayabilir.',
                   'İki kat fiyat mevcut geçerli fiyat seviyesiyle çakışabilir; her değişikliği yakalamak beklenmez.',
                   'Birincil model ve bütçe önceden sabitlendi; CatBoost ve diğer bütçeler duyarlılık karşılaştırmasıdır.',
                   'Fiyatı koruyan sıra/kimlik kontrolleri yazılım tutarlılığını sınar; normal ticari işlem etiketi değildir.',
                   'Tekrarlanan seviye modelinde alt/üst değer aynı nokta referansıdır; tahmin aralığı değildir.',
                   '80 eşleştirilmiş kaynak fatura birçok faktörde tekrar kullanılır; 800 bağımsız gerçek anomali değildir.']
    counts = Counter(f['code'] for values in current.findings for f in values)
    titles = {f['code']: f['title'] for values in current.findings for f in values}
    report = {**inherited, 'version': 'v3', 'parent_analysis_id': parent['analysis_id'], 'policy': policy,
              'evaluation_kind': 'reused_sales_invoice_development_v3', 'prior_test_seen': True, 'independent_test': False,
              'candidate_count': len(new_ids), 'total_candidate_count': int(documents.flagged.sum()),
              'delta': {'base_candidates': len(old_ids), 'additional_candidates': len(new_ids - old_ids),
                        'removed_candidates': len(old_ids - new_ids)},
              'partitions': [{**part, 'candidates': int(documents.loc[documents.partition.eq(part['name']), 'flagged'].sum())}
                             for part in inherited['partitions']],
              'findings_summary': [{'code': code, 'title': titles[code], 'invoices': count} for code, count in counts.most_common()],
              'price_context_experiment': {'primary_model': PRIMARY, 'primary_budget': 0.01,
                   'selection': price_policy['selection'], 'models': experiment_models,
                   'paired_price_changes': paired, 'implementation_checks': checks, 'limitations': limitations},
              'limitations': [*inherited['limitations'], *limitations]}
    write_json(output / 'report.json', report)
    write_json(output / 'controlled_report.json', controlled)
    samples = []
    for flag, group in current.groupby('flagged', sort=True):
        sample = group.sample(n=min(60, len(group)), random_state=20261017)[['invoice_id']].copy()
        sample['stratum'] = 'candidate' if flag else 'outside_queue'
        sample['population_in_stratum'], sample['sample_in_stratum'] = len(group), len(sample)
        sample['label'], sample['reviewer_id'], sample['note'] = '', '', ''
        samples.append(sample)
    pd.concat(samples, ignore_index=True).sample(frac=1, random_state=42).to_csv(output / 'review_sample.csv', index=False)
    protocol = json.loads((parent_output / 'review_protocol.json').read_text(encoding='utf-8'))
    write_json(output / 'review_protocol.json', {**protocol, 'version': 3, 'source_period_previously_seen': True})
    if freeze['code'] != {path: sha256(root / path) for path in CODE}:
        raise ValueError('V3 code changed after freeze')
    for filename in ('model.joblib', 'guardrails.joblib', 'price_models.joblib'):
        if sha256(output / filename) != freeze[filename + '_sha256']:
            raise ValueError('V3 model changed after freeze')
    manifest = register(root, output, parent_output, parent)
    verify_run(root, output)
    print({'analysis_id': manifest['analysis_id'], 'test_candidates': len(new_ids),
           'controlled_hits': controlled['detected_changes'],
           'price_experiment': [{k: v for k, v in item.items() if k in ('name', 'operating_points')} for item in experiment_models]}, flush=True)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--task-type', choices=['CPU', 'GPU'], default='GPU')
    args = parser.parse_args()
    run(Path(__file__).resolve().parents[1], args.output, args.task_type)
