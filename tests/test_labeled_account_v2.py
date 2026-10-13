import numpy as np
import pandas as pd
import pandas.testing as pdt
import pytest

from labeled_erp.account_features_v2 import feature_frame, feature_schema
from labeled_erp.features import ACCOUNT_AMOUNTS, ACCOUNT_CATEGORICAL, META_COLUMNS


def accounting_frame():
    frame = pd.DataFrame({column: ["x"] * 5 for column in ACCOUNT_CATEGORICAL})
    frame["TCODE"] = ["MIRO", "F110", "FB03", "MIRO", "F110"]
    frame["BLART"] = ["RE", "KZ", "SA", "RE", "KZ"]
    frame["KOART"] = ["K", "K", "S", "D", "K"]
    frame["SHKZG"] = ["S", "H", "S", "H", "S"]
    frame["DMBTR"] = ["100", "100", "100", "50", "75"]
    frame["WRBTR"] = ["100"] * 5
    frame["PSWBT"] = ["100"] * 5
    frame["BUKRS"] = ["C1", "C1", "C1", "C1", "C1"]
    frame["BELNR"] = ["D1", "D1", "D2", "D2", "D1"]
    frame["GJAHR"] = ["2025"] * 5
    frame["_template_id"] = [1, 1, 1, 1, 2]
    frame["_instance_id"] = ["same", "same", "same", "same", "same"]
    frame["USNAM"] = ["u1", "u1", "u2", "u2", "u3"]
    frame["ZZBUSPARTN"] = ["v1", "v1", "v2", "v2", "v9"]
    frame["XZAHL"] = [None, "X", None, None, "X"]
    frame["_row_id"] = [f"r{i}" for i in range(5)]
    frame["_label"] = [0, 1, 0, 1, 1]
    frame["_process_label"] = [0, 1, 0, 1, 1]
    frame["Prozess"] = ["source label"] * 5
    frame["Fraud"] = ["source label"] * 5
    frame["Fraud (2. Label)"] = ["source label"] * 5
    frame.index = [8, 8, 2, 7, 7]
    return frame


def test_v2_schema_is_stable_and_excludes_metadata_and_private_ids():
    source = accounting_frame()
    result = feature_frame(source)
    schema = feature_schema()
    assert result.index.equals(source.index)
    assert list(result.columns) == schema["categorical"] + schema["numeric"]
    assert result.columns.is_unique
    assert not set(result.columns) & set(schema["excluded"])
    assert not set(result.columns) & set(META_COLUMNS + ["BUKRS", "BELNR", "GJAHR", "USNAM", "ZZBUSPARTN"])
    assert not set(ACCOUNT_AMOUNTS + ACCOUNT_CATEGORICAL).difference(result.columns)
    assert result["XREVERSAL"].eq("__MISSING__").all()


def test_complete_case_relations_payment_invoice_roles_and_private_identity_counts():
    result = feature_frame(accounting_frame()).reset_index(drop=True)
    # Template 1, case "same" spans D1 and D2. Template 2's same-named IDs are isolated.
    assert result.loc[0, "instance_record_count"] == 4
    assert result.loc[0, "case_distinct_tcode_count"] == 3
    assert result.loc[0, "document_line_count"] == 2
    assert result.loc[0, "document_debit_line_count"] == 1
    assert result.loc[0, "document_credit_line_count"] == 1
    assert result.loc[0, "document_debit_amount"] == pytest.approx(100)
    assert result.loc[0, "document_credit_amount"] == pytest.approx(100)
    assert result.loc[0, "document_debit_credit_ratio"] == pytest.approx(1)
    assert result.loc[0, "case_payment_amount"] == pytest.approx(100)
    assert result.loc[0, "case_invoice_amount"] == pytest.approx(150)
    assert result.loc[0, "case_payment_invoice_ratio"] == pytest.approx(2 / 3)
    assert result.loc[0, "case_vendor_line_count"] == 2
    assert result.loc[0, "case_vendor_debit_line_count"] == 1
    assert result.loc[0, "case_vendor_credit_line_count"] == 1
    assert result.loc[0, "case_gl_line_count"] == 1
    assert result.loc[0, "case_tcode_debit_amount"] == pytest.approx(100)
    assert result.loc[0, "document_tcode_debit_amount"] == pytest.approx(100)
    assert result.loc[0, "case_distinct_user_count"] == 2
    assert result.loc[0, "case_distinct_counterparty_count"] == 2
    assert result.loc[0, "document_counterparty_coverage"] == pytest.approx(1)
    assert result.loc[0, "document_counterparty_consistency"] == pytest.approx(1)
    assert result.loc[4, "instance_record_count"] == 1
    assert result.loc[4, "case_payment_amount"] == pytest.approx(75)


def test_metadata_and_bijective_private_id_renames_do_not_change_features():
    source = accounting_frame().reset_index(drop=True)
    baseline = feature_frame(source)
    changed = source.copy()
    for column, mapping in {
        "_row_id": dict(zip(changed["_row_id"], ["q1", "q2", "q3", "q4", "q5"])),
        "_instance_id": {"same": "renamed-case"},
        "_template_id": {1: 101, 2: 202},
        "BUKRS": {"C1": "X"}, "BELNR": {"D1": "Y1", "D2": "Y2"},
        "GJAHR": {"2025": "2099"}, "USNAM": {"u1": "a", "u2": "b", "u3": "c"},
        "ZZBUSPARTN": {"v1": "p1", "v2": "p2", "v9": "p9"},
    }.items():
        changed[column] = changed[column].map(mapping)
    changed["_label"] = 1 - changed["_label"]
    changed["_process_label"] = 1 - changed["_process_label"]
    changed["Prozess"] = "mutated metadata"
    changed["Fraud"] = "mutated label"
    changed["Fraud (2. Label)"] = "mutated label"
    pdt.assert_frame_equal(baseline, feature_frame(changed))


@pytest.mark.parametrize("missing", ["_template_id", "_instance_id"])
def test_case_and_document_context_is_unavailable_without_namespace(missing):
    source = accounting_frame().drop(columns=[missing])
    result = feature_frame(source)
    context = [name for name in feature_schema()["numeric"] if name.startswith(("case_", "document_", "instance_"))]
    assert result[context].isna().all().all()


def test_missing_counterparty_and_user_columns_remain_unavailable():
    source = accounting_frame().drop(columns=["ZZBUSPARTN", "USNAM"])
    result = feature_frame(source)
    unavailable = [
        "case_distinct_user_count", "document_distinct_user_count", "case_user_row_count",
        "document_user_row_count", "case_distinct_counterparty_count",
        "document_distinct_counterparty_count", "document_counterparty_coverage",
        "document_counterparty_consistency",
    ]
    assert result[unavailable].isna().all().all()


def test_blank_case_and_document_ids_are_treated_as_missing_context():
    source = accounting_frame()
    source.iloc[0, source.columns.get_loc("_instance_id")] = "   "
    source.iloc[1, source.columns.get_loc("BELNR")] = ""
    result = feature_frame(source).reset_index(drop=True)
    assert np.isnan(result.loc[0, "instance_record_count"])
    assert np.isnan(result.loc[0, "case_distinct_tcode_count"])
    assert np.isnan(result.loc[1, "document_line_count"])
    assert np.isnan(result.loc[1, "document_debit_amount"])


def test_missing_document_group_fields_leave_document_context_unavailable():
    source = accounting_frame().drop(columns=["BUKRS", "BELNR", "GJAHR"])
    result = feature_frame(source)
    document_context = [
        name for name in feature_schema()["numeric"]
        if name.startswith("document_") or name == "instance_document_count"
    ]
    assert result[document_context].isna().all().all()


def test_template_namespace_prevents_cross_partition_aggregation():
    source = accounting_frame().iloc[[0, 4]].reset_index(drop=True)
    # Raw accounting IDs and instance ID collide; only template distinguishes copies.
    assert source.loc[0, "_instance_id"] == source.loc[1, "_instance_id"]
    assert source.loc[0, "BELNR"] == source.loc[1, "BELNR"]
    result = feature_frame(source)
    assert result["instance_record_count"].tolist() == [1, 1]
    assert result["document_line_count"].tolist() == [1, 1]
    assert result["case_payment_amount"].tolist() == [np.nan, 75.0] or (
        np.isnan(result.loc[0, "case_payment_amount"]) and result.loc[1, "case_payment_amount"] == 75
    )


def test_separately_keyed_synthetic_replica_does_not_change_original_features():
    source = accounting_frame().reset_index(drop=True)
    baseline = feature_frame(source)
    replica = source.copy()
    replica["_template_id"] = 99
    replica["_instance_id"] = "replica-case"
    replica["BUKRS"] = "replica-company"
    replica["BELNR"] = [f"replica-{i}" for i in range(len(replica))]
    replica["GJAHR"] = "2099"
    combined = pd.concat([source, replica], ignore_index=True)
    pdt.assert_frame_equal(baseline, feature_frame(combined).iloc[:len(source)].reset_index(drop=True))
