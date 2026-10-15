"""Immutable byte bindings and scope checks for the independent IEEE experiment."""
import hashlib
from pathlib import Path
from anomaly_recognition.integrity import inside, json_bytes, sha256
from erpsim_context.integrity_v2 import read


def verify(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    manifest = read(output / 'manifest.json')
    if (output / 'manifest.sha256').read_text(encoding='ascii').strip() != sha256(output / 'manifest.json'):
        raise ValueError('IEEE manifest changed')
    if manifest.get('schema_version') != 1:
        raise ValueError('Unknown IEEE manifest schema')
    files = manifest.get('files', {})
    if not {'plan.json', 'freeze.json', 'report.json', 'test_scores.parquet', 'test_truth.parquet'}.issubset(files):
        raise ValueError('Incomplete IEEE registration')
    for path, wanted in files.items():
        if sha256(inside(output, path)) != wanted:
            raise ValueError('IEEE artifact changed: ' + path)
    frozen = read(output / 'freeze.json')
    for section in ('code_sha256', 'source_sha256'):
        if not frozen.get(section):
            raise ValueError('IEEE dependencies missing')
        for path, wanted in frozen[section].items():
            if sha256(inside(root, path)) != wanted:
                raise ValueError('IEEE dependency changed: ' + path)
    for section in ('model_sha256', 'development_sha256'):
        if not frozen.get(section) or any(files.get(path) != wanted for path, wanted in frozen[section].items()):
            raise ValueError('IEEE frozen artifacts changed')
    identity = hashlib.sha256(json_bytes(frozen)).hexdigest()
    report = read(output / 'report.json')
    if (report.get('analysis_id') != identity or manifest.get('analysis_id') != identity
            or any(report.get(key) != value for key, value in frozen.items())):
        raise ValueError('IEEE frozen identity changed')
    if report.get('evaluation_kind') != 'independent_real_ieee_forward_time_holdout':
        raise ValueError('IEEE provenance changed')
    if report.get('erp_performance') is not None or report.get('legal_compliance') is not None:
        raise ValueError('IEEE payment data cannot validate ERP or law')
    return report
