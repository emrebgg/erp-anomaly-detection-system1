"""Source/code/artifact-bound release bundles for separate invoice experiments."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .source import digest


def json_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf8')


def write_json(path, value):
    Path(path).write_bytes(json_bytes(value) + b'\n')


def inside(base, relative):
    target = (Path(base) / relative).resolve()
    if not target.is_relative_to(Path(base).resolve()):
        raise ValueError('Invoice bundle path leaves its root')
    return target


def register(root, output, dataset, source_files, code_files):
    identity = {'schema_version': 1, 'dataset': dataset,
                'source': {name: digest(inside(root, name)) for name in source_files},
                'code': {name: digest(inside(root, name)) for name in code_files},
                'artifacts': {path.relative_to(output).as_posix(): digest(path) for path in output.rglob('*')
                              if path.is_file() and path.name not in ('manifest.json', 'manifest.sha256')}}
    result = {**identity, 'analysis_id': hashlib.sha256(json_bytes(identity)).hexdigest()}
    (output / 'manifest.json').write_bytes(json_bytes(result))
    (output / 'manifest.sha256').write_text(digest(output / 'manifest.json') + '\n', encoding='ascii')
    return result


def verify(root, output, dataset='synb2b_v1'):
    root, output = Path(root).resolve(), Path(output).resolve()
    result = json.loads((output / 'manifest.json').read_text(encoding='utf8'))
    if (output / 'manifest.sha256').read_text(encoding='ascii').strip() != digest(output / 'manifest.json'):
        raise ValueError('Invoice benchmark manifest changed')
    identity = {key: value for key, value in result.items() if key != 'analysis_id'}
    if (result.get('schema_version') != 1 or result.get('dataset') != dataset
            or hashlib.sha256(json_bytes(identity)).hexdigest() != result.get('analysis_id')):
        raise ValueError('Invoice benchmark identity changed')
    for section, base in (('source', root), ('code', root), ('artifacts', output)):
        if not result.get(section):
            raise ValueError('Invoice benchmark bindings incomplete')
        for relative, wanted in result[section].items():
            if digest(inside(base, relative)) != wanted:
                raise ValueError(f'Invoice benchmark {section} changed: {relative}')
    frozen = json.loads((output / 'freeze.json').read_text(encoding='utf8'))
    report = json.loads((output / 'report.json').read_text(encoding='utf8'))
    if (frozen.get('code') != result['code'] or frozen.get('source') != result['source']
            or report.get('dataset', {}).get('synthetic') is not True
            or report.get('real_fraud_precision') is not None or report.get('real_fraud_recall') is not None):
        raise ValueError('Invoice benchmark frozen scope changed')
    if dataset == 'synb2b_v1':
        from .pipeline import CODE
        from .source import SOURCE_PATH, SOURCE_SHA256
        required = {'report.json', 'freeze.json', 'plan.json', 'events.parquet', 'features.parquet',
                    'predictions.parquet', 'calibration_predictions.parquet', 'splits.parquet'}
        if (set(result['code']) != set(CODE) or result['source'] != {SOURCE_PATH: SOURCE_SHA256}
                or not required.issubset(result['artifacts'])):
            raise ValueError('SynB2B required bindings missing')
        for key, wanted in {'classifier_fit_train_only': True, 'selection_calibration_only': True,
                            'test_used_for_selection': False, 'strict_past_history': True}.items():
            if frozen.get(key) is not wanted:
                raise ValueError('SynB2B training/evaluation protocol changed')
        if (report.get('selected_model') != frozen.get('selected_model')
                or report.get('selected_threshold') != frozen.get('selected_threshold')):
            raise ValueError('SynB2B selected model changed')
        for relative, wanted in frozen['models'].items():
            if result['artifacts'].get(relative) != wanted:
                raise ValueError('SynB2B model changed after freeze')
    elif dataset == 'invoice_controls_v1':
        from .controls_pipeline import CODE
        from .controls_source import source_paths
        if set(result['code']) != set(CODE) or set(result['source']) != set(source_paths(root)):
            raise ValueError('Invoice controls bindings incomplete')
    else:
        raise ValueError('Unknown invoice dataset')
    return result
