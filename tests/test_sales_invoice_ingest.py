import json

import pandas as pd
import pytest

from sales_invoices import ingest
from sales_invoices.ingest import BUSINESS_FIELDS, canonicalize, sha256


def _line(invoice_id, row_id, sheet, *, quantity=2.0, unit_price=3.5, description="Widget"):
    return {
        "row_id": row_id,
        "source_sheet": sheet,
        "source_row": int(row_id.split(":")[-1]),
        "invoice_id": invoice_id,
        "stock_code": "22001",
        "description": description,
        "quantity": quantity,
        "invoice_date": pd.Timestamp("2011-01-01 12:00:00"),
        "unit_price": unit_price,
        "customer_id": "12345",
        "country": "United Kingdom",
    }


def test_canonicalize_collapses_only_identical_complete_cross_sheet_invoice():
    # The two identical rows inside each sheet are legitimate source rows and
    # must survive. The copy of the complete invoice in Sheet2 is collapsed.
    lines = pd.DataFrame([
        _line("INV-1", "0:2", "Sheet1"),
        _line("INV-1", "0:3", "Sheet1"),
        _line("INV-1", "1:2", "Sheet2"),
        _line("INV-1", "1:3", "Sheet2"),
        _line("INV-2", "0:4", "Sheet1"),
    ])

    canonical, metadata = canonicalize(lines)

    assert len(canonical) == 3
    assert canonical.invoice_id.value_counts().to_dict() == {"INV-1": 2, "INV-2": 1}
    assert set(canonical.source_sheet) == {"Sheet1"}
    assert metadata == {
        "cross_sheet_identical_invoices_collapsed": 1,
        "cross_sheet_rows_removed": 2,
        "canonical_rows": 3,
        "within_sheet_repeated_rows_preserved": True,
    }
    assert all(column in canonical.columns for column in BUSINESS_FIELDS)


def test_canonicalize_rejects_conflicting_invoice_copies_across_sheets():
    lines = pd.DataFrame([
        _line("INV-1", "0:2", "Sheet1", quantity=2),
        _line("INV-1", "0:3", "Sheet1", quantity=2),
        _line("INV-1", "1:2", "Sheet2", quantity=2),
        _line("INV-1", "1:3", "Sheet2", quantity=99),
    ])

    with pytest.raises(ValueError, match="Conflicting complete invoice across sheets: INV-1"):
        canonicalize(lines)


def test_canonicalize_preserves_identical_repeated_rows_within_one_sheet():
    lines = pd.DataFrame([
        _line("INV-1", "0:2", "Sheet1"),
        _line("INV-1", "0:3", "Sheet1"),
    ])

    canonical, metadata = canonicalize(lines)

    assert len(canonical) == 2
    assert canonical.row_id.tolist() == ["0:2", "0:3"]
    assert metadata["cross_sheet_rows_removed"] == 0
    assert metadata["cross_sheet_identical_invoices_collapsed"] == 0


def test_load_rebuilds_instead_of_trusting_forged_matching_cache(tmp_path, monkeypatch):
    source_path = tmp_path / "data" / "sales_invoices" / "raw" / "online_retail_ii.zip"
    source_path.parent.mkdir(parents=True)
    source_path.write_bytes(b"test workbook fixture")
    cache = source_path.parent.parent / "canonical.parquet"
    metadata_path = cache.with_suffix(".json")
    cache.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{"invoice_id": "FORGED-CACHE"}]).to_parquet(cache, index=False)
    metadata_path.write_text(json.dumps({
        "source_sha256": ingest.SOURCE_SHA256,
        "parquet_sha256": sha256(cache),
    }), encoding="utf-8")

    source_rows = pd.DataFrame([_line("PUBLISHER-ROW", "0:2", "Sheet1")])
    calls = []
    monkeypatch.setattr(ingest, "download", lambda _root: source_path)
    monkeypatch.setattr(ingest, "read_workbook", lambda _path: (calls.append(_path) or source_rows.copy(), {
        "publisher_rows": 1, "sheets": [{"name": "Sheet1", "rows": 1}],
        "workbook_sha256": "fixture-workbook-sha256",
    }))

    lines, details = ingest.load(tmp_path)

    assert calls == [source_path]
    assert lines.invoice_id.tolist() == ["PUBLISHER-ROW"]
    assert "FORGED-CACHE" not in set(lines.invoice_id)
    assert details["source_sha256"] == ingest.SOURCE_SHA256
    assert details["parquet_sha256"] == sha256(cache)
