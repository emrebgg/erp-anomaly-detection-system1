"""Source/code/artifact bindings for the sales-invoice research snapshot."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .ingest import SOURCE_SHA256, sha256

REQUIRED = {'report.json', 'documents.parquet', 'lines.parquet', 'model.joblib',
            'freeze.json', 'controlled_report.json', 'controlled/changes.parquet',
            'controlled/scores.parquet', 'review_sample.csv', 'review_protocol.json'}
CODE = ['sales_invoices/ingest.py', 'sales_invoices/detector.py',
        'sales_invoices/benchmark.py', 'sales_invoices/pipeline.py',
        'sales_invoices/integrity.py']


def json_bytes(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def inside(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root.resolve()):
        raise ValueError('Invoice artifact path escapes its root')
    return candidate


def register(root: Path, output: Path, source: dict) -> dict:
    artifacts = {path.relative_to(output).as_posix(): sha256(path)
                 for path in output.rglob('*') if path.is_file() and path.name not in ('manifest.json', 'manifest.sha256')}
    if not REQUIRED.issubset(artifacts):
        raise ValueError('Invoice artifacts are incomplete')
    identity = {
        'schema_version': 1, 'dataset': 'uci_online_retail_ii',
        'source': {'path': 'data/sales_invoices/raw/online_retail_ii.zip', 'sha256': source['source_sha256']},
        'code': {path: sha256(root / path) for path in CODE}, 'artifacts': artifacts,
    }
    manifest = {**identity, 'analysis_id': hashlib.sha256(json_bytes(identity)).hexdigest()}
    (output / 'manifest.json').write_bytes(json_bytes(manifest))
    (output / 'manifest.sha256').write_text(sha256(output / 'manifest.json') + '\n', encoding='ascii')
    return manifest


def verify_run(root: Path, output_dir: Path | None = None) -> dict:
    root = Path(root).resolve()
    output = Path(output_dir or root / 'outputs/sales_invoices_v1').resolve()
    manifest_path = output / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if (output / 'manifest.sha256').read_text(encoding='ascii').strip() != sha256(manifest_path):
        raise ValueError('Invoice manifest changed')
    if manifest.get('schema_version') != 1 or manifest.get('dataset') != 'uci_online_retail_ii':
        raise ValueError('Unknown sales-invoice snapshot')
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    if hashlib.sha256(json_bytes(identity)).hexdigest() != manifest.get('analysis_id'):
        raise ValueError('Invoice analysis identity changed')
    if set(manifest.get('code', {})) != set(CODE) or not REQUIRED.issubset(manifest.get('artifacts', {})):
        raise ValueError('Invoice bindings are incomplete')
    if manifest.get('source', {}).get('sha256') != SOURCE_SHA256:
        raise ValueError('Unexpected invoice source')
    source = manifest['source']
    if sha256(inside(root, source['path'])) != source['sha256']:
        raise ValueError('Invoice source changed')
    for section, base in (('code', root), ('artifacts', output)):
        for relative, wanted in manifest[section].items():
            if sha256(inside(base, relative)) != wanted:
                raise ValueError(f'Invoice {section} changed: {relative}')
    report = json.loads((output / 'report.json').read_text(encoding='utf-8'))
    controlled = json.loads((output / 'controlled_report.json').read_text(encoding='utf-8'))
    if report.get('real_precision') is not None or report.get('real_recall') is not None:
        raise ValueError('Unlabelled invoices cannot publish real precision/recall')
    if controlled.get('target_definition') != 'injected_change_present':
        raise ValueError('Controlled target scope changed')
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf-8'))
    if frozen.get('model_sha256') != manifest['artifacts']['model.joblib']:
        raise ValueError('Invoice model changed after freeze')
    if frozen.get('code') != manifest['code']:
        raise ValueError('Invoice source code changed after freeze')
    if frozen.get('policy') != report.get('policy'):
        raise ValueError('Invoice policy changed after freeze')
    return manifest
