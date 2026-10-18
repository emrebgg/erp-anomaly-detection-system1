"""Full local V2 OOF and final prediction replay; no training or download."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from benchmark_controls.core import operating_metrics
from sales_audit.core import partition
from sales_audit.source import obtain
from sales_audit.pipeline import verify
from sales_audit_v2.context import DistributionContext
from sales_audit_v2.core import SEEDS, METHODS, CANDIDATES, PRIMARY, POINTS, choose, predict, selection_folds
from sales_audit_v2.pipeline import VERSION, thresholds
from sales_audit_v2.service import sales_cases

ROOT = Path(__file__).resolve().parents[1]


def assert_context_equal(a, b):
    pd.testing.assert_frame_equal(a.legacy.table, b.legacy.table)
    assert a.products.keys() == b.products.keys()
    for name, profile in a.products.items():
        for key in ['unit', 'quantity', 'edges']:
            np.testing.assert_array_equal(profile[key], b.products[name][key])
        for key in ['lo', 'hi', 'median', 'scale', 'conditional']:
            assert profile[key] == b.products[name][key]


def test_full_v2_oof_selection_and_all_final_scores_thresholds_replay():
    output = ROOT / 'outputs' / VERSION
    if not (output / 'manifest.json').exists():
        pytest.skip('Full local sales V2 experiment not installed')
    report = verify(ROOT, output)
    frame, canonical, _ = obtain(ROOT)
    roles, reference, _ = partition(frame, canonical)
    train = roles['train']
    selection = json.loads((output / 'selection.json').read_text(encoding='utf8'))
    with np.load(output / 'oof.npz', allow_pickle=False) as saved:
        np.testing.assert_array_equal(saved['y'], train.label)
        np.testing.assert_array_equal(saved['source_row'], train.source_row)
        np.testing.assert_array_equal(saved['groups'], train.ID)
        for fold, (fit, valid) in enumerate(selection_folds(train)):
            bundle = joblib.load(output / f'oof-{fold}.joblib')
            np.testing.assert_array_equal(bundle['role_rows']['fit'], train.iloc[fit].source_row)
            np.testing.assert_array_equal(bundle['role_rows']['valid'], train.iloc[valid].source_row)
            fit_people = set(train.iloc[fit].ID)
            assert not fit_people & set(train.iloc[valid].ID)
            expected = DistributionContext().fit(reference.loc[reference.ID.isin(fit_people)])
            assert_context_equal(bundle['context'], expected)
            scores, _ = predict(bundle, train.iloc[valid])
            assert np.all(saved['fold'][valid] == fold)
            for name in CANDIDATES + ['mean_all', 'mean_boosting']:
                np.testing.assert_allclose(saved[name][valid], scores[name], rtol=1e-12, atol=1e-12)
        chosen, ap = choose(saved, saved['y'])
        assert chosen == selection['chosen'] and ap == selection['oof_ap']
    for run in report['runs']:
        bundle = joblib.load(output / f"{run['seed']}.joblib")
        assert_context_equal(bundle['context'], DistributionContext().fit(reference))
        for name, part in roles.items():
            np.testing.assert_array_equal(bundle['role_rows'][name], part.source_row)
        scores, _ = predict(bundle, roles['test'], selection['chosen'])
        calibration, _ = predict(bundle, roles['calibration'], selection['chosen'])
        assert run['thresholds'] == bundle['thresholds']
        replayed_cutoffs = thresholds(roles['calibration'].label.to_numpy(), calibration)
        for method in METHODS:
            for point in POINTS:
                assert replayed_cutoffs[method][point] == pytest.approx(bundle['thresholds'][method][point], abs=1e-12, rel=1e-12)
        with np.load(output / f"{run['seed']}.npz", allow_pickle=False) as saved:
            np.testing.assert_array_equal(saved['source_row'], roles['test'].source_row)
            np.testing.assert_array_equal(saved['groups'], roles['test'].ID)
            np.testing.assert_array_equal(saved['y'], roles['test'].label)
            for method in METHODS:
                np.testing.assert_allclose(saved[method], scores[method], rtol=1e-12, atol=1e-12)
                for point in POINTS:
                    cut = bundle['thresholds'][method][point]
                    np.testing.assert_array_equal(scores[method] >= cut, saved[method] >= cut)
                    # Parallel ExtraTrees reductions can reorder near-tied scores
                    # at ~1e-16. Frozen NPZ scores are the published metric input.
                    assert operating_metrics(saved['y'], saved[method], cut) == run['metrics'][point][method]
    cases = pd.read_parquet(output / 'cases.parquet')
    fields = ['source_row', 'ID', 'Prod', 'Quant', 'Val', 'Insp', 'label']
    pd.testing.assert_frame_equal(cases[fields].reset_index(drop=True), roles['test'][fields].reset_index(drop=True))
    first = next(r for r in report['runs'] if r['seed'] == SEEDS[0])
    assert sales_cases(ROOT)['change_counts'] == first['changes_vs_v1']
    for change, count in first['changes_vs_v1'].items():
        assert sales_cases(ROOT, change=change)['total'] == count
