"""Reconstruction and integrity checks for the optional ERPsim learner v5 bundle."""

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
from erpsim_context.integrity_v2 import read, verify
from erpsim_context.models_v5 import CANDIDATES, PARAMETERS, DocumentLearner
from erpsim_context.pipeline import metrics, operating_point
from erpsim_context.pipeline_v5 import PROTOCOL, select


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "erpsim_learners_v5"
MANIFEST = OUTPUT / "manifest.json"
pytestmark = pytest.mark.skipif(not MANIFEST.is_file(), reason="ERPsim learner v5 bundle is not frozen")


@pytest.fixture(scope="module")
def artifact():
    report = verify(ROOT, OUTPUT)
    freeze = read(OUTPUT / "freeze.json")
    plan = read(OUTPUT / "plan.json")
    selection = read(OUTPUT / "development_selection.json")
    manifest = read(MANIFEST)
    return report, freeze, plan, selection, manifest


def _assert_metric_equal(actual, expected):
    for key, value in expected.items():
        if isinstance(value, (int, float, np.integer, np.floating)):
            assert actual[key] == pytest.approx(value, abs=1e-12)
        else:
            assert actual[key] == value


def _reconstruct_oof(freeze, truth):
    folds = pd.read_parquet(OUTPUT / "folds.parquet").set_index("document_id")["fold"]
    assert folds.index.is_unique and folds.index.equals(truth.index)
    reconstructed = pd.DataFrame(index=truth.index, columns=CANDIDATES, dtype=float)
    for fold in range(3):
        validation = pd.read_parquet(OUTPUT / f"fold_{fold}_validation_features.parquet")
        expected_ids = truth.index[folds.to_numpy() == fold]
        assert validation.index.is_unique and validation.index.equals(expected_ids)
        for name in CANDIDATES:
            model = joblib.load(OUTPUT / f"fold_{fold}_{name}.joblib")
            assert isinstance(model, DocumentLearner)
            assert model.name == name
            reconstructed.loc[expected_ids, name] = model.scores(validation)
    return reconstructed


def test_oof_scores_selection_thresholds_and_gate_reconstruct_from_frozen_fold_models(artifact):
    report, freeze, _plan, selection, _manifest = artifact
    truth = pd.read_parquet(OUTPUT / "development_truth.parquet")
    assert truth.index.is_unique
    assert list(truth.columns) == ["is_fraud", "source_rows", "positive_source_rows", "positive_scenarios"]
    saved = pd.read_parquet(OUTPUT / "oof_scores.parquet")
    assert saved.index.equals(truth.index)
    assert list(saved.columns) == CANDIDATES

    reconstructed = _reconstruct_oof(freeze, truth)
    assert np.isfinite(reconstructed.to_numpy()).all()
    for name in CANDIDATES:
        np.testing.assert_allclose(saved[name], reconstructed[name], rtol=0, atol=1e-12)
    thresholds, summaries = {}, {}
    for name in CANDIDATES:
        thresholds[name], summaries[name] = operating_point(truth.is_fraud.astype(int), reconstructed[name].to_numpy())
        assert thresholds[name] == pytest.approx(selection["thresholds"][name], abs=1e-12)
        assert thresholds[name] == pytest.approx(freeze["thresholds"][name], abs=1e-12)
        _assert_metric_equal(selection["oof_metrics"][name], summaries[name])
        _assert_metric_equal(report["oof_metrics"][name], summaries[name])

    chosen = select(summaries)
    assert chosen == selection["selected_model"] == freeze["selected_model"] == report["selected_model"]
    baseline = read(ROOT / "outputs" / "erpsim_advanced" / "benchmark.json")["development"]
    prior_name = baseline["selected"]["document"]
    prior = baseline["metrics"]["document"][prior_name]
    eligible = all(summaries[chosen][key] >= prior[key] for key in ("f1", "average_precision", "tp"))
    assert eligible == selection["promotion_eligible"] == freeze["promotion_eligible"] == report["promotion_eligible"]
    assert freeze["prior_oof"] == selection["prior_oof"] == prior
    assert "outputs/erpsim_advanced/benchmark.json" in freeze["source_sha256"]


@pytest.mark.parametrize("run_name,report_key", [("fraud_3", "test"), ("normal_1", "normal_stress")])
def test_full_raw_stress_population_scores_flags_and_metrics_match_frozen_models(artifact, run_name, report_key):
    report, freeze, _plan, _selection, _manifest = artifact
    summary = report[report_key]
    frame, _categorical, _numeric = load_run(ROOT / "data" / "erpsim" / "raw", run_name)
    truth = document_truth(frame)
    saved_truth = pd.read_parquet(OUTPUT / f"{run_name}_truth.parquet")
    pd.testing.assert_frame_equal(saved_truth, truth)
    assert len(truth) == summary["documents"]
    assert len(frame) == summary["rows"]
    assert int(frame.is_fraud.sum()) == summary["positive_rows"]
    assert int(truth.is_fraud.sum()) == summary["positive_documents"]
    if run_name == "normal_1":
        assert len(truth) == 17087
        assert not truth.is_fraud.any()
        assert len(truth.loc[~truth.is_fraud]) == 17087

    features = pd.read_parquet(OUTPUT / f"{run_name}_document_context_features.parquet")
    predictions = pd.read_parquet(OUTPUT / f"{run_name}_predictions.parquet")
    assert features.index.equals(truth.index)
    assert predictions.index.equals(truth.index)
    assert list(predictions.columns) == [column for name in CANDIDATES for column in (name + "_score", name + "_flag")]
    for name in CANDIDATES:
        model = joblib.load(OUTPUT / f"final_{name}.joblib")
        assert isinstance(model, DocumentLearner)
        scores = model.scores(features)
        stored_scores = predictions[name + "_score"].to_numpy(dtype=float)
        np.testing.assert_allclose(stored_scores, scores, rtol=0, atol=1e-12)
        flags = predictions[name + "_flag"].astype(bool).to_numpy()
        np.testing.assert_array_equal(flags, scores >= freeze["thresholds"][name])
        _assert_metric_equal(summary["model_metrics"][name],
                             metrics(truth.is_fraud, scores, freeze["thresholds"][name]))

    if run_name == "fraud_3":
        scenarios = []
        selected_flags = predictions[report["selected_model"] + "_flag"].astype(bool)
        for label, part in frame.loc[frame.is_fraud].groupby("Label", sort=True):
            ids = part.document_id.unique()
            detected = int(selected_flags.loc[ids].sum())
            scenarios.append({"scenario": label, "positive_documents": len(ids), "detected_documents": detected,
                              "recall": detected / len(ids), "positive_source_rows": len(part)})
        assert scenarios == summary["scenario_recall"]


def test_frozen_configuration_fit_metadata_and_registered_hashes_are_complete(artifact):
    report, freeze, plan, _selection, manifest = artifact
    assert report["protocol"] == PROTOCOL
    assert freeze["candidates"] == report["candidates"] == CANDIDATES
    assert freeze["model_parameters"] == report["model_parameters"] == PARAMETERS
    assert freeze["learner_specs"] == report["learner_specs"]
    assert freeze["new_classifier_fits"] == report["new_classifier_fits"] == 20
    assert report["new_classifier_fits"] == len(freeze["fitted_classifiers"]) == len(report["fitted_classifiers"])
    assert read(OUTPUT / "fit_audit.json") == freeze["fitted_classifiers"] == report["fitted_classifiers"]
    assert freeze["model_sha256"] == {name: digest for name, digest in manifest["files"].items()
                                      if name.endswith(".joblib") and name in freeze["model_sha256"]}
    expected_models = {f"fold_{fold}_{name}.joblib" for fold in range(3) for name in CANDIDATES}
    expected_models |= {f"final_{name}.joblib" for name in CANDIDATES}
    assert set(freeze["model_sha256"]) == expected_models
    assert all(sha256(OUTPUT / name) == digest for name, digest in freeze["model_sha256"].items())
    assert all(manifest["files"].get(name) == digest for name, digest in freeze["model_sha256"].items())
    assert len(freeze["development_sha256"]) >= 10
    assert all(sha256(OUTPUT / name) == digest for name, digest in freeze["development_sha256"].items())
    assert all(manifest["files"].get(name) == digest for name, digest in freeze["development_sha256"].items())

    truth = pd.read_parquet(OUTPUT / "development_truth.parquet")
    folds = pd.read_parquet(OUTPUT / "folds.parquet").set_index("document_id")["fold"]
    audit = freeze["fitted_classifiers"]
    assert len(audit) == 20
    for record in audit:
        assert record["candidate"] in CANDIDATES
        if record["stage"] == "final":
            expected_ids = truth.index
        else:
            fold = int(record["stage"].split("_")[1])
            assert record["stage"] == f"fold_{fold}"
            expected_ids = truth.index[folds.to_numpy() != fold]
        assert record["training_documents"] == len(expected_ids)
        assert record["positive_documents"] == int(truth.loc[expected_ids, "is_fraud"].sum())


def test_manifest_verification_rejects_tampered_copy_without_touching_frozen_bundle(artifact, tmp_path):
    verify(ROOT, OUTPUT)
    damaged = tmp_path / "erpsim_learners_v5"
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
