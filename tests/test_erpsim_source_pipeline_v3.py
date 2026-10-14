"""Synthetic tests for source-schema ERPsim v3 model inputs and protocol."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from anomaly_recognition.integrity import bind_files, sha256, write_json
from erpsim_context import models_v2, pipeline_v3 as pipeline
from erpsim_context.models_v3 import SourceLearner


def test_source_learner_maps_numeric_missing_values_to_legacy_catboost_sentinel(monkeypatch):
    captured = {}

    class FakeCatBoost:
        classes_ = np.array([0, 1])

        def __init__(self, **_kwargs):
            pass

        def fit(self, frame, _labels, *, cat_features):
            captured["fit"] = frame.copy()
            captured["categories"] = list(cat_features)

        def predict_proba(self, frame):
            captured["score"] = frame.copy()
            return np.tile([0.8, 0.2], (len(frame), 1))

    monkeypatch.setattr(models_v2, "CatBoostClassifier", FakeCatBoost)
    learner = SourceLearner("catboost_sqrt", ["src_category"])
    features = pd.DataFrame({
        "src_category": ["vendor-A", None, "vendor-B", "vendor-A"],
        "src_amount": [np.nan, 5.0, np.inf, 8.0],
        "src_ratio": [0.0, np.nan, 0.5, 1.0],
    })
    # Infinity remains invalid through the common numeric validation.
    with pytest.raises(ValueError, match="infinity"):
        learner.fit(features, [0, 1, 0, 1])

    features.loc[2, "src_amount"] = 6.0
    learner.fit(features, [0, 1, 0, 1])
    assert captured["categories"] == ["src_category"]
    assert captured["fit"].loc[0, "src_amount"] == -999999.0
    assert captured["fit"].loc[1, "src_ratio"] == -999999.0
    assert captured["fit"].loc[1, "src_category"] == "__MISSING__"
    np.testing.assert_allclose(learner.scores(features), 0.2)
    assert captured["score"].loc[0, "src_amount"] == -999999.0
    assert captured["score"].loc[1, "src_ratio"] == -999999.0


def test_source_learner_is_catboost_only():
    with pytest.raises(ValueError, match="CatBoost only"):
        SourceLearner("lightgbm_native", [])


def test_synthetic_v3_run_freezes_four_learners_and_covers_six_oof_candidates(tmp_path, monkeypatch):
    root = tmp_path / "project"
    output = root / "outputs" / "synthetic-v3"
    root.mkdir()
    (root / "synthetic-source.txt").write_text("fixture\n", encoding="utf-8")
    for relative in pipeline.CODE:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic bound code\n", encoding="utf-8")
    baseline = root / "outputs" / "erpsim_advanced" / "benchmark.json"
    baseline.parent.mkdir(parents=True)
    write_json(baseline, {"development": {"metrics": {"document": {"prior": {
        "f1": 0.0, "average_precision": 0.0, "tp": 0,
    }}}, "selected": {"document": "prior"}},
        "results": {"document": {"tp": 0, "fp": 0, "fn": 0, "tn": 0}}})

    dev_frames = []
    for run_name in pipeline.DEVELOPMENT:
        records = []
        for doc_number in range(3):
            doc_id = f"{run_name}:doc-{doc_number}"
            for row in range(2):
                fraud = doc_number == 0 and row == 0
                records.append({"document_id": doc_id, "record_id": f"{doc_id}:row-{row}",
                                "is_fraud": fraud, "Label": "Fraud" if doc_number == 0 else "NonFraud"})
        dev_frames.append(pd.DataFrame(records))
    stress = {
        name: pd.DataFrame([
            {"document_id": f"{name}:doc-{doc}", "record_id": f"{name}:doc-{doc}:row-{row}",
             "is_fraud": fraud and row == 0, "Label": "Fraud" if fraud else "NonFraud"}
            for doc in range(2) for row in range(2)
        ])
        for name, fraud in (("fraud_3", True), ("normal_1", False))
    }
    load_calls = []

    def fake_load_run(_raw, name):
        load_calls.append(name)
        if name in stress:
            freeze_path = output / "freeze.json"
            assert freeze_path.is_file(), "stress data loaded before the v3 model freeze"
            freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
            assert set(freeze["model_sha256"]) >= {f"final_{name}.joblib" for name in pipeline.SPECS}
            for model_name, digest in freeze["model_sha256"].items():
                assert sha256(output / model_name) == digest
            return stress[name].copy(), {}
        return dev_frames[pipeline.DEVELOPMENT.index(name)].copy(), {}

    monkeypatch.setattr(pipeline, "source_files", lambda _root: ["synthetic-source.txt"])
    monkeypatch.setattr(pipeline, "load_run", fake_load_run)
    monkeypatch.setattr(pipeline, "folds", lambda truth: np.arange(len(truth)) % 3)

    class FakeLearner:
        def __init__(self, *args):
            pass

        def fit(self, _x, _y):
            return self

        def scores(self, data):
            return np.linspace(0.1, 0.9, len(data))

        def save(self, path):
            Path(path).write_bytes(b"synthetic model")

    class FakeSourceFeatures:
        def schema(self):
            cols = {"categorical": ["src_category"], "numeric": ["src_amount"]}
            return {"row": cols, "document": cols}

    class FakeAccountFeatures:
        def schema(self):
            return {"row": {"categorical": [], "numeric": ["account_numeric"]},
                    "document": {"categorical": [], "numeric": ["account_doc_numeric"]}}

    monkeypatch.setattr(pipeline, "Learner", FakeLearner)
    monkeypatch.setattr(pipeline, "fit_features", lambda *_: (FakeSourceFeatures(), FakeAccountFeatures()))

    def fake_inputs(frame, _source, _account):
        documents = sorted(frame.document_id.unique())
        return {
            "row_context": pd.DataFrame({"src_amount": np.arange(len(frame))}, index=frame.index),
            "row_account": pd.DataFrame({"src_amount": np.arange(len(frame)), "account_numeric": 1.0}, index=frame.index),
            "document_context": pd.DataFrame({"src_amount": np.arange(len(documents))}, index=documents),
            "document_account": pd.DataFrame({"src_amount": np.arange(len(documents)), "account_doc_numeric": 1.0}, index=documents),
        }

    monkeypatch.setattr(pipeline, "make_inputs", fake_inputs)
    monkeypatch.setattr(pipeline, "categorical_columns", lambda *_: ["src_category"])
    monkeypatch.setattr(pipeline, "operating_point", lambda *_: (0.5, {
        "both_90_targets_met": False, "f1": 0.5, "average_precision": 0.5, "precision": 0.5, "tp": 1,
    }))
    monkeypatch.setattr(pipeline, "metrics", lambda *_: {"f1": 0.5})
    monkeypatch.setattr(pipeline.joblib, "dump", lambda _value, path, **_kwargs: Path(path).write_bytes(b"features"))
    monkeypatch.setattr(pipeline.joblib, "load", lambda _path: FakeLearner())

    pipeline.run(root, output)

    assert pipeline.VERSION == "erpsim_source_v3"
    assert len(pipeline.SPECS) == 4 and len(pipeline.CANDIDATES) == 6
    assert load_calls == [*pipeline.DEVELOPMENT, "fraud_3", "normal_1"]
    oof = pd.read_parquet(output / "oof_scores.parquet")
    row_oof = pd.read_parquet(output / "row_oof_scores.parquet")
    assert oof.shape == (9, 6) and list(oof.columns) == pipeline.CANDIDATES
    assert row_oof.shape == (18, 2)
    assert np.isfinite(oof.to_numpy()).all() and np.isfinite(row_oof.to_numpy()).all()
