"""Additive control refinement, explicitly linked to the already-seen v1 corpus."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .controls_source import source_paths
from .integrity import inside, json_bytes, verify as verify_parent
from .source import digest

CODE = [f'invoice_benchmark/{name}.py' for name in ('source', 'metrics', 'integrity', 'controls_source',
        'controls_v2', 'controls_integrity_v2', 'controls_pipeline_v2')]


def verify(root, output=None):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/invoice_controls_v2').resolve()
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    identity = {name: value for name, value in manifest.items() if name != 'analysis_id'}
    if (manifest.get('dataset') != 'invoice_controls_v2' or manifest.get('schema_version') != 1
            or hashlib.sha256(json_bytes(identity)).hexdigest() != manifest.get('analysis_id')
            or (output / 'manifest.sha256').read_text(encoding='ascii').strip() != digest(output / 'manifest.json')):
        raise ValueError('Invoice controls v2 identity changed')
    if set(manifest['code']) != set(CODE) or set(manifest['source']) != set(source_paths(root)):
        raise ValueError('Invoice controls v2 bindings incomplete')
    if not {'report.json', 'freeze.json', 'cases.json'}.issubset(manifest['artifacts']):
        raise ValueError('Invoice controls v2 artifacts incomplete')
    for section, base in (('code', root), ('source', root), ('artifacts', output)):
        for name, wanted in manifest[section].items():
            if digest(inside(base, name)) != wanted:
                raise ValueError('Invoice controls v2 changed: ' + name)
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    report = json.loads((output / 'report.json').read_text(encoding='utf8'))
    parent_output = root / 'outputs/invoice_controls_v1'
    parent = verify_parent(root, parent_output, 'invoice_controls_v1')
    if (frozen.get('code') != manifest['code'] or frozen.get('source') != manifest['source']
            or frozen.get('parent_analysis_id') != parent['analysis_id']
            or frozen.get('parent_manifest_sha256') != digest(parent_output / 'manifest.json')
            or frozen.get('prior_examples_seen') is not True or frozen.get('independent_test') is not False
            or report.get('prior_examples_seen') is not True or report.get('independent_test') is not False
            or report.get('version') != 'v2' or report.get('dataset', {}).get('synthetic') is not True
            or report.get('real_fraud_precision') is not None or report.get('real_fraud_recall') is not None):
        raise ValueError('Invoice controls v2 evaluation scope changed')
    return manifest
