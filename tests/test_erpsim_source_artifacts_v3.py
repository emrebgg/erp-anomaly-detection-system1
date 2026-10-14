"""End-to-end checks for the optional, frozen source-schema v3 artifact."""

import json
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from erp_benchmark.pipeline import load_run
from erpsim_context.documents import document_truth
from erpsim_context.integrity_v2 import verify
from erpsim_context.pipeline import metrics, operating_point
from erpsim_context.pipeline_v3 import CANDIDATES, SPECS, pool_scores
from erpsim_context.source_features_v3 import PREFIX, SOURCE_CATEGORICAL


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "erpsim_source_v3_complete"
MANIFEST = OUTPUT / "manifest.json"
pytestmark = pytest.mark.skipif(not MANIFEST.is_file(), reason="source v3 artifact is not frozen")


@pytest.fixture(scope="module")
def artifact():
    report = verify(ROOT, OUTPUT)
    freeze = json.loads((OUTPUT / "freeze.json").read_text(encoding="utf-8"))
    selection = json.loads((OUTPUT / "development_selection.json").read_text(encoding="utf-8"))
    return report, freeze, selection


def _safe(name):
    import re
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def test_frozen_source_v3_report_freeze_and_selection_match_development_only(artifact):
    report, freeze, selection = artifact
    assert report["version"] == "erpsim_source_v3"
    assert report["selected_model"] == freeze["selected_model"] == selection["selected_model"]
    assert report["thresholds"] == freeze["thresholds"] == selection["thresholds"]
    assert report["candidates"] == CANDIDATES
    assert set(report["learner_specs"]) == set(SPECS)
    assert len(SPECS) == 4 and len(CANDIDATES) == 6

    truth = pd.read_parquet(OUTPUT / "development_truth.parquet")
    scores = pd.read_parquet(OUTPUT / "oof_scores.parquet")
    assert truth.index.equals(scores.index)
    assert list(scores.columns) == CANDIDATES
    thresholds, summaries = {}, {}
    for candidate in CANDIDATES:
        thresholds[candidate], summaries[candidate] = operating_point(
            truth.is_fraud, scores[candidate].to_numpy())
        assert thresholds[candidate] == pytest.approx(selection["thresholds"][candidate], abs=1e-12)
        for key in ("tp", "fp", "fn", "tn", "records", "alarms"):
            assert summaries[candidate][key] == selection["oof_metrics"][candidate][key]
    selected = max(CANDIDATES, key=lambda name: (
        summaries[name]["both_90_targets_met"], summaries[name]["f1"] or 0,
        summaries[name]["average_precision"] or 0, summaries[name]["precision"] or 0, name))
    assert selected == report["selected_model"]
    assert report["oof_metrics"] == selection["oof_metrics"]


def test_frozen_schema_excludes_labels_metadata_and_keeps_source_codes_nominal(artifact):
    report, freeze, _selection = artifact
    row_schema, doc_schema = freeze["row_schema"], freeze["document_schema"]
    expected_categories = [PREFIX + _safe(name) for name in SOURCE_CATEGORICAL]
    assert row_schema["categorical"] == expected_categories
    assert len(row_schema["categorical"]) == 42
    assert len(row_schema["categorical"]) + len(row_schema["numeric"]) == 124
    assert len(doc_schema["categorical"]) + len(doc_schema["numeric"]) == 412
    assert "src_vendor" in row_schema["categorical"] and "src_material" in row_schema["categorical"]
    assert "src_vendor" not in row_schema["numeric"] and "src_material" not in row_schema["numeric"]
    assert row_schema["categorical"] == report["row_schema"]["categorical"]
    assert doc_schema["categorical"] == report["document_schema"]["categorical"]

    forbidden = {"label", "is_fraud", "fraud", "document_id", "record_id", "source_row",
                 "belegnummer", "position", "transaktionsart", "erfassungsuhrzeit"}
    for schema in (row_schema, doc_schema):
        columns = schema["categorical"] + schema["numeric"]
        assert all(name.startswith(PREFIX) for name in columns)
        assert not any(name.removeprefix(PREFIX).lower() in forbidden for name in columns)
        assert set(schema["categorical"]).isdisjoint(schema["numeric"])


@pytest.mark.parametrize("run_name", ["fraud_3", "normal_1"])
def test_stress_feature_artifacts_have_complete_rows_documents_and_fixed_widths(artifact, run_name):
    report, freeze, _selection = artifact
    summary = report["test"] if run_name == "fraud_3" else report["normal_stress"]
    expected_rows = summary["rows"]
    expected_docs = summary["documents"]
    shapes = {"row_context": 124, "row_account": 187,
              "document_context": 412, "document_account": 622}
    account_schema = freeze["account_schema"]
    expected_columns = {
        "row_context": freeze["row_schema"]["categorical"] + freeze["row_schema"]["numeric"],
        "row_account": (freeze["row_schema"]["categorical"] + freeze["row_schema"]["numeric"] +
                        account_schema["row"]["numeric"]),
        "document_context": freeze["document_schema"]["categorical"] + freeze["document_schema"]["numeric"],
        "document_account": (freeze["document_schema"]["categorical"] + freeze["document_schema"]["numeric"] +
                             account_schema["document"]["numeric"]),
    }
    for suffix, width in shapes.items():
        features = pd.read_parquet(OUTPUT / f"{run_name}_{suffix}_features.parquet")
        assert features.shape == (expected_rows if suffix.startswith("row") else expected_docs, width)
        assert features.columns.is_unique
        assert list(features.columns) == expected_columns[suffix]
        assert not np.isinf(features.select_dtypes(include=["number"]).to_numpy(dtype=float)).any()


@pytest.mark.parametrize("run_name", ["fraud_3", "normal_1"])
def test_final_models_replay_all_saved_stress_matrices_and_pooled_flags(artifact, run_name):
    report, freeze, _selection = artifact
    summary = report["test"] if run_name == "fraud_3" else report["normal_stress"]
    frame, _categorical, _numeric = load_run(ROOT / "data" / "erpsim" / "raw", run_name)
    truth = document_truth(frame)
    saved_truth = pd.read_parquet(OUTPUT / f"{run_name}_truth.parquet")
    assert truth.index.equals(saved_truth.index)
    pd.testing.assert_series_equal(truth.is_fraud, saved_truth.is_fraud, check_names=False)
    assert len(frame) == summary["rows"]
    assert len(truth) == summary["documents"]
    assert int(frame.is_fraud.sum()) == summary["positive_rows"]
    assert int(truth.is_fraud.sum()) == summary["positive_documents"]

    predictions = pd.read_parquet(OUTPUT / f"{run_name}_predictions.parquet")
    row_predictions = pd.read_parquet(OUTPUT / f"{run_name}_row_predictions.parquet")
    assert predictions.index.equals(truth.index)
    assert row_predictions.index.equals(pd.Index(frame.record_id, name="record_id"))
    for model_name, spec in SPECS.items():
        input_name = spec[0] + ("_account" if spec[1] else "_context")
        features = pd.read_parquet(OUTPUT / f"{run_name}_{input_name}_features.parquet")
        if spec[0] == "row":
            assert features.index.equals(row_predictions.index)
        else:
            assert features.index.equals(truth.index)
        learner = __import__("joblib").load(OUTPUT / f"final_{model_name}.joblib")
        raw_scores = learner.scores(features)
        del learner
        if spec[0] == "document":
            pooled = {model_name: pd.Series(raw_scores, index=features.index)}
        else:
            assert len(raw_scores) == len(frame)
            np.testing.assert_allclose(row_predictions[model_name + "_score"], raw_scores,
                                       rtol=0, atol=1e-12)
            pooled = {model_name + "_" + rule: pool_scores(frame, raw_scores, rule)
                      for rule in ("max", "top2")}
        for candidate, score in pooled.items():
            aligned = score.reindex(truth.index)
            stored = predictions[candidate + "_score"]
            assert aligned.notna().all()
            np.testing.assert_allclose(aligned.to_numpy(), stored.to_numpy(), rtol=0, atol=1e-12)
            flags = stored.to_numpy() >= freeze["thresholds"][candidate]
            np.testing.assert_array_equal(flags, predictions[candidate + "_flag"].astype(bool).to_numpy())
            observed = metrics(truth.is_fraud, stored.to_numpy(), freeze["thresholds"][candidate])
            for key in ("tp", "fp", "fn", "tn", "records", "alarms"):
                assert observed[key] == summary["model_metrics"][candidate][key]


def test_manifest_verification_rejects_artifact_corruption_without_touching_frozen_bundle(artifact, tmp_path):
    _report, _freeze, _selection = artifact
    damaged = tmp_path / "erpsim_source_v3"
    try:
        shutil.copytree(OUTPUT, damaged, copy_function=os.link)
    except OSError:
        shutil.rmtree(damaged, ignore_errors=True)
        shutil.copytree(OUTPUT, damaged)
    target = damaged / "fraud_3_predictions.parquet"
    contents = target.read_bytes()
    target.unlink()
    target.write_bytes(contents + b"tampered")
    with pytest.raises(ValueError, match="artifact differs"):
        verify(ROOT, damaged)
    verify(ROOT, OUTPUT)
