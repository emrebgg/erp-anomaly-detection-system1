import json
from pathlib import Path

import pytest

from anomaly_recognition.integrity import bind_files, sha256, write_json
from labeled_erp import integrity
from labeled_erp import pipeline


def _bundle(tmp_path: Path):
    root = tmp_path / "workspace"
    output = root / "outputs" / "study"
    (root / "labeled_erp").mkdir(parents=True)
    (root / "data" / "sap_ides" / "raw").mkdir(parents=True)
    output.mkdir(parents=True)

    code = root / "labeled_erp" / "pipeline.py"
    source = root / "data" / "sap_ides" / "raw" / "source.csv"
    code.write_text("pinned code\n", encoding="utf-8")
    source.write_text("pinned source\n", encoding="utf-8")

    (output / "model.bin").write_bytes(b"frozen model bytes")
    (output / "predictions.parquet").write_bytes(b"frozen prediction bytes")
    write_json(output / "plan.json", {"version": "fixture-v1", "seed": 7})
    freeze = {
        "version": "fixture-v1",
        "code_sha256": bind_files(root, ["labeled_erp/pipeline.py"]),
        "source_sha256": bind_files(root, ["data/sap_ides/raw/source.csv"]),
        "model_sha256": {"model.bin": sha256(output / "model.bin")},
    }
    write_json(output / "freeze.json", freeze)
    report = {
        "version": "fixture-v1",
        "evaluation_kind": "external_publisher_labels_synthetic_sap",
        "real_company_precision": None,
        "real_company_recall": None,
        "records": 2,
    }
    complete = integrity.finish(root, output, report, ["model.bin", "predictions.parquet"])
    return root, output, complete, report


def _reseal_report(output: Path, report: dict) -> None:
    """Update bundle hashes so semantic report checks are reached by verify()."""
    write_json(output / "report.json", report)
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"]["report.json"] = sha256(output / "report.json")
    write_json(manifest_path, manifest)
    (output / "manifest.sha256").write_text(sha256(manifest_path) + "\n", encoding="utf-8")


def test_verify_accepts_intact_frozen_bundle(tmp_path):
    root, output, finished, initial = _bundle(tmp_path)

    verified = integrity.verify(root, output)

    assert verified == finished
    assert verified["real_company_precision"] is None
    assert verified["real_company_recall"] is None
    assert verified["version"] == initial["version"]


@pytest.mark.parametrize("artifact", ["source", "code", "model", "prediction", "report"])
def test_verify_rejects_tampered_inputs_and_outputs(tmp_path, artifact):
    root, output, _, _ = _bundle(tmp_path)
    target = {
        "source": root / "data" / "sap_ides" / "raw" / "source.csv",
        "code": root / "labeled_erp" / "pipeline.py",
        "model": output / "model.bin",
        "prediction": output / "predictions.parquet",
        "report": output / "report.json",
    }[artifact]
    target.write_bytes(target.read_bytes() + b"tampered")

    with pytest.raises(ValueError):
        integrity.verify(root, output)


@pytest.mark.parametrize("field", ["real_company_precision", "real_company_recall"])
def test_simulation_report_cannot_claim_real_company_metrics(tmp_path, field):
    root, output, _, _ = _bundle(tmp_path)
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    report[field] = 0.99
    _reseal_report(output, report)

    with pytest.raises(ValueError, match="Labelled simulation provenance differs"):
        integrity.verify(root, output)


def test_finish_refuses_to_overwrite_completed_bundle(tmp_path):
    root, output, finished, report = _bundle(tmp_path)
    before = {
        name: (output / name).read_bytes()
        for name in ("report.json", "manifest.json", "manifest.sha256")
    }
    changed_report = {**report, "records": 999}

    with pytest.raises(ValueError, match="completed|overwrite|immutable|already"):
        integrity.finish(root, output, changed_report, ["model.bin", "predictions.parquet"])

    assert integrity.verify(root, output) == finished
    assert {name: (output / name).read_bytes() for name in before} == before


def test_pipeline_returns_completed_bundle_without_retraining(tmp_path, monkeypatch):
    root, output, finished, _ = _bundle(tmp_path)

    def unexpected_work(*args, **kwargs):
        raise AssertionError("completed study should be verified and returned without retraining")

    monkeypatch.setattr(pipeline, "obtain", unexpected_work)
    monkeypatch.setattr(pipeline, "load_table", unexpected_work)
    before = sha256(output / "manifest.json")

    assert pipeline.run(root, output) == finished
    assert sha256(output / "manifest.json") == before
