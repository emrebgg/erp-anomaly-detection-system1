import json

import pandas as pd
import pytest

from sales_invoices.pipeline_v2 import pack, reconstruct_changes, unpack


def _source_lines():
    return pd.DataFrame([
        {"row_id": "S1:1", "invoice_id": "S1", "stock_code": "12345", "quantity": 2.0,
         "unit_price": 3.0, "invoice_date": pd.Timestamp("2011-10-01 10:00"), "customer_id": "42",
         "country": "UK", "source_sheet": "sheet", "source_row": 1},
        {"row_id": "S1:2", "invoice_id": "S1", "stock_code": "54321", "quantity": 1.0,
         "unit_price": 4.0, "invoice_date": pd.Timestamp("2011-10-01 10:00"), "customer_id": "42",
         "country": "UK", "source_sheet": "sheet", "source_row": 2},
        {"row_id": "S2:1", "invoice_id": "S2", "stock_code": "11111", "quantity": 5.0,
         "unit_price": 7.0, "invoice_date": pd.Timestamp("2011-10-02 10:00"), "customer_id": "77",
         "country": "UK", "source_sheet": "sheet", "source_row": 3},
    ])


def test_reconstruct_changes_isolates_copy_and_preserves_other_source_rows():
    lines = _source_lines()
    original = lines.copy(deep=True)
    change = pd.DataFrame([{
        "synthetic_invoice_id": "SYN-change", "source_invoice_id": "S1",
        "original_target_row_id": "S1:2",
        "after_json": json.dumps({"row_id": "S1:2", "invoice_id": "SYN-change",
                                  "stock_code": "99999X", "quantity": "400.0",
                                  "unit_price": "4.0", "invoice_date": "2011-10-01T10:00:00",
                                  "customer_id": "42", "country": "UK"}),
    }])

    edited = reconstruct_changes(lines, change)

    assert edited.invoice_id.unique().tolist() == ["SYN-change"]
    assert edited.row_id.tolist() == ["SYN-change:0", "SYN-change:1"]
    assert edited.stock_code.tolist() == ["12345", "99999X"]
    assert edited.quantity.tolist() == [2.0, 400.0]
    assert edited.source_row.tolist() == [1, 2]
    pd.testing.assert_frame_equal(lines, original)


def test_reconstruct_rejects_ambiguous_target_row_ids():
    lines = pd.concat([_source_lines(), _source_lines().iloc[[1]]], ignore_index=True)
    change = pd.DataFrame([{
        "synthetic_invoice_id": "SYN-change", "source_invoice_id": "S1",
        "original_target_row_id": "S1:2", "after_json": "{}",
    }])
    with pytest.raises(ValueError, match="ambiguous"):
        reconstruct_changes(lines, change)


def test_pack_unpack_roundtrip_native_lists_without_mutating_input():
    docs = pd.DataFrame([{
        "invoice_id": "I1", "channels": ["company_context"],
        "findings": [{"code": "global_quantity_extreme", "title": "Uç miktar",
                      "meaning": "İnceleme", "severity": "review"}],
        "flagged": True,
    }])
    expected = docs.copy(deep=True)

    serialized = pack(docs)
    restored = unpack(serialized)

    restored = restored[docs.columns]
    pd.testing.assert_frame_equal(restored, expected)
    pd.testing.assert_frame_equal(docs, expected)
