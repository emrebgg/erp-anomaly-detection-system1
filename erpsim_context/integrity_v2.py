"""Portable UTF-8 bundles; preserve the original Windows-locale experiment."""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from anomaly_recognition.integrity import bind_files, inside, json_bytes, sha256, write_json


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _verify(root, output, allow_legacy=False):
    manifest = read(output / "manifest.json")
    if sha256(output / "manifest.json") != (output / "manifest.sha256").read_text(encoding="ascii").strip():
        raise ValueError("ERPsim manifest hash differs")
    files = manifest.get("files", {})
    if manifest.get("schema_version") != 1 or not {"plan.json", "freeze.json", "report.json"}.issubset(files):
        raise ValueError("ERPsim manifest registration is incomplete")
    freeze = read(output / "freeze.json")
    if not freeze.get("model_sha256") or not set(freeze["model_sha256"]).issubset(files):
        raise ValueError("ERPsim frozen models are not fully registered")
    for section in ("code_sha256", "source_sha256"):
        if not freeze.get(section):
            raise ValueError("ERPsim freeze lacks input hashes")
        for name, expected in freeze[section].items():
            if sha256(inside(root, name)) != expected:
                raise ValueError("ERPsim input changed: " + name)
    for name, expected in files.items():
        path = inside(output, name)
        if not path.is_file() or sha256(path) != expected:
            raise ValueError("ERPsim artifact differs: " + name)
    for name, expected in freeze["model_sha256"].items():
        if sha256(inside(output, name)) != expected:
            raise ValueError("ERPsim model differs from freeze")
    report = read(output / "report.json")
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    identity_encoding = "utf-8"
    if allow_legacy and report.get("analysis_id") != identity:
        legacy = json.loads((output / "freeze.json").read_text(encoding="cp1252"))
        identity = hashlib.sha256(json_bytes(legacy)).hexdigest()
        identity_encoding = "legacy_windows_cp1252"
    if report.get("analysis_id") != identity or manifest.get("analysis_id") != identity:
        raise ValueError("ERPsim analysis identity differs")
    if report.get("version") != freeze.get("version"):
        raise ValueError("ERPsim experiment versions differ")
    if report.get("selected_model") != freeze.get("selected_model") or report.get("thresholds") != freeze.get("thresholds"):
        raise ValueError("ERPsim report differs from frozen model selection")
    if (report.get("evaluation_kind") != "external_publisher_labels_erpsim_simulation"
            or report.get("real_company_precision") is not None or report.get("real_company_recall") is not None):
        raise ValueError("ERPsim simulation label provenance differs")
    return report, identity_encoding


def verify(root, output):
    """Current bundles always use the canonical, explicit UTF-8 identity."""
    return _verify(Path(root).resolve(), Path(output).resolve())[0]


def repair(root, original, output):
    root, original, output = Path(root).resolve(), Path(original).resolve(), Path(output).resolve()
    if (output / "manifest.json").exists():
        return verify(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Preserve incomplete repair; use a new output path")
    report, encoding = _verify(root, original, allow_legacy=True)
    freeze, plan, manifest = [read(original / name) for name in ("freeze.json", "plan.json", "manifest.json")]
    provenance = {"kind": "metadata_encoding_repair_only", "parent_analysis_id": report["analysis_id"],
        "parent_identity_encoding": encoding,
        "model_selection_changed": False, "models_predictions_truth_changed": False,
        "evaluation_status": "Previously evaluated outcomes are reused byte for byte; this is not a new experiment."}
    code = {**freeze["code_sha256"], **bind_files(root, ["erpsim_context/integrity_v2.py"])}
    parents = [str((original / name).relative_to(root)).replace("\\", "/")
               for name in ("manifest.json", "manifest.sha256", "freeze.json", "plan.json", "report.json")]
    source = {**freeze["source_sha256"], **bind_files(root, parents)}
    version = "erpsim_context_v1_utf8"
    freeze = {**freeze, "version": version, "model_version": report["version"], "metadata_repair": provenance,
              "code_sha256": code, "source_sha256": source}
    plan = {**plan, "version": version, "metadata_repair": provenance, "code_sha256": code, "source_sha256": source}
    output.mkdir(parents=True)
    write_json(output / "plan.json", plan)
    evaluation_files = []
    for name in manifest["files"]:
        if name in {"freeze.json", "plan.json", "report.json"}:
            continue
        if name.startswith(("fraud_3_", "normal_1_")):
            evaluation_files.append(name)
        else:
            destination = inside(output, name)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(inside(original, name), destination)
    write_json(output / "freeze.json", freeze)
    for name in evaluation_files:
        destination = inside(output, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(inside(original, name), destination)
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    report = {**report, "version": version, "model_version": report["version"],
              "metadata_repair": provenance, "analysis_id": identity}
    write_json(output / "report.json", report)
    names = sorted([*manifest["files"]])
    write_json(output / "manifest.json", {"schema_version": 1, "analysis_id": identity,
        "files": bind_files(output, names)})
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "\n", encoding="ascii")
    return verify(root, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = repair(args.root, args.root / "outputs/erpsim_context_v1", args.root / "outputs/erpsim_context_v1_utf8")
    print(result["analysis_id"], flush=True)
