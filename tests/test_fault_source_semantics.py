"""Check what the benchmark labels mean; never trains or downloads via tests."""
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest
from sklearn.preprocessing import MinMaxScaler

from benchmark_controls.core import partition
from general_benchmark.source import digest
from literature_benchmark.models import crossfit_folds
from literature_benchmark.source import DATASETS

ROOT = Path(__file__).resolve().parents[1]


def test_committed_fault_semantics_record_matches_pinned_benchmark():
    audit = json.loads((ROOT / 'docs/benchmarks/fault_source_semantics_v1/audit.json').read_text(encoding='utf8'))
    assert audit['benchmark_source_sha256'] == DATASETS['fault'][-1]
    assert audit['same_label_as_other_faults_exact'] is True
    assert audit['same_feature_rows_exact'] is False
    assert audit['uci_shape'] == [1941, 34]
    assert audit['original_class_counts'] == [158, 190, 391, 72, 55, 402, 673]
    assert audit['feature_transform_matches']['zscore_ddof1']['allclose_1e_9'] is True


def test_original_uci_labels_features_and_fold_scaling_replay():
    folder = ROOT / 'data/general_adbench/source_semantics'
    archive, source = folder / 'steel_plates_faults.zip', ROOT / 'data/general_adbench/raw/12_fault.npz'
    if not archive.exists() or not source.exists():
        pytest.skip('Original UCI audit source not installed')
    audit = json.loads((ROOT / 'docs/benchmarks/fault_source_semantics_v1/audit.json').read_text(encoding='utf8'))
    assert digest(archive) == audit['archive_sha256'] and digest(source) == audit['benchmark_source_sha256']
    with ZipFile(archive) as package:
        raw = package.read(audit['member'])
    import hashlib
    assert hashlib.sha256(raw).hexdigest() == audit['member_sha256']
    uci = np.loadtxt(BytesIO(raw))
    with np.load(source, allow_pickle=False) as data:
        x, y = data['X'], data['y'].ravel()
    np.testing.assert_array_equal(y, uci[:, -1])
    np.testing.assert_array_equal(uci[:, 27:].sum(axis=0), audit['original_class_counts'])
    original = uci[:, :27]
    np.testing.assert_allclose(x, (original - original.mean(axis=0)) / original.std(axis=0, ddof=1), atol=1e-9, rtol=1e-9)
    for seed in [1, 2, 3]:
        data = partition(x, y, seed)
        fit, cal, test = data['fit_ids'], data['cal_ids'], data['test_ids']
        pairs = [(fit, cal), (fit, test)]
        for train, valid in crossfit_folds(x[fit], y[fit], data['fit_groups'], seed):
            pairs.append((fit[train], fit[valid]))
        for train, valid in pairs:
            raw_scaled = MinMaxScaler().fit(original[train]).transform(original[valid])
            publisher_scaled = MinMaxScaler().fit(x[train]).transform(x[valid])
            np.testing.assert_allclose(raw_scaled, publisher_scaled, rtol=1e-11, atol=1e-11)
