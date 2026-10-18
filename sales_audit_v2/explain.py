"""Native tree contributions in a separate immutable evidence bundle."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import Pool
from scipy.special import expit

from general_benchmark.pipeline import write
from general_benchmark.source import digest
from literature_benchmark.pipeline import hashes
from sales_audit.core import PROFILE, partition
from sales_audit.source import obtain
from sales_audit.pipeline import verify
from .context import COLUMNS
from .core import PRIMARY

VERSION = 'sales_audit_v2_explanations_v1'
CODE = ['sales_audit_v2/explain.py']


def verify_explanations(root):
    root = Path(root)
    parent = root / 'outputs/sales_audit_v2'
    verify(root, parent)
    folder = root / 'outputs' / VERSION
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    if manifest['parent_manifest_sha256'] != digest(parent / 'manifest.json'):
        raise ValueError('Explanation parent differs')
    if hashes(root, manifest['code_sha256']) != manifest['code_sha256'] or hashes(folder, manifest['files_sha256']) != manifest['files_sha256']:
        raise ValueError('Sales explanation evidence differs')
    report = json.loads((folder / 'report.json').read_text(encoding='utf8'))
    if report['version'] != VERSION or report['model_seed'] != 11:
        raise ValueError('Explanation version/seed differs')
    return report


def build(root):
    root = Path(root).resolve()
    parent, folder = root / 'outputs/sales_audit_v2', root / 'outputs' / VERSION
    if (folder / 'manifest.json').exists():
        return verify_explanations(root)
    if folder.exists() and any(folder.iterdir()):
        raise ValueError('Preserve unregistered sales explanations')
    report = verify(root, parent)
    frame, canonical, _ = obtain(root)
    roles, _, _ = partition(frame, canonical)
    test = roles['test']
    bundle = joblib.load(parent / '11.joblib')
    chosen = bundle['chosen']
    x = bundle['context'].transform(test)
    columns = PROFILE if chosen == 'profile_catboost' else COLUMNS
    features = x[columns]
    model = bundle['models'][chosen]
    if chosen in ['profile_catboost', 'distribution_catboost', 'recall_catboost']:
        pool = Pool(features, cat_features=['Prod'])
        shap = model.get_feature_importance(pool, type='ShapValues', thread_count=4)
        margin = model.predict(pool, prediction_type='RawFormulaVal', thread_count=4)
        method = 'CatBoost native TreeSHAP; raw binary-classification margin'
    elif chosen == 'distribution_lightgbm':
        features = features.copy()
        features['Prod'] = pd.Categorical(features.Prod, categories=bundle['categories'])
        shap = model.booster_.predict(features, pred_contrib=True, num_threads=4)
        margin = model.booster_.predict(features, raw_score=True, num_threads=4)
        method = 'LightGBM native TreeSHAP; raw binary-classification margin'
    else:
        raise ValueError('No unverified attribution fallback for selected learner')
    contributions, expected = np.asarray(shap[:, :-1]), np.asarray(shap[:, -1])
    error = np.abs(expected + contributions.sum(axis=1) - margin)
    if not np.isfinite(shap).all() or not np.allclose(expected + contributions.sum(axis=1), margin, rtol=0, atol=1e-7):
        raise ValueError('Tree contributions fail additivity')
    with np.load(parent / '11.npz', allow_pickle=False) as saved:
        if not np.array_equal(saved['source_row'], test.source_row.to_numpy()) or not np.allclose(expit(margin), saved[PRIMARY], rtol=1e-12, atol=1e-12):
            raise ValueError('Explanation scores differ from frozen predictions')
    folder.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(folder / 'contributions.npz', source_row=test.source_row.to_numpy(), contributions=contributions,
        expected_margin=expected, raw_margin=margin, scores=expit(margin))
    snapshot = x[columns].copy()
    snapshot.insert(0, 'source_row', test.source_row.to_numpy())
    snapshot.to_parquet(folder / 'features.parquet', index=False)
    summary = {'version': VERSION, 'parent_version': 'sales_audit_v2', 'parent_manifest_sha256': digest(parent / 'manifest.json'),
        'model_seed': 11, 'chosen': chosen, 'rows': len(test), 'feature_columns': columns,
        'method': method, 'maximum_additivity_error': float(error.max()),
        'interpretation': 'Signed contributions to this fitted model raw log-odds score, NOT causal effects, legal reasons or confirmed fraud evidence. Scores are not calibrated population fraud probabilities. V2 reused V1 test.'}
    write(folder / 'report.json', summary)
    write(folder / 'manifest.json', {'parent_manifest_sha256': digest(parent / 'manifest.json'),
        'code_sha256': hashes(root, CODE), 'files_sha256': hashes(folder, ['contributions.npz', 'features.parquet', 'report.json'])})
    return verify_explanations(root)


def read_explanation(root, source_row):
    root = Path(root)
    report = verify_explanations(root)
    folder = root / 'outputs' / VERSION
    with np.load(folder / 'contributions.npz', allow_pickle=False) as arrays:
        matches = np.flatnonzero(arrays['source_row'] == source_row)
        if len(matches) != 1:
            raise LookupError('Sales report is outside the fixed explanation cohort')
        i = int(matches[0])
        contributions = arrays['contributions'][i]
        expected, margin, score = float(arrays['expected_margin'][i]), float(arrays['raw_margin'][i]), float(arrays['scores'][i])
    inputs = pd.read_parquet(folder / 'features.parquet')
    row = inputs.loc[inputs.source_row.eq(source_row)]
    if len(row) != 1 or abs(expected + contributions.sum() - margin) > 1e-7 or abs(expit(margin) - score) > 1e-12:
        raise ValueError('Explanation row differs')
    values = json.loads(row.to_json(orient='records', double_precision=15))[0]
    entries = [{'feature': name, 'input_value': values[name], 'contribution': float(contributions[j])}
        for j, name in enumerate(report['feature_columns'])]
    return {'version': VERSION, 'model_seed': 11, 'source_row': int(source_row), 'chosen': report['chosen'],
        'expected_margin': expected, 'raw_margin': margin, 'reconstructed_score': score,
        'additivity_error': float(abs(expected + contributions.sum() - margin)),
        'features': entries, 'interpretation': report['interpretation']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', default='.')
    print(json.dumps(build(parser.parse_args().root), indent=2))
