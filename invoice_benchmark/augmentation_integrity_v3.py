"""Immutable augmented study, its fixed V2 baseline and fresh-network inventory."""
import hashlib
import json
from pathlib import Path

from .augmentation_models_v3 import PARAMETERS
from .augmentation_protocol_v3 import CODE, FLAGS, ROLES
from .integrity import inside, json_bytes
from .pair_integrity_v2 import verify as verify_parent
from .pair_protocol_v2 import GENERATOR_PATH, GENERATOR_SHA256
from .source import SOURCE_PATH, SOURCE_SHA256, digest


def verify(root, output=None):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/synb2b_augmented_v3').resolve()
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    sources = {SOURCE_PATH: SOURCE_SHA256, GENERATOR_PATH: GENERATOR_SHA256}
    if (manifest.get('schema_version') != 1 or manifest.get('dataset') != 'synb2b_augmented_v3'
            or hashlib.sha256(json_bytes(identity)).hexdigest() != manifest.get('analysis_id')
            or (output / 'manifest.sha256').read_text().strip() != digest(output / 'manifest.json')
            or manifest.get('source') != sources or set(manifest.get('code', {})) != set(CODE)):
        raise ValueError('Augmented study identity/source/code differs')
    required = {'plan.json', 'freeze.json', 'report.json', 'train_features.parquet', 'train_targets.parquet',
                'calibration_features.parquet', 'calibration_targets.parquet', 'calibration_predictions.parquet'}
    required.update(name + '.joblib' for name in PARAMETERS)
    for role, seeds in ROLES.items():
        for seed in seeds:
            required.update(f'networks/{seed}/{name}' for name in ('source.parquet', 'features.parquet'))
            if role == 'test':
                required.update(f'networks/{seed}/{name}' for name in ('pair_evidence.parquet', 'predictions.parquet', 'report.json'))
    if not required.issubset(manifest['artifacts']):
        raise ValueError('Augmented study artifact inventory incomplete')
    for section, base in (('source', root), ('code', root), ('artifacts', output)):
        for name, expected in manifest[section].items():
            if digest(inside(base, name)) != expected:
                raise ValueError('Augmented study binding changed: ' + name)
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    report = json.loads((output / 'report.json').read_text(encoding='utf8'))
    parent_output = root / 'outputs/synb2b_pairs_v2'
    parent = verify_parent(root, parent_output)
    if (frozen['code'] != manifest['code'] or frozen['source'] != sources
            or frozen['parent_analysis_id'] != parent['analysis_id']
            or frozen['parent_manifest_sha256'] != digest(parent_output / 'manifest.json')
            or frozen['network_roles'] != {name: list(seeds) for name, seeds in ROLES.items()}
            or frozen.get('sealed_before_test_generation') is not True):
        raise ValueError('Augmented study lineage/freeze differs')
    for key, value in FLAGS.items():
        if frozen.get(key) is not value or report.get(key) is not value:
            raise ValueError('Augmented study scope changed: ' + key)
    if (report['dataset']['synthetic'] is not True or report.get('real_fraud_precision') is not None
            or report.get('real_fraud_recall') is not None or report.get('system2_used') is not False
            or report['selected_model'] != frozen['selected_model']
            or report['selected_threshold'] != frozen['selected_threshold']
            or [item['seed'] for item in report['replications']] != list(ROLES['test'])):
        raise ValueError('Augmented study reported target/model differs')
    for name, expected in {**frozen['models'], **frozen['development_files']}.items():
        if manifest['artifacts'].get(name) != expected:
            raise ValueError('Augmented study changed after freeze: ' + name)
    return manifest
