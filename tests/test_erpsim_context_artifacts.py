"""Read-only regression checks for the completed, immutable ERPsim study."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from erp_benchmark.pipeline import load_run
from erpsim_context.documents import document_inputs, document_truth
from erpsim_context.integrity_v2 import verify
from anomaly_recognition.integrity import sha256
from erpsim_context.models import CANDIDATES
from erpsim_context.pipeline import operating_point


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "erpsim_context_v1_utf8"
ORIGINAL = ROOT / "outputs" / "erpsim_context_v1"
ANALYSIS_ID = "0a138003452d61e24f1341c44e082f33b8dc78dbca2cc8a95ba8b0da009df3fb"
RUNS = ("normal_2", "fraud_1", "fraud_2")


@pytest.fixture(scope="module")
def bundle():
    if not OUTPUT.exists():
        pytest.skip("Local ERPsim source/model bundle is not distributed with Git")
    report = verify(ROOT, OUTPUT)
    assert report["analysis_id"] == ANALYSIS_ID
    return report


def test_frozen_bundle_has_expected_documents_rows_and_models(bundle):
    freeze = json.loads((OUTPUT / "freeze.json").read_text(encoding="utf-8"))
    assert bundle["selected_model"] == "lightgbm_sqrt"
    assert bundle["version"] == "erpsim_context_v1_utf8"
    assert freeze["metadata_repair"]["parent_analysis_id"] == "62c7b84d18602fbac3128d5cc4d9306daff2cf422593cafadf548a9e50fe2979"
    assert freeze["metadata_repair"]["model_selection_changed"] is False
    assert freeze["metadata_repair"]["models_predictions_truth_changed"] is False
    assert bundle["development"]["runs"] == list(RUNS)
    assert bundle["development"]["rows"] == 108545
    assert bundle["development"]["documents"] == 32558
    assert bundle["development"]["positive_rows"] == 74
    assert bundle["development"]["positive_documents"] == 18
    assert bundle["test"]["rows"] == 37407
    assert bundle["test"]["documents"] == 10207
    assert bundle["test"]["positive_rows"] == 86
    assert bundle["test"]["positive_documents"] == 14
    assert bundle["normal_stress"]["rows"] == 54677
    assert bundle["normal_stress"]["documents"] == 17087
    assert bundle["normal_stress"]["positive_documents"] == 0
    assert len(freeze["model_sha256"]) == 20
    assert set(CANDIDATES) == set(bundle["candidates"])


def test_utf8_reexport_preserves_original_models_evaluation_and_training_artifacts(bundle):
    old_manifest = json.loads((ORIGINAL / "manifest.json").read_text(encoding="utf-8"))
    old_report = json.loads((ORIGINAL / "report.json").read_text(encoding="utf-8"))
    assert old_report["analysis_id"] == bundle["metadata_repair"]["parent_analysis_id"]
    assert sha256(ORIGINAL / "manifest.json") == (ORIGINAL / "manifest.sha256").read_text(encoding="ascii").strip()
    metadata_files = {"plan.json", "freeze.json", "report.json", "manifest.json", "manifest.sha256"}
    for name in old_manifest["files"]:
        if name not in metadata_files:
            assert sha256(ORIGINAL / name) == sha256(OUTPUT / name), name


def test_all_oof_documents_have_one_score_per_model_and_match_fold_counts(bundle):
    truth = pd.read_parquet(OUTPUT / "development_truth.parquet")
    folds = pd.read_parquet(OUTPUT / "folds.parquet").set_index("document_id")["fold"]
    scores = pd.read_parquet(OUTPUT / "oof_scores.parquet")
    assert truth.index.is_unique
    assert folds.index.is_unique
    assert folds.index.equals(truth.index)
    assert scores.index.equals(truth.index)
    assert list(scores.columns) == list(CANDIDATES)
    assert np.isfinite(scores.to_numpy()).all()

    summaries = {row["fold"]: row for row in bundle["development"]["folds"]}
    for fold in range(3):
        validation_ids = folds.index[folds.eq(fold)]
        training_ids = folds.index[~folds.eq(fold)]
        summary = summaries[fold]
        assert len(validation_ids) == summary["validation_documents"]
        assert int(truth.loc[validation_ids, "is_fraud"].sum()) == summary["validation_positive_documents"]
        assert len(training_ids) == summary["train_documents"]
        assert int(truth.loc[training_ids, "is_fraud"].sum()) == summary["train_positive_documents"]

    for model_name in CANDIDATES:
        threshold, selection = operating_point(truth["is_fraud"].astype(int), scores[model_name].to_numpy())
        assert threshold == pytest.approx(bundle["thresholds"][model_name], abs=1e-12)
        assert selection["tp"] == bundle["oof_metrics"][model_name]["tp"]
        assert selection["fp"] == bundle["oof_metrics"][model_name]["fp"]
        assert selection["fn"] == bundle["oof_metrics"][model_name]["fn"]
        assert selection["tn"] == bundle["oof_metrics"][model_name]["tn"]


@pytest.mark.parametrize("run_name", ["fraud_3", "normal_1"])
def test_evaluation_predictions_cover_every_document_and_use_frozen_thresholds(bundle, run_name):
    features = pd.read_parquet(OUTPUT / f"{run_name}_features.parquet")
    predictions = pd.read_parquet(OUTPUT / f"{run_name}_predictions.parquet")
    truth = pd.read_parquet(OUTPUT / f"{run_name}_truth.parquet")
    source = load_run(ROOT / "data" / "erpsim" / "raw", run_name)[0]
    source_truth = document_truth(source)
    assert features.index.is_unique
    assert features.index.equals(predictions.index)
    assert features.index.equals(truth.index)
    assert features.index.equals(source_truth.index)
    expected = bundle["test"] if run_name == "fraud_3" else bundle["normal_stress"]
    assert len(source) == expected["rows"]
    assert len(features) == expected["documents"]
    assert int(source.is_fraud.sum()) == expected["positive_rows"]
    assert int(source_truth.is_fraud.sum()) == expected["positive_documents"]
    pd.testing.assert_series_equal(truth["is_fraud"], source_truth["is_fraud"])
    for model_name in CANDIDATES:
        score = predictions[model_name + "_score"].to_numpy(dtype=float)
        flag = predictions[model_name + "_flag"].to_numpy(dtype=bool)
        assert np.isfinite(score).all()
        assert ((score >= 0) & (score <= 1)).all()
        np.testing.assert_array_equal(flag, score >= bundle["thresholds"][model_name])


def test_reloaded_selected_cpu_model_reproduces_full_publisher_stress_scores(bundle):
    features = pd.read_parquet(OUTPUT / "fraud_3_features.parquet")
    stored = pd.read_parquet(OUTPUT / "fraud_3_predictions.parquet")
    model = joblib.load(OUTPUT / "final_lightgbm_sqrt.joblib")
    replay = model.scores(features)
    assert len(replay) == 10207
    np.testing.assert_allclose(replay, stored["lightgbm_sqrt_score"].to_numpy(), rtol=0, atol=1e-12)


def test_reloaded_fold_zero_cpu_model_reproduces_its_oof_scores(bundle):
    raw = ROOT / "data" / "erpsim" / "raw"
    source = pd.concat([load_run(raw, name)[0] for name in RUNS], ignore_index=True)
    truth = document_truth(source)
    fold_table = pd.read_parquet(OUTPUT / "folds.parquet").set_index("document_id")
    validation_ids = fold_table.index[fold_table["fold"].eq(0)]
    validation = source.loc[source.document_id.isin(validation_ids)].reset_index(drop=True)

    fitted_features = joblib.load(OUTPUT / "fold_0_features.joblib")
    validation_inputs = document_inputs(validation, fitted_features.transform(validation))
    model = joblib.load(OUTPUT / "fold_0_lightgbm_sqrt.joblib")
    replay = model.scores(validation_inputs)
    oof = pd.read_parquet(OUTPUT / "oof_scores.parquet")

    assert validation_inputs.index.equals(truth.loc[validation_ids].index.sort_values())
    assert len(replay) == len(validation_ids)
    np.testing.assert_allclose(replay, oof.loc[validation_inputs.index, "lightgbm_sqrt"], rtol=0, atol=1e-12)


@pytest.mark.skipif(
    not (ROOT / "data" / "erpsim" / "checkpoints" / "tabicl-classifier-v2-20260212.ckpt").is_file(),
    reason="TabICL checkpoint is unavailable",
)
def test_reloaded_tabicl_bundle_points_to_frozen_checkpoint_and_package_version(bundle):
    torch = pytest.importorskip("torch")
    if not torch.cuda.is_available():
        pytest.skip("TabICL replay needs the available CUDA runtime")
    import importlib.metadata

    model = joblib.load(OUTPUT / "final_tabicl_2.joblib")
    expected = (ROOT / "data" / "erpsim" / "checkpoints" / "tabicl-classifier-v2-20260212.ckpt").resolve()
    assert Path(model.checkpoint).resolve() == expected
    environment = bundle["environment"]["packages"]
    assert importlib.metadata.version("tabicl") == environment["tabicl"]

    # The frozen evaluation used 1,024-row prediction batches. TabICL's GPU
    # inference varies slightly with batch composition, so compare the same
    # original first batch instead of a differently composed 256-row sample.
    features = pd.read_parquet(OUTPUT / "fraud_3_features.parquet").iloc[:1024]
    predictions = pd.read_parquet(OUTPUT / "fraud_3_predictions.parquet").iloc[:1024]
    replay = model.scores(features)
    assert len(replay) == 1024
    np.testing.assert_allclose(
        replay, predictions["tabicl_2_score"].to_numpy(), rtol=0, atol=1e-5,
    )
