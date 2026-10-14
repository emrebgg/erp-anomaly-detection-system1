"""Post-freeze artifact checks for the locally produced account-v2 study."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import joblib

from erp_benchmark.pipeline import load_run
from erpsim_context import pipeline_v2 as pipeline
from erpsim_context.integrity_v2 import verify


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "erpsim_account_v2"


@pytest.fixture(scope="module")
def artifacts():
    if not (OUTPUT / "manifest.json").is_file():
        pytest.skip("account-v2 artifact bundle has not been frozen")
    # A present but invalid bundle must fail verification, not silently skip.
    report = verify(ROOT, OUTPUT)
    freeze = json.loads((OUTPUT / "freeze.json").read_text(encoding="utf-8"))
    return report, freeze


def _read_parquet(name):
    return pd.read_parquet(OUTPUT / name)


def test_frozen_bundle_counts_and_model_selection_recompute(artifacts):
    report, freeze = artifacts
    assert (report["development"]["rows"], report["development"]["documents"],
            report["development"]["positive_rows"], report["development"]["positive_documents"]) == (
                108545, 32558, 74, 18)
    assert (report["test"]["rows"], report["test"]["documents"],
            report["test"]["positive_rows"], report["test"]["positive_documents"]) == (
                37407, 10207, 86, 14)
    assert (report["normal_stress"]["rows"], report["normal_stress"]["documents"],
            report["normal_stress"]["positive_rows"], report["normal_stress"]["positive_documents"]) == (
                54677, 17087, 0, 0)

    truth = _read_parquet("development_truth.parquet")
    folds = _read_parquet("folds.parquet")
    oof = _read_parquet("oof_scores.parquet")
    row_oof = _read_parquet("row_oof_scores.parquet")
    assert folds.document_id.is_unique and len(folds) == len(truth) == 32558
    assert int(truth.is_fraud.sum()) == 18
    assert set(folds.fold) == {0, 1, 2}
    assert oof.index.is_unique and set(oof.index) == set(truth.index)
    assert row_oof.index.is_unique and len(row_oof) == 108545
    assert list(oof.columns) == pipeline.CANDIDATES
    assert list(row_oof.columns) == [name for name, spec in pipeline.SPECS.items() if spec[0] == "row"]
    assert np.isfinite(oof.to_numpy()).all() and np.isfinite(row_oof.to_numpy()).all()

    source_rows = []
    for run_name in pipeline.DEVELOPMENT:
        frame = load_run(ROOT / "data" / "erpsim" / "raw", run_name)[0]
        source_rows.append(frame[["document_id", "record_id"]])
    dev_rows = pd.concat(source_rows, ignore_index=True)
    fold_by_document = folds.set_index("document_id").fold
    aligned = dev_rows.document_id.map(fold_by_document)
    assert aligned.notna().all()
    assert len(dev_rows) == len(row_oof) and set(dev_rows.record_id) == set(row_oof.index)
    assert dev_rows.assign(fold=aligned).groupby("document_id").fold.nunique().eq(1).all()

    frozen_selection = json.loads((OUTPUT / "development_selection.json").read_text(encoding="utf-8"))
    assert frozen_selection["thresholds"] == report["thresholds"] == freeze["thresholds"]
    assert frozen_selection["oof_metrics"] == report["oof_metrics"] == freeze["oof_selections"]
    for candidate in pipeline.CANDIDATES:
        threshold, selection = pipeline.operating_point(truth.is_fraud, oof[candidate].to_numpy())
        assert threshold == pytest.approx(report["thresholds"][candidate])
        assert selection == report["oof_metrics"][candidate]
    selected = max(pipeline.CANDIDATES, key=lambda name: (
        report["oof_metrics"][name]["both_90_targets_met"], report["oof_metrics"][name]["f1"] or 0,
        report["oof_metrics"][name]["average_precision"] or 0,
        report["oof_metrics"][name]["precision"] or 0, name))
    assert report["selected_model"] == freeze["selected_model"] == selected
    prior, chosen = report["prior_oof"], report["oof_metrics"][selected]
    assert report["promotion_eligible"] == freeze["promotion_eligible"] == bool(
        chosen["f1"] >= prior["f1"] and chosen["average_precision"] >= prior["average_precision"]
        and chosen["tp"] >= prior["tp"])


@pytest.mark.parametrize("run_name,expected_rows,expected_docs,expected_positive_rows", [
    ("fraud_3", 37407, 10207, 86), ("normal_1", 54677, 17087, 0),
])
def test_stress_inputs_cover_source_and_replay_final_models(run_name, expected_rows, expected_docs,
                                                             expected_positive_rows, artifacts):
    report, _freeze = artifacts
    frame = load_run(ROOT / "data" / "erpsim" / "raw", run_name)[0]
    assert len(frame) == expected_rows
    assert frame.document_id.nunique() == expected_docs
    assert int(frame.is_fraud.sum()) == expected_positive_rows
    stored_predictions = _read_parquet(run_name + "_predictions.parquet")
    stored_rows = _read_parquet(run_name + "_row_predictions.parquet")
    assert stored_predictions.index.is_unique and set(stored_predictions.index) == set(frame.document_id)
    assert stored_rows.index.is_unique and set(stored_rows.index) == set(frame.record_id)

    for name, spec in pipeline.SPECS.items():
        kind = pipeline.input_key(spec)
        features = _read_parquet(f"{run_name}_{kind}_features.parquet")
        if spec[0] == "row":
            assert features.index.is_unique and set(features.index) == set(frame.record_id)
            assert features.index.name == "record_id"
            row_scores = joblib.load(OUTPUT / f"final_{name}.joblib").scores(features)
            saved_row_scores = stored_rows[name + "_score"].reindex(features.index)
            np.testing.assert_allclose(row_scores, saved_row_scores.to_numpy(), rtol=1e-12, atol=1e-12)
            for pool in ("max", "top2"):
                candidate = name + "_" + pool
                pooled = pipeline.pool_scores(frame, row_scores, pool).reindex(stored_predictions.index)
                np.testing.assert_allclose(pooled, stored_predictions[candidate + "_score"], rtol=1e-12, atol=1e-12)
                assert stored_predictions[candidate + "_flag"].equals(
                    stored_predictions[candidate + "_score"].ge(report["thresholds"][candidate]))
        else:
            assert features.index.is_unique and set(features.index) == set(frame.document_id)
            scores = joblib.load(OUTPUT / f"final_{name}.joblib").scores(features)
            np.testing.assert_allclose(scores, stored_predictions[name + "_score"].reindex(features.index),
                                       rtol=1e-12, atol=1e-12)
            assert stored_predictions[name + "_flag"].equals(
                stored_predictions[name + "_score"].ge(report["thresholds"][name]))
