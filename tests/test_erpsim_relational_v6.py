import numpy as np
import pandas as pd
import pytest

from erpsim_context.relational_v6 import FEATURES, document_inputs


def sample():
    return pd.DataFrame({
        "document_id": ["d1", "d1", "d1", "d1"],
        "Position": ["1", "2", "3", "4"],
        "amount in local currency": [100.0, 60.0, 40.0, 50.0],
        "amount": [100.0, 60.0, 40.0, 50.0],
        "quantity in entry unit": [2.0, 2.0, 1.0, 1.0],
        "debit/credit indicator": ["S", "H", "H", "S"],
        "account type": ["M", "K", "S", "S"],
        "transaction": ["BSX", "WRX", "GBB", "BSX"],
        "material": ["m1", "m1", "m2", "m1"],
        "unit of entry": ["EA", "EA", "KG", "KG"],
        # Metadata may exist in source frames but is never consumed or returned.
        "Label": ["scenario text"] * 4,
        "vendor": ["vendor-id"] * 4,
    })


def test_signed_amount_roles_and_dimensionless_balance():
    result = document_inputs(sample())
    row = result.loc["d1"]
    assert result.index.tolist() == ["d1"]
    assert row.rel_local_balance_residual == pytest.approx(50 / 250)
    assert row.rel_local_net_share == pytest.approx(50 / 250)
    assert row.rel_debit_local_share == pytest.approx(150 / 250)
    assert row.rel_credit_local_share == pytest.approx(100 / 250)
    assert row.rel_account_M_debit_share == pytest.approx(100 / 250)
    assert row.rel_account_K_credit_share == pytest.approx(60 / 250)
    assert row.rel_transaction_BSX_debit_share == pytest.approx(150 / 250)
    assert row.rel_transaction_GBB_net_share == pytest.approx(-40 / 250)
    assert "vendor" not in result.columns and "Label" not in result.columns
    assert result.columns.tolist() == FEATURES


def test_duplicate_join_rows_do_not_change_financial_totals():
    frame = sample()
    joined = pd.concat([frame, frame.iloc[[0, 0]]], ignore_index=True)
    original = document_inputs(frame).loc["d1"]
    repeated = document_inputs(joined).loc["d1"]
    assert repeated.rel_local_balance_residual == pytest.approx(original.rel_local_balance_residual)
    assert repeated.rel_account_M_debit_share == pytest.approx(original.rel_account_M_debit_share)
    assert repeated.rel_position_count == 4
    assert repeated.rel_duplicate_rows == 2


def test_conflicted_duplicate_position_is_omitted_and_coverage_reports_it():
    frame = sample()
    duplicate = frame.iloc[[0]].copy()
    duplicate["amount in local currency"] = 999.0
    result = document_inputs(pd.concat([frame, duplicate], ignore_index=True)).loc["d1"]
    assert result.rel_conflicted_positions == 1
    assert result.rel_position_coverage == pytest.approx(3 / 4)
    # A reconciliation residual is withheld when any posting is ambiguous.
    assert np.isnan(result.rel_local_balance_residual)


def test_unknown_direction_is_not_inferred_and_zero_denominator_is_missing():
    frame = sample().iloc[[0]].copy()
    frame.loc[:, "debit/credit indicator"] = "?"
    row = document_inputs(frame).loc["d1"]
    assert row.rel_unknown_direction_position_share == 1.0
    assert np.isnan(row.rel_local_balance_residual)
    assert np.isnan(row.rel_account_M_debit_share)


def test_balanced_document_has_zero_residual_and_missing_amount_withholds_it():
    frame = sample().iloc[:2].copy()
    frame.loc[1, ["amount in local currency", "amount"]] = 100.0
    balanced = document_inputs(frame).loc["d1"]
    assert balanced.rel_local_balance_residual == pytest.approx(0.0)
    frame.loc[1, "amount in local currency"] = np.nan
    incomplete = document_inputs(frame).loc["d1"]
    assert incomplete.rel_local_posting_coverage == pytest.approx(0.5)
    assert np.isnan(incomplete.rel_local_balance_residual)


def test_role_totals_are_withheld_when_any_role_posting_is_unknown_or_missing():
    frame = sample()
    frame.loc[3, "account type"] = "M"
    frame.loc[3, "debit/credit indicator"] = "?"
    unknown = document_inputs(frame).loc["d1"]
    assert np.isnan(unknown.rel_account_M_debit_share)
    assert np.isnan(unknown.rel_account_M_credit_share)

    frame = sample()
    frame.loc[1, "amount in local currency"] = np.nan
    missing = document_inputs(frame).loc["d1"]
    assert np.isnan(missing.rel_account_K_credit_share)
    assert missing.rel_local_posting_coverage == pytest.approx(0.75)


def test_negative_amounts_are_reported_and_directional_features_withheld():
    frame = sample()
    frame.loc[0, "amount in local currency"] = -100.0
    row = document_inputs(frame).loc["d1"]
    assert row.rel_local_negative_posting_share == pytest.approx(0.25)
    assert row.rel_local_posting_coverage == 1.0
    assert np.isnan(row.rel_local_balance_residual)
    assert np.isnan(row.rel_account_M_debit_share)


def test_rescaling_amounts_preserves_relational_ratios():
    frame = sample()
    baseline = document_inputs(frame).loc["d1"]
    frame[["amount in local currency", "amount"]] *= 1000
    scaled = document_inputs(frame).loc["d1"]
    for feature in ["rel_local_balance_residual", "rel_debit_local_share",
                    "rel_account_K_credit_share", "rel_transaction_BSX_net_share"]:
        assert scaled[feature] == pytest.approx(baseline[feature])


def test_material_price_dispersion_only_compares_same_declared_unit():
    frame = sample()
    result = document_inputs(frame).loc["d1"]
    # m1/EA has two positions priced at 50 and 30; m1/KG is a separate peer.
    assert result.rel_multi_line_material_groups == 1
    assert result.rel_material_price_log_range_max == pytest.approx(np.log(50) - np.log(30))


def test_missing_required_schema_and_missing_document_ids_are_rejected():
    with pytest.raises(ValueError, match="missing required columns"):
        document_inputs(sample().drop(columns=["Position"]))
    frame = sample()
    frame.loc[0, "document_id"] = None
    with pytest.raises(ValueError, match="document_id values"):
        document_inputs(frame)


def test_empty_input_has_stable_empty_numeric_schema():
    frame = sample().iloc[:0]
    result = document_inputs(frame)
    assert result.empty
    assert result.columns.tolist() == FEATURES
    assert result.index.name == "document_id"
