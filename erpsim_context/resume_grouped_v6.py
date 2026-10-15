"""Explicit V6 partial-run migration for an equivalent Parquet string dtype.

The original training source stays immutable. This adapter only relaxes the
development-frame dtype comparison; values and registered bytes must match.
Every inherited file and the adapter are bound into the new experiment plan.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import platform
import shutil
from pathlib import Path

import pandas as pd

from anomaly_recognition.integrity import bind_files, sha256, write_json
from . import pipeline_grouped_v6 as pipeline


PARENT = Path("outputs/erpsim_grouped_v6")
OUTPUT = Path("outputs/erpsim_grouped_v6_complete")


def equivalent_development_frames(output, frames, state):
    entry = state.get("development_artifacts")
    if not isinstance(entry, dict) or bind_files(output, list(entry["files"])) != entry["files"]:
        raise ValueError("Inherited development checkpoint differs")
    for name, expected in frames.items():
        # object strings can reload as StringDtype in pandas 3. This compares
        # identical values/identity/order, without requiring storage dtype.
        pd.testing.assert_frame_equal(pd.read_parquet(output / name), expected, check_dtype=False)


def run(root, parent=None, output=None):
    root = Path(root).resolve()
    parent = root / PARENT if parent is None else Path(parent).resolve()
    output = root / OUTPUT if output is None else Path(output).resolve()
    if not parent.is_relative_to(root) or not output.is_relative_to(root) or parent == output:
        raise ValueError("Distinct parent and destination must stay within the workspace")
    if (output / "manifest.json").exists():
        return pipeline.verify(root, output)
    old_plan = pipeline.read(parent / "plan.json")
    pipeline.checked_bindings(root, old_plan)
    progress = pipeline.read(parent / "progress.json")
    for record in progress.values():
        if "files" in record and bind_files(parent, list(record["files"])) != record["files"]:
            raise ValueError("Parent stage files differ")
    model_entries = {key: value for key, value in progress.items() if "model_sha256" in value}
    for name, record in model_entries.items():
        if sha256(parent / (name + ".joblib")) != record["model_sha256"]:
            raise ValueError("Parent classifier differs")
    parent_files = sorted(p.name for p in parent.iterdir() if p.is_file())
    parent_paths = [(parent / name).relative_to(root).as_posix() for name in parent_files]
    lineage = {"kind": "partial_checkpoint_parquet_string_dtype_validation_repair",
        "parent_output": parent.relative_to(root).as_posix(), "parent_plan_sha256": sha256(parent / "plan.json"),
        "inherited_classifier_count": len(model_entries),
        "training_inputs_models_splits_parameters_threshold_rule_changed": False,
        "change": "Only development-frame equality ignores pandas object/StringDtype storage difference; bytes and values still checked"}
    original_sources = pipeline.development_sources
    pipeline.CODE = sorted(set(pipeline.CODE + ["erpsim_context/resume_grouped_v6.py"]))
    pipeline.PROTOCOL = {**pipeline.PROTOCOL, "resume_metadata": lineage}
    pipeline.development_sources = lambda workspace: original_sources(workspace) + parent_paths
    pipeline.save_development_frames = equivalent_development_frames
    sources = pipeline.development_sources(root)
    plan = {"version": pipeline.VERSION, "protocol": pipeline.PROTOCOL,
        "candidates": pipeline.CANDIDATES, "learner_specs": pipeline.SPECS,
        "model_parameters": {name: pipeline.PARAMETERS[spec["learner"]] for name, spec in pipeline.SPECS.items()},
        "development_runs": pipeline.DEVELOPMENT, "limitations": pipeline.LIMITATIONS,
        "code_sha256": bind_files(root, pipeline.CODE), "source_sha256": bind_files(root, sources),
        "environment": {"python": platform.python_version(), "packages": {name: importlib.metadata.version(name)
            for name in ("numpy", "pandas", "scikit-learn", "catboost", "lightgbm", "xgboost", "scipy", "pyarrow", "joblib")}}}
    if not output.exists():
        output.mkdir(parents=True)
        for name in parent_files:
            if name != "plan.json":
                shutil.copyfile(parent / name, output / name)
        write_json(output / "plan.json", plan)
        write_json(output / "resume_migration.json", lineage)
    elif not (output / "plan.json").exists() or pipeline.read(output / "plan.json") != plan:
        raise ValueError("Preserve different or unregistered migration output")
    return pipeline.run(root, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = run(args.root)
    print({"analysis_id": result["analysis_id"], "nested": result["nested"]["metrics"]}, flush=True)
