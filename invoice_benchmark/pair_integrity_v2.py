"""Separate lineage and scope verification; frozen v1 verification is unchanged."""
import hashlib
import json
from pathlib import Path

from .integrity import inside, json_bytes, verify as verify_parent
from .pair_protocol_v2 import CODE, GENERATOR_PATH, GENERATOR_SHA256, REPLICA_ARGS, SEEDS
from .source import SOURCE_PATH, SOURCE_SHA256, digest


def verify(root, output=None):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/synb2b_pairs_v2').resolve()
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    identity = {key: value for key, value in manifest.items() if key != 'analysis_id'}
    if (manifest.get('dataset') != 'synb2b_pairs_v2' or manifest.get('schema_version') != 1
            or hashlib.sha256(json_bytes(identity)).hexdigest() != manifest.get('analysis_id')
            or (output / 'manifest.sha256').read_text(encoding='ascii').strip() != digest(output / 'manifest.json')):
        raise ValueError('Pair-context experiment identity changed')
    expected_source = {SOURCE_PATH: SOURCE_SHA256, GENERATOR_PATH: GENERATOR_SHA256}
    if set(manifest['code']) != set(CODE) or manifest['source'] != expected_source:
        raise ValueError('Pair-context bindings are incomplete')
    required = {'plan.json', 'freeze.json', 'report.json', 'features.parquet', 'pair_evidence.parquet',
                'predictions.parquet', 'calibration_predictions.parquet'}
    for seed in SEEDS:
        required.update(f'replicas/{seed}/{name}' for name in ('source.parquet', 'features.parquet', 'predictions.parquet', 'report.json'))
    if not required.issubset(manifest['artifacts']):
        raise ValueError('Pair-context artifact inventory incomplete')
    for section, base in (('source', root), ('code', root), ('artifacts', output)):
        for name, expected in manifest[section].items():
            if digest(inside(base, name)) != expected:
                raise ValueError('Pair-context binding changed: ' + name)
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    report = json.loads((output / 'report.json').read_text(encoding='utf8'))
    parent_output = root / 'outputs/synb2b_v1'
    parent = verify_parent(root, parent_output)
    if (frozen['code'] != manifest['code'] or frozen['source'] != manifest['source']
            or frozen['parent_analysis_id'] != parent['analysis_id']
            or frozen['parent_manifest_sha256'] != digest(parent_output / 'manifest.json')
            or frozen['replica_seeds'] != list(SEEDS) or frozen['replica_arguments'] != REPLICA_ARGS):
        raise ValueError('Pair-context frozen lineage/protocol changed')
    for key, value in {'prior_test_seen': True, 'independent_test': False,
                       'classifier_fit_train_only': True, 'selection_calibration_only': True,
                       'replicas_used_for_selection': False, 'strict_past_history': True,
                       'replicas_generated_after_freeze': True}.items():
        if frozen.get(key) is not value or report.get(key) is not value:
            raise ValueError('Pair-context evaluation scope changed: ' + key)
    if (report['dataset']['synthetic'] is not True or report.get('real_fraud_precision') is not None
            or report.get('real_fraud_recall') is not None or report.get('system2_used') is not False
            or report['selected_model'] != frozen['selected_model']
            or report['selected_threshold'] != frozen['selected_threshold']):
        raise ValueError('Pair-context reported scope/model changed')
    for name, expected in {**frozen['models'], **frozen['development_files']}.items():
        if manifest['artifacts'].get(name) != expected:
            raise ValueError('Pair-context model changed after freeze')
    parent_model = frozen['parent_model']
    if parent['artifacts'].get(parent_model['name']) != parent_model['sha256']:
        raise ValueError('Frozen parent model changed')
    if [item['seed'] for item in report['replications']] != list(SEEDS):
        raise ValueError('Pair-context replica report inventory changed')
    return manifest
