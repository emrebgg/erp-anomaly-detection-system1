"""DEV-only overlap diagnostic under one frozen final feature reference.

This does not measure held-out prediction quality. The actual CV references
differ by fold; matching final-reference vectors need not match in every fold.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from anomaly_recognition.integrity import bind_files, write_json
from .feature_audit_v5 import normalized_input_fingerprints
from .integrity_v2 import read
from .verification import verify


def summarize(fingerprints, labels, assignment):
    if not len(fingerprints) or len(fingerprints) != len(labels) or len(labels) != len(assignment):
        raise ValueError("Every document needs an input group, label and fold")
    if (pd.isna(labels).any() or not np.isin(labels, [0, 1]).all()
            or pd.isna(assignment).any() or not np.isin(assignment, [0, 1, 2]).all()
            or any(not isinstance(value, str) or not value for value in fingerprints)):
        raise ValueError("Invalid binary labels, input groups or fold assignment")
    frame = pd.DataFrame({"group": list(fingerprints), "positive": np.asarray(labels, dtype=bool),
                          "fold": np.asarray(assignment, dtype=int)})
    grouped = frame.groupby("group", sort=False).agg(size=("positive", "size"), positives=("positive", "sum"),
                                                     folds=("fold", "nunique"))
    spanning = grouped.index[grouped.folds.gt(1)]
    overlap = frame.group.isin(spanning)
    return {
        "documents": len(frame), "input_groups": len(grouped),
        "groups_spanning_folds": len(spanning), "documents_in_spanning_groups": int(overlap.sum()),
        "positive_groups": int(grouped.positives.gt(0).sum()),
        "positive_groups_spanning_folds": int((grouped.positives.gt(0) & grouped.folds.gt(1)).sum()),
        "positive_documents_in_spanning_groups": int((frame.positive & overlap).sum()),
        "folds": [{"fold": fold, "validation_documents": int(frame.fold.eq(fold).sum()),
            "validation_documents_with_group_in_training": int((frame.fold.eq(fold) & overlap).sum()),
            "positive_validation_documents_with_group_in_training": int((frame.fold.eq(fold) & overlap & frame.positive).sum())}
            for fold in sorted(frame.fold.unique().tolist())],
    }


def run(root, output):
    root = Path(root).resolve()
    parent = root / "outputs/erpsim_source_v3_complete"
    report = verify(root, parent)
    feature_path = parent / "development_document_context_features.parquet"
    truth_path, folds_path = parent / "development_truth.parquet", parent / "folds.parquet"
    features, truth = pd.read_parquet(feature_path), pd.read_parquet(truth_path)
    assignment = pd.read_parquet(folds_path).set_index("document_id")
    if (not features.index.equals(truth.index) or not assignment.index.is_unique
            or set(assignment.index) != set(features.index)):
        raise ValueError("Development feature, truth and fold coverage differs")
    assignment = assignment.reindex(features.index)
    fingerprints = normalized_input_fingerprints(features, report["document_schema"]["categorical"])
    result = {"version": "erpsim_final_reference_fold_overlap_v5", "parent_analysis_id": report["analysis_id"],
        **summarize(fingerprints, truth.is_fraud.to_numpy(), assignment.fold.to_numpy()),
        "scope": "DEV only; matching normalized document vectors under the final V3 reference",
        "limitations": ["No model fitting or stress outcome access occurs in this audit.",
            "Final-reference equality is a potential overlap diagnostic, not proof that all fold-specific matrices are identical.",
            "This is not a model accuracy estimate or a blind test; no threshold or selection changes follow this diagnostic."],
        "sources_sha256": bind_files(root, [str(path.relative_to(root)).replace("\\", "/") for path in (
            feature_path, truth_path, folds_path, parent / "freeze.json", parent / "manifest.json",
            root / "erpsim_context/feature_audit_v5.py", root / "erpsim_context/fold_overlap_v5.py")])}
    output = Path(output)
    write_json(output if output.is_absolute() else root / output, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("outputs/erpsim_feature_fold_overlap_v5.json"))
    args = parser.parse_args()
    result = run(args.root, args.output)
    print({key: result[key] for key in ("documents", "input_groups", "groups_spanning_folds", "positive_groups_spanning_folds")})
