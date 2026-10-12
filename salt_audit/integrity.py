"""Cross-bind the serving release to its pre-scoring freeze without refitting it."""
from pathlib import Path

import joblib

from .ingest import EXPECTED_ARCHIVE_SHA256
from .model import KEYS
from .pipeline import read_json, verify_run as verify_files


def verify_run(root: Path, output: Path | None = None):
    root = Path(root).resolve()
    output = Path(output or root / 'outputs/salt_audit/v2')
    manifest, report = verify_files(root, output)
    freeze = read_json(output / 'freeze.json')
    if (manifest['source_archive_sha256'] != EXPECTED_ARCHIVE_SHA256
            or freeze['source_archive_sha256'] != EXPECTED_ARCHIVE_SHA256
            or manifest['source_manifest_sha256'] != freeze['source_manifest_sha256']
            or manifest['code_sha256'] != freeze['code_sha256']
            or manifest['files']['models.joblib'] != freeze['model_sha256']
            or manifest['files']['validation_scores.parquet'] != freeze['validation_scores_sha256']):
        raise ValueError('SALT serving artifacts differ from the pre-scoring freeze')
    if (report['model_sha256'] != freeze['model_sha256']
            or report['model_unchanged_after_scoring'] is not True
            or report['real_precision'] is not None or report['real_recall'] is not None
            or freeze['fit_labels_used'] is not False):
        raise ValueError('SALT report contradicts the frozen unlabeled experiment')
    thresholds = {row['key']: row['threshold'] for row in report['detectors'] if row['key'] in KEYS}
    bundle = joblib.load(output / 'models.joblib')  # verified local model, never an uploaded pickle
    if thresholds != freeze['thresholds'] or bundle['thresholds'] != freeze['thresholds']:
        raise ValueError('SALT serving thresholds differ from the validation freeze')
    return manifest, report
