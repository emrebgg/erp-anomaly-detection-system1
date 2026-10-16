import numpy as np
import pandas as pd
import pytest

from invoice_benchmark.features import FEATURE_COLUMNS, NUMERIC_COLUMNS, build_features


def events():
    return pd.DataFrame([
        {'transaction_id': f'T{i}', 'timestamp': stamp, 'buyer_id': 'B1', 'supplier_id': 'S1',
         'amount': amount, 'payment_terms_days': 30, 'supplier_bank_account': bank,
         'supplier_category': 'goods', 'buyer_country': 'GB'}
        for i, (stamp, amount, bank) in enumerate([(1, 100., 'A'), (2, 101., 'A'),
                                                (3, 100., 'B'), (3, 102., 'A'), (4, 140., 'B')])])


def test_future_and_labels_do_not_change_earlier_features():
    raw = events()
    before = raw.copy(deep=True)
    prefix = build_features(raw.iloc[:2])
    raw['fraud_injected'] = [1, 0, 1, 0, 1]
    raw['fraud_topology'] = 'TARGET'
    raw['supplier_age_days'] = 999999
    full = build_features(raw)
    pd.testing.assert_frame_equal(prefix, full.loc[prefix.index])
    pd.testing.assert_frame_equal(before, raw[before.columns])
    assert list(full.columns) == FEATURE_COLUMNS
    assert not {'transaction_id', 'supplier_id', 'buyer_id', 'fraud_injected', 'fraud_topology', 'supplier_age_days'} & set(full.columns)


def test_same_timestamp_events_do_not_see_each_other():
    result = build_features(events())
    assert result.loc['T2', 'edge_history_count'] == result.loc['T3', 'edge_history_count'] == 2
    assert result.loc['T2', 'supplier_bank_changed'] == 1
    assert result.loc['T3', 'supplier_bank_changed'] == 0
    assert result.loc['T4', 'edge_history_count'] == 4
    assert result.loc['T1', 'edge_nearamount_7d_count'] == 1


def test_permutation_and_entity_renaming_do_not_create_identity_features():
    raw = events()
    expected = build_features(raw)
    renamed = raw.copy()
    for key in ('buyer_id', 'supplier_id', 'supplier_bank_account'):
        renamed[key] = 'RENAMED-' + renamed[key]
    actual = build_features(renamed.sample(frac=1, random_state=42))
    pd.testing.assert_frame_equal(expected.sort_index(), actual.sort_index())


def test_readonly_numeric_arrays_and_missing_values_are_supported():
    raw = events()
    raw.loc[0, 'amount'] = np.nan
    raw.loc[1, 'payment_terms_days'] = np.nan
    result = build_features(raw)
    assert np.isfinite(result[NUMERIC_COLUMNS].to_numpy()).all()
    assert result.loc['T0', 'amount_missing'] == 1
    assert result.loc['T1', 'payment_terms_missing'] == 1


def test_duplicate_transaction_identity_is_rejected():
    raw = events()
    raw.loc[1, 'transaction_id'] = raw.loc[0, 'transaction_id']
    with pytest.raises(ValueError):
        build_features(raw)
