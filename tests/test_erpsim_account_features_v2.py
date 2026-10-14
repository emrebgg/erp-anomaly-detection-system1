"""Focused synthetic checks for account-aware ERPsim features."""

import numpy as np
import pandas as pd
import pytest

from erpsim_context.account_features_v2 import AccountFeatures, economic


def _rows(n=10):
    return pd.DataFrame({
        "document_id": [f"doc-{i}" for i in range(n)],
        "record_id": [f"run:row:{i}" for i in range(n)],
        "source_row": np.arange(n),
        "Belegnummer": [f"voucher-{i}" for i in range(n)],
        "Position": np.arange(n),
        "vendor": [f"vendor-{i}" for i in range(n)],
        "material": ["mat-A" if i < 8 else "mat-B" for i in range(n)],
        "G/L account": ["4000"] * n,
        "general ledger account": ["4000"] * n,
        "inventory account": ["1400"] * n,
        "alternative account number": ["ALT"] * n,
        "cost element": ["COST"] * n,
        "transaction": ["MIGO"] * n,
        "account type": ["S"] * n,
        "debit/credit indicator": ["S"] * n,
        "posting key": ["40"] * n,
        "base unit of measure": ["EA"] * n,
        "amount in local currency": [20.0] * n,
        "quantity": [2.0] * n,
        "total stock": [10.0] * n,
        "total value": [100.0] * n,
        "Label": ["normal"] * n,
        "is_fraud": [False] * n,
    })


def test_fit_rejects_positive_training_documents():
    frame = _rows()
    frame.loc[0, "is_fraud"] = True
    with pytest.raises(ValueError, match="entirely negative"):
        AccountFeatures().fit(frame)


def test_row_and_document_features_ignore_labels_and_identifier_renaming():
    train = _rows()
    fitted = AccountFeatures().fit(train)
    original_rows = fitted.row_inputs(train)
    original_docs = fitted.document_inputs(train).sort_index()

    changed = train.copy()
    changed["Label"] = "changed label"
    changed["is_fraud"] = True
    changed["record_id"] = [f"other:row:{i}" for i in range(len(changed))]
    changed["source_row"] = np.arange(len(changed)) + 1000
    changed["Belegnummer"] = "different voucher"
    changed["Position"] = np.arange(len(changed)) + 500
    changed["vendor"] = "different vendor"
    changed["document_id"] = [f"renamed-{i}" for i in range(len(changed))]
    changed_rows = fitted.row_inputs(changed)
    changed_docs = fitted.document_inputs(changed).sort_index()

    pd.testing.assert_frame_equal(original_rows.reset_index(drop=True), changed_rows.reset_index(drop=True))
    pd.testing.assert_frame_equal(original_docs.reset_index(drop=True), changed_docs.reset_index(drop=True))


def test_transform_batch_composition_does_not_refit_peer_references():
    train = _rows()
    fitted = AccountFeatures().fit(train)
    probe = _rows(1)
    probe["document_id"] = "probe"
    probe["material"] = "mat-A"
    probe["amount in local currency"] = 80.0

    alone = fitted.row_inputs(probe)
    extra = _rows(1)
    extra["document_id"] = "unrelated-test-document"
    extra["material"] = "new-material"
    extra["amount in local currency"] = 1_000_000.0
    together = fitted.row_inputs(pd.concat([probe, extra], ignore_index=True)).iloc[[0]]
    pd.testing.assert_frame_equal(alone.reset_index(drop=True), together.reset_index(drop=True))


def test_unknown_missing_and_zero_economic_values_are_masked_and_finite():
    frame = _rows(4)
    frame.loc[0, "base unit of measure"] = pd.NA
    frame.loc[1, "quantity"] = 0.0
    frame.loc[2, "total stock"] = 0.0
    frame.loc[3, "amount in local currency"] = np.inf
    values = economic(frame)
    assert values.loc[0, "acct_price_comparable"] == 0
    assert pd.isna(values.loc[0, "acct_unit_price_ratio"])
    assert pd.isna(values.loc[0, "acct_local_unit_price_log"])
    assert pd.isna(values.loc[1, "acct_unit_price_ratio"])
    assert pd.isna(values.loc[2, "acct_unit_price_ratio"])
    assert values.loc[3, "acct_price_comparable"] == 0
    assert not np.isinf(values.to_numpy(dtype=float)).any()


def test_price_ratio_is_dimensionless_and_document_roles_stay_separate():
    frame = _rows(10)
    # Both transaction and stock unit prices are 10, so the ratio is exactly 1.
    prices = economic(frame)
    np.testing.assert_allclose(prices["acct_unit_price_ratio"], 1.0)
    np.testing.assert_allclose(prices["acct_price_log_ratio"], 0.0)

    frame.loc[0, "amount in local currency"] = -20.0
    frame.loc[1, "quantity"] = -2.0
    fitted = AccountFeatures().fit(_rows())
    values = fitted.document_inputs(frame)
    assert values.loc["doc-0", "acct_amount_negative_median"] == 1.0
    assert values.loc["doc-1", "acct_quantity_negative_median"] == 1.0
    assert values.loc["doc-0", "acct_document_role_S_price_median"] == 0.0
    frame.loc[0, "account type"] = "D"
    split = fitted.document_inputs(frame)
    assert split.loc["doc-0", "acct_document_role_D_rows"] == 1
    assert split.loc["doc-0", "acct_document_role_S_rows"] == 0
    assert split.loc["doc-0", "acct_document_role_D_price_median"] == 0.0


def test_matched_role_and_material_price_references_use_dimensionless_log_gaps():
    train = _rows(16)
    train.loc[8:, "account type"] = "D"
    train.loc[8:, "amount in local currency"] = 40.0
    fitted = AccountFeatures().fit(train)
    probes = train.iloc[[0, 8]].copy()
    probes["document_id"] = ["probe-S", "probe-D"]
    probes["amount in local currency"] = 40.0
    features = fitted.row_inputs(probes)

    # S references have price ratio 1, D references ratio 2; probes are ratio 2.
    assert features.iloc[0]["acct_peer_role_0_log_gap"] == pytest.approx(np.log(2))
    assert features.iloc[1]["acct_peer_role_0_log_gap"] == pytest.approx(0.0)
    assert features.iloc[0]["acct_peer_material_0_log_gap"] == pytest.approx(np.log(2))
    assert features.iloc[1]["acct_peer_material_0_log_gap"] == pytest.approx(0.0)
    assert features.iloc[0]["acct_peer_role_0_support_log"] == pytest.approx(np.log1p(8))
    assert features.iloc[1]["acct_peer_material_0_fallback"] == 0.0


def test_support_counts_distinct_documents_not_duplicate_rows_and_schema_is_explicit():
    train = _rows(10)
    base = AccountFeatures().fit(train)
    duplicated = AccountFeatures().fit(pd.concat([train, train.iloc[[0]]], ignore_index=True))
    probe = train.iloc[[0]].copy()
    left, right = base.row_inputs(probe), duplicated.row_inputs(probe)
    for column in ("acct_account_0_support_log", "acct_role_0_support_log",
                   "acct_peer_material_0_support_log", "acct_peer_role_0_support_log"):
        np.testing.assert_allclose(left[column], right[column])

    schema = AccountFeatures.schema()
    assert set(schema["row"]["categorical"]).isdisjoint(schema["row"]["numeric"])
    assert set(schema["document"]["categorical"]).isdisjoint(schema["document"]["numeric"])
    assert all(name.startswith("acct_") or name.startswith("set_") or name.startswith("unique_")
               for name in schema["document"]["categorical"])
    result = base.row_inputs(train)
    assert list(result.columns) == schema["row"]["categorical"] + schema["row"]["numeric"]
    numeric = result[schema["row"]["numeric"]].to_numpy(dtype=float)
    assert not np.isinf(numeric).any()
