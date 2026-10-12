import json
import sqlite3
import sys
import types

import joblib
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from salt_audit.model import COHORT, NUMERIC, PAIRS, SalesProfiles
from salt_audit.service import SalesAuditService, SalesDocumentNotFound


def _write_table(path, rows):
    pq.write_table(pa.Table.from_pylist(rows), path)


def _fixture_service(tmp_path, monkeypatch):
    output = tmp_path / "outputs" / "salt_audit" / "v2"
    tables = tmp_path / "outputs" / "salt_audit" / "tables"
    output.mkdir(parents=True)
    tables.mkdir(parents=True)
    source_manifest = {
        "analysis_id": "source-1",
        "tables": {
            filename: {"path": f"outputs/salt_audit/tables/{filename}"}
            for filename in ("salesdocument.parquet", "salesdocumentitem.parquet", "customer.parquet", "address.parquet")
        },
    }
    (tmp_path / "outputs" / "salt_audit" / "source_manifest.json").write_text(json.dumps(source_manifest))
    headers = [
        {"SALESDOCUMENT": 1001, "CREATIONTIMESTAMP": pd.Timestamp("2018-02-01T12:00:00"), "SALESDOCUMENTTYPE": "SO", "SALESORGANIZATION": "0010", "TRANSACTIONCURRENCY": "USD", "CUSTOMERPAYMENTTERMS": 1, "SHIPPINGCONDITION": 2},
        {"SALESDOCUMENT": 1002, "CREATIONTIMESTAMP": pd.Timestamp("2018-02-02T12:00:00"), "SALESDOCUMENTTYPE": "SO", "SALESORGANIZATION": "0010", "TRANSACTIONCURRENCY": "USD", "CUSTOMERPAYMENTTERMS": 1, "SHIPPINGCONDITION": 2},
        {"SALESDOCUMENT": 1003, "CREATIONTIMESTAMP": pd.Timestamp("2018-02-03T12:00:00"), "SALESDOCUMENTTYPE": "SO", "SALESORGANIZATION": "0010", "TRANSACTIONCURRENCY": "USD", "CUSTOMERPAYMENTTERMS": 1, "SHIPPINGCONDITION": 2},
    ]
    _write_table(tables / "salesdocument.parquet", headers)
    item_rows = [
        {"ID": 1, "SALESDOCUMENT": 1001, "SALESDOCUMENTITEM": "10", "SOLDTOPARTY": 7, "PRODUCT": "p1"},
        {"ID": 2, "SALESDOCUMENT": 1001, "SALESDOCUMENTITEM": "20", "SOLDTOPARTY": 8, "PRODUCT": "p2"},
        {"ID": 3, "SALESDOCUMENT": 1002, "SALESDOCUMENTITEM": "10", "SOLDTOPARTY": 7, "PRODUCT": "p1"},
    ]
    item_rows.extend(
        {"ID": 100 + index, "SALESDOCUMENT": 1003, "SALESDOCUMENTITEM": f"{index:03d}",
         "SOLDTOPARTY": 8 if index == 200 else 7, "PRODUCT": f"p{index % 3}"}
        for index in range(201)
    )
    _write_table(tables / "salesdocumentitem.parquet", item_rows)
    _write_table(tables / "customer.parquet", [{"CUSTOMER": 7, "ADDRESSID": 70}, {"CUSTOMER": 8, "ADDRESSID": 80}])
    _write_table(tables / "address.parquet", [{"ADDRESSID": 70, "COUNTRY": "US"}, {"ADDRESSID": 80, "COUNTRY": "CA"}])

    train = pd.DataFrame({name: np.linspace(0, 1, 60) for name in NUMERIC})
    for name in COHORT:
        train[name] = "normal"
    for name in {column for pair in PAIRS for column in pair}:
        if name not in train:
            train[name] = "normal"
    profiles = SalesProfiles().fit(train)
    joblib.dump({"profiles": profiles, "features": NUMERIC}, output / "models.joblib")
    order_rows = []
    for index, document_id in enumerate(("1001", "1002")):
        row = {name: float(index) for name in NUMERIC}
        row.update({name: "normal" for name in COHORT})
        row.update({name: "normal" for name in {column for pair in PAIRS for column in pair}})
        row.update({"document_id": document_id, "customer_id": "<MULTIPLE>" if index == 0 else "7", "data_quality": False,
                    "unresolved_customer_ref": False, "unresolved_address_ref": False, "no_items_in_release": False})
        order_rows.append(row)
    pd.DataFrame(order_rows).to_parquet(output / "orders.parquet", index=False)
    pd.DataFrame([
        {"document_id": "1001", "isolation_forest": 1.0, "cohort": 0.5, "relationships": 2.0,
         "isolation_forest_flag": True, "cohort_flag": False, "relationships_flag": True, "score": 0.99},
        {"document_id": "1002", "isolation_forest": 0.1, "cohort": 0.2, "relationships": 0.3,
         "isolation_forest_flag": False, "cohort_flag": False, "relationships_flag": False, "score": 0.3},
    ]).to_parquet(output / "scores.parquet", index=False)
    connection = sqlite3.connect(output / "candidates.sqlite")
    connection.execute("""CREATE TABLE candidates (
      document_id TEXT PRIMARY KEY, created TEXT, customer_id TEXT, item_count INTEGER,
      score REAL, channels TEXT, partition TEXT, isolation_forest INTEGER, cohort INTEGER,
      relationships INTEGER, data_quality INTEGER)""")
    connection.executemany("INSERT INTO candidates VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        ("1001", "2018-02-01", "<MULTIPLE>", 2, .99, '["isolation_forest","relationships"]', "train", 1, 0, 1, 0),
        ("1002", "2018-02-02", "7", 1, .3, '["cohort"]', "train", 0, 1, 0, 0),
    ])
    connection.commit()
    connection.close()
    (output / "run_manifest.json").write_text("{}")
    file_names = ["run_manifest.json", "report.json", "models.joblib", "orders.parquet", "scores.parquet", "candidates.sqlite", "expert_review_sample.csv"]
    for name in file_names:
        (output / name).touch(exist_ok=True)
    (output / "expert_review_sample.csv").write_text(
        "document_id,partition,candidate,stratum,reviewer_notes\n1003,test,False,test | outside_queue,secret\n",
        encoding="utf-8",
    )
    report = {
        "analysis_id": "run-1",
        "dataset": {"name": "test"},
        "population": {"orders": 2, "items": 3, "customers": 2, "addresses": 2},
        "candidate_count": 2,
        "detectors": [
            {"key": "isolation_forest", "name": "IF", "threshold": .8},
            {"key": "cohort", "name": "Cohort", "threshold": .7},
            {"key": "relationships", "name": "Relations", "threshold": 1.5},
            {"key": "data_quality", "name": "Data quality", "threshold": None},
        ],
        "partitions": [], "real_precision": None, "real_recall": None,
        "limitations": ["No confirmed fraud labels"],
    }
    pipeline = types.ModuleType("salt_audit.integrity")
    pipeline.verify_run = lambda root, run_dir: ({"analysis_id": "run-1", "source_analysis_id": "source-1",
                                                    "files": {name: "fake" for name in file_names}, "code_sha256": {}}, report)
    monkeypatch.setitem(sys.modules, "salt_audit.integrity", pipeline)
    return SalesAuditService(tmp_path)


def test_candidate_pagination_channel_search_and_export(tmp_path, monkeypatch):
    service = _fixture_service(tmp_path, monkeypatch)
    result = service.candidates(page=1, page_size=1)
    assert result["total"] == 2
    assert result["items"][0]["document_id"] == "1001"
    assert service.candidates(channel="cohort")["items"][0]["document_id"] == "1002"
    assert service.candidates(q="1002")["total"] == 1
    assert service.export_csv(channel="relationships").count("1001") == 1
    with pytest.raises(ValueError):
        service.candidates(channel="fraud")
    with pytest.raises(ValueError):
        service.candidates(page_size=10000)


def test_evidence_keeps_mixed_customer_unassigned_and_uses_source_rows(tmp_path, monkeypatch):
    service = _fixture_service(tmp_path, monkeypatch)
    evidence = service.evidence("1001")
    assert evidence["header"]["SALESDOCUMENT"] == 1001
    assert evidence["item_total"] == 2
    assert evidence["customer"] is None and evidence["address"] is None
    assert evidence["fraud_confirmed"] is False and evidence["legal_violation_confirmed"] is False
    assert {item["detector"] for item in evidence["components"]} == {"isolation_forest", "cohort", "relationships", "data_quality"}
    quality = next(item for item in evidence["components"] if item["detector"] == "data_quality")
    assert quality["threshold"] is None and quality["flagged"] is False
    assert evidence["findings"]
    with pytest.raises(SalesDocumentNotFound):
        service.evidence("../1001")
    with pytest.raises(SalesDocumentNotFound):
        service.evidence("9999")


def test_meta_is_copy_and_verified_input_changes_fail_closed(tmp_path, monkeypatch):
    service = _fixture_service(tmp_path, monkeypatch)
    meta = service.meta()
    meta["dataset"]["name"] = "caller mutation"
    assert service.meta()["dataset"]["name"] == "test"
    with (service.output_dir / "scores.parquet").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="changed"):
        service.candidates()


def test_blinded_sample_evidence_includes_non_candidate_without_queue_metadata(tmp_path, monkeypatch):
    service = _fixture_service(tmp_path, monkeypatch)
    sample = service.review_sample()
    assert sample["total"] == 1
    assert sample["items"] == [{"document_id": "1003", "partition": "test"}]
    assert "candidate" not in sample["items"][0] and "stratum" not in sample["items"][0]
    packet = service.sample_evidence("1003")
    assert packet["blinded_review"] is True
    assert packet["document_id"] == "1003" and packet["item_total"] == 201
    assert len(packet["items"]) == 200
    assert packet["header"]["SALESDOCUMENT"] == 1003
    assert packet["customer"] is None and packet["address"] is None
    forbidden = {"score", "components", "findings", "candidate", "stratum", "channels", "fraud_confirmed"}
    assert not forbidden.intersection(packet)
    with pytest.raises(SalesDocumentNotFound):
        service.sample_evidence("1002")
