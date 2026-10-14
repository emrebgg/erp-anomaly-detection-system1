"""Synthetic serving-time checks for frozen ERPsim report semantics."""
import json

import pytest

from anomaly_recognition.integrity import bind_files, sha256, write_json
from erpsim_context.pipeline_v2 import finish
from erpsim_context.verification import verify


def _bundle(tmp_path, version="erpsim_account_v2", include_v2_fields=True):
    root = tmp_path / "project"
    output = root / "outputs" / "sample"
    output.mkdir(parents=True)
    (root / "rule.py").write_text("synthetic source rule\n", encoding="utf-8")
    (root / "source.csv").write_text("synthetic publisher fixture\n", encoding="utf-8")
    write_json(output / "plan.json", {"version": version})
    (output / "model.joblib").write_bytes(b"synthetic model bytes")
    (output / "development.parquet").write_bytes(b"synthetic development artifact")

    freeze = {
        "version": version,
        "selected_model": "doc_context_cb" if include_v2_fields else "catboost_sqrt",
        "thresholds": {"doc_context_cb": 0.5} if include_v2_fields else {"catboost_sqrt": 0.5},
        "code_sha256": bind_files(root, ["rule.py"]),
        "source_sha256": bind_files(root, ["source.csv"]),
        "model_sha256": bind_files(output, ["model.joblib"]),
        "development_sha256": bind_files(output, ["development.parquet"]),
    }
    report = {
        "version": version,
        "selected_model": freeze["selected_model"],
        "thresholds": freeze["thresholds"],
        "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None,
        "real_company_recall": None,
    }
    if include_v2_fields:
        freeze.update({
            "candidates": ["doc_context_cb", "row_context_cb_max"],
            "oof_selections": {"doc_context_cb": {"f1": 0.5}, "row_context_cb_max": {"f1": 0.4}},
            "learner_specs": {"doc_context_cb": ["document", False, "catboost_sqrt"],
                              "row_context_cb": ["row", False, "catboost_sqrt"]},
            "promotion_eligible": True,
            "row_schema": {"numeric": ["row_num"]},
            "document_schema": {"numeric": ["doc_num"]},
            "account_schema": {"row": {"numeric": ["acct_num"]}},
            "environment": {"python": "synthetic", "packages": {"pandas": "synthetic"}},
            "evaluation_status": "development_OOF_and_reused_run_stress_after_previous_test_seen",
            "primary_unit": "run-qualified document",
            "folds": 3,
            "model_selection": "fixed synthetic rule",
            "threshold_selection": "fixed synthetic rule",
            "feature_fit": "negative training documents only",
            "row_training": "publisher row labels",
            "pooling": "fixed maximum and top-two mean",
            "promotion_gate": "synthetic gate",
        })
        report.update({
            "candidates": freeze["candidates"],
            "oof_metrics": freeze["oof_selections"],
            "learner_specs": freeze["learner_specs"],
            "promotion_eligible": freeze["promotion_eligible"],
            "row_schema": freeze["row_schema"],
            "document_schema": freeze["document_schema"],
            "account_schema": freeze["account_schema"],
            "environment": freeze["environment"],
            "protocol": {key: freeze[key] for key in (
                "evaluation_status", "primary_unit", "folds", "model_selection", "threshold_selection",
                "feature_fit", "row_training", "pooling", "promotion_gate")},
        })
    write_json(output / "freeze.json", freeze)
    finish(root, output, report)
    return root, output, freeze


def _refresh_manifest(output, *, omit=None):
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if omit is not None:
        manifest["files"].pop(omit, None)
    else:
        for name in manifest["files"]:
            manifest["files"][name] = sha256(output / name)
    write_json(manifest_path, manifest)
    (output / "manifest.sha256").write_text(sha256(manifest_path) + "\n", encoding="ascii")


@pytest.mark.parametrize("version,include_v2_fields", [
    ("erpsim_context_v1_utf8", False), ("erpsim_account_v2", True),
])
def test_semantic_verifier_accepts_consistent_historical_and_v2_bundles(tmp_path, version, include_v2_fields):
    root, output, _freeze = _bundle(tmp_path, version, include_v2_fields)
    report = verify(root, output)
    assert report["version"] == version


@pytest.mark.parametrize("report_key,replacement", [
    ("candidates", ["forged_model"]),
    ("oof_metrics", {"doc_context_cb": {"f1": 0.99}}),
    ("learner_specs", {"doc_context_cb": ["row", True, "other"]}),
    ("promotion_eligible", False),
    ("row_schema", {"numeric": ["forged"]}),
    ("document_schema", {"numeric": ["forged"]}),
    ("account_schema", {"row": {"numeric": ["forged"]}}),
    ("environment", {"python": "changed"}),
])
def test_semantic_verifier_rejects_refreshed_manifest_with_report_freeze_drift(
        tmp_path, report_key, replacement):
    root, output, _freeze = _bundle(tmp_path)
    report_path = output / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report[report_key] = replacement
    write_json(report_path, report)
    _refresh_manifest(output)

    with pytest.raises(ValueError, match="report .* differs from frozen"):
        verify(root, output)


def test_semantic_verifier_rejects_protocol_drift_after_manifest_refresh(tmp_path):
    root, output, _freeze = _bundle(tmp_path)
    report_path = output / "report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["protocol"]["feature_fit"] = "all rows"
    write_json(report_path, report)
    _refresh_manifest(output)

    with pytest.raises(ValueError, match="protocol differs from frozen plan"):
        verify(root, output)


def test_semantic_verifier_rejects_removed_development_hash_registration(tmp_path):
    root, output, freeze = _bundle(tmp_path)
    name = next(iter(freeze["development_sha256"]))
    _refresh_manifest(output, omit=name)

    # The immutable verifier permits a rehashed manifest to omit this parquet;
    # the serving-time layer requires every frozen development artifact.
    with pytest.raises(ValueError, match="development artifacts are not fully registered"):
        verify(root, output)


def test_semantic_verifier_rejects_unfrozen_joblib_in_manifest(tmp_path):
    root, output, _freeze = _bundle(tmp_path)
    (output / "unfrozen.joblib").write_bytes(b"unfrozen model")
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"]["unfrozen.joblib"] = sha256(output / "unfrozen.joblib")
    write_json(manifest_path, manifest)
    (output / "manifest.sha256").write_text(sha256(manifest_path) + "\n", encoding="ascii")

    with pytest.raises(ValueError, match="frozen model registration differs"):
        verify(root, output)
