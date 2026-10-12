"""Immutable, source/code-bound bundles for controlled recognition experiments."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def json_bytes(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def write_json(path: Path, value) -> None:
    Path(path).write_bytes(json_bytes(value))


def inside(root: Path, relative: str) -> Path:
    path = (Path(root).resolve() / relative).resolve()
    try:
        path.relative_to(Path(root).resolve())
    except ValueError as exc:
        raise ValueError("Recognition manifest path escapes its trusted directory") from exc
    return path


def bind_files(root: Path, names: list[str]) -> dict[str, str]:
    return {name: sha256(inside(root, name)) for name in names}


def verify_bundle(root: Path, output: Path) -> dict:
    root, output = Path(root).resolve(), Path(output).resolve()
    manifest_path = output / "manifest.json"
    digest_path = output / "manifest.sha256"
    if digest_path.read_text(encoding="utf-8").strip() != sha256(manifest_path):
        raise ValueError("Recognition manifest hash differs")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or not manifest.get("files"):
        raise ValueError("Unsupported or incomplete recognition bundle")
    for name, expected in manifest["files"].items():
        if sha256(inside(output, name)) != expected:
            raise ValueError(f"Recognition output changed: {name}")
    freeze_path = output / "freeze.json"
    if manifest.get("freeze_sha256") != sha256(freeze_path):
        raise ValueError("Recognition freeze differs")
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
    for section in ("code_sha256", "source_sha256"):
        if not freeze.get(section):
            raise ValueError(f"Recognition freeze lacks {section}")
        for name, expected in freeze[section].items():
            if sha256(inside(root, name)) != expected:
                raise ValueError(f"Recognition {section} changed: {name}")
    analysis_id = hashlib.sha256(json_bytes(freeze)).hexdigest()
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    if report.get("analysis_id") != analysis_id or manifest.get("analysis_id") != analysis_id:
        raise ValueError("Recognition experiment identities differ")
    if report.get("version") != freeze.get("version"):
        raise ValueError("Recognition experiment versions differ")
    if report.get("real_precision") is not None or report.get("real_recall") is not None:
        raise ValueError("Controlled recognition bundle claims unsupported real accuracy")
    if report.get("evaluation_kind") != "controlled_record_interventions":
        raise ValueError("Recognition evaluation provenance is missing")
    return report


def begin_bundle(root: Path, output: Path, plan: dict) -> dict | None:
    """Freeze before creating outcomes; existing complete bundles are read only."""
    output = Path(output)
    if (output / "manifest.json").exists():
        report = verify_bundle(root, output)
        if json.loads((output / "freeze.json").read_text(encoding="utf-8")) != plan:
            raise ValueError("Existing recognition plan differs; use a new version/output")
        return report
    if output.exists() and any(output.iterdir()):
        raise ValueError("Incomplete recognition bundle; preserve it and use a new version/output")
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "freeze.json", plan)
    return None


def finish_bundle(root: Path, output: Path, report: dict, files: list[str]) -> dict:
    freeze = json.loads((output / "freeze.json").read_text(encoding="utf-8"))
    # Refuse publication if source/rules changed while outcomes were generated.
    for section in ("code_sha256", "source_sha256"):
        for name, expected in freeze[section].items():
            if sha256(inside(root, name)) != expected:
                raise ValueError(f"Recognition input changed during experiment: {name}")
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    report = {**report, "analysis_id": identity}
    write_json(output / "report.json", report)
    manifest = {
        "schema_version": 1, "analysis_id": identity,
        "freeze_sha256": sha256(output / "freeze.json"),
        "files": bind_files(output, sorted(set([*files, "freeze.json", "report.json"]))),
    }
    write_json(output / "manifest.json", manifest)
    (output / "manifest.sha256").write_text(sha256(output / "manifest.json") + "\n", encoding="utf-8")
    return verify_bundle(root, output)


def classification_metrics(rows: list[dict]) -> dict:
    """Metrics on predefined controlled labels; source records are not fraud labels."""
    def counts(part):
        tp = sum(bool(row["expected_positive"]) and bool(row["predicted_positive"]) for row in part)
        fp = sum(not row["expected_positive"] and bool(row["predicted_positive"]) for row in part)
        fn = sum(bool(row["expected_positive"]) and not row["predicted_positive"] for row in part)
        tn = sum(not row["expected_positive"] and not row["predicted_positive"] for row in part)
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
        specificity = tn / (tn + fp) if tn + fp else None
        return dict(records=len(part), tp=tp, fp=fp, fn=fn, tn=tn, precision=precision,
                    recall=recall, f1=f1, specificity=specificity)
    result = counts(rows)
    result["by_type"] = {kind: counts([row for row in rows if row["scenario"] == kind])
                         for kind in sorted({row["scenario"] for row in rows})}
    result["label_scope"] = "Predefined source-constraint/process interventions only; not real fraud labels"
    return result
