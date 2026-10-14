"""Independent deterministic refit audit for the frozen ERPsim v3 OOF models.

This tool reads and verifies a completed experiment, retrains each fold learner
from the pinned development source, and writes its audit outside the experiment.
It does not select models, thresholds, or modify experiment artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from erp_benchmark.pipeline import load_run
from . import pipeline_v3 as protocol
from .integrity_v2 import read
from .verification import verify


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _root_file(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Pinned path escapes audit root: " + relative)
    return path


def _bindings(root: Path, output: Path, audit_file: Path) -> dict:
    freeze = read(output / "freeze.json")
    sections = {}
    for key in ("code_sha256", "source_sha256"):
        declared = freeze.get(key)
        if not isinstance(declared, dict) or not declared:
            raise ValueError("Experiment freeze lacks " + key)
        observed = {name: _sha(_root_file(root, name)) for name in declared}
        if observed != declared:
            raise ValueError("Experiment inputs changed: " + key)
        sections[key] = observed
    if not audit_file.is_file():
        raise ValueError("Audit source file is unavailable")
    sections["audit_source_sha256"] = _sha(audit_file)
    model_names = sorted(freeze.get("model_sha256", {}))
    if not model_names:
        raise ValueError("Experiment freeze has no model hashes")
    models = {name: _sha(output / name) for name in model_names}
    if models != freeze["model_sha256"]:
        raise ValueError("Saved models differ from the frozen model hashes")
    sections["model_sha256"] = models
    return sections


def run(root, output=None, audit_output=None):
    root = Path(root).resolve()
    output = Path(output or root / "outputs/erpsim_source_v3_complete").resolve()
    audit_output = Path(audit_output or root / "outputs/erpsim_source_v3_refit_audit").resolve()
    if audit_output == output or output in audit_output.parents:
        raise ValueError("Audit output must be separate from the experiment bundle")
    if audit_output.exists():
        raise ValueError("Audit output already exists; preserve it and choose a new path")

    report = verify(root, output)
    freeze = read(output / "freeze.json")
    if report.get("version") != protocol.VERSION or freeze.get("version") != protocol.VERSION:
        raise ValueError("Completed experiment is not the pinned v3 protocol")
    audit_file = Path(__file__).resolve()
    initial_bindings = _bindings(root, output, audit_file)

    dev = pd.concat(
        [load_run(root / "data/erpsim/raw", name)[0] for name in protocol.DEVELOPMENT],
        ignore_index=True,
    )
    truth = protocol.document_truth(dev)
    assignment = protocol.folds(truth)
    stored_folds = pd.read_parquet(output / "folds.parquet")
    expected_folds = pd.DataFrame({"document_id": truth.index, "fold": assignment})
    if not stored_folds.reset_index(drop=True).equals(expected_folds.reset_index(drop=True)):
        raise ValueError("Saved fold assignment differs from pinned seed-42 protocol")
    saved_oof = pd.read_parquet(output / "oof_scores.parquet")
    if not saved_oof.index.equals(truth.index) or list(saved_oof.columns) != protocol.CANDIDATES:
        raise ValueError("Saved OOF candidate scores are not aligned to development truth")
    row_names = [name for name, spec in protocol.SPECS.items() if spec[0] == "row"]
    expected_row_index = pd.Index(dev.record_id, name="record_id")
    if expected_row_index.has_duplicates:
        raise ValueError("Development source record IDs are not unique")
    saved_row_oof = pd.read_parquet(output / "row_oof_scores.parquet")
    if (not saved_row_oof.index.equals(expected_row_index)
            or list(saved_row_oof.columns) != row_names):
        raise ValueError("Saved raw row OOF scores are not aligned to development source rows")

    comparisons = []
    reconstructed = pd.DataFrame(index=truth.index, columns=protocol.CANDIDATES, dtype=float)
    reconstructed_rows = pd.DataFrame(index=expected_row_index, columns=row_names, dtype=float)
    fits = 0
    for fold in range(3):
        print(f"Refit audit fold {fold}: fresh normal references", flush=True)
        train_ids = truth.index[assignment != fold]
        val_ids = truth.index[assignment == fold]
        train = dev.loc[dev.document_id.isin(train_ids)].reset_index(drop=True)
        val = dev.loc[dev.document_id.isin(val_ids)].reset_index(drop=True)
        if set(train.document_id) & set(val.document_id):
            raise ValueError("A development document crosses folds")
        negative_ids = truth.loc[train_ids].index[~truth.loc[train_ids].is_fraud]
        source_ref, account_ref = protocol.fit_features(train, negative_ids)
        train_inputs = protocol.make_inputs(train, source_ref, account_ref)
        val_inputs = protocol.make_inputs(val, source_ref, account_ref)
        for name, spec in protocol.SPECS.items():
            print(f"Refit audit fold {fold}: {name}", flush=True)
            key = protocol.input_key(spec)
            if spec[0] == "document":
                y = truth.loc[train_inputs[key].index].is_fraud.astype(int)
            else:
                y = train.is_fraud.astype(int)
            categorical = protocol.categorical_columns(spec, account_ref, source_ref)
            fresh = protocol.Learner(spec[2], categorical).fit(train_inputs[key], y)
            saved = joblib.load(output / f"fold_{fold}_{name}.joblib")
            fresh_scores = np.asarray(fresh.scores(val_inputs[key]), dtype=float)
            saved_scores = np.asarray(saved.scores(val_inputs[key]), dtype=float)
            if fresh_scores.shape != saved_scores.shape or not np.isfinite(fresh_scores).all() or not np.isfinite(saved_scores).all():
                raise ValueError(f"Fold {fold} {name} returned invalid score vectors")
            max_abs = float(np.max(np.abs(fresh_scores - saved_scores), initial=0.0))
            matched = bool(np.allclose(fresh_scores, saved_scores, rtol=0, atol=1e-12))
            comparisons.append({"fold": fold, "learner": name, "validation_rows": len(val_inputs[key]),
                                "max_abs_difference": max_abs, "matched": matched})
            if not matched:
                raise ValueError(f"Fresh refit differs from saved validation scores: fold {fold} {name}")
            pooled, row_scores = protocol.score_candidates(val, val_inputs, fresh, name, spec)
            for candidate, values in pooled.items():
                if not values.index.equals(val_ids):
                    values = values.reindex(val_ids)
                if values.isna().any():
                    raise ValueError(f"Refit pooling dropped documents: {candidate}")
                reconstructed.loc[val_ids, candidate] = values.to_numpy(dtype=float)
            if spec[0] == "row":
                row_ids = pd.Index(val.record_id, name="record_id")
                if row_scores is None:
                    raise ValueError(f"Fold {fold} {name} returned no raw row scores")
                row_scores = np.asarray(row_scores, dtype=float)
                if (len(row_scores) != len(row_ids) or not np.isfinite(row_scores).all()
                        or not val_inputs[key].index.equals(val.index)):
                    raise ValueError(f"Fold {fold} {name} raw row scores are invalid or misaligned")
                reconstructed_rows.loc[row_ids, name] = row_scores
            fits += 1

    if not np.isfinite(reconstructed.to_numpy(dtype=float)).all():
        raise ValueError("Reconstructed OOF scores are incomplete")
    oof_comparisons = {}
    for candidate in protocol.CANDIDATES:
        fresh_scores = reconstructed[candidate].to_numpy(dtype=float)
        saved_scores = saved_oof[candidate].to_numpy(dtype=float)
        max_abs = float(np.max(np.abs(fresh_scores - saved_scores), initial=0.0))
        matched = bool(np.allclose(fresh_scores, saved_scores, rtol=0, atol=1e-12))
        oof_comparisons[candidate] = {"max_abs_difference": max_abs, "matched": matched}
        if not matched:
            raise ValueError("Reconstructed OOF scores differ: " + candidate)

    if not np.isfinite(reconstructed_rows.to_numpy(dtype=float)).all():
        raise ValueError("Reconstructed raw row OOF scores are incomplete")
    row_oof_comparisons = {}
    for name in row_names:
        fresh_scores = reconstructed_rows[name].to_numpy(dtype=float)
        saved_scores = saved_row_oof[name].to_numpy(dtype=float)
        max_abs = float(np.max(np.abs(fresh_scores - saved_scores), initial=0.0))
        matched = bool(np.allclose(fresh_scores, saved_scores, rtol=0, atol=1e-12))
        row_oof_comparisons[name] = {"max_abs_difference": max_abs, "matched": matched}
        if not matched:
            raise ValueError("Reconstructed raw row OOF scores differ: " + name)

    final_bindings = _bindings(root, output, audit_file)
    if final_bindings != initial_bindings:
        raise ValueError("Experiment inputs or saved models changed during refit audit")
    verified_report = verify(root, output)
    if verified_report.get("analysis_id") != report.get("analysis_id"):
        raise ValueError("Experiment identity changed during refit audit")

    result = {
        "analysis_id": report["analysis_id"],
        "version": protocol.VERSION,
        "audit_kind": "read_only_independent_deterministic_fold_refit",
        "passed": True,
        "feature_reference_fit_pairs": 3,
        "source_feature_reference_fits": 3,
        "account_feature_reference_fits": 3,
        "fold_classifier_fits": fits,
        "feature_references_per_fold": ["SourceFeatures", "AccountFeatures"],
        "fold_score_comparisons": comparisons,
        "oof_candidate_comparisons": oof_comparisons,
        "row_oof_comparisons": row_oof_comparisons,
        "bindings": initial_bindings,
    }
    audit_output.parent.mkdir(parents=True, exist_ok=True)
    audit_output.mkdir()
    (audit_output / "report.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--audit-output", type=Path)
    args = parser.parse_args(argv)
    result = run(args.root, args.output, args.audit_output)
    print(json.dumps({key: result[key] for key in ("analysis_id", "version", "passed", "fold_classifier_fits")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
