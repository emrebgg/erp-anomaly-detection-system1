"""Synthetic parity and leakage checks for the v3 source feature adapter."""

import numpy as np
import pandas as pd
import pytest

from erp_benchmark.advanced import EconomicFeatures, document_features
from erpsim_context.source_features_v3 import (
    EXCLUDED, PREFIX, SOURCE_CATEGORICAL, SOURCE_NUMERIC, SourceFeatures,
)


def _frame(documents=8, rows_per_document=2):
    count = documents * rows_per_document
    data = {
        "document_id": [f"run:doc-{i // rows_per_document}" for i in range(count)],
        "record_id": [f"run:row-{i}" for i in range(count)],
        "source_row": np.arange(count),
        "Label": ["NonFraud"] * count,
        "is_fraud": [False] * count,
        "Belegnummer": [f"voucher-{i // rows_per_document}" for i in range(count)],
        "Position": np.arange(count),
        "Transaktionsart": ["metadata-only"] * count,
        "Erfassungsuhrzeit": ["12:00:00"] * count,
    }
    for field in SOURCE_CATEGORICAL:
        if field == "material":
            data[field] = [f"material-{i % 3}" for i in range(count)]
        elif field == "vendor":
            data[field] = [f"vendor-{i % 4}" for i in range(count)]
        elif field == "transaction":
            data[field] = ["MIGO"] * count
        elif field == "account type":
            data[field] = ["S"] * count
        elif field == "base unit of measure":
            data[field] = ["EA"] * count
        else:
            data[field] = [f"{field}-value-{i % 2}" for i in range(count)]
    for index, field in enumerate(SOURCE_NUMERIC):
        data[field] = np.arange(count, dtype=float) + index + 1.0
    data["amount in local currency"] = np.arange(count, dtype=float) + 10.0
    data["amount"] = np.arange(count, dtype=float) + 12.0
    data["quantity"] = np.ones(count, dtype=float)
    data["quantity in order unit"] = np.ones(count, dtype=float)
    data["quantity in entry unit"] = np.ones(count, dtype=float)
    data["total stock"] = np.full(count, 10.0)
    data["total value"] = np.full(count, 100.0)
    return pd.DataFrame(data)


def _check_no_infinity(frame, numeric):
    assert not np.isinf(frame[numeric].to_numpy(dtype=float)).any()


def test_default_schema_matches_publisher_feature_whitelist_and_keeps_nominal_codes():
    assert len(SOURCE_CATEGORICAL) == 42
    assert len(SOURCE_NUMERIC) == 10
    assert "vendor" in SOURCE_CATEGORICAL and "material" in SOURCE_CATEGORICAL
    assert "vendor" not in SOURCE_NUMERIC and "material" not in SOURCE_NUMERIC

    source = SourceFeatures().fit(_frame())
    schema = source.schema()
    for unit in ("row", "document"):
        categorical = schema[unit]["categorical"]
        numeric = schema[unit]["numeric"]
        assert categorical and numeric
        assert set(categorical).isdisjoint(numeric)
        assert all(name.startswith(PREFIX) for name in categorical + numeric)
    assert "src_vendor" in schema["row"]["categorical"]
    assert "src_material" in schema["row"]["categorical"]
    assert "src_vendor" not in schema["row"]["numeric"]
    assert "src_material" not in schema["row"]["numeric"]
    assert set(EXCLUDED).issubset(set(schema["excluded"]))


def test_source_rows_and_documents_match_frozen_economic_feature_implementation():
    train = _frame()
    test = _frame(3, 3)
    engineer = EconomicFeatures(SOURCE_CATEGORICAL, SOURCE_NUMERIC).fit(train)
    expected_rows = engineer.transform(test)
    expected_docs, expected_doc_categorical = document_features(test, expected_rows, SOURCE_CATEGORICAL)

    source = SourceFeatures().fit(train)
    rows = source.row_inputs(test)
    docs = source.document_inputs(test, rows)
    expected_rows = expected_rows.copy()
    expected_rows.columns = [PREFIX + column for column in expected_rows.columns]
    expected_docs = expected_docs.copy()
    expected_docs.columns = [PREFIX + column for column in expected_docs.columns]
    pd.testing.assert_frame_equal(rows, expected_rows[rows.columns])
    pd.testing.assert_frame_equal(docs, expected_docs[docs.columns])
    assert all(PREFIX + column in source.schema()["document"]["categorical"] for column in expected_doc_categorical)

    direct = source.document_inputs(test)
    pd.testing.assert_frame_equal(docs, direct)


def test_transform_ignores_label_and_identity_renames_while_preserving_document_groups():
    train = _frame()
    test = _frame(4, 2)
    source = SourceFeatures().fit(train)
    rows = source.row_inputs(test)
    docs = source.document_inputs(test, rows).sort_index()

    changed = test.copy()
    changed["Label"] = "fraud"
    changed["is_fraud"] = True
    changed["record_id"] = [f"new-run:record-{i}" for i in range(len(changed))]
    changed["source_row"] += 50_000
    changed["Belegnummer"] = [f"new-voucher-{i // 2}" for i in range(len(changed))]
    changed["Position"] += 9_000
    changed["Transaktionsart"] = "changed metadata"
    changed["Erfassungsuhrzeit"] = "23:59:59"
    changed["document_id"] = [f"renamed-doc-{i // 2}" for i in range(len(changed))]

    changed_rows = source.row_inputs(changed)
    changed_docs = source.document_inputs(changed, changed_rows).sort_index()
    pd.testing.assert_frame_equal(rows.reset_index(drop=True), changed_rows.reset_index(drop=True))
    pd.testing.assert_frame_equal(docs.reset_index(drop=True), changed_docs.reset_index(drop=True))

    banned = {name.lower() for name in EXCLUDED}
    assert not any(name.removeprefix(PREFIX).lower() in banned for name in rows.columns)
    assert not any(name.removeprefix(PREFIX).lower() in banned for name in docs.columns)


def test_source_fit_rejects_positive_or_missing_document_training_data():
    frame = _frame()
    frame.loc[0, "is_fraud"] = True
    with pytest.raises(ValueError, match="entirely negative"):
        SourceFeatures().fit(frame)
    frame = _frame()
    frame.loc[0, "document_id"] = None
    with pytest.raises(ValueError, match="document IDs"):
        SourceFeatures().fit(frame)


def test_schema_rejects_label_or_identity_fields_and_cached_row_misalignment():
    with pytest.raises(ValueError, match="Labels and identity"):
        SourceFeatures([*SOURCE_CATEGORICAL, "record_id"], SOURCE_NUMERIC)
    source = SourceFeatures().fit(_frame())
    frame = _frame(2, 2)
    rows = source.row_inputs(frame)
    with pytest.raises(ValueError, match="not aligned"):
        source.document_inputs(frame, rows.iloc[::-1])
    with pytest.raises(ValueError, match="schema or order"):
        source.document_inputs(frame, rows.iloc[:, ::-1])


def test_numeric_outputs_preserve_nan_without_infinity_and_document_cache_alignment():
    train = _frame()
    source = SourceFeatures().fit(train)
    test = _frame(2, 2)
    test.loc[test.index[0], "quantity"] = 0.0
    test.loc[test.index[1], "total stock"] = 0.0
    rows = source.row_inputs(test)
    docs = source.document_inputs(test, rows)
    row_numeric = source.schema()["row"]["numeric"]
    doc_numeric = source.schema()["document"]["numeric"]
    _check_no_infinity(rows, row_numeric)
    _check_no_infinity(docs, doc_numeric)
    assert rows.index.equals(test.index)
    assert docs.index.name == "_doc"
    assert rows[row_numeric].isna().any().any()
    assert docs[doc_numeric].isna().any().any()
