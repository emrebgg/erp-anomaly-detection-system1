import numpy as np
import pandas as pd
import pytest

from invoice_benchmark.pair_features_v2 import PAIR_COLUMNS, build_pair_features


def events():
    return pd.DataFrame([
        {'transaction_id': f'X{index}', 'timestamp': day * 86400, 'buyer_id': 'B', 'supplier_id': 'S',
         'amount': amount, 'payment_terms_days': term, 'supplier_bank_account': bank,
         'supplier_category': 'goods', 'buyer_country': 'GB'}
        for index, (day, amount, term, bank) in enumerate([(0, 100., 30, 'A'), (5, 101., 30, 'A'),
                                                         (5, 200., 15, 'B'), (6, 99., 30, 'A'), (100, 120., 30, 'A')])])


def test_pair_features_use_strictly_earlier_events_and_return_causal_references():
    frame = events()
    features, evidence = build_pair_features(frame)
    assert features.loc['X1', 'pair_history_90d_count'] == features.loc['X2', 'pair_history_90d_count'] == 1
    assert features.loc['X1', 'pair_same_context_7d_count'] == 1
    assert features.loc['X2', 'pair_same_context_7d_known'] == 0
    assert features.loc['X3', 'pair_history_90d_count'] == 3
    assert evidence.loc['X3', 'same_context_reference_id'] == 'X0'
    assert features.loc['X4', 'pair_history_90d_count'] == 0
    assert pd.isna(evidence.loc['X4', 'nearest_reference_id'])
    by_id = frame.set_index('transaction_id')
    for identity, row in evidence.iterrows():
        for reference in row.dropna():
            assert by_id.loc[reference, 'timestamp'] < by_id.loc[identity, 'timestamp']


def test_append_future_labels_and_permutation_cannot_change_past_numeric_features():
    frame = events()
    prefix, _ = build_pair_features(frame.iloc[:2])
    frame['fraud_injected'], frame['fraud_topology'], frame['supplier_age_days'] = 1, 'TARGET', -999
    full, _ = build_pair_features(frame)
    pd.testing.assert_frame_equal(prefix, full.loc[prefix.index])
    shuffled, _ = build_pair_features(frame.sample(frac=1, random_state=7))
    pd.testing.assert_frame_equal(full.sort_index(), shuffled.sort_index())
    assert full.columns.tolist() == PAIR_COLUMNS


def test_opaque_identifier_renaming_changes_only_reference_names():
    frame = events()
    original, _ = build_pair_features(frame)
    for name in ('buyer_id', 'supplier_id', 'supplier_bank_account'):
        frame[name] = 'renamed-' + frame[name]
    frame.transaction_id = [f'NEW{index}' for index in range(len(frame))]
    renamed, _ = build_pair_features(frame)
    np.testing.assert_array_equal(original.to_numpy(), renamed.to_numpy())


def test_nonfinite_amount_and_missing_entities_do_not_create_false_matches():
    frame = events()
    frame.loc[0, 'amount'] = np.nan
    frame.loc[1, 'buyer_id'] = None
    features, _ = build_pair_features(frame)
    assert np.isfinite(features.to_numpy()).all()
    assert features.loc['X1', 'pair_history_90d_count'] == 0
    assert features.loc['X2', 'pair_closest_7d_known'] == 0


def test_duplicate_event_identity_is_rejected():
    frame = events()
    frame.loc[1, 'transaction_id'] = 'X0'
    with pytest.raises(ValueError):
        build_pair_features(frame)
