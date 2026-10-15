"""Development refinement: global fallback and minute-level timestamp tolerance.

V1 final-period invoices have already been inspected. This is explicitly a
development comparison, never a new independent or fraud-labelled test.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import joblib
import pandas as pd

from .benchmark import SCENARIOS
from .guardrails_v2 import GlobalInvoiceGuards
from .ingest import sha256
from .integrity import verify_run as verify_parent
from .integrity_v2 import CODE, register, verify_run


def write_json(path: Path, payload: dict):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def unpack(documents: pd.DataFrame) -> pd.DataFrame:
    result = documents.copy()
    for name in ('channels', 'findings'):
        result[name] = result[name + '_json'].map(json.loads)
    return result.drop(columns=['channels_json', 'findings_json'])


def pack(documents: pd.DataFrame) -> pd.DataFrame:
    result = documents.copy()
    for name in ('channels', 'findings'):
        result[name + '_json'] = result[name].map(lambda value: json.dumps(value, ensure_ascii=False))
    return result.drop(columns=['channels', 'findings'])


def reconstruct_changes(lines: pd.DataFrame, changes: pd.DataFrame) -> pd.DataFrame:
    """Reconstruct isolated edited copies, preserving unedited source evidence."""
    needed = lines[lines.invoice_id.isin(changes.source_invoice_id)]
    groups = dict(tuple(needed.groupby('invoice_id', sort=False)))
    edited = []
    for change in changes.itertuples():
        frame = groups[change.source_invoice_id].copy()
        target = frame.index[frame.row_id.eq(change.original_target_row_id)]
        if len(target) != 1:
            raise ValueError('Controlled target source row is ambiguous')
        after = json.loads(change.after_json)
        for name in ('stock_code', 'quantity', 'unit_price', 'invoice_date', 'customer_id', 'country'):
            if name in after:
                value = after[name]
                if name in ('quantity', 'unit_price'):
                    value = float(value)
                if name == 'invoice_date':
                    value = pd.Timestamp(value)
                frame.at[target[0], name] = value
        frame['invoice_id'] = change.synthetic_invoice_id
        frame['row_id'] = [f'{change.synthetic_invoice_id}:{offset}' for offset in range(len(frame))]
        edited.append(frame)
    return pd.concat(edited, ignore_index=True)


def controlled(base_model, guards, lines, documents, parent_output, output):
    changes = pd.read_parquet(parent_output / 'controlled/changes.parquet')
    source_groups = dict(tuple(lines[lines.partition.eq('test')].groupby('invoice_id', sort=False)))
    indexed = documents.set_index('invoice_id', drop=False)
    new_cases = []
    # Separate extra scenario; do not compare a changed denominator as an
    # improvement of the nine shared v1 families.
    for identity in sorted(source_groups):
        row = indexed.loc[identity]
        if row.is_cancellation or row.structural_count > 0:
            continue
        if any(finding['code'] == 'global_quantity_extreme' for finding in row.findings):
            continue
        frame = source_groups[identity]
        eligible = frame[(frame.quantity > 0) & (frame.unit_price > 0)
                         & frame.stock_code.str.match(r'^[0-9]{5}[A-Za-z]*$')]
        if eligible.empty:
            continue
        source = eligible.iloc[0]
        before = {name: str(source[name]) for name in ('row_id', 'invoice_id', 'stock_code', 'quantity',
                                                      'unit_price', 'invoice_date', 'customer_id', 'country')}
        synthetic_id = f'SYN-new_product_quantity-{len(new_cases):04d}'
        after = {**before, 'invoice_id': synthetic_id, 'stock_code': '99999X',
                 'quantity': str(float(guards.policy['global_quantity_threshold']) * 20)}
        new_cases.append({'synthetic_invoice_id': synthetic_id, 'source_invoice_id': identity,
                          'scenario': 'new_product_quantity', 'expected_finding': 'global_quantity_extreme',
                          'original_target_row_id': str(source.row_id),
                          'before_json': json.dumps(before), 'after_json': json.dumps(after)})
        if len(new_cases) == 80:
            break
    if len(new_cases) != 80 or lines.stock_code.eq('99999X').any():
        raise ValueError('Could not construct the predeclared unseen-product scenario')
    changes = pd.concat([changes, pd.DataFrame(new_cases)], ignore_index=True)
    edited = reconstruct_changes(lines, changes)
    base_scores, context = base_model.score(edited)
    scores = guards.enrich(base_scores.reset_index(drop=True), context).set_index('invoice_id', drop=False)
    definitions = [*SCENARIOS, ('new_product_quantity', 'Yeni ürün: şirket genelinden öğrenilen miktar sınırının 20 katı', 'global_quantity_extreme')]
    scenarios, examples, score_frames = [], [], []
    for code, title, expected in definitions:
        family = changes[changes.scenario.eq(code)]
        result = scores.loc[family.synthetic_invoice_id].copy()
        hits = result.findings.map(lambda values: expected in {value['code'] for value in values})
        original = indexed.loc[family.source_invoice_id]
        scenarios.append({'code': code, 'title': title, 'changed': len(family),
                          'detected': int(hits.sum()), 'detection_rate': float(hits.mean()),
                          'baseline_alerts': int(original.flagged.sum()),
                          'newly_flagged': int((result.flagged.to_numpy() & ~original.flagged.to_numpy()).sum()),
                          'any_alerts': int(result.flagged.sum()), 'expected_finding': expected})
        result['scenario'] = code
        result['intended_finding_detected'] = hits.to_numpy()
        score_frames.append(pack(result).reset_index(drop=True))
        for wanted in (True, False):
            matches = result.loc[hits.eq(wanted)]
            if not matches.empty:
                sample = matches.iloc[0]
                change = family[family.synthetic_invoice_id.eq(sample.invoice_id)].iloc[0].to_dict()
                examples.append({**change, 'before': json.loads(change['before_json']),
                                 'after': json.loads(change['after_json']), 'detected': wanted,
                                 'findings': sample.findings})
    controls = documents[documents.partition.eq('test')]
    changed, detected = len(changes), sum(value['detected'] for value in scenarios)
    inherited = json.loads((parent_output / 'controlled_report.json').read_text(encoding='utf-8'))
    report = {**{key: value for key, value in inherited.items() if key not in ('scenarios', 'examples')},
              'version': 'v2', 'prior_test_seen': True, 'independent_test': False,
              'changed_invoices': changed, 'detected_changes': detected,
              'control_invoices': len(controls), 'alerted_controls': int(controls.flagged.sum()),
              'control_alert_rate': float(controls.flagged.mean()), 'recall_on_injected_changes': detected / changed,
              'shared_v1_scenarios': {'changed': len(changes) - len(new_cases),
                                      'detected': sum(value['detected'] for value in scenarios[:-1])},
              'scenarios': scenarios, 'examples': examples,
              'limitations': [*inherited['limitations'],
                              'V1 son dönemi görüldükten sonra geliştirildi; yeni kör test değildir.',
                              'Yeni ürün ailesi ayrı eklenmiştir; toplam oran v1 ile eşit paydada bir başarı artışı değildir.']}
    (output / 'controlled').mkdir()
    changes.to_parquet(output / 'controlled/changes.parquet', index=False)
    pd.concat(score_frames, ignore_index=True).to_parquet(output / 'controlled/scores.parquet', index=False)
    return report


def run(root: Path, output: Path | None = None):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/sales_invoices_v2').resolve()
    if (output / 'manifest.json').exists():
        return verify_run(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Incomplete v2 run exists; preserve it and choose a new output directory')
    parent_output = root / 'outputs/sales_invoices_v1'
    parent = verify_parent(root, parent_output)
    lines = pd.read_parquet(parent_output / 'lines.parquet')
    base_docs = unpack(pd.read_parquet(parent_output / 'documents.parquet'))
    guards = GlobalInvoiceGuards().fit(lines[lines.partition.eq('train')])
    output.mkdir(parents=True, exist_ok=True)
    for name in ('model.joblib', 'lines.parquet'):
        shutil.copyfile(parent_output / name, output / name)
    joblib.dump(guards, output / 'guardrails.joblib', compress=3)
    inherited = json.loads((parent_output / 'report.json').read_text(encoding='utf-8'))
    policy = {**inherited['policy'], 'global_guards': guards.policy}
    freeze = {'version': 'v2', 'parent_analysis_id': parent['analysis_id'],
              'model_sha256': sha256(output / 'model.joblib'),
              'guardrails_sha256': sha256(output / 'guardrails.joblib'),
              'code': {path: sha256(root / path) for path in CODE}, 'policy': policy,
              'prior_test_seen': True, 'independent_test': False, 'base_model_refitted': False,
              'guards_fit_training_only': True, 'controlled_seed': 20261015}
    write_json(output / 'freeze.json', freeze)
    print('V2 guards frozen; applying to inherited real invoice scores...', flush=True)
    documents = guards.enrich(base_docs, lines)
    pack(documents).to_parquet(output / 'documents.parquet', index=False)
    old_ids = set(base_docs.loc[base_docs.partition.eq('test') & base_docs.flagged, 'invoice_id'])
    current = documents[documents.partition.eq('test')]
    new_ids = set(current.loc[current.flagged, 'invoice_id'])
    report = {**inherited, 'version': 'v2', 'policy': policy,
              'parent_analysis_id': parent['analysis_id'], 'evaluation_kind': 'reused_sales_invoice_development_v2',
              'prior_test_seen': True, 'independent_test': False,
              'candidate_count': len(new_ids), 'total_candidate_count': int(documents.flagged.sum()),
              'partitions': [{**part, 'candidates': int(documents.loc[documents.partition.eq(part['name']), 'flagged'].sum())}
                             for part in inherited['partitions']],
              'delta': {'base_candidates': len(old_ids), 'additional_candidates': len(new_ids - old_ids),
                        'removed_candidates': len(old_ids - new_ids)},
              'limitations': [*inherited['limitations'],
                              'V2, v1 son dönem bulguları görüldükten sonra geliştirilmiştir; bağımsız kör değerlendirme değildir.',
                              'Şirket geneli yüksek miktar/tutar uyarısı geçerli toptan satış ve iadelerde de üretilebilir.',
                              'Aynı gün beş dakikayı aşmayan zaman farkı v2 varsayımıyla tek başına yapısal hata sayılmaz.']}
    counts = {}
    for values in current.findings:
        for finding in values:
            counts.setdefault(finding['code'], {'code': finding['code'], 'title': finding['title'], 'invoices': 0})['invoices'] += 1
    report['findings_summary'] = sorted(counts.values(), key=lambda value: -value['invoices'])
    write_json(output / 'report.json', report)
    base_model = joblib.load(output / 'model.joblib')
    controlled_report = controlled(base_model, guards, lines, documents, parent_output, output)
    write_json(output / 'controlled_report.json', controlled_report)
    samples = []
    for flag, group in current.groupby('flagged', sort=True):
        sample = group.sample(n=min(60, len(group)), random_state=20261016)[['invoice_id']].copy()
        sample['stratum'] = 'candidate' if flag else 'outside_queue'
        sample['population_in_stratum'], sample['sample_in_stratum'] = len(group), len(sample)
        sample['label'], sample['reviewer_id'], sample['note'] = '', '', ''
        samples.append(sample)
    pd.concat(samples, ignore_index=True).sample(frac=1, random_state=42).to_csv(output / 'review_sample.csv', index=False)
    protocol = json.loads((parent_output / 'review_protocol.json').read_text(encoding='utf-8'))
    write_json(output / 'review_protocol.json', {**protocol, 'version': 2, 'source_period_previously_seen': True})
    if (sha256(output / 'guardrails.joblib') != freeze['guardrails_sha256']
            or sha256(output / 'model.joblib') != freeze['model_sha256']):
        raise ValueError('V2 frozen model changed during scoring')
    manifest = register(root, output, parent_output, parent)
    verify_run(root, output)
    print({'analysis_id': manifest['analysis_id'], 'test_candidates': len(new_ids), 'delta': report['delta'],
           'shared_scenario_hits': controlled_report['shared_v1_scenarios'],
           'unknown_product_hits': controlled_report['scenarios'][-1]['detected']}, flush=True)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    run(Path(__file__).resolve().parents[1], args.output)
