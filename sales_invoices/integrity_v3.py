"""Hash-bound, seen-period price-context experiment on the verified v2 parent."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .ingest import sha256
from .integrity import inside, json_bytes
from .integrity_v2 import verify_run as verify_parent

CODE = ['sales_invoices/price_levels_v3.py', 'sales_invoices/price_quantiles_v3.py',
        'sales_invoices/price_calibration_v3.py', 'sales_invoices/price_benchmark_v3.py',
        'sales_invoices/pipeline_v3.py', 'sales_invoices/integrity_v3.py']
REQUIRED = {'report.json', 'documents.parquet', 'lines.parquet', 'model.joblib', 'guardrails.joblib',
            'price_models.joblib', 'freeze.json', 'controlled_report.json', 'controlled/changes.parquet',
            'controlled/scores.parquet', 'controlled/paired_price_changes.parquet',
            'controlled/paired_price_scores.parquet', 'price_scores_supported_levels.parquet',
            'price_scores_conditional_quantiles.parquet', 'review_sample.csv', 'review_protocol.json'}


def register(root, output, parent_output, parent):
    artifacts = {path.relative_to(output).as_posix(): sha256(path) for path in output.rglob('*')
                 if path.is_file() and path.name not in ('manifest.json', 'manifest.sha256')}
    identity = {'schema_version': 3, 'dataset': 'uci_online_retail_ii', 'source': parent['source'],
                'parent': {'path': parent_output.relative_to(root).as_posix(), 'analysis_id': parent['analysis_id'],
                           'manifest_sha256': sha256(parent_output / 'manifest.json')},
                'code': {path: sha256(root / path) for path in CODE}, 'artifacts': artifacts}
    manifest = {**identity, 'analysis_id': hashlib.sha256(json_bytes(identity)).hexdigest()}
    (output / 'manifest.json').write_bytes(json_bytes(manifest))
    (output / 'manifest.sha256').write_text(sha256(output / 'manifest.json') + '\n', encoding='ascii')
    return manifest


def verify_run(root: Path, output_dir=None):
    root = Path(root).resolve()
    output = Path(output_dir or root / 'outputs/sales_invoices_v3').resolve()
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf-8'))
    if (output / 'manifest.sha256').read_text(encoding='ascii').strip() != sha256(output / 'manifest.json'):
        raise ValueError('Sales v3 manifest changed')
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    if (manifest.get('schema_version') != 3 or manifest.get('dataset') != 'uci_online_retail_ii'
            or hashlib.sha256(json_bytes(identity)).hexdigest() != manifest.get('analysis_id')):
        raise ValueError('Unknown or changed sales v3 identity')
    info = manifest['parent']
    parent_dir = inside(root, info['path'])
    parent = verify_parent(root, parent_dir)
    if (info['analysis_id'] != parent['analysis_id'] or manifest['source'] != parent['source']
            or info['manifest_sha256'] != sha256(parent_dir / 'manifest.json')):
        raise ValueError('Sales v3 parent changed')
    if set(manifest.get('code', {})) != set(CODE) or not REQUIRED.issubset(manifest.get('artifacts', {})):
        raise ValueError('Sales v3 bindings are incomplete')
    for section, base in (('code', root), ('artifacts', output)):
        for relative, wanted in manifest[section].items():
            if sha256(inside(base, relative)) != wanted:
                raise ValueError(f'Sales v3 {section} changed: {relative}')
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf-8'))
    report = json.loads((output / 'report.json').read_text(encoding='utf-8'))
    controlled = json.loads((output / 'controlled_report.json').read_text(encoding='utf-8'))
    if (frozen.get('code') != manifest['code'] or frozen.get('policy') != report.get('policy')
            or frozen.get('parent_analysis_id') != parent['analysis_id']):
        raise ValueError('Sales v3 freeze changed')
    for file in ('model.joblib', 'guardrails.joblib', 'price_models.joblib'):
        if frozen.get(file + '_sha256') != manifest['artifacts'][file]:
            raise ValueError('Sales v3 frozen model changed')
    for file in ('model.joblib', 'guardrails.joblib'):
        if manifest['artifacts'][file] != parent['artifacts'][file]:
            raise ValueError('Sales v3 inherited model changed')
    for key, value in {'prior_test_seen': True, 'independent_test': False, 'base_model_refitted': False,
                       'price_models_fit_training_only': True, 'thresholds_calibration_only': True,
                       'model_selected_using_test': False, 'primary_budget': 0.01,
                       'primary_model': 'supported_levels'}.items():
        if ((isinstance(value, bool) and frozen.get(key) is not value)
                or (not isinstance(value, bool) and frozen.get(key) != value)):
            raise ValueError('Sales v3 frozen evaluation scope changed: ' + key)
    for payload in (report, controlled):
        if (payload.get('version') != 'v3' or payload.get('prior_test_seen') is not True
                or payload.get('independent_test') is not False or payload.get('real_precision') is not None
                or payload.get('real_recall') is not None):
            raise ValueError('Sales v3 evaluation scope changed')
    if (report.get('parent_analysis_id') != parent['analysis_id']
            or report.get('evaluation_kind') != 'reused_sales_invoice_development_v3'
            or controlled.get('target_definition') != 'injected_change_present'):
        raise ValueError('Sales v3 evaluation meaning changed')
    return manifest
