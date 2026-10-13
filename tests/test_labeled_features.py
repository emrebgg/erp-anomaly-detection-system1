import numpy as np
import pandas as pd
import pytest

from labeled_erp.features import (
    ACCOUNT_AMOUNTS,
    ACCOUNT_CATEGORICAL,
    CHANGE_CATEGORICAL,
    CHANGE_NUMERIC,
    feature_frame,
    feature_schema,
)


def account_frame():
    frame = pd.DataFrame({column: ["x", "y", "z"] for column in ACCOUNT_CATEGORICAL})
    frame["DMBTR"] = ["1.234,50", "-20,25", "bad"]
    frame["WRBTR"] = ["1,234.50", None, "2,00"]
    frame["PSWBT"] = [0, "(10,00)", ""]
    frame["BUKRS"] = ["A", "A", "A"]
    frame["BELNR"] = ["D1", "D1", "D2"]
    frame["GJAHR"] = ["2025"] * 3
    frame["USNAM"] = ["alice", "bob", "alice"]
    frame["SHKZG"] = ["S", "H", "S"]
    frame["_instance_id"] = ["case-a", "case-a", "case-a"]
    frame["_row_id"] = ["r1", "r2", "r3"]
    frame["_template_id"] = [1] * 3
    frame["_label"] = [0, 1, 0]
    frame["_process_label"] = [0, 1, 0]
    frame["Prozess"] = ["P2P"] * 3
    frame.index = [7, 7, 2]
    return frame


def change_frame():
    frame = pd.DataFrame({column: ["x", "y"] for column in CHANGE_CATEGORICAL})
    frame["VALUE_OLD"] = ["1.234,50", "vendor-123456"]
    frame["VALUE_NEW"] = ["1.300,00", "vendor-654321"]
    frame["FNAME"] = ["NETWR", "BANKN"]
    for column, values in {
        "USERNAME": ["alice", "bob"], "OBJECTID": ["object-a", "object-b"],
        "CHANGENR": ["1", "2"], "TABKEY": ["key-a", "key-b"],
        "UDATE": ["20250101", "20250102"], "UTIME": ["120000", "130000"],
        "_row_id": ["r1", "r2"], "_template_id": [1, 1], "_instance_id": ["i1", "i2"],
        "_label": [0, 1], "_process_label": [0, 1], "Prozess": ["P2P", "P2P"],
    }.items():
        frame[column] = values
    return frame


def test_account_features_are_whitelisted_aligned_and_finance_parsed():
    source = account_frame()
    features = feature_frame(source, "account")
    schema = feature_schema("BKPF_BSEG")
    assert features.index.equals(source.index)
    assert list(features.columns) == schema["categorical"] + schema["numeric"]
    assert not set(source.columns) & set(features.columns) - set(ACCOUNT_CATEGORICAL + ACCOUNT_AMOUNTS)
    assert features.iloc[0]["DMBTR"] == pytest.approx(1234.5)
    # Duplicate input index is preserved; positional access verifies the second row.
    assert features.iloc[1]["DMBTR"] == pytest.approx(-20.25)
    assert features.iloc[2]["DMBTR_parse_error"] == 1
    assert features.iloc[1]["PSWBT"] == pytest.approx(-10)
    assert features.iloc[0]["document_line_count"] == 2
    assert features.iloc[0]["document_positive_balance"] == pytest.approx(1234.5)
    assert features.iloc[0]["document_negative_balance"] == pytest.approx(20.25)
    assert features.iloc[0]["instance_record_count"] == 3
    assert features.iloc[0]["instance_document_count"] == 2
    assert features.iloc[0]["instance_user_count"] == 2


def test_metadata_label_and_bijective_id_changes_do_not_change_features():
    source = account_frame().reset_index(drop=True)
    baseline = feature_frame(source, "BKPF_BSEG")
    changed = source.copy()
    changed["_row_id"] = ["totally-new-1", "totally-new-2", "totally-new-3"]
    changed["_template_id"] = [700, 700, 700]
    changed["_instance_id"] = ["renamed-case", "renamed-case", "renamed-case"]
    changed["_label"] = [1, 0, 1]
    changed["_process_label"] = [1, 0, 1]
    changed["Prozess"] = ["OTHER"] * 3
    changed["BELNR"] = changed["BELNR"].map({"D1": "X9", "D2": "X8"})
    changed["BUKRS"] = "RENAMED"
    changed["GJAHR"] = "2099"
    changed["USNAM"] = changed["USNAM"].map({"alice": "u9", "bob": "u8"})
    pd.testing.assert_frame_equal(baseline, feature_frame(changed, "account"))


def test_context_features_are_unavailable_without_private_grouping_metadata():
    source = account_frame().drop(columns=["_instance_id", "BUKRS", "BELNR", "GJAHR", "USNAM"])
    features = feature_frame(source, "BKPF_BSEG")
    assert features["instance_record_count"].isna().all()
    assert features["instance_document_count"].isna().all()
    assert features["instance_user_count"].isna().all()
    assert features["document_line_count"].isna().all()


def test_change_features_never_return_raw_values_or_identifiers():
    source = change_frame()
    features = feature_frame(source, "changes")
    schema = feature_schema("CDHDR-CDPOS")
    assert list(features.columns) == schema["categorical"] + schema["numeric"]
    assert set(features.columns) == set(CHANGE_CATEGORICAL + CHANGE_NUMERIC)
    assert not set(source.columns) & set(features.columns) - set(CHANGE_CATEGORICAL)
    assert "VALUE_OLD" not in features and "VALUE_NEW" not in features
    assert features.loc[0, "numeric_delta"] == pytest.approx(65.5)
    assert features.loc[0, "value_changed"] == 1
    # Non-numeric free text contributes only coarse lengths/empty/change indicators.
    assert np.isnan(features.loc[1, "old_numeric"])
    assert features.loc[1, "old_numeric_parse_error"] == 0
    assert features.loc[1, "old_numeric_missing"] == 1
    assert "vendor-123456" not in features.astype(str).to_string()


@pytest.mark.parametrize("field", ["BANKL", "BANKN", "ACCOUNT_ID"])
def test_numeric_bank_or_account_ids_never_affect_change_features(field):
    source = change_frame()
    source.loc[1, "FNAME"] = field
    source.loc[1, "VALUE_OLD"] = "000123456789"
    source.loc[1, "VALUE_NEW"] = "000987654321"
    baseline = feature_frame(source, "changes")
    renamed = source.copy()
    renamed.loc[1, "VALUE_OLD"] = "111123456789"
    renamed.loc[1, "VALUE_NEW"] = "222987654321"
    pd.testing.assert_frame_equal(baseline, feature_frame(renamed, "changes"))
    assert baseline.loc[1, "old_numeric_missing"] == 1
    assert baseline.loc[1, "old_numeric_parse_error"] == 0


def test_feature_extraction_rejects_missing_core_columns_and_unknown_table():
    with pytest.raises(ValueError, match="missing required core columns"):
        feature_frame(pd.DataFrame({"TCODE": ["FB01"]}), "account")
    with pytest.raises(ValueError, match="Unsupported labeled ERP table"):
        feature_schema("BKPF")
