import numpy as np
import pandas as pd
import pytest

from sales_audit.core import PROFILE
from sales_audit_v2 import core
from sales_audit_v2.context import COLUMNS, DistributionContext
from sales_audit_v2.metrics import paired_interval
from sales_audit_v2.pipeline import run
from tests.test_sales_audit_protocol import frame


def test_distribution_midrank_missing_and_sparse_profiles_do_not_use_labels():
    data = frame()
    first = DistributionContext().fit(data)
    changed = data.copy()
    changed.Insp = 'unknown'
    second = DistributionContext().fit(changed)
    pd.testing.assert_frame_equal(first.transform(data), second.transform(data))
    assert first.transform(data).unit_percentile.eq(.5).all()
    new = data.iloc[:3].copy()
    new.loc[new.index[0], 'Val'] = np.nan
    new.loc[new.index[1], 'Quant'] = np.nan
    new.loc[new.index[2], 'Prod'] = 'unseen'
    x = first.transform(new)
    assert np.isnan(x.iloc[0].unit_percentile)
    assert np.isnan(x.iloc[1].quantity_percentile) and x.iloc[1].conditional_known == 0
    assert x.iloc[2].distribution_known == 0 and np.isnan(x.iloc[2].unit_iqr_z)
    sparse = DistributionContext().fit(data.iloc[:12]).transform(data.iloc[:2])
    assert sparse.distribution_known.eq(1).all() and sparse.profile_known.eq(0).all()
    assert not set(['ID', 'source_row', 'label', 'Insp']) & set(COLUMNS)


def test_quantity_conditioning_distinguishes_valid_volume_price_tiers():
    data = frame(240)
    data.Prod = 'p'
    data.Quant = np.repeat([10., 100., 1000., 10000.], 60)
    data.Val = data.Quant * np.repeat([40., 20., 10., 5.], 60)
    context = DistributionContext().fit(data)
    x = context.transform(data)
    assert x.conditional_known.eq(1).all()
    np.testing.assert_allclose(x.conditional_unit_gap, 0, atol=1e-12)
    changed = data.iloc[-1:].copy()
    changed.Val *= 8
    assert context.transform(changed).conditional_unit_gap.iloc[0] == pytest.approx(np.log(8))


def test_neighbor_distances_are_exact_including_ties_and_arbitrary_index():
    data = frame(20)
    data.Prod, data.Quant, data.Val = 'p', 1., np.exp(np.arange(20) * .1)
    context = DistributionContext().fit(data)
    new = data.iloc[[2, 10, 18]].copy()
    new.index = [100, 11, 88]
    new.Val = np.exp([-.3, .78, 2.2])
    x = context.transform(new)
    distances = np.sort(np.abs(np.log(new.Val.to_numpy())[:, None] - np.log(data.Val.to_numpy())[None, :]), axis=1)
    np.testing.assert_allclose(x.nearest_unit_gap, distances[:, 0], atol=1e-12)
    np.testing.assert_allclose(x.neighbor_unit_radius, distances[:, 9], atol=1e-12)
    assert list(x.index) == [100, 11, 88]


def test_oof_groups_disjoint_each_training_row_validated_once():
    data = frame()
    data['label'] = data.Insp.eq('fraud').astype(int)
    covered = []
    for fit, valid in core.selection_folds(data):
        assert not set(data.iloc[fit].ID) & set(data.iloc[valid].ID)
        covered.extend(valid)
    assert sorted(covered) == list(range(len(data)))


def test_selection_only_declared_single_learners_and_ties_stable():
    y = np.array([0, 1, 0, 1])
    scores = {name: y.astype(float) for name in core.CANDIDATES}
    scores['mean_all'] = y.astype(float)
    chosen, ap = core.choose(scores, y)
    assert chosen == 'profile_catboost' and set(ap) == set(core.CANDIDATES)
    scores['profile_catboost'] = 1. - y
    assert core.choose(scores, y)[0] == 'distribution_catboost'


def test_precision_cutoff_and_infeasible_case():
    assert core.precision_cutoff([0, 0, 1, 1], [.1, .4, .5, .6]) == .5
    assert core.precision_cutoff([0, 1], [.5, .5]) > 1


def test_small_actual_v2_suite_and_legacy_weight_reuse(monkeypatch):
    monkeypatch.setitem(core.PARAMETERS, 'catboost', {**core.PARAMETERS['catboost'], 'iterations': 3})
    monkeypatch.setitem(core.PARAMETERS, 'recall_catboost', {**core.PARAMETERS['recall_catboost'], 'iterations': 3})
    monkeypatch.setitem(core.PARAMETERS, 'lightgbm', {**core.PARAMETERS['lightgbm'], 'n_estimators': 3})
    monkeypatch.setitem(core.PARAMETERS, 'extra_trees', {**core.PARAMETERS['extra_trees'], 'n_estimators': 3})
    data = frame()
    data['label'] = data.Insp.eq('fraud').astype(int)
    bundle = core.fit_models(data, data, 11)
    scores, features = core.predict(bundle, data.iloc[:8], 'distribution_lightgbm')
    changed = data.iloc[:8].copy()
    changed.Insp = 'anything'
    changed.ID = 'different'
    again, _ = core.predict(bundle, changed, 'distribution_lightgbm')
    for name, values in scores.items():
        np.testing.assert_array_equal(values, again[name])
        assert values.shape == (8,) and np.isfinite(values).all() and np.all((values >= 0) & (values <= 1))
    np.testing.assert_array_equal(scores[core.PRIMARY], scores['distribution_lightgbm'])
    legacy = {'context': bundle['context'].legacy, 'models': {'profile_catboost': bundle['models']['profile_catboost']}}
    reused = core.fit_models(data, data, 11, legacy)
    assert reused['models']['profile_catboost'] is legacy['models']['profile_catboost']
    np.testing.assert_array_equal(core.predict(reused, data.iloc[:8])[0]['profile_catboost'], scores['profile_catboost'])
    invalid = data.iloc[:1].copy()
    invalid.ID = 'outside'
    with pytest.raises(ValueError, match='non-training'):
        core.fit_models(invalid, data, 11)


def test_paired_interval_identical_predictions_have_zero_difference():
    y = np.arange(80) % 2
    runs = [{'groups': np.arange(80) // 4, 'y': y, core.PRIMARY: y.astype(float),
        'profile_catboost': y.astype(float), 'threshold': .5, 'baseline_threshold': .5}] * 3
    result = paired_interval(runs, 40)
    assert result == paired_interval(runs, 40)
    assert all(v == {'lower': 0., 'upper': 0.} for v in result['intervals'].values())


def test_evaluation_requires_v2_pretest_freeze(tmp_path):
    with pytest.raises(ValueError, match='Freeze ALL V2'):
        run(tmp_path, 'evaluate')
