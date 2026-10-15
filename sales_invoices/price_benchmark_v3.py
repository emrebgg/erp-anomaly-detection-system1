"""Paired, explicitly artificial price edits on already-seen source invoices."""
from __future__ import annotations

import json

import pandas as pd

from .pipeline_v2 import pack, reconstruct_changes, unpack

PRICE_FAMILIES = {'price_up', 'price_down', 'subtle_price_up'}
FACTORS = (0.2, 1 / 3, 0.5, 2 / 3, 0.8, 1.25, 1.5, 2.0, 3.0, 5.0)


def old_scenarios(models, calibrations, lines, original_scores, parent, output):
    changes = pd.read_parquet(parent / 'controlled/changes.parquet')
    edited = reconstruct_changes(lines, changes)
    parent_scores = unpack(pd.read_parquet(parent / 'controlled/scores.parquet'))
    primary = None
    outcomes = {}
    for name, model in models.items():
        scores = model.score_lines(edited)
        for budget, calibration in calibrations[name].items():
            scored = calibration.score(scores)
            # reconstruct_changes preserves row order within the source invoice.
            source_offsets = lines.groupby('invoice_id', sort=False).row_id.agg(list).to_dict()
            target_ids = {row.synthetic_invoice_id:
                          f'{row.synthetic_invoice_id}:{source_offsets[row.source_invoice_id].index(row.original_target_row_id)}'
                          for row in changes.itertuples()}
            targets = scored.set_index('row_id').loc[list(target_ids.values())]
            source_targets = original_scores[name][budget].set_index('row_id').loc[changes.original_target_row_id]
            new_hit = targets.price_context_flag.to_numpy() & ~source_targets.price_context_flag.to_numpy()
            outcomes[(name, budget)] = dict(zip(changes.synthetic_invoice_id, new_hit, strict=True))
            if name == 'supported_levels' and budget == 0.01:
                primary = scored
    from .price_calibration_v3 import enrich_documents
    documents = enrich_documents(parent_scores, primary)
    report = json.loads((parent / 'controlled_report.json').read_text(encoding='utf-8'))
    indexed = documents.set_index('invoice_id')
    parent_index = parent_scores.set_index('invoice_id')
    scenarios, all_hits = [], []
    for scenario in report['scenarios']:
        family = changes[changes.scenario.eq(scenario['code'])]
        old_hits = parent_index.loc[family.synthetic_invoice_id].findings.map(
            lambda values: scenario['expected_finding'] in {value['code'] for value in values}).to_numpy()
        new_hits = family.synthetic_invoice_id.map(outcomes[('supported_levels', 0.01)]).to_numpy(dtype=bool)
        hits = old_hits | new_hits if scenario['code'] in PRICE_FAMILIES else old_hits
        scenarios.append({**scenario, 'detected': int(hits.sum()), 'detection_rate': float(hits.mean()),
                          'parent_detected': int(old_hits.sum()),
                          'new_target_price_findings': int((new_hits & ~old_hits).sum()),
                          'any_alerts': int(indexed.loc[family.synthetic_invoice_id].flagged.sum())})
        all_hits.extend(zip(family.synthetic_invoice_id, hits, strict=True))
    hits_by_id = dict(all_hits)
    documents['intended_finding_detected'] = documents.invoice_id.map(hits_by_id)
    (output / 'controlled').mkdir()
    changes.to_parquet(output / 'controlled/changes.parquet', index=False)
    pack(documents).to_parquet(output / 'controlled/scores.parquet', index=False)
    examples = []
    for scenario in scenarios:
        family = changes[changes.scenario.eq(scenario['code'])]
        for wanted in (True, False):
            match = family[family.synthetic_invoice_id.map(hits_by_id).eq(wanted)]
            if match.empty:
                continue
            change = match.iloc[0].to_dict()
            examples.append({**change, 'before': json.loads(change['before_json']),
                             'after': json.loads(change['after_json']), 'detected': wanted,
                             'findings': indexed.loc[change['synthetic_invoice_id'], 'findings']})
    report.update(version='v3', scenarios=scenarios, examples=examples,
                  detected_changes=sum(value['detected'] for value in scenarios),
                  recall_on_injected_changes=sum(value['detected'] for value in scenarios) / len(changes),
                  inherited_v2_scenarios={'changed': len(changes),
                                          'detected': sum(value['parent_detected'] for value in scenarios)})
    report['limitations'] += [
        'V3 fiyat ailelerinde yalnız değiştirilen hedef satırda yeni oluşan fiyat bağlamı bulgusu ek başarı sayılır.',
        'Özgün faturalar etiketlenmemiştir; bu değişiklikleri yakalama oranı gerçek recall değildir.',
        'Aynı 80 eski fiyat örneği önceden görülmüştür; modeller ve bütçe test sonucuyla seçilmemiştir.']
    return report, outcomes


def paired_prices(models, calibrations, lines, output):
    # Select by source eligibility and a fixed seed, without any candidate scores.
    eligible = lines.loc[lines.partition.eq('test') & lines.quantity.gt(0) & lines.unit_price.gt(0)
                         & ~lines.invoice_id.str.upper().str.startswith(('C', 'A'))
                         & lines.stock_code.isin(models['conditional_quantiles'].support_invoices)
                         & lines.stock_code.str.fullmatch(r'[0-9]{5}[A-Za-z]*')]
    selected = eligible.drop_duplicates('invoice_id').sample(n=80, random_state=20261016)
    groups = dict(tuple(lines[lines.invoice_id.isin(selected.invoice_id)].groupby('invoice_id', sort=False)))
    edits, changes = [], []
    for factor in FACTORS:
        for offset, row in enumerate(selected.itertuples()):
            frame = groups[row.invoice_id].copy()
            identity = f'PAIR-{factor:.6f}-{offset:03d}'
            target_offset = frame.row_id.tolist().index(row.row_id)
            frame.loc[frame.row_id.eq(row.row_id), 'unit_price'] = float(row.unit_price) * factor
            frame['invoice_id'] = identity
            frame['row_id'] = [f'{identity}:{i}' for i in range(len(frame))]
            edits.append(frame)
            changes.append({'factor': factor, 'source_invoice_id': row.invoice_id,
                            'original_target_row_id': row.row_id, 'synthetic_invoice_id': identity,
                            'target_row_id': f'{identity}:{target_offset}',
                            'before_price': row.unit_price, 'after_price': float(row.unit_price) * factor})
    changes = pd.DataFrame(changes)
    changes.to_parquet(output / 'controlled/paired_price_changes.parquet', index=False)
    edited = pd.concat(edits, ignore_index=True)
    originals = lines.loc[lines.invoice_id.isin(selected.invoice_id)]
    records, results = [], []
    for name, model in models.items():
        calibration = calibrations[name][0.01]
        after = calibration.score(model.score_lines(edited)).set_index('row_id')
        before = calibration.score(model.score_lines(originals)).set_index('row_id')
        for row in changes.itertuples():
            new, old = bool(after.loc[row.target_row_id, 'price_context_flag']), bool(before.loc[row.original_target_row_id, 'price_context_flag'])
            records.append({'model': name, **row._asdict(), 'detected': new,
                            'baseline_price_alert': old, 'newly_detected': new and not old})
    scored = pd.DataFrame(records).drop(columns='Index')
    scored.to_parquet(output / 'controlled/paired_price_scores.parquet', index=False)
    for factor, family in scored.groupby('factor', sort=False):
        results.append({'factor': factor, 'cases': 80, 'models': [
            {'name': name, 'detected': int(group.detected.sum()),
             'newly_detected': int(group.newly_detected.sum()),
             'baseline_price_alerts': int(group.baseline_price_alert.sum())}
            for name, group in family.groupby('model', sort=False)]})
    # Reordering and renaming invoices must preserve line scores. These are
    # implementation checks, never verified-normal business transactions.
    checks = []
    reordered = originals.sample(frac=1, random_state=42).copy()
    reordered['invoice_id'] = 'XCONTROL-' + reordered.invoice_id
    for name, model in models.items():
        a = model.score_lines(originals)
        b = model.score_lines(reordered)
        if a.row_id.tolist() != originals.row_id.tolist() or b.row_id.tolist() != reordered.row_id.tolist():
            raise ValueError('Price scorer changed source row order')
        pd.testing.assert_frame_equal(a.drop(columns='invoice_id').set_index('row_id').sort_index(),
                                      b.drop(columns='invoice_id').set_index('row_id').sort_index(),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
        checks.append({'model': name, 'source_invoices': 80, 'row_order_and_id_invariance': True})
    return results, checks
