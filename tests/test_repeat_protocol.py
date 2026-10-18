import numpy as np
import pandas as pd
import pytest

from repeat_benchmark import core
from repeat_benchmark.features import build, EXTRA
from repeat_benchmark.pipeline import fresh, run, text_values


def raw():
    return pd.DataFrame({'transaction_id': ['a', 'b', 'c', 'd', 'e'], 'timestamp': [0, 86400, 86400, 172800, 259200],
        'buyer_id': ['b'] * 5, 'supplier_id': ['s'] * 5, 'amount': [100., 101., 99., 100., 200.],
        'payment_terms_days': [30] * 5, 'supplier_bank_account': ['bank'] * 5,
        'supplier_category': ['m'] * 5, 'buyer_country': ['TR'] * 5,
        'label': [0, 1, 1, 0, 0], 'fraud_topology': ['untrusted'] * 5})


def test_nullable_string_topology_preserves_full_target_names():
    values = text_values(pd.Series([None, core.T2, 'T1_vendor_injection'], dtype='str'))
    assert values.tolist() == ['', core.T2, 'T1_vendor_injection']
    assert (values == core.T2).sum() == 1


def test_repeat_context_excludes_labels_ids_and_timestamp_peers():
    frame = raw()
    x = build(frame)
    assert list(x) == EXTRA and x.iloc[0].eq(0).all()
    assert x.loc['b', 'repeat_close_7d'] == x.loc['c', 'repeat_close_7d'] == 1
    assert x.loc['d', 'repeat_close_7d'] == 3
    assert x.loc['d', 'repeat_cadence_known'] == 1
    assert x.loc['d', 'repeat_cadence_days'] == 1
    assert x.loc['e', 'repeat_close_90d'] == 0
    frame[['label', 'fraud_topology']] = ['changed', 'anything']
    pd.testing.assert_frame_equal(build(frame), x)
    shuffled = frame.iloc[[4, 0, 3, 2, 1]]
    pd.testing.assert_frame_equal(build(shuffled).loc[x.index], x)


def test_future_change_and_id_renaming_cannot_change_past_features():
    frame = raw()
    x = build(frame)
    frame.loc[4, 'amount'] = 100.
    pd.testing.assert_frame_equal(build(frame).iloc[:4], x.iloc[:4])
    frame = raw()
    frame.transaction_id = ['z', 'y', 'x', 'w', 'v']
    np.testing.assert_array_equal(build(frame).to_numpy(), x.to_numpy())
    frame.loc[2, 'buyer_id'] = None
    assert build(frame).iloc[2].eq(0).all()


def test_recency_windows_reference_history_and_closed_boundary():
    frame = raw().iloc[:3].copy()
    frame.timestamp = [0, 7 * 86400, 91 * 86400]
    x = build(frame)
    assert x.iloc[1].repeat_close_7d == 1
    assert x.iloc[2].repeat_close_90d == 1  # first event is expired
    assert x.iloc[2].repeat_close_7d == 0
    assert x.iloc[2].repeat_older_count == 1


def test_cutoff_precision_constraints_and_highest_cutoff_tie():
    y = np.r_[np.ones(20), np.zeros(20), np.ones(20), np.zeros(20)].astype(int)
    halves = np.repeat([0, 1], 40)
    scores = np.where(y == 1, .8, .2)
    cutoff, gate = core.policy_cutoff(y, scores, halves)
    assert cutoff == .8 and gate
    thresholds, passed = core.cuts(y, scores, halves)
    assert thresholds['fixed_half'] == .5 and passed
    # One calibration half cannot be sacrificed to make pooled numbers look good.
    scores[:20] = .1
    _, passed = core.policy_cutoff(y, scores, halves)
    assert not passed
    with pytest.raises(ValueError):
        core.policy_cutoff(y, scores * np.nan, halves)


def test_calibration_choice_stable_and_excludes_hgb_control():
    y = np.r_[np.ones(20), np.zeros(20)].astype(int)
    scores = {m: y * .8 for m in core.METHODS}
    thresholds = {m: {'precision_policy': .5} for m in core.METHODS}
    gates = {m: True for m in core.METHODS}
    assert core.choose(y, scores, thresholds, gates) == 'control_catboost'
    assert 'repeat_hgb' not in core.CANDIDATES


def test_evaluation_and_generation_require_frozen_contract(tmp_path):
    with pytest.raises((OSError, ValueError)):
        run(tmp_path, 'evaluate')
    for seed, frozen in [(core.FRESH_SEEDS[0], {}), (999, {'all_models_frozen_before_fresh_generation': True})]:
        with pytest.raises(ValueError, match='requires'):
            fresh(tmp_path, tmp_path / 'out', seed, frozen)
    assert not (tmp_path / 'out').exists()
