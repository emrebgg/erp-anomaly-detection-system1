"""Validate separately bound post-test diagnostics before displaying them."""
from __future__ import annotations

import json
from pathlib import Path
from anomaly_recognition.integrity import sha256
from .diagnostics import _hash_json, _input_hashes
from .integrity import verify


def read_diagnostics(root: Path, parent_output: Path, parent: dict) -> dict:
    current = verify(root, parent_output)
    if current["analysis_id"] != parent["analysis_id"]:
        raise ValueError("Diagnostics parent differs from the cached study")
    path = Path(root) / "outputs/sap_ides_labeled_v1_diagnostics/report.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    identity = report.get("analysis_id")
    if identity != _hash_json({k: v for k, v in report.items() if k != "analysis_id"}):
        raise ValueError("Diagnostics report identity differs")
    if report.get("parent_analysis_id") != parent["analysis_id"]:
        raise ValueError("Diagnostics report belongs to another study")
    if report.get("diagnostics_code_sha256") != sha256(Path(root) / "labeled_erp/diagnostics.py"):
        raise ValueError("Post-test diagnostics code changed")
    freeze = json.loads((parent_output / "freeze.json").read_text(encoding="utf-8"))
    if report.get("input_sha256") != _input_hashes(Path(root), Path(parent_output), freeze):
        raise ValueError("Post-test diagnostics inputs changed")
    for table in report["tables"]:
        original = next(t for t in parent["tables"] if t["table"] == table["table"])
        metrics = original["model_metrics"][original["selected_model"]]
        if (table["selected_model"] != original["selected_model"]
                or table["test_rows"] != metrics["records"]
                or table["false_positive_rows"] != metrics["fp"]
                or table["false_negative_rows"] != metrics["fn"]):
            raise ValueError("Diagnostics confusion counts differ from the parent study")
    return report
