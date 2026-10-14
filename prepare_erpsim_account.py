"""Prepare ERPsim inputs for a clean account-v2 run without retraining v1."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from erp_benchmark.ingest import obtain


REGISTRY = Path("docs/benchmarks/erpsim_account_v2/parents/parents.json")
PARENT_FILES = {
    "outputs/erpsim_advanced/benchmark.json": "advanced_benchmark.json",
    "outputs/erpsim_context_v1_utf8/report.json": "context_report.json",
    "outputs/erpsim_context_v1_utf8/manifest.json": "context_manifest.json",
}
MARKER = Path("outputs/erpsim_parent_metadata.json")


def _sha256(path: Path) -> str:
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _load_registry(root: Path, registry_path: Path | None = None) -> list[dict[str, str]]:
    path = registry_path or root / REGISTRY
    try:
        registry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read parent metadata registry: {path}") from exc
    if not isinstance(registry, dict) or registry.get("schema_version") != 1:
        raise ValueError("Unsupported parent metadata registry")
    records = registry.get("files")
    if not isinstance(records, list) or len(records) != len(PARENT_FILES):
        raise ValueError("Parent metadata registry must list exactly three files")
    seen_targets, seen_sources = set(), set()
    normalized = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Invalid parent metadata registry record")
        target, source, digest = record.get("target"), record.get("file"), record.get("sha256")
        if not isinstance(target, str) or not isinstance(source, str) or not isinstance(digest, str):
            raise ValueError("Parent metadata record requires target, file, and sha256")
        if PARENT_FILES.get(target) != source:
            raise ValueError("Parent metadata registry contains a non-whitelisted path")
        if target in seen_targets or source in seen_sources:
            raise ValueError("Parent metadata registry contains duplicate paths")
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise ValueError("Parent metadata registry contains an invalid SHA256")
        seen_targets.add(target)
        seen_sources.add(source)
        normalized.append({"target": target, "file": source, "sha256": digest})
    if seen_targets != set(PARENT_FILES):
        raise ValueError("Parent metadata registry is incomplete")
    return normalized


def prepare(root: Path, registry_path: Path | None = None) -> dict:
    """Obtain the publisher data and provision only the three pinned parent files.

    Every registry source and every existing destination is checked before any
    destination is copied. Existing matching targets are kept as-is.
    """
    root = Path(root).resolve()
    records = _load_registry(root, registry_path)
    source_root = (Path(registry_path).resolve().parent if registry_path else root / REGISTRY.parent).resolve()

    # Validate the whole parent bundle before obtaining data or copying one file.
    sources = {}
    for record in records:
        source = source_root / record["file"]
        if not source.is_file() or _sha256(source) != record["sha256"]:
            raise ValueError("Parent metadata source is missing or differs: " + record["file"])
        sources[record["target"]] = source
        target = root / record["target"]
        if target.exists() and (not target.is_file() or _sha256(target) != record["sha256"]):
            raise ValueError("Existing parent metadata target differs; refusing to overwrite: " + record["target"])

    marker_path = root / MARKER
    previous_marker = None
    if marker_path.exists():
        try:
            previous_marker = json.loads(marker_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Existing parent metadata marker is invalid") from exc
        if (not isinstance(previous_marker, dict) or previous_marker.get("schema_version") != 1
                or not isinstance(previous_marker.get("copied_targets"), list)):
            raise ValueError("Existing parent metadata marker is invalid")

    obtain(root)

    copied = []
    for record in records:
        target = root / record["target"]
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(sources[record["target"]], target)
        copied.append(record["target"])

    if copied:
        marker = {"schema_version": 1,
                  "status": "metadata_only_prior_comparisons; prior model bundles are not provisioned",
                  "copied_targets": copied}
        if previous_marker is not None:
            marker["copied_targets"] = list(dict.fromkeys([*previous_marker["copied_targets"], *copied]))
        marker_path.parent.mkdir(parents=True, exist_ok=True)
        marker_path.write_text(json.dumps(marker, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"raw": str(root / "data" / "erpsim" / "raw"), "copied_targets": copied}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    result = prepare(args.root)
    print("ERPsim source ready.")
    print("Prior comparisons are metadata only when model bundles are absent.")
    print("Run: python -m erpsim_context.pipeline_v2")
    if result["copied_targets"]:
        print("Provisioned parent metadata: " + ", ".join(result["copied_targets"]))


if __name__ == "__main__":
    main()
