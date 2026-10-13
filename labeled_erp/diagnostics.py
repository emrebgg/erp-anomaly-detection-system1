"""Read-only error and feature-conflict diagnostics for a frozen labelled test.

This module is intentionally outside the experiment's frozen training code. It
consumes only saved TEST predictions/truth plus the pinned source and label-free
feature builder; it never selects a model or changes a threshold.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from anomaly_recognition.integrity import sha256
from .features import feature_frame
from .ingest import load_table
from .integrity import verify


TABLES = ("accounting", "changes")
SAFE_CATEGORIES = {
    "accounting": ("TCODE", "BLART", "KOART", "BSCHL", "SHKZG", "KTOSL", "WAERS"),
    "changes": ("TCODE", "OBJECTCLAS", "CHANGE_IND", "TABNAME", "FNAME", "CHNGIND", "TEXT_CASE"),
}


def _hash_json(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _value(value: Any) -> Any:
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        numeric = float(value)
        if not np.isfinite(numeric):
            return None
        return 0.0 if numeric == 0.0 else numeric
    return str(value)


def _feature_key(row: pd.Series, columns: list[str]) -> bytes:
    return json.dumps([_value(row[column]) for column in columns], ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _safe_category_summary(group: pd.DataFrame, table: str, columns: list[str]) -> dict[str, str | None]:
    summary: dict[str, str | None] = {}
    for column in SAFE_CATEGORIES[table]:
        if column not in columns:
            continue
        values = [_value(value) for value in group[column].tolist()]
        unique = {json.dumps(value, ensure_ascii=False, sort_keys=True) for value in values}
        # A feature-equivalence class must have one value per category. Keep this
        # guard explicit so a future key change cannot publish a misleading summary.
        summary[column] = values[0] if len(unique) == 1 and values else None
    return summary


def _error_breakdown(frame: pd.DataFrame, field: str | None) -> dict[str, Any]:
    if field is None or field not in frame.columns:
        return {"available": False, "groups": []}
    work = frame.loc[frame.is_error].copy()
    if work.empty:
        return {"available": True, "groups": []}
    work["_group_value"] = work[field].map(lambda value: "(empty)" if value is None or str(value).strip() == "" else str(value))
    groups = []
    for value, group in work.groupby("_group_value", sort=True, dropna=False):
        fp = int((group.outcome == "fp").sum())
        fn = int((group.outcome == "fn").sum())
        groups.append({"value": str(value), "error_rows": len(group), "false_positives": fp, "false_negatives": fn})
    groups.sort(key=lambda item: (-item["error_rows"], item["value"]))
    return {"available": True, "groups": groups}


def summarize_table(
    table: str,
    predictions: pd.DataFrame,
    truth: pd.DataFrame,
    features: pd.DataFrame,
    raw: pd.DataFrame,
    selected_model: str,
    top_groups: int = 20,
) -> dict[str, Any]:
    """Summarize only saved TEST predictions/truth and their feature vectors."""
    if table not in TABLES:
        raise ValueError(f"Unsupported labelled table: {table!r}")
    if top_groups < 0:
        raise ValueError("top_groups cannot be negative")
    for label, frame in (("predictions", predictions), ("truth", truth)):
        if "row_id" not in frame or frame.row_id.duplicated().any():
            raise ValueError(f"{label} rows need unique row_id values")
    if "label" not in truth or "template_id" not in truth:
        raise ValueError("truth needs label and template_id columns")
    if selected_model + "_predicted" not in predictions:
        raise ValueError(f"Predictions lack selected-model decision: {selected_model}")
    if features.index.duplicated().any() or raw.index.duplicated().any():
        raise ValueError("Feature/source rows need unique row IDs")

    truth_ids, prediction_ids = set(truth.row_id.astype(str)), set(predictions.row_id.astype(str))
    if truth_ids != prediction_ids:
        raise ValueError("Saved prediction and truth row IDs differ")
    ordered = truth.row_id.astype(str).tolist()
    if not set(ordered).issubset(set(map(str, features.index))) or not set(ordered).issubset(set(map(str, raw.index))):
        raise ValueError("TEST row IDs are missing from features or source records")

    pred = predictions.copy()
    y = truth.copy()
    pred["row_id"] = pred.row_id.astype(str)
    y["row_id"] = y.row_id.astype(str)
    pred = pred.set_index("row_id", drop=False).loc[ordered]
    y = y.set_index("row_id", drop=False).loc[ordered]
    feat = features.copy()
    feat.index = feat.index.map(str)
    feat = feat.loc[ordered]
    src = raw.copy()
    src.index = src.index.map(str)
    src = src.loc[ordered]

    labels = y.label.astype(bool).to_numpy()
    predicted = pred[selected_model + "_predicted"].astype(bool).to_numpy()
    outcomes = np.where(labels, np.where(predicted, "tp", "fn"), np.where(predicted, "fp", "tn"))
    joined = pd.DataFrame({"row_id": ordered, "template_id": y.template_id.astype(int).to_numpy(),
                           "label": labels, "predicted": predicted, "outcome": outcomes})
    for field in ("TCODE", "FNAME"):
        if field in src.columns:
            joined[field] = src[field].to_numpy()
    joined["is_error"] = joined.outcome.isin(("fp", "fn"))

    templates = []
    for template_id, group in joined.groupby("template_id", sort=True):
        templates.append({"template_id": int(template_id), "test_rows": len(group),
                          "positives": int(group.label.sum()), "false_positives": int((group.outcome == "fp").sum()),
                          "false_negatives": int((group.outcome == "fn").sum())})

    columns = list(features.columns)
    buckets: dict[bytes, list[int]] = {}
    for position, (_, row) in enumerate(feat.iterrows()):
        buckets.setdefault(_feature_key(row, columns), []).append(position)
    conflicts = []
    conflicting_rows = positive_rows = negative_rows = 0
    for key, positions in buckets.items():
        group_labels = labels[positions]
        positives, negatives = int(group_labels.sum()), int((~group_labels).sum())
        if not positives or not negatives:
            continue
        conflicting_rows += len(positions)
        positive_rows += positives
        negative_rows += negatives
        feature_group_id = hashlib.sha256(key).hexdigest()
        conflicts.append({"feature_group_id": feature_group_id, "rows": len(positions), "positive_rows": positives,
                          "negative_rows": negatives,
                          "category_summary": _safe_category_summary(feat.iloc[positions], table, columns)})
    conflicts.sort(key=lambda item: (-item["rows"], -item["positive_rows"], item["feature_group_id"]))

    return {
        "table": table,
        "selected_model": selected_model,
        "feature_equivalence": {
            "definition": "Exact equality over the label-free feature_frame columns before estimator transforms; confined to TEST rows.",
            "feature_count": len(columns),
            "classes_with_both_labels": len(conflicts),
            "rows_in_conflicting_classes": conflicting_rows,
            "positive_rows_in_conflicts": positive_rows,
            "negative_rows_in_conflicts": negative_rows,
            "top_conflicting_groups": conflicts[:top_groups],
        },
        "test_rows": len(joined),
        "test_positives": int(labels.sum()),
        "false_positive_rows": int((joined.outcome == "fp").sum()),
        "false_negative_rows": int((joined.outcome == "fn").sum()),
        "errors_by_template": templates,
        "errors_by_tcode": _error_breakdown(joined, "TCODE" if "TCODE" in joined else None),
        "errors_by_fname": _error_breakdown(joined, "FNAME" if "FNAME" in joined else None),
    }


def _input_hashes(root: Path, study_output: Path, freeze: dict[str, Any]) -> dict[str, Any]:
    table_files = {table: {
        "predictions": sha256(study_output / f"{table}_predictions.parquet"),
        "truth": sha256(study_output / f"{table}_truth.parquet"),
    } for table in TABLES}
    models = {name: sha256(study_output / name) for name in sorted(freeze["model_sha256"])}
    sources = {name: sha256(root / name) for name in sorted(freeze["source_sha256"])}
    if sources != freeze["source_sha256"]:
        raise ValueError("Pinned source hashes differ from the completed parent study")
    return {
        "parent_report_sha256": sha256(study_output / "report.json"),
        "parent_freeze_sha256": sha256(study_output / "freeze.json"),
        "parent_manifest_sha256": sha256(study_output / "manifest.json"),
        "model_sha256": models,
        "test_sha256": table_files,
        "source_sha256": sources,
        "feature_builder_sha256": sha256(root / "labeled_erp" / "features.py"),
        "ingest_sha256": sha256(root / "labeled_erp" / "ingest.py"),
    }


def run(root: Path, study_output: Path | None = None, output: Path | None = None, top_groups: int = 20) -> dict[str, Any]:
    root = Path(root).resolve()
    study_output = Path(study_output or root / "outputs/sap_ides_labeled_v1").resolve()
    output = Path(output or root / "outputs/sap_ides_labeled_v1_diagnostics").resolve()
    if (output / "report.json").exists():
        raise ValueError("Completed diagnostics are immutable; choose a new output directory")

    parent = verify(root, study_output)
    freeze = json.loads((study_output / "freeze.json").read_text(encoding="utf-8"))
    inputs = _input_hashes(root, study_output, freeze)
    diagnostics = []
    for table in TABLES:
        source = load_table(root, table)
        scope = source[source._template_id.le(22)].copy()
        features = feature_frame(scope, table)
        features.index = scope._row_id.astype(str).to_numpy()
        raw = scope.set_index(scope._row_id.astype(str), drop=False)
        predictions = pd.read_parquet(study_output / f"{table}_predictions.parquet")
        truth = pd.read_parquet(study_output / f"{table}_truth.parquet")
        table_report = next(item for item in parent["tables"] if item["table"] == table)
        diagnostics.append(summarize_table(table, predictions, truth, features, raw,
                                           table_report["selected_model"], top_groups))

    code_hash = sha256(Path(__file__))
    report: dict[str, Any] = {
        "schema_version": 1,
        "parent_analysis_id": parent["analysis_id"],
        "diagnostics_code_sha256": code_hash,
        "input_sha256": inputs,
        "scope_note": "Post-test diagnostics only: labels are joined after the parent study's frozen TEST predictions. No model or threshold selection is performed here.",
        "interpretation_limit": "Conflicting exact feature vectors demonstrate identical model inputs with opposite publisher labels in TEST. Counts do not define an achievable recall bound.",
        "tables": diagnostics,
    }
    report["analysis_id"] = _hash_json(report)
    output.mkdir(parents=True, exist_ok=False)
    target = output / "report.json"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temporary, target)
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--study-output", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--top-groups", type=int, default=20)
    args = parser.parse_args()
    result = run(args.root, args.study_output, args.output, args.top_groups)
    print(result["analysis_id"])
