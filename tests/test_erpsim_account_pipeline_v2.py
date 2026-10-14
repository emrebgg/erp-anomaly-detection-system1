"""Synthetic regression tests for the account-aware ERPsim pipeline."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from anomaly_recognition.integrity import bind_files, json_bytes, sha256, write_json
from erpsim_context import pipeline_v2 as pipeline
from erpsim_context.integrity_v2 import verify


def _instances():
    return pd.DataFrame({
        "document_id": ["d1", "d1", "d1", "d2", "d3", "d3"],
        "row": range(6),
    })


@pytest.mark.parametrize("rule", ["max", "top2"])
def test_pooling_is_label_independent_renaming_and_row_order_invariant(rule):
    frame = _instances()
    scores = np.array([0.2, 0.9, 0.5, 0.3, 0.1, 0.4])
    expected = pipeline.pool_scores(frame, scores, rule)

    changed = frame.iloc[[5, 2, 4, 0, 3, 1]].copy()
    changed["document_id"] = changed.document_id.map({"d1": "renamed-A", "d2": "renamed-B", "d3": "renamed-C"})
    changed["label"] = [True, False, True, False, True, False]
    changed_scores = scores[[5, 2, 4, 0, 3, 1]]
    actual = pipeline.pool_scores(changed, changed_scores, rule)
    actual.index = actual.index.map({"renamed-A": "d1", "renamed-B": "d2", "renamed-C": "d3"})
    pd.testing.assert_series_equal(expected, actual.sort_index())


@pytest.mark.parametrize("rule,expected", [("max", [0.4, 0.25, 0.7]), ("top2", [0.25, 0.25, 0.6])])
def test_pooling_keeps_singletons_and_all_negative_documents(rule, expected):
    frame = pd.DataFrame({"document_id": ["singleton", "negative", "negative", "third", "third"]})
    result = pipeline.pool_scores(frame, [0.25, 0.1, 0.4, 0.5, 0.7], rule)
    assert result.index.tolist() == ["negative", "singleton", "third"]
    np.testing.assert_allclose(result.to_numpy(), expected)


@pytest.mark.parametrize("frame,scores", [
    (pd.DataFrame({"document_id": ["a", None]}), [0.1, 0.2]),
    (pd.DataFrame({"document_id": ["a"]}), [np.nan]),
    (pd.DataFrame({"document_id": ["a"]}), [-0.01]),
    (pd.DataFrame({"document_id": ["a"]}), [1.01]),
    (pd.DataFrame({"document_id": ["a", "b"]}), [0.2]),
])
def test_pooling_rejects_missing_alignment_and_invalid_probabilities(frame, scores):
    with pytest.raises(ValueError):
        pipeline.pool_scores(frame, scores)


def test_fit_features_receives_rows_from_entirely_negative_training_documents(monkeypatch):
    captured = {}

    class FakeContext:
        def fit(self, frame):
            captured["context"] = frame.row.tolist()
            return self

    class FakeAccount:
        def fit(self, frame):
            captured["account"] = frame.row.tolist()
            return self

    monkeypatch.setattr(pipeline, "ContextFeatures", FakeContext)
    monkeypatch.setattr(pipeline, "AccountFeatures", FakeAccount)
    train = pd.DataFrame({
        "document_id": ["neg", "neg", "mixed", "mixed", "pos"],
        "row": [10, 11, 20, 21, 30],
    })
    context, account = pipeline.fit_features(train, {"neg"})
    assert captured == {"context": [10, 11], "account": [10, 11]}
    assert isinstance(context, FakeContext) and isinstance(account, FakeAccount)


def _finish_fixture(tmp_path):
    root = tmp_path / "project"
    output = root / "outputs" / "v2"
    output.mkdir(parents=True)
    (root / "rule.py").write_text("synthetic feature rule\n", encoding="utf-8")
    (root / "source.csv").write_text("synthetic publisher fixture\n", encoding="utf-8")
    write_json(output / "plan.json", {"version": pipeline.VERSION})
    (output / "model.joblib").write_bytes(b"frozen synthetic model")
    freeze = {
        "version": pipeline.VERSION,
        "selected_model": "row_context_cb_max",
        "thresholds": {"row_context_cb_max": 0.5},
        "code_sha256": bind_files(root, ["rule.py"]),
        "source_sha256": bind_files(root, ["source.csv"]),
        "model_sha256": bind_files(output, ["model.joblib"]),
    }
    write_json(output / "freeze.json", freeze)
    report = {
        "version": pipeline.VERSION,
        "selected_model": freeze["selected_model"],
        "thresholds": freeze["thresholds"],
        "evaluation_kind": "external_publisher_labels_erpsim_simulation",
        "real_company_precision": None,
        "real_company_recall": None,
    }
    pipeline.finish(root, output, report)
    return root, output, freeze


def test_finish_binds_canonical_utf8_identity_and_verifies_model_and_inputs(tmp_path):
    root, output, freeze = _finish_fixture(tmp_path)
    report = verify(root, output)
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert report["analysis_id"] == identity
    assert manifest["analysis_id"] == identity
    assert (output / "manifest.sha256").read_text(encoding="ascii").strip() == sha256(output / "manifest.json")

    (output / "model.joblib").write_bytes(b"tampered model")
    with pytest.raises(ValueError, match="artifact differs|model differs"):
        verify(root, output)


def test_finish_rejects_source_change_after_freeze(tmp_path):
    root, output, _ = _finish_fixture(tmp_path)
    (root / "source.csv").write_text("changed fixture\n", encoding="utf-8")
    with pytest.raises(ValueError, match="input changed"):
        pipeline.finish(root, output, {})


def test_synthetic_run_freezes_all_learners_before_stress_and_covers_oof(tmp_path, monkeypatch):
    root = tmp_path / "project"
    output = root / "outputs" / "synthetic-v2"
    root.mkdir()
    source_path = root / "synthetic-source.txt"
    source_path.write_text("fixture\n", encoding="utf-8")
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
    for run_number, run_name in enumerate(pipeline.DEVELOPMENT):
        records = []
        for doc_number in range(3):
            doc_id = f"{run_name}:doc-{doc_number}"
            fraud = doc_number == 0
            for line in range(2):
                records.append({"document_id": doc_id, "record_id": f"{doc_id}:row-{line}",
                                "is_fraud": fraud and line == 0, "Label": "Fraud" if fraud else "NonFraud"})
        dev_frames.append(pd.DataFrame(records))
    stress = {}
    for run_name, fraud in (("fraud_3", True), ("normal_1", False)):
        stress[run_name] = pd.DataFrame([
            {"document_id": f"{run_name}:doc-{doc}", "record_id": f"{run_name}:doc-{doc}:row-{row}",
             "is_fraud": fraud and row == 0, "Label": "Fraud" if fraud else "NonFraud"}
            for doc in range(2) for row in range(2)
        ])

    load_calls = []

    def fake_load_run(_raw, name):
        load_calls.append(name)
        if name in stress:
            freeze_path = output / "freeze.json"
            assert freeze_path.is_file(), "stress data loaded before the model freeze"
            frozen = json.loads(freeze_path.read_text(encoding="utf-8"))
            assert frozen["model_sha256"]
            for model_name, digest in frozen["model_sha256"].items():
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

    class FakeFeatures:
        def schema(self):
            return {"row": {"categorical": []}, "document": {"categorical": []}}

    monkeypatch.setattr(pipeline, "Learner", FakeLearner)
    monkeypatch.setattr(pipeline, "fit_features", lambda *_: (FakeFeatures(), FakeFeatures()))

    def fake_inputs(frame, _context, _account):
        documents = sorted(frame.document_id.unique())
        return {
            "row_context": pd.DataFrame({"x": np.arange(len(frame))}, index=frame.index),
            "row_account": pd.DataFrame({"x": np.arange(len(frame))}, index=frame.index),
            "document_context": pd.DataFrame({"x": np.arange(len(documents))}, index=documents),
            "document_account": pd.DataFrame({"x": np.arange(len(documents))}, index=documents),
        }

    monkeypatch.setattr(pipeline, "make_inputs", fake_inputs)
    monkeypatch.setattr(pipeline, "categorical_columns", lambda *_: [])
    monkeypatch.setattr(pipeline, "operating_point", lambda *_: (0.5, {
        "both_90_targets_met": False, "f1": 0.5, "average_precision": 0.5, "precision": 0.5, "tp": 1,
    }))
    monkeypatch.setattr(pipeline, "metrics", lambda *_: {"f1": 0.5})
    monkeypatch.setattr(pipeline.joblib, "dump", lambda _value, path, **_kwargs: Path(path).write_bytes(b"features"))
    monkeypatch.setattr(pipeline.joblib, "load", lambda _path: FakeLearner())

    pipeline.run(root, output)

    assert load_calls == [*pipeline.DEVELOPMENT, "fraud_3", "normal_1"]
    oof = pd.read_parquet(output / "oof_scores.parquet")
    row_oof = pd.read_parquet(output / "row_oof_scores.parquet")
    assert list(oof.columns) == pipeline.CANDIDATES
    assert oof.shape == (9, 9) and np.isfinite(oof.to_numpy()).all()
    assert row_oof.shape == (18, 3) and np.isfinite(row_oof.to_numpy()).all()
