"""Local frozen-source replay, no fitting and no download."""
import json
from pathlib import Path
import warnings

import joblib
import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from benchmark_controls.core import cutoff, operating_metrics
from literature_benchmark.metrics import evaluate
from prospective_benchmark.core import METHODS, MEMBERS, partition, predict
from prospective_benchmark.pipeline import VERSION, verify
from prospective_benchmark.source import obtain

ROOT = Path(__file__).resolve().parents[1]


def test_all_new_source_predictions_selection_and_cutoffs_replay():
    output = ROOT / 'outputs' / VERSION
    if not (output / 'manifest.json').exists():
        pytest.skip('Full local prospective experiment not installed')
    report = verify(ROOT, output)
    assert len(report['runs']) == 12
    row_sets = {}
    for run in report['runs']:
        _, x, y = obtain(ROOT, run['dataset'])
        data = partition(x, y)
        stem = f"{run['dataset']}__{run['seed']}"
        bundle = joblib.load(output / (stem + '.joblib'))
        if run['dataset'] not in row_sets:
            row_sets[run['dataset']] = data['test_ids']
        np.testing.assert_array_equal(row_sets[run['dataset']], data['test_ids'])
        for train, valid in bundle['folds']:
            assert not set(data['fit_groups'][train]) & set(data['fit_groups'][valid])
        aps = {m: average_precision_score(data['fit_y'], bundle['oof'][m]) for m in MEMBERS}
        assert bundle['chosen'] == run['chosen'] == max(aps, key=aps.get)
        for m in MEMBERS:
            scaler = bundle['models'][m].steps[0][1]
            np.testing.assert_allclose(scaler.data_min_, data['fit_x'].min(axis=0))
            np.testing.assert_allclose(scaler.data_max_, data['fit_x'].max(axis=0))
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', message='X does not have valid feature names')
            scores, cal = predict(bundle, data['test_x']), predict(bundle, data['cal_x'])
        with np.load(output / (stem + '.npz'), allow_pickle=False) as saved:
            np.testing.assert_array_equal(saved['source_id'], data['test_ids'])
            np.testing.assert_array_equal(saved['y'], data['test_y'])
            np.testing.assert_array_equal(saved['groups'], data['test_groups'])
            for method in METHODS:
                threshold = cutoff(data['cal_y'], cal[method])
                assert threshold == bundle['thresholds'][method] == run['thresholds'][method]
                np.testing.assert_allclose(saved[method], scores[method], rtol=1e-12, atol=1e-12)
                assert evaluate(data['test_y'], scores[method]) == run['fixed'][method]
                assert operating_metrics(data['test_y'], scores[method], threshold) == run['calibrated'][method]
