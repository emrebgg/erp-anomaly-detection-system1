"""Full local evidence replay. Never fit, download or modify an experiment."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from benchmark_controls.core import cutoff, operating_metrics
from sales_audit.core import METHODS, SEEDS, ProductContext, partition, predict, f1_cutoff
from sales_audit.pipeline import VERSION, verify
from sales_audit.source import obtain
from sales_audit.service import sales_cases

ROOT = Path(__file__).resolve().parents[1]


def test_sales_frozen_predictions_calibration_cutoffs_source_rows_and_context_replay():
    output = ROOT / 'outputs' / VERSION
    if not (output / 'manifest.json').exists():
        pytest.skip('Full local sales audit experiment not installed')
    report = verify(ROOT, output)
    frame, canonical, source_audit = obtain(ROOT)
    roles, reference, role_audit = partition(frame, canonical)
    assert source_audit == report['source_audit'] and role_audit == report['role_audit']
    expected_context = ProductContext().fit(reference)
    test, cal = roles['test'], roles['calibration']
    for seed in SEEDS:
        bundle = joblib.load(output / f'{seed}.joblib')
        run = next(r for r in report['runs'] if r['seed'] == seed)
        pd.testing.assert_frame_equal(bundle['context'].table, expected_context.table)
        assert bundle['fit_reference_rows'] == len(reference) and bundle['fit_labelled_rows'] == len(roles['train'])
        for name, part in roles.items():
            np.testing.assert_array_equal(bundle['role_rows'][name], part.source_row)
        scores, features = predict(bundle, test)
        calibration, _ = predict(bundle, cal)
        assert run['test_profile_coverage'] == features.profile_known.mean()
        with np.load(output / f'{seed}.npz', allow_pickle=False) as saved:
            np.testing.assert_array_equal(saved['source_row'], test.source_row)
            np.testing.assert_array_equal(saved['y'], test.label)
            np.testing.assert_array_equal(saved['groups'], test.ID)
            for method in METHODS:
                np.testing.assert_allclose(saved[method], scores[method], rtol=1e-12, atol=1e-12)
                thresholds = {'calibration_max_f1': f1_cutoff(cal.label, calibration[method]),
                    'fixed_half': .5, 'calibration_recall90': cutoff(cal.label, calibration[method])}
                assert thresholds == bundle['thresholds'][method] == run['thresholds'][method]
                for point, threshold in thresholds.items():
                    assert operating_metrics(test.label.to_numpy(), scores[method], threshold) == run['metrics'][point][method]
    cases = pd.read_parquet(output / 'cases.parquet')
    fields = ['source_row', 'ID', 'Prod', 'Quant', 'Val', 'Insp', 'label']
    pd.testing.assert_frame_equal(cases[fields].reset_index(drop=True), test[fields].reset_index(drop=True))
    assert sales_cases(ROOT)['counts'] == {'tp': 219, 'fp': 36, 'fn': 34, 'tn': 2153}
