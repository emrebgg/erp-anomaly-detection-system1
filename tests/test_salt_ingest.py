import hashlib
import json
import zipfile
from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from salt_audit import ingest as salt_ingest


def _fixture_archive(tmp_path: Path, monkeypatch):
    tables = {
        "salesdocumentitem.parquet": pa.table({
            "SALESDOCUMENT": [10, 10],
            "SALESDOCUMENTITEM": ["000010", "000020"],
            "ID": [100, 101],
            "PLANT": [0, 2],
            "PRODUCT": ["anon-a", "anon-b"],
            "SOLDTOPARTY": [1, 1],
            "SHIPTOPARTY": [1, 1],
            "BILLTOPARTY": [1, 1],
            "PAYERPARTY": [1, 1],
            "CREATIONTIMESTAMP": pa.array(
                [datetime(2020, 1, 1), datetime(2020, 1, 2)], type=pa.timestamp("ns")
            ),
        }),
        "salesdocument.parquet": pa.table({
            "SALESDOCUMENT": [10],
            "SALESDOCUMENTTYPE": ["TA"],
            "TRANSACTIONCURRENCY": ["EUR"],
            "CREATIONTIMESTAMP": pa.array([datetime(2020, 1, 1)], type=pa.timestamp("ns")),
        }),
        "customer.parquet": pa.table({"CUSTOMER": [1], "ADDRESSID": [20]}),
        "address.parquet": pa.table({"ADDRESSID": [20], "COUNTRY": ["DE"], "REGION": [""]}),
    }
    specs = {}
    content = {}
    for name, table in tables.items():
        buf = pa.BufferOutputStream()
        pq.write_table(table, buf)
        raw = buf.getvalue().to_pybytes()
        content[name] = raw
        specs[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "rows": table.num_rows}

    monkeypatch.setattr(salt_ingest, "DATA_FILES", specs)
    monkeypatch.setattr(salt_ingest, "EXPECTED_MEMBERS", {"db"} | {f"db/{name}" for name in specs})
    archive_path = tmp_path / "fixture.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("db/", b"")
        for name, raw in content.items():
            archive.writestr(f"db/{name}", raw)
    return archive_path


def test_ingest_fixture_preserves_schema_provenance_and_unknown_labels(tmp_path, monkeypatch):
    archive = _fixture_archive(tmp_path, monkeypatch)
    out = tmp_path / "ingested"
    result = salt_ingest.ingest_archive(
        archive, out, expected_archive_sha256=salt_ingest.sha256_file(archive), fetch_publisher_docs=False
    )

    assert result["analysis_id"] == hashlib.sha256(
        json.dumps({k: v for k, v in result.items() if k not in {"analysis_id", "manifest_sha256"}},
                   sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    assert result["total_rows_across_distinct_tables"] == 5
    assert result["tables"]["salesdocumentitem.parquet"]["rows"] == 2
    assert result["tables"]["salesdocument.parquet"]["columns"]["CREATIONTIMESTAMP"]["type"] == "timestamp[ns]"
    assert result["tables"]["salesdocumentitem.parquet"]["columns"]["PLANT"]["zero_count"] == 1
    assert result["tables"]["salesdocumentitem.parquet"]["columns"]["PLANT"]["min"] == 0
    assert result["tables"]["address.parquet"]["columns"]["REGION"]["blank_count"] == 1
    assert result["provenance"]["labels"].startswith("No anomaly")
    assert "fraud" not in " ".join(result["provenance"].keys()).lower()
    assert "PRODUCT" not in result["tables"]["salesdocumentitem.parquet"]["columns"] or "example_values" not in result["tables"]["salesdocumentitem.parquet"]["columns"]["PRODUCT"]
    manifest_file = out.parent / "source_manifest.json"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest["analysis_id"] == result["analysis_id"]
    assert salt_ingest.sha256_file(manifest_file) == result["manifest_sha256"]
    assert manifest_file.with_suffix(".json.sha256").read_text(encoding="ascii").split()[0] == result["manifest_sha256"]
    assert salt_ingest.sha256_file(out / "salesdocumentitem.parquet") == result["tables"]["salesdocumentitem.parquet"]["sha256"]


def test_checksum_mismatch_fails_before_extraction(tmp_path):
    archive = tmp_path / "wrong.zip"
    archive.write_bytes(b"not the publisher archive")
    with pytest.raises(salt_ingest.SaltIntegrityError, match="SHA-256 mismatch"):
        salt_ingest.ingest_archive(archive, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_zip_path_traversal_is_rejected(tmp_path):
    archive_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../escape.txt", "bad")
    with pytest.raises(salt_ingest.SaltIntegrityError, match="Unsafe ZIP member"):
        salt_ingest._validate_archive(archive_path, salt_ingest.sha256_file(archive_path))


def test_unexpected_archive_member_is_rejected(tmp_path, monkeypatch):
    archive_path = tmp_path / "extra.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("db/", b"")
        archive.writestr("db/not-a-salt-table.txt", "extra")
    with pytest.raises(salt_ingest.SaltIntegrityError, match="Unexpected SALT archive members"):
        salt_ingest._validate_archive(archive_path, salt_ingest.sha256_file(archive_path))


def test_existing_table_drift_fails_without_partial_overwrite(tmp_path, monkeypatch):
    archive = _fixture_archive(tmp_path, monkeypatch)
    out = tmp_path / "ingested"
    salt_ingest.ingest_archive(
        archive, out, expected_archive_sha256=salt_ingest.sha256_file(archive), fetch_publisher_docs=False
    )
    before = {name: salt_ingest.sha256_file(out / name) for name in salt_ingest.DATA_FILES}
    (out / "address.parquet").write_bytes(b"mutated")
    with pytest.raises(salt_ingest.SaltIntegrityError, match="Refusing to overwrite"):
        salt_ingest.ingest_archive(
            archive, out, expected_archive_sha256=salt_ingest.sha256_file(archive), fetch_publisher_docs=False
        )
    assert salt_ingest.sha256_file(out / "salesdocumentitem.parquet") == before["salesdocumentitem.parquet"]
    assert salt_ingest.sha256_file(out / "salesdocument.parquet") == before["salesdocument.parquet"]
    assert salt_ingest.sha256_file(out / "customer.parquet") == before["customer.parquet"]
