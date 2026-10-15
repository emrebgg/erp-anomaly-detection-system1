"""Synthetic checkpoint and resume tests for ERPsim v5; never load real outcomes."""

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

import erpsim_context.pipeline_v5 as pipeline
from anomaly_recognition.integrity import sha256, write_json
from erpsim_context.models_v5 import CANDIDATES, PARAMETERS


class SavedModel:
    def __init__(self, name, columns, categorical, rows, positives):
        self.name = name
        self.columns = list(columns)
        self.categorical = list(categorical)
        self.training_rows = rows
        self.training_positives = positives

    def scores(self, inputs):
        return np.full(len(inputs), 0.8, dtype=float)


class FakeContext:
    def schema(self):
        return {"document": {"categorical": [], "numeric": ["amount"]}}

    def document_inputs(self, frame):
        return pd.DataFrame(
            {"amount": np.arange(len(frame), dtype=float)},
            index=pd.Index(frame.document_id.astype(str), name="document_id"),
        )


def _training_data():
    data = pd.DataFrame(
        {"category": ["a", "b", "a"], "amount": [0.0, np.nan, 4.0]},
        index=pd.Index(["normal_2:d1", "fraud_1:d2", "fraud_2:d3"], name="document_id"),
    )
    data.attrs["categorical"] = ["category"]
    return data


def _write_fit_checkpoint(output, data=None, target=None, name=None):
    output.mkdir(parents=True, exist_ok=True)
    data = data if data is not None else _training_data()
    target = target if target is not None else pd.Series([0, 1, 0], index=data.index, dtype=int)
    name = name or CANDIDATES[0]
    prefix = "fold_0"
    key = f"{prefix}_{name}"
    input_path = output / f"{prefix}_training_features.parquet"
    data.to_parquet(input_path)
    model_path = output / f"{key}.joblib"
    model = SavedModel(name, data.columns, data.attrs["categorical"], len(data), int(np.asarray(target).sum()))
    joblib.dump(model, model_path)
    record = {"stage": prefix, "candidate": name, "training_documents": len(data),
              "positive_documents": int(np.asarray(target).sum()), "feature_schema": {}}
    state = {key: {"model_sha256": sha256(model_path), "input_sha256": sha256(input_path),
                   "target_sha256": hashlib.sha256(np.asarray(target, dtype=np.int8).tobytes()).hexdigest(),
                   "seconds": 0.25, "fit": record}}
    write_json(output / "fit_progress.json", state)
    return data, target, model_path, input_path


def test_fit_checkpoint_reuses_model_without_fitting(monkeypatch, tmp_path):
    output = tmp_path / "partial"
    data, target, _model_path, _input_path = _write_fit_checkpoint(output)

    def forbidden_fit(*_args, **_kwargs):
        raise AssertionError("a matching checkpoint must be reused")

    monkeypatch.setattr(pipeline, "DocumentLearner", forbidden_fit)
    timing, fits = {}, []
    model = pipeline.fit_model(CANDIDATES[0], data, target, output, "fold_0", timing, fits)
    assert isinstance(model, SavedModel)
    assert timing["fold_0_" + CANDIDATES[0]] == 0.25
    assert len(fits) == 1


@pytest.mark.parametrize("mutation", ["input", "target", "schema", "target_index"])
def test_fit_checkpoint_rejects_changed_inputs(monkeypatch, tmp_path, mutation):
    output = tmp_path / "partial"
    data, target, _model_path, input_path = _write_fit_checkpoint(output)
    if mutation == "input":
        cached = pd.read_parquet(input_path)
        cached.loc[cached.index[0], "amount"] = 7.0
        cached.to_parquet(input_path)
    elif mutation == "target":
        target.iloc[0] = 1
    elif mutation == "schema":
        data.attrs["categorical"] = []
    else:
        target.index = target.index[::-1]
    monkeypatch.setattr(pipeline, "DocumentLearner", lambda *_args, **_kwargs: pytest.fail("must reject"))
    with pytest.raises(ValueError):
        pipeline.fit_model(CANDIDATES[0], data, target, output, "fold_0", {}, [])


def test_fit_rejects_unregistered_partial_model(tmp_path):
    output = tmp_path / "partial"
    output.mkdir()
    data = _training_data()
    joblib.dump(SavedModel(CANDIDATES[0], data.columns, data.attrs["categorical"], 3, 1),
                output / f"fold_0_{CANDIDATES[0]}.joblib")
    data.to_parquet(output / "fold_0_training_features.parquet")
    with pytest.raises(ValueError, match="unregistered partial model"):
        pipeline.fit_model(CANDIDATES[0], data, pd.Series([0, 1, 0], index=data.index),
                           output, "fold_0", {}, [])


@pytest.mark.parametrize("section", ["source_sha256", "code_sha256"])
def test_partial_resume_rejects_changed_source_or_code(tmp_path, section):
    root = tmp_path / "root"
    root.mkdir()
    source = root / "input.bin"
    source.write_bytes(b"frozen")
    plan = {"source_sha256": {}, "code_sha256": {}, "model_parameters": PARAMETERS,
            "candidates": CANDIDATES}
    plan[section]["input.bin"] = sha256(source)
    output = tmp_path / "partial"
    output.mkdir()
    pipeline.check_partial(root, output, plan)
    source.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Partial experiment input changed"):
        pipeline.check_partial(root, output, plan)


def test_run_rejects_existing_partial_plan_that_differs(tmp_path, monkeypatch):
    root, output = tmp_path / "root", tmp_path / "partial"
    root.mkdir()
    output.mkdir()
    write_json(output / "plan.json", {"seed": 999, "code_sha256": {}, "source_sha256": {},
                                       "model_parameters": PARAMETERS, "candidates": CANDIDATES})
    monkeypatch.setattr(pipeline, "parent_binding", lambda _root: ({}, []))
    monkeypatch.setattr(pipeline, "bind_files", lambda _root, _names: {})
    with pytest.raises(ValueError, match="Partial experiment plan differs"):
        pipeline.run(root, output)


@pytest.mark.parametrize("section", ["model_sha256", "development_sha256"])
def test_partial_resume_rejects_changed_frozen_artifact(tmp_path, section):
    root, output = tmp_path / "root", tmp_path / "partial"
    root.mkdir()
    output.mkdir()
    artifact_name = "final_model.joblib" if section == "model_sha256" else "development_truth.parquet"
    artifact = output / artifact_name
    artifact.write_bytes(b"frozen artifact")
    plan = {"source_sha256": {}, "code_sha256": {}, "model_parameters": PARAMETERS,
            "candidates": CANDIDATES}
    freeze = {**plan, "model_sha256": {}, "development_sha256": {}}
    freeze[section][artifact_name] = sha256(artifact)
    write_json(output / "freeze.json", freeze)
    assert pipeline.check_partial(root, output, plan) == freeze
    artifact.write_bytes(b"changed artifact")
    with pytest.raises(ValueError, match="Partial frozen artifact changed"):
        pipeline.check_partial(root, output, plan)


def test_save_features_reuses_identical_cache_and_rejects_mismatch(tmp_path):
    data = _training_data()
    path = tmp_path / "features.parquet"
    pipeline.save_features(data, path)
    original = path.read_bytes()
    pipeline.save_features(data.copy(), path)
    assert path.read_bytes() == original
    changed = data.copy()
    changed.loc[changed.index[0], "amount"] = 99.0
    with pytest.raises(AssertionError):
        pipeline.save_features(changed, path)
    assert path.read_bytes() == original


def test_frozen_evaluate_scores_synthetic_stress_without_refitting(tmp_path, monkeypatch):
    root, output = tmp_path / "root", tmp_path / "frozen"
    root.mkdir()
    output.mkdir()
    parent = root / pipeline.PARENT
    parent.mkdir(parents=True)
    joblib.dump((FakeContext(), None), parent / "final_features.joblib")
    benchmark = root / "outputs" / "erpsim_advanced" / "benchmark.json"
    benchmark.parent.mkdir(parents=True)
    benchmark.write_text(json.dumps({
        "development": {"selected": {"document": "old"},
                        "metrics": {"document": {"old": {"f1": 0.1, "average_precision": 0.1, "tp": 1}}}},
        "results": {"document": {"tp": 1, "fp": 1, "fn": 1, "tn": 1}},
    }), encoding="utf-8")

    plan = {"version": pipeline.VERSION, "code_sha256": {}, "source_sha256": {},
            "model_parameters": PARAMETERS, "candidates": CANDIDATES}
    write_json(output / "plan.json", plan)
    model_hashes = {}
    for name in CANDIDATES:
        path = output / f"final_{name}.joblib"
        joblib.dump(SavedModel(name, ["amount"], [], 3, 1), path)
        model_hashes[path.name] = sha256(path)
    truth_path = output / "development_truth.parquet"
    pd.DataFrame({"is_fraud": [True], "positive_scenarios": [["synthetic"]]},
                 index=pd.Index(["normal_2:d1"], name="document_id")).to_parquet(truth_path)
    freeze = {**plan, "selected_model": CANDIDATES[0], "thresholds": {name: 0.5 for name in CANDIDATES},
              "fitted_classifiers": [], "parent_analyses": {}, "oof_selections": {},
              "promotion_eligible": False, "prior_oof": {}, "document_schema": {"categorical": [], "numeric": ["amount"]},
              "development": {"rows": 1, "documents": 1, "positive_rows": 1, "positive_documents": 1,
                              "runs": [], "folds": []},
              "timing_seconds": {}, "environment": {},
              "model_sha256": model_hashes, "development_sha256": {truth_path.name: sha256(truth_path)}}
    write_json(output / "freeze.json", freeze)

    frame = pd.DataFrame({"document_id": ["fraud_3:d1", "fraud_3:d2"],
                          "Label": ["SyntheticFraud", "NonFraud"], "is_fraud": [True, False]})
    def synthetic_truth(part):
        return pd.DataFrame({"is_fraud": part.is_fraud.to_numpy(),
                             "positive_scenarios": [["synthetic"] if value else [] for value in part.is_fraud]},
                            index=pd.Index(part.document_id.astype(str), name="document_id"))

    monkeypatch.setattr(pipeline, "load_run", lambda *_args: (frame.copy(), [], []))
    monkeypatch.setattr(pipeline, "document_truth", synthetic_truth)
    monkeypatch.setattr(pipeline, "finish", lambda _root, _output, report: report)
    monkeypatch.setattr(pipeline.DocumentLearner, "fit", lambda *_args, **_kwargs: pytest.fail("frozen evaluation refit"))
    report = pipeline.evaluate(root, output, freeze)
    assert report["selected_model"] == CANDIDATES[0]
    assert report["test"]["documents"] == 2
    assert report["normal_stress"]["documents"] == 2
    assert report["test"]["model_metrics"][CANDIDATES[0]]["tp"] == 1
