"""Controlled invoice changes, kept outside the actual-company review queue.

The target is whether a deliberate edit was inserted, NOT genuine fraud. An
unchanged source invoice is an unlabelled control, never a verified normal case.
Recovery requires the intended finding; an unrelated existing alert is not a hit.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

SCENARIOS = [
    ('price_up', 'Ürün fiyatı: referansın 8 katı', 'product_price_deviation'),
    ('price_down', 'Ürün fiyatı: referansın onda biri', 'product_price_deviation'),
    ('quantity_up', 'Ürün miktarı: geçmiş üst sınırının belirgin üstü', 'product_quantity_deviation'),
    ('negative_price', 'Satış belgesine negatif fiyat', 'negative_unit_price'),
    ('customer_conflict', 'Aynı faturada farklı müşteri', 'multiple_customers'),
    ('country_conflict', 'Aynı faturada farklı ülke', 'multiple_countries'),
    ('date_conflict', 'Aynı faturada farklı tarih', 'inconsistent_invoice_timestamp'),
    ('cancel_sign', 'İptal işaretine rağmen pozitif miktar', 'cancellation_positive_quantity'),
    ('subtle_price_up', 'Zorlayıcı test: fiyat referansın 2 katı', 'product_price_deviation'),
]


def _codes(row) -> set[str]:
    return {finding['code'] for finding in row.findings}


def run_controlled(detector, test_lines: pd.DataFrame, output: Path, per_scenario: int = 80,
                   seed: int = 20261015) -> dict:
    """Evaluate fixed interventions after model/policy freeze; no tuning or fit."""
    output.mkdir(parents=True, exist_ok=True)
    original_docs, evidence = detector.score(test_lines)
    original_docs = original_docs.set_index('invoice_id', drop=False)
    eligible = original_docs[(~original_docs.is_cancellation) & (original_docs.line_count >= 2)
                             & (original_docs.structural_count == 0)].invoice_id.tolist()
    eligible = [identity for identity in eligible if not identity.upper().startswith('A')]
    rng = np.random.default_rng(seed)
    # The shuffled source IDs are selected without consulting detection outcomes.
    eligible = list(rng.permutation(eligible))
    grouped = dict(tuple(evidence.groupby('invoice_id', sort=False)))
    scenarios, changes, changed_frames, examples = [], [], [], []
    for code, title, expected in SCENARIOS:
        selected = []
        for invoice_id in eligible:
            before = original_docs.loc[invoice_id]
            # Exclude only pre-existing *intended* findings, so unrelated original
            # outliers remain represented and are explicitly counted below.
            if expected in _codes(before):
                continue
            source = grouped[invoice_id]
            valid = source[(source.unit_price > 0) & (source.quantity > 0)
                           & (source.price_history_count >= 20)]
            if valid.empty or source.customer_id.eq('').any() or source.country.eq('').any():
                continue
            selected.append((invoice_id, source, valid.index[0]))
            if len(selected) == per_scenario:
                break
        if not selected:
            raise ValueError(f'No eligible source invoices for controlled scenario {code}')
        batch = []
        for number, (invoice_id, source, position) in enumerate(selected):
            mutated = source.copy()
            synthetic_id = ('C' if code == 'cancel_sign' else 'SYN-') + f'{code}-{number:04d}'
            original_row = source.loc[position]
            mutated['invoice_id'] = synthetic_id
            mutated['row_id'] = [f'{synthetic_id}:{offset}' for offset in range(len(mutated))]
            if code in ('price_up', 'price_down', 'subtle_price_up'):
                factor = {'price_up': 8.0, 'price_down': 0.1, 'subtle_price_up': 2.0}[code]
                mutated.at[position, 'unit_price'] = float(original_row.unit_price_reference * factor)
            elif code == 'quantity_up':
                upper = float(original_row.get('quantity_upper_bound', original_row.quantity_reference * 10))
                mutated.at[position, 'quantity'] = float(max(original_row.quantity_reference * 30, upper * 2))
            elif code == 'negative_price':
                mutated.at[position, 'unit_price'] = -abs(float(original_row.unit_price))
            elif code == 'customer_conflict':
                mutated.at[position, 'customer_id'] = 'CONTROLLED-OTHER-CUSTOMER'
            elif code == 'country_conflict':
                mutated.at[position, 'country'] = 'CONTROLLED-OTHER-COUNTRY'
            elif code == 'date_conflict':
                mutated.at[position, 'invoice_date'] += pd.Timedelta(days=14)
            # cancel_sign changes only the document prefix, preserving quantities.
            batch.append(mutated)
            before_values = {name: str(original_row[name]) for name in
                             ('row_id', 'invoice_id', 'stock_code', 'quantity', 'unit_price',
                              'customer_id', 'country', 'invoice_date')}
            after_values = {name: str(mutated.loc[position, name]) for name in before_values}
            changes.append({'synthetic_invoice_id': synthetic_id, 'source_invoice_id': invoice_id,
                            'scenario': code, 'expected_finding': expected,
                            'original_target_row_id': str(original_row.row_id),
                            'before_json': json.dumps(before_values, ensure_ascii=False),
                            'after_json': json.dumps(after_values, ensure_ascii=False)})
        edited = pd.concat(batch, ignore_index=True)
        scores, _ = detector.score(edited)
        detected = [expected in _codes(row) for _, row in scores.iterrows()]
        baseline_alerts = int(sum(bool(original_docs.loc[identity].flagged) for identity, _, _ in selected))
        newly_flagged = int(sum(bool(scores.iloc[index].flagged)
                                and not bool(original_docs.loc[identity].flagged)
                                for index, (identity, _, _) in enumerate(selected)))
        scenarios.append({'code': code, 'title': title, 'changed': len(selected),
                          'detected': sum(detected), 'detection_rate': float(np.mean(detected)),
                          'baseline_alerts': baseline_alerts, 'newly_flagged': newly_flagged,
                          'any_alerts': int(scores.flagged.sum()),
                          'expected_finding': expected})
        scores['scenario'] = code
        scores['intended_finding_detected'] = detected
        scores['findings_json'] = scores.findings.map(lambda value: json.dumps(value, ensure_ascii=False))
        changed_frames.append(scores.drop(columns=['findings', 'channels']).reset_index(drop=True))
        # One detected and one missed example, if present, make failures inspectable.
        for wanted in (True, False):
            matching = [index for index, result in enumerate(detected) if result == wanted]
            if matching:
                index = matching[0]
                identity = scores.iloc[index].invoice_id
                change = next(item for item in reversed(changes) if item['synthetic_invoice_id'] == identity)
                examples.append({**change, 'before': json.loads(change['before_json']),
                                 'after': json.loads(change['after_json']),
                                 'detected': wanted, 'findings': scores.iloc[index].findings})
    pd.DataFrame(changes).to_parquet(output / 'changes.parquet', index=False)
    pd.concat(changed_frames, ignore_index=True).to_parquet(output / 'scores.parquet', index=False)
    changed = sum(item['changed'] for item in scenarios)
    hits = sum(item['detected'] for item in scenarios)
    report = {
        'target_definition': 'injected_change_present', 'seed': seed,
        'changed_invoices': changed, 'control_invoices': len(original_docs),
        'detected_changes': hits, 'alerted_controls': int(original_docs.flagged.sum()),
        'recall_on_injected_changes': hits / changed,
        'control_alert_rate': float(original_docs.flagged.mean()),
        'scenarios': scenarios, 'examples': examples,
        'real_precision': None, 'real_recall': None,
        'limitations': [
            'Değişiklikler sentetiktir; gerçek şirket satırları yalnız başlangıç noktasıdır.',
            'Kontroller değiştirilmemiş kaynak faturalarıdır; uzman tarafından normal diye doğrulanmamıştır.',
            'Başarı, amaçlanan yeni bulgunun üretilmesini gerektirir; ilgisiz eski uyarılar isabet sayılmaz.',
            'Yapısal senaryolar önceden yazılmış kaynak kontrollerini sınar; öğrenilmiş hile tespiti başarısı değildir.',
            'Aynı kaynak fatura farklı senaryolarda tekrar kullanılabilir; senaryolar bağımsız şirket örnekleri değildir.',
            'İki kat fiyat testi bilerek eşik altında kalabilir; her kasıtlı değişiklik gözlenen alanlardan ayırt edilemez.',
            'Gerçek precision/recall ve Türk mevzuatı uygunluğu bu deneyden hesaplanamaz.',
        ],
    }
    return report
