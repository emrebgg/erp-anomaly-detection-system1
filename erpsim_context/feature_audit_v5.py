"""DEV-only diagnostic for exact V5 document-input collisions.

This audit normalizes frozen V3 development inputs with the V5 learner's
schema preparation, then measures how many publisher labels differ inside
identical normalized-input groups. It never fits a model or reads stress data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from anomaly_recognition.integrity import sha256, write_json
from .integrity_v2 import read
from .models_v5 import CANDIDATES, DocumentLearner


PARENT = Path("outputs/erpsim_source_v3_complete")
FEATURE_FILE = "development_document_context_features.parquet"
TRUTH_FILE = "development_truth.parquet"
AUDIT_VERSION = "erpsim_feature_audit_v5"
FORBIDDEN_FEATURE_NAMES = {
    "document_id", "record_id", "is_fraud", "label", "positive_scenarios",
    "score", "flag", "outcome", "prediction", "target", "fraud_label",
}


def _is_forbidden_feature(name: str) -> bool:
    normalized = name.strip().lower()
    return (normalized in FORBIDDEN_FEATURE_NAMES
            or normalized.endswith(("_score", "_flag", "_label", "_prediction")))


def _canonical_rows(prepared: pd.DataFrame, categorical: set[str]) -> list[bytes]:
    columns = list(prepared.columns)
    result = []
    for row in prepared.itertuples(index=False, name=None):
        values = []
        for column, value in zip(columns, row, strict=True):
            if column in categorical:
                values.append(["category", str(value)])
            else:
                number = float(value)
                if np.isnan(number):
                    values.append(["number", "NaN"])
                else:
                    # IEEE signed zero has the same numeric value to these learners.
                    values.append(["number", "0x0.0p+0" if number == 0 else number.hex()])
        result.append(json.dumps([columns, values], ensure_ascii=False,
                                 separators=(",", ":"), allow_nan=False).encode("utf-8"))
    return result


def _normalize(features: pd.DataFrame, categorical: list[str]) -> tuple[DocumentLearner, pd.DataFrame]:
    if not isinstance(features, pd.DataFrame):
        raise TypeError("features must be a pandas DataFrame")
    if any(not isinstance(column, str) for column in features.columns):
        raise TypeError("feature names must be strings")
    forbidden = [column for column in features.columns if _is_forbidden_feature(column)]
    if forbidden:
        raise ValueError(f"Targets, identifiers, scores, and predictions cannot be features: {forbidden}")
    if isinstance(categorical, (str, bytes)) or any(not isinstance(column, str) for column in categorical):
        raise TypeError("categorical schema must be a sequence of feature names")
    learner = DocumentLearner(CANDIDATES[0], categorical)
    learner._check_schema(features, fitting=True)
    return learner, learner._prepare(features)


def normalized_input_fingerprints(features: pd.DataFrame, categorical: list[str]) -> list[str]:
    """Hash each normalized feature row; document index and target are excluded."""
    # Reuse precisely the V5 input checks and transformations, without fit() or labels.
    learner, prepared = _normalize(features, categorical)
    return [hashlib.sha256(row).hexdigest() for row in _canonical_rows(prepared, set(learner.categorical))]


def theoretical_group_oracle(groups: list[dict], positive_documents: int) -> dict:
    """Best in-sample F1 when every identical-input group gets one decision."""
    if positive_documents < 0:
        raise ValueError("positive_documents must be nonnegative")
    ordered = sorted(groups, key=lambda group: (
        group["positive"] / group["size"], group["positive"], group["negative"], group["fingerprint"]
    ), reverse=True)
    tp = fp = predicted_groups = 0
    best = {"f1": 0.0, "tp": 0, "fp": 0, "fn": positive_documents, "predicted_groups": 0}

    def consider(current_tp: int, current_fp: int, selected_groups: int) -> None:
        nonlocal best
        fn = positive_documents - current_tp
        denominator = 2 * current_tp + current_fp + fn
        f1 = (2 * current_tp / denominator) if denominator else 0.0
        if f1 > best["f1"]:
            best = {"f1": f1, "tp": current_tp, "fp": current_fp,
                    "fn": fn, "predicted_groups": selected_groups}

    consider(tp, fp, predicted_groups)
    for group in ordered:
        tp += int(group["positive"])
        fp += int(group["negative"])
        predicted_groups += 1
        consider(tp, fp, predicted_groups)
    return best


def audit_frames(features: pd.DataFrame, truth: pd.DataFrame, categorical: list[str]) -> dict:
    """Summarize collisions using all DEV documents and their aligned labels."""
    if not isinstance(truth, pd.DataFrame) or "is_fraud" not in truth.columns:
        raise ValueError("truth must contain an is_fraud column")
    if not features.index.equals(truth.index):
        raise ValueError("feature and truth document indexes must align exactly")
    labels = truth["is_fraud"]
    if labels.isna().any() or not labels.isin([True, False, 0, 1]).all():
        raise ValueError("is_fraud must contain only nonmissing binary labels")
    positive = labels.astype(bool).to_numpy()
    learner, prepared = _normalize(features, categorical)
    canonical_rows = _canonical_rows(prepared, set(learner.categorical))
    fingerprints = [hashlib.sha256(row).hexdigest() for row in canonical_rows]
    groups_by_hash: dict[str, dict] = {}
    canonical_by_hash: dict[str, bytes] = {}
    # No IDs or raw feature values leave this function or appear in output.
    for fingerprint, canonical, is_positive in zip(fingerprints, canonical_rows, positive, strict=True):
        prior = canonical_by_hash.setdefault(fingerprint, canonical)
        if prior != canonical:
            raise RuntimeError("SHA-256 collision between different normalized feature rows")
        group = groups_by_hash.setdefault(fingerprint, {
            "fingerprint": fingerprint, "size": 0, "positive": 0, "negative": 0,
        })
        group["size"] += 1
        group["positive"] += int(is_positive)
        group["negative"] += int(not is_positive)

    groups = list(groups_by_hash.values())
    mixed = [group for group in groups if group["positive"] and group["negative"]]
    positive_documents = int(positive.sum())
    negative_documents = int(len(positive) - positive_documents)
    oracle = theoretical_group_oracle(groups, positive_documents)
    if sum(group["size"] for group in groups) != len(features):
        raise AssertionError("collision groups must retain every development document")
    if sum(group["negative"] for group in groups) != negative_documents:
        raise AssertionError("collision grouping dropped development negatives")

    return {
        "documents": int(len(features)),
        "positive_documents": positive_documents,
        "negative_documents": negative_documents,
        "unique_normalized_input_groups": int(len(groups)),
        "duplicate_documents": int(len(features) - len(groups)),
        "mixed_label_groups": int(len(mixed)),
        "positive_documents_in_mixed_groups": int(sum(group["positive"] for group in mixed)),
        "negative_documents_in_mixed_groups": int(sum(group["negative"] for group in mixed)),
        "unavoidable_fp_at_100_percent_recall": int(sum(group["negative"] for group in mixed)),
        "unavoidable_fn_at_zero_fp": int(sum(group["positive"] for group in mixed)),
        "identical_input_group_oracle": {
            "best_f1": float(oracle["f1"]),
            "tp": int(oracle["tp"]), "fp": int(oracle["fp"]), "fn": int(oracle["fn"]),
            "predicted_groups": int(oracle["predicted_groups"]),
            "decision_rule": "Sort groups by positive label share; evaluate each prefix and the empty prediction.",
        },
    }


def _within_root(root: Path, relative: str) -> Path:
    target = (root / relative).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"frozen source path escapes root: {relative}") from exc
    return target


def run(root: Path, output: Path) -> dict:
    root = Path(root).resolve()
    output = Path(output)
    if not output.is_absolute():
        output = root / output
    parent = root / PARENT
    freeze_path = parent / "freeze.json"
    manifest_path = parent / "manifest.json"
    freeze = read(freeze_path)
    manifest = read(manifest_path)
    manifest_hash_file = parent / "manifest.sha256"
    if sha256(manifest_path) != manifest_hash_file.read_text(encoding="ascii").strip():
        raise ValueError("parent V3 manifest checksum differs")
    if manifest.get("files", {}).get("freeze.json") != sha256(freeze_path):
        raise ValueError("parent V3 freeze differs from its manifest")
    if freeze.get("version") != "erpsim_source_v3":
        raise ValueError("expected the frozen ERPsim source V3 development feature bundle")
    schema = freeze.get("document_schema") or {}
    categorical = schema.get("categorical")
    if not isinstance(categorical, list):
        raise ValueError("frozen V3 document schema lacks categorical feature names")

    feature_path = parent / FEATURE_FILE
    truth_path = parent / TRUTH_FILE
    feature_hash = sha256(feature_path)
    truth_hash = sha256(truth_path)
    expected_artifacts = freeze.get("development_sha256", {})
    for filename, actual in ((FEATURE_FILE, feature_hash), (TRUTH_FILE, truth_hash)):
        expected = expected_artifacts.get(filename)
        if not expected:
            raise ValueError(f"parent freeze lacks a hash for DEV artifact: {filename}")
        if expected != actual:
            raise ValueError(f"frozen DEV artifact hash differs: {filename}")

    code_hashes = {}
    for relative, expected in sorted(freeze.get("code_sha256", {}).items()):
        actual = sha256(_within_root(root, relative))
        if actual != expected:
            raise ValueError(f"frozen V3 code hash differs: {relative}")
        code_hashes[relative] = actual
    audit_code = "erpsim_context/feature_audit_v5.py"
    code_hashes[audit_code] = sha256(_within_root(root, audit_code))

    features = pd.read_parquet(feature_path)
    truth = pd.read_parquet(truth_path)
    summary = audit_frames(features, truth, categorical)
    summary["interpretation_limits"] = [
        "This is a diagnostic of exact normalized input collisions in the finite V3 DEV sample, not a new model evaluation.",
        "The theoretical group oracle uses DEV labels to bound decisions when identical normalized inputs must share one output; it is not training, a performance claim, or a generalization guarantee.",
        "Input equivalence is a property of this normalization and schema; it is not causal evidence, fraud proof, or a legal conclusion.",
        "All development document negatives are retained in the counts and oracle calculation.",
    ]
    result = {
        "version": AUDIT_VERSION,
        "parent_version": freeze["version"],
        "sources_sha256": {
            "features": feature_hash,
            "development_truth": truth_hash,
            "parent_freeze": sha256(freeze_path),
            "parent_manifest": sha256(manifest_path),
            "code": code_hashes,
        },
        "document_schema": {"categorical_features": len(categorical), "total_features": len(features.columns)},
        **summary,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("outputs/erpsim_feature_audit_v5.json"))
    args = parser.parse_args()
    result = run(args.root, args.output)
    print(json.dumps({"version": result["version"], "documents": result["documents"],
                      "unique_normalized_input_groups": result["unique_normalized_input_groups"],
                      "mixed_label_groups": result["mixed_label_groups"],
                      "oracle_best_f1": result["identical_input_group_oracle"]["best_f1"]}, sort_keys=True))


if __name__ == "__main__":
    main()
