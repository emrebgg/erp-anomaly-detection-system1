from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from payment_benchmark import pipeline
from payment_benchmark.metrics import evaluate, operating_point


def test_validation_cutoff_meets_target_only_with_at_least_ten_true_positives():
    y = np.array([1] * 10 + [0] * 30)
    scores = np.array([.8] * 10 + [.1] * 30)
    threshold, metrics = operating_point(y, scores)
    assert threshold == .8 and metrics["both_90_targets_met"]
    assert metrics["tp"] == 10 and metrics["fp"] == metrics["fn"] == 0
    assert not operating_point([1, 0], [.8, .1])[1]["both_90_targets_met"]


@pytest.mark.parametrize("y,scores", [([.2, 1], [.1, .9]), ([0, 1], [np.nan, .9]), ([0, 1], [-1, .9]),
    ([0, 1], [.2]), ([], [])])
def test_invalid_labels_scores_and_alignment_are_rejected(y, scores):
    with pytest.raises(ValueError):
        operating_point(y, scores)


def test_complete_negative_population_determines_precision_and_false_alarm_load():
    metric = evaluate([1, 0, 0, 0], [.8, .7, .1, .2], .5)
    assert (metric["tp"], metric["fp"], metric["fn"], metric["tn"]) == (1, 1, 0, 2)
    assert metric["precision"] == .5
    assert metric["false_alarms_per_10000_negatives"] == pytest.approx(10000 / 3)


class ToyLearner:
    def __init__(self, name, categorical):
        self.name = name

    def fit(self, data, target):
        assert data.index.equals(target.index)
        self.train_ids = data.index.tolist()
        return self

    def scores(self, data):
        assert not set(data.index) & set(self.train_ids)
        return data.V1.to_numpy()

    def save(self, path):
        joblib.dump(self, path)


def test_pipeline_freezes_validation_choice_before_any_test_prediction(monkeypatch, tmp_path):
    source_dir = tmp_path / "data/card_payments/raw"
    source_dir.mkdir(parents=True)
    source = source_dir / "creditcard.arff"
    source.write_text("synthetic fixture", encoding="utf8")
    (source_dir / "source_metadata.json").write_text("{}", encoding="utf8")
    (tmp_path / "code.py").write_text("# fixture", encoding="utf8")
    data = pd.DataFrame({name: np.arange(120, dtype=float) + ix for ix, name in enumerate(pipeline.FEATURE_COLUMNS)})
    data["Time"] = [1.] * 40 + [90000.] * 40 + [140000.] * 40
    data["Class"] = [int(i % 3 == 0) for i in range(120)]
    data["V1"] = np.where(data.Class, .8, .1)
    data.index.name = "row_id"
    monkeypatch.setattr(pipeline, "CODE", ["code.py"])
    monkeypatch.setattr(pipeline, "obtain", lambda root: source)
    monkeypatch.setattr(pipeline, "load_data", lambda path: data.copy())
    monkeypatch.setattr(pipeline, "DocumentLearner", ToyLearner)
    original_load = pipeline.joblib.load
    output = tmp_path / "bundle"
    # Test inference is the only code path loading persisted models in a fresh
    # run. Refuse it unless the validation selection is already frozen.
    def frozen_load(path):
        assert (output / "freeze.json").is_file()
        frozen = pipeline.read(output / "freeze.json")
        assert frozen["selected_model"] in pipeline.CANDIDATES
        return original_load(path)
    monkeypatch.setattr(pipeline.joblib, "load", frozen_load)
    report = pipeline.run(tmp_path, output)
    assert report["test_metrics"][report["selected_model"]]["tp"] == 13
    assert report["test_metrics"][report["selected_model"]]["fp"] == 0
    assert report["erp_performance"] is report["legal_compliance"] is None
    assert "Time" not in report["feature_columns"] and "Class" not in report["feature_columns"]
    assert pipeline.run(tmp_path, output)["analysis_id"] == report["analysis_id"]
    changed = output / "test_predictions.parquet"
    changed.write_bytes(b"changed")
    with pytest.raises(ValueError, match="artifact differs"):
        pipeline.verify(tmp_path, output)


def test_partial_model_checkpoint_rejects_modified_training_values(monkeypatch, tmp_path):
    x = pd.DataFrame({"V1": [.1, .8]}, index=[0, 1])
    y = pd.Series([0, 1], index=x.index)
    x.to_parquet(tmp_path / "train_features.parquet")
    y.to_frame("Class").to_parquet(tmp_path / "train_truth.parquet")
    state = {}
    monkeypatch.setattr(pipeline, "DocumentLearner", ToyLearner)
    pipeline.fit(pipeline.CANDIDATES[0], x, y, tmp_path, state)
    (tmp_path / "train_features.parquet").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checkpoint differs"):
        pipeline.fit(pipeline.CANDIDATES[0], x, y, tmp_path, state)
