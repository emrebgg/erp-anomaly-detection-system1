import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

import sales_invoices.review_packet as review_packet


class FakeReviewService:
    def __init__(self, root, version="v2", *, extra_column=False, bad_line_total=False, empty_sample=False):
        self.version = version
        self.manifest = {"analysis_id": "verified-fixture", "source": {"sha256": "abc123"}}
        self.extra_column = extra_column
        self.bad_line_total = bad_line_total
        self.empty_sample = empty_sample
        self.assert_calls = 0

    def assert_unchanged(self):
        self.assert_calls += 1

    def review_sample(self):
        if self.empty_sample:
            return {"analysis_id": "verified-fixture", "total": 0, "items": []}
        return {"analysis_id": "verified-fixture", "total": 2,
                "items": [{"invoice_id": "INV-A"}, {"invoice_id": "INV-B"}]}

    def review_evidence(self, invoice_id):
        lines = [{
            "row_id": f"{invoice_id}-{index}", "invoice_id": invoice_id, "stock_code": "22001",
            "description": "=HYPERLINK(\"https://invalid\",\"click\")" if index == 0 else "ordinary",
            "quantity": 1.0, "unit_price": 2.5, "invoice_date": "2011-01-01T10:00:00",
            "customer_id": "C-1", "country": "UK", "source_sheet": "sheet-1", "source_row": index + 2,
        } for index in range(105 if invoice_id == "INV-A" else 1)]
        if self.extra_column:
            lines[-1]["score"] = 0.99
        return {"analysis_id": "verified-fixture", "invoice_id": invoice_id,
                "header": {"score": 0.99}, "lines": lines,
                "line_total": len(lines) - 1 if self.bad_line_total else len(lines)}


def _install_service(monkeypatch, *, extra_column=False, bad_line_total=False, empty_sample=False):
    instances = []

    def factory(root, version):
        service = FakeReviewService(root, version, extra_column=extra_column,
                                    bad_line_total=bad_line_total, empty_sample=empty_sample)
        instances.append(service)
        return service

    monkeypatch.setattr(review_packet, "SalesInvoiceService", factory)
    return instances


def test_packet_contains_all_raw_lines_and_blind_reviewer_template(tmp_path, monkeypatch):
    services = _install_service(monkeypatch)
    output = review_packet.create_review_packet(tmp_path, "review.zip", version="v2")
    assert output.exists()
    assert services[0].version == "v2"
    assert services[0].assert_calls >= 2

    with ZipFile(output) as archive:
        names = set(archive.namelist())
        assert names == {"README.md", "manifest.json", "review_template.csv",
                         "sources/0001.csv", "sources/0002.csv"}
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["analysis_id"] == "verified-fixture"
        assert manifest["version"] == "v2"
        assert manifest["total_invoices"] == 2
        assert manifest["total_lines"] == 106
        assert manifest["invoices"] == [
            {"invoice_id": "INV-A", "file": "sources/0001.csv", "line_count": 105},
            {"invoice_id": "INV-B", "file": "sources/0002.csv", "line_count": 1},
        ]
        assert set(manifest["files_sha256"]) == names - {"manifest.json"}
        for name, digest in manifest["files_sha256"].items():
            assert hashlib.sha256(archive.read(name)).hexdigest() == digest
        template = list(csv.DictReader(io.StringIO(archive.read("review_template.csv").decode("utf-8"))))
        assert list(template[0]) == ["analysis_id", "invoice_id", "label", "reviewer_id", "note"]
        assert [row["invoice_id"] for row in template] == ["INV-A", "INV-B"]
        assert all(row["label"] == row["reviewer_id"] == row["note"] == "" for row in template)
        lines = list(csv.DictReader(io.StringIO(archive.read("sources/0001.csv").decode("utf-8"))))
        assert len(lines) == 105
        assert list(lines[0]) == list(review_packet.RAW_LINE_COLUMNS)
        assert lines[0]["description"].startswith("'=HYPERLINK")
        assert all("score" not in line for line in lines)
        readme = archive.read("README.md").decode("utf-8")
        assert "CC BY 4.0" in readme
        assert "anomaly" in readme and "normal" in readme and "uncertain" in readme and "unassessable" in readme
        assert "hile" in readme.lower() and "hukuk ihlali" in readme.lower()


def test_packet_rejects_derived_evidence_before_creating_zip(tmp_path, monkeypatch):
    _install_service(monkeypatch, extra_column=True)
    output = tmp_path / "reject.zip"
    with pytest.raises(ValueError, match="derived columns"):
        review_packet.create_review_packet(tmp_path, output, version="v3")
    assert not output.exists()


@pytest.mark.parametrize(("bad_line_total", "empty_sample", "message"), [
    (True, False, "line count"),
    (False, True, "unexpected schema"),
])
def test_packet_rejects_incomplete_or_empty_source_population_before_write(
        tmp_path, monkeypatch, bad_line_total, empty_sample, message):
    _install_service(monkeypatch, bad_line_total=bad_line_total, empty_sample=empty_sample)
    output = tmp_path / "incomplete.zip"
    with pytest.raises(ValueError, match=message):
        review_packet.create_review_packet(tmp_path, output, version="v2")
    assert not output.exists()


def test_packet_never_overwrites_existing_file(tmp_path, monkeypatch):
    services = _install_service(monkeypatch)
    output = tmp_path / "existing.zip"
    output.write_bytes(b"keep existing")
    with pytest.raises(FileExistsError):
        review_packet.create_review_packet(tmp_path, output, version="v2")
    assert output.read_bytes() == b"keep existing"
    assert services == []


def test_packet_requires_exact_version(tmp_path, monkeypatch):
    services = _install_service(monkeypatch)
    with pytest.raises(ValueError, match="version must be"):
        review_packet.create_review_packet(tmp_path, version="v4")
    assert services == []
