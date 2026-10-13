"""Integrity regression tests use isolated miniature bundles, never experiment outputs."""
import json

import pytest

from anomaly_recognition.integrity import bind_files, sha256, write_json
from erpsim_context.integrity import finish, verify


def _bundle(tmp_path):
    root = tmp_path / "project"
    output = root / "outputs" / "sample"
    output.mkdir(parents=True)
    (root / "rule.py").write_text("feature rule v1\n", encoding="utf-8")
    (root / "simulation.csv").write_text("publisher-labeled simulation fixture\n", encoding="utf-8")
    write_json(output / "plan.json", {"version": "erpsim_context_test"})
    (output / "model.joblib").write_bytes(b"test model bytes")
    freeze = {
        "version": "erpsim_context_test",
        "code_sha256": bind_files(root, ["rule.py"]),
        "source_sha256": bind_files(root, ["simulation.csv"]),
        "model_sha256": bind_files(output, ["model.joblib"]),
    }
    write_json(output / "freeze.json", freeze)
    report = {
        "version": freeze["version"],
        "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None,
        "real_company_recall": None,
        "simulation_source": "publisher-labeled synthetic fixture",
    }
    finish(root, output, report, ["plan.json", "model.joblib"])
    return root, output


def _refresh_manifest(output):
    """Re-hash edited report files to exercise semantic checks beyond file hashes."""
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"] = bind_files(output, list(manifest["files"]))
    write_json(manifest_path, manifest)
    (output / "manifest.sha256").write_text(sha256(manifest_path) + "\n", encoding="utf-8")


def test_verified_bundle_binds_simulation_provenance_and_identity(tmp_path):
    root, output = _bundle(tmp_path)

    report = verify(root, output)

    assert report["evaluation_kind"] == "external_publisher_labels_erpsim_simulation"
    assert report["real_company_precision"] is None
    assert report["real_company_recall"] is None
    assert report["analysis_id"] == json.loads((output / "manifest.json").read_text())["analysis_id"]


def test_verify_rejects_relabelled_simulation_provenance_even_with_refreshed_manifest(tmp_path):
    root, output = _bundle(tmp_path)
    report_path = output / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["evaluation_kind"] = "real_company_fraud_labels"
    report["real_company_precision"] = 0.99
    write_json(report_path, report)
    _refresh_manifest(output)

    with pytest.raises(ValueError, match="simulation label provenance"):
        verify(root, output)


def test_verify_rejects_report_identity_mismatch_even_with_refreshed_manifest(tmp_path):
    root, output = _bundle(tmp_path)
    report_path = output / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["analysis_id"] = "0" * 64
    write_json(report_path, report)
    _refresh_manifest(output)

    with pytest.raises(ValueError, match="analysis identity differs"):
        verify(root, output)


def test_verify_rejects_report_version_mismatch_even_with_refreshed_manifest(tmp_path):
    root, output = _bundle(tmp_path)
    report_path = output / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["version"] = "erpsim_context_other"
    write_json(report_path, report)
    _refresh_manifest(output)

    with pytest.raises(ValueError, match="experiment versions differ"):
        verify(root, output)


def test_verify_rejects_changed_bound_simulation_inputs(tmp_path):
    root, output = _bundle(tmp_path)
    (root / "simulation.csv").write_text("changed publisher labels\n", encoding="utf-8")

    with pytest.raises(ValueError, match="input changed"):
        verify(root, output)


def test_verify_rejects_missing_frozen_model(tmp_path):
    root, output = _bundle(tmp_path)
    (output / "model.joblib").unlink()

    with pytest.raises(ValueError, match="artifact missing"):
        verify(root, output)
