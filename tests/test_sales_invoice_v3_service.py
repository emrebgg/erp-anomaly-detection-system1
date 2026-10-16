import json
import sys
import types

import pandas as pd
from fastapi.testclient import TestClient

from ledger_api.main import create_app
from sales_invoices.service import SalesInvoiceService


def _v3_fixture(tmp_path, monkeypatch):
    output = tmp_path / "outputs" / "sales_invoices_v3"
    output.mkdir(parents=True)
    code_dir = tmp_path / "sales_invoices"
    code_dir.mkdir(exist_ok=True)
    for name in ("service.py", "integrity_v3.py"):
        (code_dir / name).write_text("# fixture", encoding="utf-8")
    report = {"version": "v3", "price_context_experiment": {"threshold": 0.995},
              "policy": {}, "dataset": {}, "population": {}, "partitions": [], "limitations": []}
    (output / "report.json").write_text(json.dumps(report), encoding="utf-8")
    (output / "controlled_report.json").write_text(json.dumps({"scenarios": [], "limitations": []}), encoding="utf-8")
    (output / "review_sample.csv").write_text(
        "invoice_id,stratum,population_in_stratum,sample_in_stratum,label,reviewer_id,note\nINV-1,candidate,1,1,,,\n",
        encoding="utf-8")
    docs = pd.DataFrame([{
        "invoice_id": "INV-1", "partition": "test", "customer_id": "C-1", "country": "UK",
        "invoice_date": pd.Timestamp("2011-01-01"), "line_count": 105, "total_gbp": 525.0,
        "score": .997, "flagged": True, "channels_json": '["price_context"]',
        "findings_json": '[{"code":"conditional_price_deviation","title":"Conditional price deviation","meaning":"Review the contextual price evidence."}]',
    }])
    rows = []
    for index in range(105):
        rows.append({
            "row_id": f"row-{index+1}", "invoice_id": "INV-1", "stock_code": "22001",
            "description": "merchandise", "quantity": 1.0, "unit_price": 5.0,
            "invoice_date": pd.Timestamp("2011-01-01"), "customer_id": "C-1", "country": "UK",
            "source_sheet": "sheet", "source_row": index + 2, "unit_price_reference": 5.0,
            "price_history_count": 30, "price_ratio": 1.0, "quantity_reference": 1.0,
            "quantity_upper_bound": 10.0, "quantity_ratio": 1.0,
            "price_supported": True, "price_nonconformity": .2 if index == 104 else 0.0,
            "context_price": 5.0, "price_lower": 4.0, "price_upper": 6.0,
            "price_support_invoices": 30, "price_context_level": "customer_product",
            "price_context_flag": index == 104, "price_context_threshold": .995,
        })
    docs.to_parquet(output / "documents.parquet")
    pd.DataFrame(rows).to_parquet(output / "lines.parquet")
    integrity = types.ModuleType("sales_invoices.integrity_v3")
    integrity.verify_run = lambda root, out: {"analysis_id": "v3-fixture"}
    monkeypatch.setitem(sys.modules, "sales_invoices.integrity_v3", integrity)
    return output


def test_v3_requires_exact_version_and_schema(tmp_path, monkeypatch):
    _v3_fixture(tmp_path, monkeypatch)
    service = SalesInvoiceService(tmp_path, version="v3")
    assert service.metadata()["version"] == "v3"
    assert service.report["price_context_experiment"]["threshold"] == .995
    for invalid in ("v4", "latest", "V3"):
        try:
            SalesInvoiceService(tmp_path, version=invalid)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted unsupported version {invalid!r}")


def test_v3_price_context_focus_surfaces_row_beyond_first_hundred(tmp_path, monkeypatch):
    _v3_fixture(tmp_path, monkeypatch)
    service = SalesInvoiceService(tmp_path, version="v3")
    packet = service.evidence("INV-1")
    assert packet["line_total"] == 105
    assert packet["lines"][0]["row_id"] == "row-105"
    assert packet["lines"][0]["is_focused"] is True
    assert packet["lines"][0]["price_context_flag"] is True
    assert packet["focus_row_ids"] == ["row-105"]
    assert service.candidates(channel="price_context")["items"][0]["invoice_id"] == "INV-1"


def test_v3_explicit_api_version_and_blind_packet_hide_derived_price_fields(tmp_path, monkeypatch):
    _v3_fixture(tmp_path, monkeypatch)
    client = TestClient(create_app(tmp_path))
    # The API remains on V2 by default while V3 remains explicitly selectable.
    assert client.get("/api/sales-invoices/report").status_code == 503
    report = client.get("/api/sales-invoices/report?version=v3")
    assert report.status_code == 200
    assert report.json()["version"] == "v3"
    assert report.json()["analysis_id"] == "v3-fixture"
    candidates = client.get("/api/sales-invoices/candidates?version=v3&channel=price_context")
    assert candidates.status_code == 200
    assert candidates.json()["items"][0]["invoice_id"] == "INV-1"
    evidence = client.get("/api/sales-invoices/documents/INV-1/evidence?version=v3")
    assert evidence.status_code == 200
    assert evidence.json()["lines"][0]["row_id"] == "row-105"
    blind = client.get("/api/sales-invoices/review-sample/INV-1/evidence?version=v3")
    assert blind.status_code == 200
    line = blind.json()["lines"][0]
    assert "price_context_flag" not in line
    assert "price_nonconformity" not in line
    assert "context_price" not in line
