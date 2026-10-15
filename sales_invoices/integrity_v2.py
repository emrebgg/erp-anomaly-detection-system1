"""Frozen development refinement, explicitly dependent on the seen v1 snapshot."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .ingest import sha256
from .integrity import inside, json_bytes, verify_run as verify_parent

CODE = ['sales_invoices/guardrails_v2.py', 'sales_invoices/pipeline_v2.py', 'sales_invoices/integrity_v2.py']
REQUIRED = {'report.json', 'documents.parquet', 'lines.parquet', 'model.joblib', 'guardrails.joblib',
            'freeze.json', 'controlled_report.json', 'controlled/changes.parquet',
            'controlled/scores.parquet', 'review_sample.csv', 'review_protocol.json'}


def register(root: Path, output: Path, parent_output: Path, parent: dict) -> dict:
    artifacts = {path.relative_to(output).as_posix(): sha256(path) for path in output.rglob('*')
                 if path.is_file() and path.name not in ('manifest.json', 'manifest.sha256')}
    identity = {'schema_version': 2, 'dataset': 'uci_online_retail_ii',
                'source': parent['source'],
                'parent': {'path': parent_output.relative_to(root).as_posix(),
                           'analysis_id': parent['analysis_id'],
                           'manifest_sha256': sha256(parent_output / 'manifest.json')},
                'code': {path: sha256(root / path) for path in CODE}, 'artifacts': artifacts}
    manifest = {**identity, 'analysis_id': hashlib.sha256(json_bytes(identity)).hexdigest()}
    (output / 'manifest.json').write_bytes(json_bytes(manifest))
    (output / 'manifest.sha256').write_text(sha256(output / 'manifest.json') + '\n', encoding='ascii')
    return manifest


def verify_run(root: Path, output_dir: Path | None = None) -> dict:
    root = Path(root).resolve()
    output = Path(output_dir or root / 'outputs/sales_invoices_v2').resolve()
    manifest_path = output / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if (output / 'manifest.sha256').read_text(encoding='ascii').strip() != sha256(manifest_path):
        raise ValueError('Sales v2 manifest changed')
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    if (manifest.get('schema_version') != 2 or manifest.get('dataset') != 'uci_online_retail_ii'
            or hashlib.sha256(json_bytes(identity)).hexdigest() != manifest.get('analysis_id')):
        raise ValueError('Unknown or changed sales v2 identity')
    parent_info = manifest['parent']
    parent_dir = inside(root, parent_info['path'])
    parent = verify_parent(root, parent_dir)
    if (parent_info['analysis_id'] != parent['analysis_id']
            or parent_info['manifest_sha256'] != sha256(parent_dir / 'manifest.json')
            or manifest['source'] != parent['source']):
        raise ValueError('Sales v2 parent changed')
    if set(manifest.get('code', {})) != set(CODE) or not REQUIRED.issubset(manifest.get('artifacts', {})):
        raise ValueError('Sales v2 bindings are incomplete')
    for section, base in (('code', root), ('artifacts', output)):
        for relative, wanted in manifest[section].items():
            if sha256(inside(base, relative)) != wanted:
                raise ValueError(f'Sales v2 {section} changed: {relative}')
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf-8'))
    report = json.loads((output / 'report.json').read_text(encoding='utf-8'))
    controlled = json.loads((output / 'controlled_report.json').read_text(encoding='utf-8'))
    if (frozen.get('code') != manifest['code']
            or frozen.get('parent_analysis_id') != parent['analysis_id']
            or frozen.get('model_sha256') != manifest['artifacts']['model.joblib']
            or frozen.get('guardrails_sha256') != manifest['artifacts']['guardrails.joblib']
            or frozen.get('policy') != report.get('policy')):
        raise ValueError('Sales v2 freeze changed')
    for key, wanted in {'prior_test_seen': True, 'independent_test': False,
                        'base_model_refitted': False, 'guards_fit_training_only': True}.items():
        if frozen.get(key) is not wanted:
            raise ValueError('Sales v2 frozen evaluation scope changed: ' + key)
    for filename in ('model.joblib', 'lines.parquet'):
        if manifest['artifacts'][filename] != parent['artifacts'][filename]:
            raise ValueError('Sales v2 changed inherited source or base model')
    if (report.get('real_precision') is not None or report.get('real_recall') is not None
            or report.get('version') != 'v2'
            or report.get('parent_analysis_id') != parent['analysis_id']
            or report.get('evaluation_kind') != 'reused_sales_invoice_development_v2'
            or report.get('prior_test_seen') is not True or report.get('independent_test') is not False
            or controlled.get('target_definition') != 'injected_change_present'
            or controlled.get('prior_test_seen') is not True
            or controlled.get('independent_test') is not False
            or controlled.get('real_precision') is not None or controlled.get('real_recall') is not None):
        raise ValueError('Sales v2 evaluation scope changed')
    return manifest
