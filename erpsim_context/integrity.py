"""Immutable publisher-labelled ERPsim bundles, including optional model weights."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from anomaly_recognition.integrity import sha256, bind_files, inside, json_bytes, write_json


def verify(root: Path, output: Path) -> dict:
    output = Path(output)
    manifest_path = output / "manifest.json"
    if sha256(manifest_path) != (output / "manifest.sha256").read_text().strip():
        raise ValueError("ERPsim manifest differs")
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("files"), dict):
        raise ValueError("ERPsim manifest is incomplete or unsupported")
    manifest_files = manifest["files"]
    if not {"plan.json", "freeze.json", "report.json"}.issubset(manifest_files):
        raise ValueError("ERPsim manifest omits required artifacts")
    freeze = json.loads((output / "freeze.json").read_text())
    model_hashes = freeze.get("model_sha256")
    if not isinstance(model_hashes, dict) or not model_hashes:
        raise ValueError("ERPsim freeze lacks model hashes")
    if not set(model_hashes).issubset(manifest_files):
        raise ValueError("ERPsim manifest omits a frozen model")
    for section in ("code_sha256", "source_sha256"):
        if not freeze.get(section):
            raise ValueError("ERPsim freeze lacks bound inputs")
        for name, expected in freeze[section].items():
            if sha256(inside(root, name)) != expected:
                raise ValueError("ERPsim input changed: " + name)
    for name, expected in manifest_files.items():
        path = inside(output, name)
        if not path.is_file():
            raise ValueError("ERPsim artifact missing: " + name)
        if sha256(path) != expected:
            raise ValueError("ERPsim artifact changed: " + name)
    for name, expected in model_hashes.items():
        if sha256(inside(output, name)) != expected:
            raise ValueError("ERPsim model changed after freeze")
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    report = json.loads((output / "report.json").read_text())
    if identity != report["analysis_id"] or identity != manifest["analysis_id"]:
        raise ValueError("ERPsim analysis identity differs")
    if report.get("version") != freeze.get("version"):
        raise ValueError("ERPsim experiment versions differ")
    if (report.get("evaluation_kind") != "external_publisher_labels_erpsim_simulation"
            or report.get("real_company_precision") is not None or report.get("real_company_recall") is not None):
        raise ValueError("ERPsim simulation label provenance differs")
    return report


def finish(root, output, report, files):
    if (output / "manifest.json").exists():
        raise ValueError("Completed ERPsim study is immutable")
    freeze = json.loads((output / "freeze.json").read_text())
    for section in ("code_sha256", "source_sha256"):
        if bind_files(root, list(freeze[section])) != freeze[section]:
            raise ValueError("ERPsim inputs changed during experiment")
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    write_json(output / "report.json", {**report, "analysis_id": identity})
    write_json(output / "manifest.json", {"schema_version": 1, "analysis_id": identity,
        "files": bind_files(output, sorted(set([*files, "plan.json", "freeze.json", "report.json"])))})
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "\n")
    return verify(root, output)
