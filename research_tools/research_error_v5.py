"""Analyze frozen mistakes; scenario/group annotations never enter predictors."""
from collections import defaultdict
import json
from pathlib import Path
import urllib.request

import pandas as pd

from procurement_desktop.dataset_library import registry, analysis

ROOT = Path(__file__).resolve().parents[1]


def get(base, path):
    with urllib.request.urlopen(base + path, timeout=60) as response: return json.load(response)


def outcomes(rows, labels):
    result = {}
    for row in rows:
        truth = labels.get(row['case_id'])
        if row.get('model_scored') and type(truth) is bool:
            predicted = any(f['origin'] == 'machine_learning' for f in row['findings'])
            result[row['case_id']] = ('tp' if predicted else 'fn') if truth else ('fp' if predicted else 'tn')
    return result


def cohort_summary(groups):
    result = []
    for (field, value), counts in sorted(groups.items()):
        tp, fp, tn, fn = (counts.get(k, 0) for k in ('tp', 'fp', 'tn', 'fn'))
        # Positive-only scenario slices cannot estimate deployment precision.
        precision = tp / (tp + fp) if tp + fp and tn + fp else None
        result.append({'field': field, 'value': value, 'tp': tp, 'fp': fp, 'tn': tn, 'fn': fn,
                       'positive_support': tp + fn, 'negative_support': tn + fp,
                       'precision': precision, 'recall': tp / (tp + fn) if tp + fn else None})
    return result


def run(base, output):
    output.mkdir(parents=True, exist_ok=False)
    view = get(base, '/api/operator/dataset-library/performance'); datasets = []; reports = {}
    topologies = pd.read_parquet(ROOT / 'data/synb2b/raw/synb2b_fraud.parquet', columns=['transaction_id', 'fraud_topology']).set_index('transaction_id').fraud_topology.to_dict()
    for item in view['datasets']:
        if item['measurement_state'] != 'measured': continue
        entry = registry.spec(item['source']['id']); raw = registry.load(entry)['cases']; labels = registry.load(entry, labels=True)
        exported = get(base, f"/api/operator/dataset-library/runs/{view['run_id']}/datasets/{entry['id']}/export")
        report = exported['analysis']; reports[entry['id']] = exported
        assignment = outcomes(report['rows'], labels); groups = defaultdict(lambda: defaultdict(int)); examples = defaultdict(list)
        for case in raw:
            outcome = assignment.get(case['id'])
            if outcome is None: continue
            pairs = []
            if entry['id'] == 'synb2b':
                topology = topologies[case['id']]
                if isinstance(topology, str): pairs.append(('Yayıncı türü · yalnız hata analizi', topology))
                age = case['values'].get('supplier_age_days')
                pairs.append(('Tedarikçi yaşı', 'Eksik' if age is None else '0–30 gün' if age <= 30 else '31–180 gün' if age <= 180 else '180 günden fazla'))
                term = case['values'].get('payment_terms_days')
                pairs.append(('Ödeme vadesi', 'Eksik' if term is None else '0–7 gün' if term <= 7 else '8–60 gün' if term <= 60 else '60 günden fazla'))
            elif entry['id'].startswith('sap_'):
                pairs += [('Kaynak senaryosu · yalnız hata analizi', str(case.get('template_id', 'Bilinmiyor'))),
                          ('İşlem kodu', str(case['values'].get('TCODE', 'Eksik')))]
            elif entry['id'] == 'erpsim':
                rows = case['values']['document_rows']; pairs.append(('Belge satır sayısı', '1–2' if rows <= 2 else '3–10' if rows <= 10 else '10’dan fazla'))
            else:
                pairs.append(('Ülke', str(case['values'].get('country', 'Eksik'))))
                bids = case['values'].get('lot_bidscount')
                pairs.append(('Teklif sayısı', 'Eksik/geçersiz' if bids is None or bids <= 0 else '1' if bids == 1 else '2–5' if bids <= 5 else '5’ten fazla'))
            for pair in pairs: groups[pair][outcome] += 1
            if outcome in ('fn', 'fp', 'tp'): examples[outcome].append(case['id'])
        counts = {key: sum(x == key for x in assignment.values()) for key in ('tp', 'fp', 'tn', 'fn')}
        if any(counts[key] != report['evaluation'][key] for key in counts): raise ValueError('Mistake inventory differs from frozen report')
        datasets.append({'id': entry['id'], 'name': entry['name'], 'kind': entry['kind'], 'metrics': item['metrics'],
                         'analysis_sha256': report['analysis_sha256'], 'input_sha256': entry['input_sha256'],
                         'cohorts': cohort_summary(groups), 'examples': {k: v[:8] for k, v in examples.items()},
                         'limitations': ['Senaryo/şablon açıklamaları yalnız hata analizindedir; model girdisi değildir.',
                                         'Bu geliştirme kayıtları görülmüştür; yeni kör değerlendirme değildir.',
                                         'Yalnız pozitif senaryo diliminde kesinlik ölçülmez.']})
        (output / (entry['id'] + '-report.json')).write_text(json.dumps(exported, ensure_ascii=False), encoding='utf-8')
    result = analysis.wire({'version': 'frozen_error_analysis_v5', 'run_id': view['run_id'], 'datasets': datasets})
    (output / 'error-analysis.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    for dataset in datasets:
        print(dataset['id'], sorted([(c['field'], c['value'], c['fn'], c['fp']) for c in dataset['cohorts']], key=lambda r: -(r[2] + r[3]))[:8], flush=True)
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(); parser.add_argument('--base', default='http://127.0.0.1:8786'); parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(); run(args.base, args.output.resolve())
