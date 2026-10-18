"""Deterministic raw facts and one-field sensitivity beside frozen TreeSHAP."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from general_benchmark.pipeline import write
from literature_benchmark.pipeline import hashes
from general_benchmark.source import digest
from sales_audit.core import PROFILE
from .context import COLUMNS
from .core import PRIMARY
from .explain import verify_explanations

VERSION = 'sales_audit_v2_evidence_v1'
CODE = ['sales_audit_v2/narrative.py']


def evidence_rows(bundle, records):
    # Explicit allow-list: ground-truth labels/outcomes NEVER enter explanations.
    rows = records[['source_row', 'Prod', 'Quant', 'Val']].copy().reset_index(drop=True)
    x = bundle['context'].transform(rows)
    chosen = bundle['chosen']
    if chosen not in ['profile_catboost', 'distribution_catboost', 'recall_catboost']:
        raise ValueError('No unverified sensitivity fallback')
    columns = PROFILE if chosen == 'profile_catboost' else COLUMNS
    model = bundle['models'][chosen]
    scores = model.predict_proba(x[columns], thread_count=4)[:, 1]
    threshold = bundle['thresholds'][PRIMARY]['calibration_max_f1']
    conditional = x.conditional_known.eq(1) & x.conditional_unit_gap.notna()
    centers = np.where(conditional, x.log_unit - x.conditional_unit_gap,
        rows.Prod.map({name: profile['median'] for name, profile in bundle['context'].products.items()}))
    reference = np.exp(centers)
    support = np.expm1(np.where(conditional, x.log_conditional_support, x.log_distribution_support)).round()
    valid = np.isfinite(reference) & np.isfinite(rows.Quant) & (rows.Quant > 0)
    modified = rows.copy()
    modified.loc[valid, 'Val'] = rows.loc[valid, 'Quant'] * reference[valid]
    after = np.full(len(rows), np.nan)
    if valid.any():
        changed = bundle['context'].transform(modified.loc[valid])
        after[valid] = model.predict_proba(changed[columns], thread_count=4)[:, 1]
    unit = np.where((rows.Quant > 0) & (rows.Val > 0), rows.Val / rows.Quant, np.nan)
    result = pd.DataFrame({'source_row': rows.source_row, 'product': rows.Prod, 'quantity': rows.Quant,
        'value': rows.Val, 'unit_value': unit, 'reference_unit_value': reference, 'reference_support': support,
        'reference_kind': np.where(conditional, 'quantity_group_median', 'product_median'),
        'unit_ratio': unit / reference, 'score': scores, 'threshold': threshold, 'flagged': scores >= threshold,
        'sensitivity_available': valid, 'replacement_value': modified.Val.where(valid), 'replacement_score': after,
        'score_delta': after - scores, 'replacement_flagged': pd.Series(after >= threshold).where(valid)})
    if not np.isfinite(scores).all() or not np.isfinite(after[valid]).all():
        raise ValueError('Nonfinite sales evidence score')
    return result


def verify(root):
    root = Path(root)
    verify_explanations(root)
    folder = root / 'outputs' / VERSION
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    if manifest['parent_manifest_sha256'] != digest(root / 'outputs/sales_audit_v2/manifest.json') or manifest['shap_manifest_sha256'] != digest(root / 'outputs/sales_audit_v2_explanations_v1/manifest.json'):
        raise ValueError('Sales evidence parent changed')
    if set(manifest['code_sha256']) != set(CODE) or hashes(root, CODE) != manifest['code_sha256'] or hashes(folder, manifest['files_sha256']) != manifest['files_sha256']:
        raise ValueError('Sales facts/sensitivity evidence changed')
    report = json.loads((folder / 'report.json').read_text(encoding='utf8'))
    if report['version'] != VERSION or report['model_seed'] != 11:
        raise ValueError('Sales facts/sensitivity identity changed')
    return report


def build(root):
    root = Path(root).resolve()
    folder = root / 'outputs' / VERSION
    if (folder / 'manifest.json').exists():
        return verify(root)
    if folder.exists() and any(folder.iterdir()):
        raise ValueError('Preserve incomplete evidence')
    parent = verify_explanations(root)
    bundle = joblib.load(root / 'outputs/sales_audit_v2/11.joblib')
    cases = pd.read_parquet(root / 'outputs/sales_audit_v2/cases.parquet')
    rows = evidence_rows(bundle, cases)
    with np.load(root / 'outputs/sales_audit_v2/11.npz', allow_pickle=False) as saved:
        if not np.array_equal(rows.source_row, saved['source_row']) or not np.allclose(rows.score, saved[PRIMARY], atol=1e-12, rtol=1e-12):
            raise ValueError('Sales evidence differs from frozen predictions')
    folder.mkdir(parents=True, exist_ok=True)
    rows.to_parquet(folder / 'evidence.parquet', index=False)
    delta = rows.loc[rows.sensitivity_available, 'score_delta']
    report = {'version': VERSION, 'model_seed': 11, 'rows': len(rows), 'chosen': parent['chosen'],
        'sensitivity_available': int(rows.sensitivity_available.sum()), 'score_increased': int(delta.gt(1e-12).sum()),
        'score_decreased': int(delta.lt(-1e-12).sum()),
        'method': 'Only Val is replaced by original Quant times a training-salesperson product/quantity-group median unit value; recompute ALL derived features through frozen context and predict with SAME frozen selected model. No label-driven reason or new fit.',
        'scope': 'A descriptive one-field sensitivity, not causal proof, a minimal counterfactual, legal justification or recommended record correction. All scores including increases retained. Source currency/unit unspecified; reference can include uninspected training records.'}
    write(folder / 'report.json', report)
    write(folder / 'manifest.json', {'parent_manifest_sha256': digest(root / 'outputs/sales_audit_v2/manifest.json'),
        'shap_manifest_sha256': digest(root / 'outputs/sales_audit_v2_explanations_v1/manifest.json'),
        'code_sha256': hashes(root, CODE), 'files_sha256': hashes(folder, ['evidence.parquet', 'report.json'])})
    return verify(root)


def read_evidence(root, source_row):
    root = Path(root)
    report = verify(root)
    rows = pd.read_parquet(root / 'outputs' / VERSION / 'evidence.parquet')
    row = rows.loc[rows.source_row.eq(source_row)]
    if len(row) != 1:
        raise LookupError('Outside fixed sales evidence cohort')
    values = json.loads(row.to_json(orient='records', double_precision=15))[0]
    return {'version': VERSION, 'source_row': int(source_row), 'model_seed': 11,
        'facts': {key: values[key] for key in ['product', 'quantity', 'value', 'unit_value', 'reference_unit_value', 'reference_support', 'reference_kind', 'unit_ratio']},
        'decision': {key: values[key] for key in ['score', 'threshold', 'flagged']},
        'sensitivity': {key: values[key] for key in ['sensitivity_available', 'replacement_value', 'replacement_score', 'score_delta', 'replacement_flagged']},
        'interpretation': report['scope']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    print(json.dumps(build(parser.parse_args().root), ensure_ascii=False, indent=2))
