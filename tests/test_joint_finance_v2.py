from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from joint_finance import core as old
from joint_finance_v2 import core, features, pipeline, worlds


def modules():
    return {'registry': SimpleNamespace(FEATURES=[
        SimpleNamespace(name='missing_po', source_tables='purchase_orders', feature_type='binary')])}


def invoices():
    return pd.DataFrame({
        'transaction_id': ['a', 'b', 'c', 'd'],
        'timestamp': [1704067200, 1704240000, 1704240000, 1704326400],
        'buyer_id': ['B'] * 4, 'supplier_id': ['S'] * 4,
        'amount': [100., 102., 104., 105.], 'payment_terms_days': [30] * 4,
        'supplier_bank_account': ['BANK1', 'BANK2', 'BANK1', 'BANK2'],
        'supplier_category': ['Parts'] * 4, 'buyer_country': ['TR'] * 4,
    })


def test_context_adds_observed_bank_change_without_labels_or_raw_ids():
    raw = invoices()
    result = features.synb2b(raw, modules())
    poisoned = raw.assign(fraud_injected=1, fraud_topology='all fraud', memo='F01')
    pd.testing.assert_frame_equal(result, features.synb2b(poisoned, modules()))
    assert result.loc['b', 'context__supplier_bank_changed'] == 1
    assert result.context_observed.eq(1).all()
    assert result['relation__missing_po'].isna().all()
    assert not any(c in result for c in ['buyer_id', 'supplier_id', 'fraud_injected'])
    assert result.select_dtypes('number').shape == result.shape


def test_future_and_same_timestamp_rows_do_not_change_past_context():
    raw = invoices()
    before = features.synb2b(raw.iloc[:2], modules())
    full = features.synb2b(raw, modules())
    pd.testing.assert_frame_equal(before, full.loc[before.index])
    shuffled = features.synb2b(raw.iloc[[3, 2, 1, 0]], modules())
    pd.testing.assert_frame_equal(full, shuffled.loc[full.index])
    renamed = raw.replace({'B': 'OTHER_BUYER', 'S': 'OTHER_SUPPLIER',
                           'BANK1': 'NEW1', 'BANK2': 'NEW2'})
    pd.testing.assert_frame_equal(full, features.synb2b(renamed, modules()))


def test_unavailable_context_is_unknown_not_bank_mismatch():
    base = features.previous.synb2b(invoices(), modules())
    extended = features.extend(base, None, modules())
    assert extended.context_observed.eq(0).all()
    assert extended.filter(like='context__').isna().all().all()
    pd.testing.assert_frame_equal(base, extended[base.columns])


def test_fresh_tests_and_unchanged_training_budget():
    assert core.SOURCE_TRAIN == old.SOURCE_TRAIN and core.FIN_TRAIN == old.FIN_TRAIN
    assert core.PARAMETERS == old.PARAMETERS
    assert core.FIN_CAL == old.FIN_CAL and core.SOURCE_CAL == old.SOURCE_CAL
    assert not set(core.FIN_TEST + core.SOURCE_TEST) & set(old.FIN_TEST + old.SOURCE_TEST + core.FIN_CAL + core.SOURCE_CAL + core.FIN_TRAIN + core.SOURCE_TRAIN)
    assert len(features.CONTEXT) == 72
    with pytest.raises(ValueError, match='reuses'):
        pipeline.generate('.', 'calibration')


def test_test_generation_requires_frozen_model(tmp_path):
    from finrca_benchmark.core import write_once
    out = tmp_path / 'outputs' / core.VERSION
    write_once(out / 'plan.json', {'code_sha256': {}})
    with pytest.raises(FileNotFoundError, match='freeze.json'):
        worlds.generate(tmp_path, 'synb2b', core.SOURCE_TEST[0], 'test')
    assert not (out / 'worlds').exists()
