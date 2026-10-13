"""UTF-8 identity repair must preserve the original fitted experiment bytes."""
import hashlib
import json
from pathlib import Path

import pytest

from anomaly_recognition.integrity import bind_files, json_bytes, sha256, write_json
from erpsim_context.integrity_v2 import _verify, repair, verify


def _legacy_bundle(tmp_path):
    root = tmp_path / "root"
    output = root / "outputs" / "legacy"
    output.mkdir(parents=True)
    repair_module = root / "erpsim_context" / "integrity_v2.py"
    repair_module.parent.mkdir(parents=True)
    repair_module.write_bytes((Path(__file__).resolve().parents[1]
                               / "erpsim_context" / "integrity_v2.py").read_bytes())
    (root / "rules.py").write_text("version = 1\n", encoding="utf-8")
    (root / "simulation.csv").write_text("run,row\nfraud_3,1\n", encoding="utf-8")

    payloads = {
        "final_catboost_sqrt.joblib": b"fixture fitted model bytes",
        "development_truth.parquet": b"fixture development truth bytes",
        "fraud_3_truth.parquet": b"fixture fraud_3 truth bytes",
        "fraud_3_predictions.parquet": b"fixture fraud_3 prediction bytes",
        "fraud_3_features.parquet": b"fixture fraud_3 feature bytes",
        "normal_1_truth.parquet": b"fixture normal_1 truth bytes",
        "normal_1_predictions.parquet": b"fixture normal_1 prediction bytes",
    }
    for name, content in payloads.items():
        (output / name).write_bytes(content)
    plan = {"version": "erpsim_context_v1", "learner_note": "öğrenilmiş referans"}
    write_json(output / "plan.json", plan)
    freeze = {
        **plan,
        "selected_model": "catboost_sqrt",
        "thresholds": {"catboost_sqrt": 0.5},
        "model_sha256": bind_files(output, ["final_catboost_sqrt.joblib"]),
        "code_sha256": bind_files(root, ["rules.py"]),
        "source_sha256": bind_files(root, ["simulation.csv"]),
    }
    write_json(output / "freeze.json", freeze)

    # Legacy Windows identity hashing used the default CP1252 text decoder even
    # though json_bytes wrote UTF-8. Keep the fixture's Turkish characters real.
    legacy_freeze = json.loads((output / "freeze.json").read_text(encoding="cp1252"))
    legacy_identity = hashlib.sha256(json_bytes(legacy_freeze)).hexdigest()
    report = {
        "analysis_id": legacy_identity,
        "version": "erpsim_context_v1",
        "selected_model": "catboost_sqrt",
        "thresholds": {"catboost_sqrt": 0.5},
        "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None,
        "real_company_recall": None,
    }
    write_json(output / "report.json", report)
    names = ["plan.json", "freeze.json", "report.json", *payloads]
    manifest = {"schema_version": 1, "analysis_id": legacy_identity,
                "files": bind_files(output, names)}
    write_json(output / "manifest.json", manifest)
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "\n", encoding="ascii")
    return root, output, payloads, legacy_identity


def test_legacy_cp1252_identity_repairs_to_canonical_utf8_without_changing_payloads(tmp_path):
    root, original, payloads, legacy_identity = _legacy_bundle(tmp_path)
    destination = root / "outputs" / "utf8"

    legacy_report, encoding = _verify(root, original, allow_legacy=True)
    repaired_report = repair(root, original, destination)
    canonical_report = verify(root, destination)

    assert encoding == "legacy_windows_cp1252"
    assert legacy_report["analysis_id"] == legacy_identity
    assert legacy_identity != canonical_report["analysis_id"]
    assert repaired_report["analysis_id"] == canonical_report["analysis_id"]
    repaired_freeze = json.loads((destination / "freeze.json").read_text(encoding="utf-8"))
    assert repaired_freeze["learner_note"] == "öğrenilmiş referans"
    assert repaired_report["metadata_repair"]["parent_identity_encoding"] == "legacy_windows_cp1252"
    assert repaired_report["metadata_repair"]["model_selection_changed"] is False
    assert repaired_report["metadata_repair"]["models_predictions_truth_changed"] is False
    assert hashlib.sha256(json_bytes(repaired_freeze)).hexdigest() == canonical_report["analysis_id"]

    unchanged = ["final_catboost_sqrt.joblib", "development_truth.parquet", "fraud_3_truth.parquet",
                 "fraud_3_predictions.parquet", "normal_1_truth.parquet", "normal_1_predictions.parquet"]
    for name in unchanged:
        assert (destination / name).read_bytes() == (original / name).read_bytes() == payloads[name]


def test_canonical_repair_fails_if_parent_bundle_is_tampered(tmp_path):
    root, original, _, _ = _legacy_bundle(tmp_path)
    destination = root / "outputs" / "utf8"
    repair(root, original, destination)
    parent_report = original / "report.json"
    parent_report.write_bytes(parent_report.read_bytes() + b" ")

    with pytest.raises(ValueError, match="input changed"):
        verify(root, destination)
