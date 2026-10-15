"""Serving-time semantic checks layered over immutable ERPsim hash checks."""
from __future__ import annotations

from pathlib import Path

from .integrity_v2 import read, verify as verify_immutable


_PROTOCOL_KEYS = (
    "evaluation_status", "primary_unit", "folds", "model_selection", "threshold_selection",
    "feature_fit", "row_training", "pooling", "promotion_gate", "tabicl_context_limit",
    "fusion_calibration", "parent_replay",
)
_REPORT_FREEZE_FIELDS = {
    "candidates": "candidates",
    "oof_metrics": "oof_selections",
    "learner_specs": "learner_specs",
    "promotion_eligible": "promotion_eligible",
    "row_schema": "row_schema",
    "document_schema": "document_schema",
    "account_schema": "account_schema",
    "environment": "environment",
    "resume_metadata": "resume_metadata",
    "fusion_specs": "fusion_specs",
    "parent_analyses": "parent_analyses",
    "development_replay": "development_replay",
    "development_preflight": "development_preflight",
    "new_classifier_fits": "new_classifier_fits",
    "model_parameters": "model_parameters",
    "fitted_classifiers": "fitted_classifiers",
    "development": "development",
    "timing_seconds": "timing_seconds",
}


def verify(root: Path, output: Path) -> dict:
    """Verify bytes and ensure report claims remain tied to the immutable freeze.

    ``integrity_v2.verify`` remains the authority for file, source, code, model,
    and canonical UTF-8 identity hashes. This layer checks report metadata that
    is not itself included in that identity.
    """
    root, output = Path(root).resolve(), Path(output).resolve()
    report = verify_immutable(root, output)
    freeze = read(output / "freeze.json")
    manifest = read(output / "manifest.json")

    for report_key, freeze_key in _REPORT_FREEZE_FIELDS.items():
        if freeze_key in freeze and report.get(report_key) != freeze[freeze_key]:
            raise ValueError(f"ERPsim report {report_key} differs from frozen {freeze_key}")

    frozen_protocol = {key: freeze[key] for key in _PROTOCOL_KEYS if key in freeze}
    protocol = report.get("protocol")
    if frozen_protocol:
        if not isinstance(protocol, dict) or protocol != frozen_protocol:
            raise ValueError("ERPsim report protocol differs from frozen plan")
    elif protocol is not None:
        if not isinstance(protocol, dict) or any(freeze.get(key) != value for key, value in protocol.items()):
            raise ValueError("ERPsim report protocol differs from frozen plan")

    development_hashes = freeze.get("development_sha256")
    if development_hashes is not None:
        if not isinstance(development_hashes, dict) or not development_hashes:
            raise ValueError("ERPsim freeze development artifact hashes are invalid")
        registered = manifest.get("files", {})
        if any(registered.get(name) != digest for name, digest in development_hashes.items()):
            raise ValueError("ERPsim development artifacts are not fully registered in the manifest")

    model_hashes = freeze.get("model_sha256", {})
    registered_models = {name for name in manifest.get("files", {}) if Path(name).suffix == ".joblib"}
    if set(model_hashes) != registered_models:
        raise ValueError("ERPsim frozen model registration differs from the manifest")

    return report
