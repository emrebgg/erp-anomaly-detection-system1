"""Read-only integrity and replay checks for the optional fusion v4 bundle."""

import json
import os
import shutil
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from anomaly_recognition.integrity import sha256
from erp_benchmark.pipeline import load_run
from erpsim_context.documents import document_truth
from erpsim_context.fusion_v4 import CANDIDATES, FusionRules, SPECS, align, component_frame, select
from erpsim_context.integrity_v2 import read
from erpsim_context.pipeline import metrics, operating_point
from erpsim_context.verification import verify


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "erpsim_fusion_v4"
MANIFEST = OUTPUT / "manifest.json"
EXPECTED_ANALYSIS_ID = "39d1bade66d59ae09658a4323da1d431f5aebabd27d7d9879cd412e83a860726"
pytestmark = pytest.mark.skipif(not MANIFEST.is_file(), reason="fusion v4 artifact is not frozen")


@pytest.fixture(scope="module")
def artifact():
    report = verify(ROOT, OUTPUT)
    freeze = read(OUTPUT / "freeze.json")
    selection = read(OUTPUT / "development_selection.json")
    manifest = read(OUTPUT / "manifest.json")
    assert report["analysis_id"] == EXPECTED_ANALYSIS_ID
    return report, freeze, selection, manifest


def _parent_oof(freeze, truth):
    parents = {}
    for version, entry in freeze["parent_analyses"].items():
        output = ROOT / entry["output"]
        parent_report = read(output / "report.json")
        assert parent_report["analysis_id"] == entry["analysis_id"]
        parents[version] = pd.read_parquet(output / "oof_scores.parquet")
    return component_frame(parents, truth.index)


def test_dev_oof_selection_reconstructs_from_frozen_parent_scores_only(artifact):
    report, freeze, selection, _manifest = artifact
    truth = pd.read_parquet(OUTPUT / "development_truth.parquet")
    folds = pd.read_parquet(OUTPUT / "folds.parquet").set_index("document_id")["fold"]
    components = pd.read_parquet(OUTPUT / "development_components.parquet")
    stored_scores = pd.read_parquet(OUTPUT / "oof_scores.parquet")
    assert truth.index.is_unique and truth.index.equals(components.index)
    assert folds.index.is_unique and folds.index.equals(truth.index)
    assert stored_scores.index.equals(truth.index)
    assert list(stored_scores.columns) == CANDIDATES

    reconstructed = _parent_oof(freeze, truth)
    pd.testing.assert_frame_equal(components, reconstructed, check_exact=False, rtol=0, atol=1e-12)
    rules = joblib.load(OUTPUT / "fusion_spec.joblib")
    assert isinstance(rules, FusionRules)
    assert rules.specs == SPECS == report["fusion_specs"] == freeze["fusion_specs"]
    regenerated = rules.transform(reconstructed)
    for name in CANDIDATES:
        np.testing.assert_allclose(stored_scores[name], regenerated[name], rtol=0, atol=1e-12)
        threshold, summary = operating_point(truth.is_fraud.astype(int), regenerated[name].to_numpy())
        assert threshold == pytest.approx(selection["thresholds"][name], abs=1e-12)
        assert threshold == pytest.approx(freeze["thresholds"][name], abs=1e-12)
        assert threshold == pytest.approx(report["thresholds"][name], abs=1e-12)
        for key in ("tp", "fp", "fn", "tn", "records", "alarms", "f1", "average_precision",
                    "precision", "recall", "both_90_targets_met"):
            assert summary[key] == pytest.approx(selection["oof_metrics"][name][key])

    summaries = selection["oof_metrics"]
    chosen = select(summaries)
    assert chosen == report["selected_model"] == freeze["selected_model"] == selection["selected_model"]
    old = read(ROOT / "outputs/erpsim_advanced/benchmark.json")["development"]
    old_selected = old["selected"]["document"]
    baseline = old["metrics"]["document"][old_selected]
    selected = summaries[chosen]
    gate = all(selected[key] >= baseline[key] for key in ("f1", "average_precision", "tp"))
    assert gate == selection["promotion_eligible"] == freeze["promotion_eligible"] == report["promotion_eligible"]
    assert freeze["new_classifier_fits"] == report["new_classifier_fits"] == 0


@pytest.mark.parametrize("run_name,report_key", [("fraud_3", "test"), ("normal_1", "normal_stress")])
def test_stress_components_scores_flags_and_full_population_match_parent_artifacts(artifact, run_name, report_key):
    report, freeze, _selection, _manifest = artifact
    summary = report[report_key]
    frame, _categorical, _numeric = load_run(ROOT / "data/erpsim/raw", run_name)
    truth = document_truth(frame)
    saved_truth = pd.read_parquet(OUTPUT / f"{run_name}_truth.parquet")
    pd.testing.assert_frame_equal(saved_truth, truth)
    assert len(frame) == summary["rows"]
    assert len(truth) == summary["documents"]
    assert int(frame.is_fraud.sum()) == summary["positive_rows"]
    assert int(truth.is_fraud.sum()) == summary["positive_documents"]
    if run_name == "normal_1":
        assert len(truth) == 17087
        assert int(truth.is_fraud.sum()) == 0
        assert int((~truth.is_fraud).sum()) == 17087

    components = pd.read_parquet(OUTPUT / f"{run_name}_components.parquet")
    predictions = pd.read_parquet(OUTPUT / f"{run_name}_predictions.parquet")
    assert components.index.equals(truth.index)
    assert predictions.index.equals(truth.index)
    parent_scores = {
        version: pd.read_parquet(ROOT / entry["output"] / f"{run_name}_predictions.parquet")
        for version, entry in freeze["parent_analyses"].items()
    }
    reconstructed = component_frame(parent_scores, truth.index, suffix="_score")
    pd.testing.assert_frame_equal(components, reconstructed, check_exact=False, rtol=0, atol=1e-12)

    regenerated = joblib.load(OUTPUT / "fusion_spec.joblib").transform(reconstructed)
    for name in CANDIDATES:
        score = predictions[name + "_score"].to_numpy(dtype=float)
        np.testing.assert_allclose(score, regenerated[name].to_numpy(), rtol=0, atol=1e-12)
        threshold = freeze["thresholds"][name]
        flags = predictions[name + "_flag"].astype(bool).to_numpy()
        np.testing.assert_array_equal(flags, score >= threshold)
        observed = metrics(truth.is_fraud, score, threshold)
        for key in ("records", "tp", "fp", "fn", "tn", "alarms", "precision", "recall", "f1", "average_precision"):
            assert observed[key] == pytest.approx(summary["model_metrics"][name][key])

    if run_name == "fraud_3":
        scenarios = []
        selected_flags = predictions[report["selected_model"] + "_flag"].astype(bool)
        for label, part in frame.loc[frame.is_fraud].groupby("Label", sort=True):
            ids = part.document_id.unique()
            detected = int(selected_flags.loc[ids].sum())
            scenarios.append({"scenario": label, "positive_documents": len(ids), "detected_documents": detected,
                              "recall": detected / len(ids), "positive_source_rows": len(part)})
        assert scenarios == summary["scenario_recall"]


def test_freeze_registers_raw_sources_parent_dependencies_and_fixed_configuration(artifact):
    report, freeze, _selection, manifest = artifact
    source_hashes = freeze["source_sha256"]
    raw_inputs = [name for name in source_hashes if name.startswith("data/erpsim/raw/")]
    assert raw_inputs
    assert all((ROOT / name).is_file() and sha256(ROOT / name) == source_hashes[name] for name in raw_inputs)
    for parent in freeze["parent_analyses"].values():
        dependencies = parent["dependencies_sha256"]
        assert dependencies
        assert all(source_hashes.get(name) == digest for name, digest in dependencies.items())
    rules = joblib.load(OUTPUT / "fusion_spec.joblib")
    assert rules.specs == SPECS == report["fusion_specs"]
    assert manifest["files"]["fusion_spec.joblib"] == freeze["model_sha256"]["fusion_spec.joblib"]
    assert EXPECTED_ANALYSIS_ID == report["analysis_id"]


def test_manifest_verification_rejects_a_changed_copy_without_touching_frozen_bundle(artifact, tmp_path):
    damaged = tmp_path / "erpsim_fusion_v4"
    try:
        shutil.copytree(OUTPUT, damaged, copy_function=os.link)
    except OSError:
        if damaged.exists():
            shutil.rmtree(damaged)
        shutil.copytree(OUTPUT, damaged)
    target = damaged / "fraud_3_predictions.parquet"
    contents = target.read_bytes()
    target.unlink()
    target.write_bytes(contents[:-1] + bytes([contents[-1] ^ 1]))
    with pytest.raises(ValueError, match="artifact differs"):
        verify(ROOT, damaged)
    verify(ROOT, OUTPUT)
