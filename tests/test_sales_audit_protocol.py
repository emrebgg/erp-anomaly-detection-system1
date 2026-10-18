import numpy as np
import pandas as pd
import pytest

from sales_audit import core
from sales_audit.source import canonical_labels
from sales_audit.metrics import clustered_interval
from sales_audit.pipeline import run


def frame(n=240):
    return pd.DataFrame({'ID': ['s' + str(i // 4) for i in range(n)], 'Prod': ['p' + str(i % 2) for i in range(n)],
        'Quant': np.arange(n) % 17 + 100., 'Val': (np.arange(n) % 17 + 100.) * 10,
        'Insp': np.where(np.arange(n) % 8 == 0, 'fraud', 'ok'), 'source_row': np.arange(1, n + 1)})


def test_unknown_never_negative_duplicates_collapsed_conflicts_removed():
    data = pd.DataFrame({'ID': ['a'] * 7, 'Prod': ['p'] * 7, 'Quant': [1, 1, 2, 3, 3, 4, 5],
        'Val': [10, 10, 20, 30, 30, np.nan, 50], 'Insp': ['ok', 'ok', 'unkn', 'ok', 'fraud', 'fraud', 'fraud'],
        'source_row': range(1, 8)})
    canonical, audit = canonical_labels(data)
    assert canonical.source_row.tolist() == [1, 6, 7]
    assert canonical.label.tolist() == [0, 1, 1]
    assert audit['ambiguous_input_groups'] == 1 and audit['ambiguous_labelled_rows_excluded'] == 2
    assert audit['same_label_duplicate_rows_excluded'] == 1 and audit['unlabelled_rows'] == 1
    assert canonical.Val.isna().sum() == 1


def test_salesperson_roles_disjoint_and_reference_contains_training_people_only():
    data = frame()
    canonical, _ = canonical_labels(data)
    roles, reference, audit = core.partition(data, canonical)
    for a, b in [('train', 'calibration'), ('train', 'test'), ('calibration', 'test')]:
        assert not set(roles[a].ID) & set(roles[b].ID)
    assert set(reference.ID) == set(roles['train'].ID)
    assert sum(len(part) for part in roles.values()) == len(canonical)
    assert all(part.label.nunique() == 2 for part in roles.values())
    assert audit['train_test_shared_salespeople'] == 0


def test_product_context_uses_no_labels_and_requires_support():
    data = frame()
    one = core.ProductContext().fit(data)
    changed = data.copy()
    changed.Insp = 'fraud'
    two = core.ProductContext().fit(changed)
    pd.testing.assert_frame_equal(one.table, two.table)
    new = data.iloc[:2].copy()
    new.loc[new.index[0], 'Val'] *= 2
    new.loc[new.index[1], 'Prod'] = 'unseen'
    x = one.transform(new)
    assert x.iloc[0].unit_log_gap == pytest.approx(np.log(2))
    assert x.iloc[1].profile_known == 0 and np.isnan(x.iloc[1].unit_abs_z)
    assert one.table.unit.eq(np.log(10)).all()
    assert core.ProductContext().fit(data.iloc[:10]).table.empty


def test_predictors_exclude_salesperson_labels_and_row_identity():
    original = frame()
    changed = original.copy()
    changed.ID = 'different'
    changed.Insp = 'different'
    changed.source_row = -1
    pd.testing.assert_frame_equal(core.raw_features(original), core.raw_features(changed))
    assert not set(['ID', 'Insp', 'label', 'source_row']) & set(core.PROFILE)


def test_small_actual_suite_produces_aligned_finite_scores_without_test_labels(monkeypatch):
    monkeypatch.setitem(core.PARAMETERS, 'catboost', {**core.PARAMETERS['catboost'], 'iterations': 3})
    monkeypatch.setitem(core.PARAMETERS, 'isolation_forest', {'n_estimators': 3, 'max_samples': 32, 'n_jobs': 1})
    data = frame()
    canonical, _ = canonical_labels(data)
    bundle = core.fit_suite(data, canonical, 11)
    test = data.iloc[:10].copy()
    first, _ = core.predict(bundle, test)
    test.Insp = 'unkn'
    second, _ = core.predict(bundle, test)
    assert set(first) == set(core.METHODS)
    for name in core.METHODS:
        np.testing.assert_array_equal(first[name], second[name])
        assert first[name].shape == (10,) and np.isfinite(first[name]).all()
        assert np.all((first[name] >= 0) & (first[name] <= 1))


def test_max_f1_threshold_comes_from_validation_scores():
    y, scores = np.array([0, 0, 1, 1]), np.array([.1, .6, .7, .8])
    assert core.f1_cutoff(y, scores) == .7


def test_cluster_interval_resamples_shared_people_not_independent_seed_rows():
    runs = []
    for _ in range(3):
        y = np.arange(80) % 2
        runs.append({'groups': np.arange(80) // 4, 'y': y, core.PRIMARY: y.astype(float),
            'threshold': .5, 'raw_catboost': np.ones(80) * .5})
    first = clustered_interval(runs, 40)
    assert first == clustered_interval(runs, 40)
    assert first['intervals']['precision']['lower'] == 1
    assert first['intervals']['recall']['lower'] == 1
    assert first['intervals']['ap_gain_vs_raw_pp']['lower'] > 0


def test_sales_evaluation_requires_frozen_models(tmp_path):
    with pytest.raises(ValueError, match='Freeze ALL'):
        run(tmp_path, 'evaluate')
