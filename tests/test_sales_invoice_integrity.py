import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from sales_invoices import integrity
from sales_invoices.ingest import sha256
from sales_invoices.pipeline import BOUNDARIES, partitions


def _invoice(invoice_id, dates):
    return pd.DataFrame({
        "invoice_id": [invoice_id] * len(dates),
        "invoice_date": [pd.Timestamp(value) for value in dates],
        "row_id": [f"{invoice_id}-{index}" for index in range(len(dates))],
    })


def test_partitions_keep_complete_invoices_in_disjoint_chronological_periods():
    lines = pd.concat([
        _invoice("train", ["2010-01-01", "2010-11-30"]),
        _invoice("calibration", ["2010-12-01", "2011-08-31"]),
        _invoice("test", ["2011-09-01", "2011-12-01"]),
    ], ignore_index=True)

    result = partitions(lines)

    assert set(result) == {"train", "calibration", "test"}
    assert all(not frame.empty for frame in result.values())
    invoice_sets = {name: set(frame.invoice_id) for name, frame in result.items()}
    assert not (invoice_sets["train"] & invoice_sets["calibration"])
    assert not (invoice_sets["train"] & invoice_sets["test"])
    assert not (invoice_sets["calibration"] & invoice_sets["test"])
    assert result["train"].invoice_id.unique().tolist() == ["train"]
    assert result["calibration"].invoice_id.unique().tolist() == ["calibration"]
    assert result["test"].invoice_id.unique().tolist() == ["test"]
    assert result["train"].invoice_date.max() < pd.Timestamp(BOUNDARIES[0])
    assert result["calibration"].invoice_date.min() >= pd.Timestamp(BOUNDARIES[0])
    assert result["calibration"].invoice_date.max() < pd.Timestamp(BOUNDARIES[1])
    assert result["test"].invoice_date.min() >= pd.Timestamp(BOUNDARIES[1])


@pytest.mark.parametrize("dates", [
    ["2010-11-30", "2010-12-01"],
    ["2011-08-31", "2011-09-01"],
])
def test_partitions_reject_invoice_crossing_period_boundary(dates):
    with pytest.raises(ValueError, match="Invoice crosses a chronological boundary"):
        partitions(_invoice("crossing", dates))


def test_partitions_reject_missing_chronological_period():
    lines = pd.concat([
        _invoice("train", ["2010-01-01"]),
        _invoice("test", ["2011-10-01"]),
    ], ignore_index=True)

    with pytest.raises(ValueError, match="All chronological partitions must be nonempty"):
        partitions(lines)


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _frozen_run(tmp_path: Path, monkeypatch, *, policy_mismatch=False):
    root = tmp_path / "root"
    output = root / "outputs" / "invoice-run"
    source_path = integrity.inside(root, "data/sales_invoices/raw/online_retail_ii.zip")
    source_path.parent.mkdir(parents=True, exist_ok=True)
    source_path.write_bytes(b"tiny pinned source fixture")
    source_hash = sha256(source_path)
    monkeypatch.setattr(integrity, "SOURCE_SHA256", source_hash)

    # Use tiny stand-ins for the bound source/code files. The test isolates
    # integrity behavior and does not need the real 45 MB publisher archive.
    code_files = {}
    for index, relative in enumerate(integrity.CODE):
        path = integrity.inside(root, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"fixture source {index}", encoding="utf-8")
        code_files[relative] = sha256(path)

    output.mkdir(parents=True)
    for relative in integrity.REQUIRED:
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture artifact")
    (output / "model.joblib").write_bytes(b"fixture model")
    policy = {"context": "fixed"}
    report_policy = policy if not policy_mismatch else {"context": "changed"}
    _write_json(output / "report.json", {
        "real_precision": None, "real_recall": None, "policy": report_policy,
    })
    _write_json(output / "controlled_report.json", {
        "target_definition": "injected_change_present",
    })
    _write_json(output / "freeze.json", {
        "model_sha256": sha256(output / "model.joblib"),
        "code": code_files,
        "policy": policy,
    })
    source = {"source_sha256": source_hash}
    integrity.register(root, output, source)
    return root, output, source


def test_integrity_fixture_registers_and_verifies_complete_bound_run(tmp_path, monkeypatch):
    root, output, source = _frozen_run(tmp_path, monkeypatch)

    manifest = integrity.verify_run(root, output)

    assert manifest["source"]["sha256"] == source["source_sha256"]
    assert set(integrity.REQUIRED).issubset(manifest["artifacts"])
    assert manifest["analysis_id"]


@pytest.mark.parametrize("target", ["artifact", "code", "source"])
def test_integrity_rejects_changed_bound_file(tmp_path, monkeypatch, target):
    root, output, _ = _frozen_run(tmp_path, monkeypatch)
    if target == "artifact":
        path = output / "documents.parquet"
    elif target == "code":
        path = integrity.inside(root, integrity.CODE[0])
    else:
        path = integrity.inside(root, "data/sales_invoices/raw/online_retail_ii.zip")
    path.write_bytes(path.read_bytes() + b"tampered")

    with pytest.raises(ValueError, match="changed"):
        integrity.verify_run(root, output)


def test_integrity_rejects_policy_that_differs_from_frozen_policy(tmp_path, monkeypatch):
    root, output, _ = _frozen_run(tmp_path, monkeypatch, policy_mismatch=True)

    with pytest.raises(ValueError, match="policy changed after freeze"):
        integrity.verify_run(root, output)


def test_integrity_rejects_path_traversal(tmp_path):
    with pytest.raises(ValueError, match="escapes its root"):
        integrity.inside(tmp_path, "../outside.txt")


def test_integrity_rejects_path_traversal_in_manifest(tmp_path, monkeypatch):
    root, output, _ = _frozen_run(tmp_path, monkeypatch)
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["artifacts"]["../outside.txt"] = "0" * 64
    identity = {key: value for key, value in manifest.items() if key != "analysis_id"}
    manifest["analysis_id"] = hashlib.sha256(integrity.json_bytes(identity)).hexdigest()
    manifest_path.write_bytes(integrity.json_bytes(manifest))
    (output / "manifest.sha256").write_text(sha256(manifest_path) + "\n", encoding="ascii")

    with pytest.raises(ValueError, match="escapes its root"):
        integrity.verify_run(root, output)
