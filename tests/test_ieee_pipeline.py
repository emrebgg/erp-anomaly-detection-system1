import joblib
import numpy as np
import pandas as pd
import pytest

from ieee_benchmark import pipeline
from ieee_benchmark.integrity import verify


class ToyLearner:
    def __init__(self, name, categorical):
        self.name, self.categorical = name, list(categorical)

    def fit(self, features, labels):
        assert features.index.equals(labels.index)
        assert not set(features.columns) & {"isFraud", "TransactionID", "TransactionDT"}
        self.train_index = features.index.tolist()
        self.columns = list(features.columns)
        return self

    def scores(self, features):
        assert not set(features.index) & set(self.train_index)
        assert list(features.columns) == self.columns
        return features.V1.to_numpy(dtype=float)

    def save(self, path):
        joblib.dump(self, path)


def fixture_source(tmp_path, monkeypatch):
    source_dir = tmp_path / "data/ieee/raw"
    source_dir.mkdir(parents=True)
    source = source_dir / "ieee.arff"
    source.write_text("synthetic fixture, not a real performance evaluation", encoding="utf8")
    (source_dir / "source_metadata.json").write_text("{}", encoding="utf8")
    (tmp_path / "bound_code.py").write_text("# fixture dependency\n", encoding="utf8")
    labels = np.asarray([int(i % 3 == 0) for i in range(120)])
    frame = pd.DataFrame({"TransactionDT": [10 + i for i in range(40)]
                         + [10 + 120 * 86400 + i for i in range(40)]
                         + [10 + 150 * 86400 + i for i in range(40)],
                          "isFraud": labels, "V1": np.where(labels, .8, .1),
                          "V2": np.arange(120, dtype=float), "card1": [1.] * 120})
    frame.index.name = "row_id"
    monkeypatch.setattr(pipeline, "CODE", ["bound_code.py"])
    monkeypatch.setattr(pipeline, "obtain", lambda root: source)
    monkeypatch.setattr(pipeline, "load_data", lambda path: frame.copy())
    monkeypatch.setattr(pipeline, "IeeeLearner", ToyLearner)
    monkeypatch.setattr(pipeline.subprocess, "check_output", lambda *args, **kwargs: "Mock GPU, 16384 MiB, mock driver")
    return frame, source


def test_models_features_ensembles_and_policies_freeze_before_first_test_transform_or_score(tmp_path, monkeypatch):
    frame, _ = fixture_source(tmp_path, monkeypatch)
    output = tmp_path / "bundle"
    original_transform = pipeline.IeeeFeatures.transform
    original_scores = ToyLearner.scores
    events = []

    def assert_frozen():
        assert (output / "freeze.json").is_file()
        frozen = pipeline.read(output / "freeze.json")
        assert frozen["candidates"] == pipeline.CANDIDATES + list(pipeline.ENSEMBLES)
        assert set(frozen["selections"]) == set(pipeline.MODES)
        assert len(frozen["model_sha256"]) == len(pipeline.CANDIDATES) + 1
        assert frozen["ensembles"] == pipeline.ENSEMBLES
        assert set(frozen["feature_schema"]["categorical"]) == {"card1"}

    def guarded_transform(builder, values):
        if len(values) and values.index.min() >= 80:
            assert_frozen()
            events.append("test_transform")
        return original_transform(builder, values)

    def guarded_scores(model, values):
        if values.index.min() >= 80:
            assert_frozen()
            events.append("test_score:" + model.name)
        return original_scores(model, values)

    monkeypatch.setattr(pipeline.IeeeFeatures, "transform", guarded_transform)
    monkeypatch.setattr(ToyLearner, "scores", guarded_scores)
    report = pipeline.run(tmp_path, output)
    assert events == ["test_transform"] + ["test_score:" + name for name in pipeline.CANDIDATES]
    assert report["erp_performance"] is report["legal_compliance"] is None
    assert report["primary_policy"] == "balanced80" and report["system2_used"] is False
    assert report["split_summary"]["rows"]["test"] == 40
    for mode in pipeline.MODES:
        metric = report["test_metrics"][mode]
        assert (metric["tp"], metric["fp"], metric["fn"], metric["tn"]) == (13, 0, 0, 27)
        assert metric["records"] == 40
        assert report["selections"][mode]["feasible"]
    assert set(report["candidate_test_metrics"]) == set(pipeline.CANDIDATES + list(pipeline.ENSEMBLES))
    truth = pd.read_parquet(output / "test_truth.parquet")
    pd.testing.assert_series_equal(truth.isFraud, frame.loc[80:, "isFraud"])
    scores = pd.read_parquet(output / "test_scores.parquet")
    assert scores.index.equals(truth.index)
    pd.testing.assert_series_equal(scores.mean_all, scores[pipeline.CANDIDATES].mean(axis=1), check_names=False)
    pd.testing.assert_series_equal(scores.max_all, scores[pipeline.CANDIDATES].max(axis=1), check_names=False)
    original_identity = report["analysis_id"]
    monkeypatch.setattr(pipeline, "obtain", lambda root: pytest.fail("Completed bundle must verify without network"))
    assert pipeline.run(tmp_path, output)["analysis_id"] == original_identity
    assert verify(tmp_path, output)["analysis_id"] == original_identity
    (output / "test_scores.parquet").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="artifact changed"):
        verify(tmp_path, output)


def test_dependency_change_during_fit_prevents_freeze_and_test_inference(tmp_path, monkeypatch):
    fixture_source(tmp_path, monkeypatch)
    output = tmp_path / "bundle"
    original_fit = ToyLearner.fit
    original_scores = ToyLearner.scores
    def changed_fit(model, features, labels):
        result = original_fit(model, features, labels)
        (tmp_path / "bound_code.py").write_text("# changed during fitting\n", encoding="utf8")
        return result
    def no_test_scores(model, features):
        assert features.index.max() < 80
        return original_scores(model, features)
    monkeypatch.setattr(ToyLearner, "fit", changed_fit)
    monkeypatch.setattr(ToyLearner, "scores", no_test_scores)
    with pytest.raises(ValueError, match="dependency changed"):
        pipeline.run(tmp_path, output)
    assert not (output / "freeze.json").exists()
    assert not (output / "test_scores.parquet").exists()


def test_registered_input_checkpoint_rejects_changed_training_values(tmp_path):
    features = pipeline.IeeeFeatures()
    transformed = features.fit_transform(pd.DataFrame({"V1": [1., 2.]}))
    tables = {"train_features.parquet": transformed}
    state = {}
    pipeline.store_inputs(tmp_path, tables, features, state)
    changed = {"train_features.parquet": pd.DataFrame({"V1": [1., 99.]})}
    with pytest.raises(AssertionError):
        pipeline.store_inputs(tmp_path, changed, features, state)
    (tmp_path / "train_features.parquet").write_bytes(b"altered bytes")
    with pytest.raises(ValueError, match="checkpoint changed"):
        pipeline.store_inputs(tmp_path, tables, features, state)


def test_incomplete_or_unregistered_outputs_are_preserved(tmp_path, monkeypatch):
    fixture_source(tmp_path, monkeypatch)
    output = tmp_path / "bundle"
    output.mkdir()
    marker = output / "unknown.bin"
    marker.write_bytes(b"preserve me")
    with pytest.raises(ValueError, match="Preserve unregistered"):
        pipeline.run(tmp_path, output)
    assert marker.read_bytes() == b"preserve me"
