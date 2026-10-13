import hashlib
import zipfile
from pathlib import Path

import pytest

from labeled_erp import ingest


def _write_archive(root: Path, table: str, csv_text: str, monkeypatch, member: str | None = None) -> Path:
    spec = ingest.TABLES[table]
    raw = root / "data" / "sap_ides" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    archive_path = raw / spec["archive"]
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member or spec["member"], csv_text.encode("utf-8"))
    source_files = dict(ingest.SOURCE_FILES)
    source_files[spec["archive"]] = {
        **source_files[spec["archive"]],
        "sha256": ingest.sha256_file(archive_path),
    }
    monkeypatch.setattr(ingest, "SOURCE_FILES", source_files)
    return archive_path


def test_accounting_load_preserves_source_and_adds_canonical_fields(tmp_path, monkeypatch):
    source = (
        ",Prozess_händisch,Fraud,Fraud (2. Label),Prozess,BELNR\n"
        "0,1,1,0,instance-a,100\n"
        "1,2,1,1,instance-a,101\n"
        "2,3,0,0,instance-b,102\n"
    )
    _write_archive(tmp_path, "accounting", source, monkeypatch)

    frame = ingest.load_table(
        tmp_path,
        expected_counts={"rows": 3, "local_positives": 1, "process_positives": 2, "instances": 2},
    )

    assert frame["Prozess_händisch"].tolist() == ["1", "2", "3"]
    assert frame["Fraud (2. Label)"].tolist() == ["0", "1", "0"]
    assert frame["Fraud"].tolist() == ["1", "1", "0"]
    assert frame["_row_id"].tolist() == ["accounting:row:0", "accounting:row:1", "accounting:row:2"]
    assert frame["_template_id"].tolist() == [1, 2, 3]
    assert frame["_instance_id"].tolist() == ["instance-a", "instance-a", "instance-b"]
    assert frame["_label"].tolist() == [0, 1, 0]
    assert frame["_process_label"].tolist() == [1, 1, 0]
    assert str(frame["_row_id"].dtype) == "string"


def test_changes_load_has_no_inferred_instance_id_and_parses_template(tmp_path, monkeypatch):
    source = (
        "Prozess,Fraud,Fraud (2. Label),OBJECTID\n"
        "1.0,1.0,0.0,doc-a\n"
        "2.0,1.0,1.0,doc-b\n"
        "3.0,0.0,0.0,doc-c\n"
    )
    _write_archive(tmp_path, "changes", source, monkeypatch)

    frame = ingest.load_table(
        tmp_path,
        "changes",
        expected_counts={"rows": 3, "local_positives": 1, "process_positives": 2},
    )

    assert frame["_template_id"].tolist() == [1, 2, 3]
    assert frame["_instance_id"].isna().all()
    assert frame["_label"].tolist() == [0, 1, 0]


@pytest.mark.parametrize("bad_value", ["2", "-1", "", "not-a-label"])
def test_nonbinary_or_missing_label_is_rejected(tmp_path, monkeypatch, bad_value):
    source = f"Prozess,Fraud,Fraud (2. Label)\n1,0,0\n2,1,{bad_value}\n"
    _write_archive(tmp_path, "changes", source, monkeypatch)

    with pytest.raises(ingest.LabeledERPIntegrityError, match="binary 0/1|missing or non-numeric"):
        ingest.load_table(
            tmp_path,
            "changes",
            expected_counts={"rows": 2, "local_positives": 0, "process_positives": 1},
        )


def test_zip_path_traversal_is_rejected_without_extracting(tmp_path, monkeypatch):
    source = "Prozess,Fraud,Fraud (2. Label)\n1,0,0\n"
    archive_path = _write_archive(tmp_path, "changes", source, monkeypatch, member="../escape.csv")

    with pytest.raises(ingest.LabeledERPIntegrityError, match="Unsafe ZIP member"):
        ingest.load_table(tmp_path, "changes", expected_counts={"rows": 1})
    assert not (tmp_path / "data" / "sap_ides" / "escape.csv").exists()


def test_pinned_counts_are_enforced_unless_fixture_counts_are_supplied(tmp_path, monkeypatch):
    source = "Prozess,Fraud,Fraud (2. Label)\n1,0,0\n"
    _write_archive(tmp_path, "changes", source, monkeypatch)

    with pytest.raises(ingest.LabeledERPIntegrityError, match="pinned count mismatch"):
        ingest.load_table(tmp_path, "changes")
    assert len(ingest.load_table(tmp_path, "changes", expected_counts={"rows": 1})) == 1


def test_obtain_manifest_uses_pinned_source_hashes_without_trace_archive(tmp_path, monkeypatch):
    files = {
        "01_BKPF_BSEG_Data_Set.zip": b"account archive",
        "02_CDHDR-CDPOS_Data_Set.zip": b"change archive",
        "LICENSE.txt": b"license",
        "README.md": b"readme",
    }
    specs = {
        name: {"url": f"https://example.test/{name}", "sha256": hashlib.sha256(body).hexdigest()}
        for name, body in files.items()
    }
    monkeypatch.setattr(ingest, "SOURCE_FILES", specs)

    class FakeResponse:
        def __init__(self, content):
            self.content = content

        def raise_for_status(self):
            return None

    requested = []

    def fake_get(url, timeout):
        requested.append(url)
        name = url.rsplit("/", 1)[-1]
        return FakeResponse(files[name])

    monkeypatch.setattr(ingest.requests, "get", fake_get)
    manifest = ingest.obtain(tmp_path)

    assert set(manifest["files"]) == set(files)
    assert manifest["commit"] == ingest.COMMIT
    assert manifest["license"] == "CC BY-NC 4.0"
    assert "synthetic" in manifest["origin"].lower()
    assert len(requested) == 4
    assert not any("03_Trace" in url for url in requested)
    assert all((tmp_path / "data" / "sap_ides" / "raw" / name).is_file() for name in files)
