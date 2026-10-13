"""Source/code/model-bound labelled studies; completed experiments are immutable."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from anomaly_recognition.integrity import sha256, json_bytes, bind_files, inside, write_json


def verify(root: Path, output: Path) -> dict:
    root, output = Path(root).resolve(), Path(output).resolve()
    manifest_path = output / "manifest.json"
    if sha256(manifest_path) != (output / "manifest.sha256").read_text().strip():
        raise ValueError("Labelled study manifest differs")
    manifest = json.loads(manifest_path.read_text())
    freeze = json.loads((output / "freeze.json").read_text())
    for section in ("code_sha256", "source_sha256"):
        if not freeze.get(section):
            raise ValueError("Study freeze lacks input hashes")
        for name, expected in freeze[section].items():
            if sha256(inside(root, name)) != expected:
                raise ValueError("Labelled study input changed: " + name)
    for name, expected in manifest["files"].items():
        if sha256(inside(output, name)) != expected:
            raise ValueError("Labelled study artifact changed: " + name)
    for name, expected in freeze["model_sha256"].items():
        if sha256(inside(output, name)) != expected:
            raise ValueError("Labelled model differs from pre-test freeze")
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    if report["analysis_id"] != identity or manifest["analysis_id"] != identity:
        raise ValueError("Labelled study identity differs")
    if (report["evaluation_kind"] != "external_publisher_labels_synthetic_sap"
            or report.get("real_company_precision") is not None or report.get("real_company_recall") is not None):
        raise ValueError("Labelled simulation provenance differs")
    return report


def finish(root: Path, output: Path, report: dict, files: list[str]) -> dict:
    if (output / "manifest.json").exists():
        raise ValueError("Completed labelled study is immutable; use a new output/version")
    freeze = json.loads((output / "freeze.json").read_text())
    for section in ("code_sha256", "source_sha256"):
        if bind_files(root, list(freeze[section])) != freeze[section]:
            raise ValueError("Study inputs changed during experiment")
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    write_json(output / "report.json", {**report, "analysis_id": identity})
    manifest = {"schema_version": 1, "analysis_id": identity,
                "files": bind_files(output, [*files, "plan.json", "freeze.json", "report.json"])}
    write_json(output / "manifest.json", manifest)
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "\n")
    return verify(root, output)
