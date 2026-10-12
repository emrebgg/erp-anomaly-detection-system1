"""Serving must honor the original freeze even if a later manifest is rebound."""
import json

import pytest

from salt_audit import integrity
from salt_audit.ingest import EXPECTED_ARCHIVE_SHA256


def fixture(tmp_path, monkeypatch):
    thresholds = {'isolation_forest': .7, 'cohort': 5., 'relationships': 10.}
    frozen = {'source_archive_sha256': EXPECTED_ARCHIVE_SHA256, 'source_manifest_sha256': 'source',
              'code_sha256': {'fit.py': 'code'}, 'model_sha256': 'original_model',
              'validation_scores_sha256': 'original_validation', 'thresholds': thresholds, 'fit_labels_used': False}
    (tmp_path / 'freeze.json').write_text(json.dumps(frozen))
    manifest = {'source_archive_sha256': EXPECTED_ARCHIVE_SHA256, 'source_manifest_sha256': 'source',
                'code_sha256': frozen['code_sha256'],
                'files': {'models.joblib': 'original_model', 'validation_scores.parquet': 'original_validation'}}
    report = {'model_sha256': 'original_model', 'model_unchanged_after_scoring': True,
              'real_precision': None, 'real_recall': None,
              'detectors': [{'key': key, 'threshold': value} for key, value in thresholds.items()]}
    monkeypatch.setattr(integrity, 'verify_files', lambda root, output: (manifest, report))
    monkeypatch.setattr(integrity.joblib, 'load', lambda path: {'thresholds': dict(thresholds)})
    return manifest, report


@pytest.mark.parametrize('filename', ['models.joblib', 'validation_scores.parquet'])
def test_rebound_manifest_cannot_replace_a_frozen_artifact(tmp_path, monkeypatch, filename):
    manifest, _ = fixture(tmp_path, monkeypatch)
    manifest['files'][filename] = 'rebound_to_different_bytes'
    with pytest.raises(ValueError, match='pre-scoring freeze'):
        integrity.verify_run(tmp_path, tmp_path)


def test_serving_thresholds_and_truth_claims_must_match_freeze(tmp_path, monkeypatch):
    manifest, report = fixture(tmp_path, monkeypatch)
    assert integrity.verify_run(tmp_path, tmp_path)[0] is manifest
    report['detectors'][0]['threshold'] = .8
    with pytest.raises(ValueError, match='thresholds'):
        integrity.verify_run(tmp_path, tmp_path)
    report['detectors'][0]['threshold'] = .7
    report['real_precision'] = .99
    with pytest.raises(ValueError, match='unlabeled experiment'):
        integrity.verify_run(tmp_path, tmp_path)
