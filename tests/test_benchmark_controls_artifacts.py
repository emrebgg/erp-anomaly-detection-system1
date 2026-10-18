"""Optional full local replay: never retrains; checks thresholds against calibration only."""
import json
from pathlib import Path
import warnings

import joblib
import numpy as np
import pytest

from benchmark_controls.core import METHODS, MEMBERS, cutoff, operating_metrics, partition, predict
from benchmark_controls.pipeline import VERSION, verify
from literature_benchmark.metrics import evaluate
from literature_benchmark.source import obtain

ROOT = Path(__file__).resolve().parents[1]


def test_every_control_prediction_and_cutoff_replays_on_source():
    output = ROOT / 'outputs' / VERSION
    if not (output / 'manifest.json').exists():
        pytest.skip('Full local control experiment not installed')
    report = verify(ROOT, output)
    assert len(report['runs']) == 9
    for run in report['runs']:
        _, x, y = obtain(ROOT, run['dataset'])
        data = partition(x, y, run['seed'])
        stem = f"{run['dataset']}__{run['seed']}"
        bundle = joblib.load(output / (stem + '.joblib'))
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', message='X does not have valid feature names')
            cal_scores = predict(bundle, data['cal_x'])
            scores = predict(bundle, data['test_x'])
        for train, valid in bundle['folds']:
            assert not set(data['fit_groups'][train]) & set(data['fit_groups'][valid])
        for name in MEMBERS:
            scaler = bundle['models'][name].steps[0][1]
            np.testing.assert_allclose(scaler.data_min_, data['fit_x'].min(axis=0))
            np.testing.assert_allclose(scaler.data_max_, data['fit_x'].max(axis=0))
        checkpoint = json.loads((output / (stem + '.fit.json')).read_text(encoding='utf8'))
        for name in ['cat', 'lgb']:
            records = checkpoint['selection'][name]
            assert records['selected_candidate'] == int(np.argmax([r['oof_ap'] for r in records['candidates']]))
        with np.load(output / (stem + '.npz'), allow_pickle=False) as saved:
            np.testing.assert_array_equal(saved['source_id'], data['test_ids'])
            np.testing.assert_array_equal(saved['y'], data['test_y'])
            np.testing.assert_array_equal(saved['groups'], data['test_groups'])
            for method in METHODS:
                threshold = cutoff(data['cal_y'], cal_scores[method])
                assert threshold == bundle['thresholds'][method] == run['thresholds'][method]
                assert operating_metrics(data['cal_y'], cal_scores[method], threshold)['recall'] >= .9
                np.testing.assert_allclose(saved[method], scores[method], atol=1e-12, rtol=1e-12)
                assert evaluate(data['test_y'], scores[method]) == run['fixed'][method]
                assert operating_metrics(data['test_y'], scores[method], threshold) == run['calibrated'][method]
