"""Synthetic resume tests; never read ERPsim source data or train real models."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from anomaly_recognition.integrity import bind_files, write_json
from erpsim_context import resume_v3 as resume


def test_resume_reuses_cached_models_and_fits_only_missing_fold_and_final_models(tmp_path, monkeypatch):
    root = tmp_path / "project"
    partial = root / "outputs" / "erpsim_source_v3"
    output = root / "outputs" / "erpsim_source_v3_complete"
    partial.mkdir(parents=True)
    (root / "synthetic-source.txt").write_text("synthetic only", encoding="utf-8")
    for relative in resume.CODE:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("synthetic bound code", encoding="utf-8")
    (root / "erpsim_context" / "resume_v3.py").write_text("synthetic resume code", encoding="utf-8")

    dev_frames = []
    for run_name in resume.DEVELOPMENT:
        dev_frames.append(pd.DataFrame([
            {"document_id": f"{run_name}:d{d}", "record_id": f"{run_name}:d{d}:r{r}",
             "is_fraud": d == 0 and r == 0, "Label": "Fraud" if d == 0 else "NonFraud"}
            for d in range(3) for r in range(2)]))
    stress = {name: pd.DataFrame([
        {"document_id": f"{name}:d{d}", "record_id": f"{name}:d{d}:r{r}",
         "is_fraud": fraud and r == 0, "Label": "Fraud" if fraud else "NonFraud"}
        for d in range(2) for r in range(2)])
        for name, fraud in (("fraud_3", True), ("normal_1", False))}
    dev = pd.concat(dev_frames, ignore_index=True)
    truth_ids = sorted(f"{run}:d{d}" for run in resume.DEVELOPMENT for d in range(3))
    truth = pd.DataFrame({"is_fraud": [int(doc.rsplit("d", 1)[1]) == 0 for doc in truth_ids]},
                         index=pd.Index(truth_ids, name="document_id"))
    assignment = np.arange(len(truth)) % 3
    # Build the exact parent checkpoint inputs expected by run().
    pd.DataFrame({"document_id": truth.index, "fold": assignment}).to_parquet(partial / "folds.parquet", index=False)
    truth.to_parquet(partial / "development_truth.parquet")
    for fold in range(3):
        (partial / f"fold_{fold}_features.joblib").write_bytes(f"feature-{fold}".encode())
        for name in resume.SPECS:
            if not (fold == 1 and name == "row_source_account_cb"):
                (partial / f"fold_{fold}_{name}.joblib").write_bytes(f"model-{fold}-{name}".encode())
    parent = {"version": resume.VERSION, "candidates": resume.CANDIDATES, "seed": 42,
              "learner_specs": {name: list(spec) for name, spec in resume.SPECS.items()},
              "code_sha256": bind_files(root, resume.CODE), "source_sha256": {}}
    write_json(partial / "plan.json", parent)

    class Features:
        def schema(self):
            return {"row": {"categorical": ["category"], "numeric": ["value"]},
                    "document": {"categorical": ["category"], "numeric": ["value"]}}

        def row_inputs(self, frame):
            return pd.DataFrame({"category": "a", "value": 1.0}, index=frame.index)

        def document_inputs(self, frame, rows):
            docs = sorted(frame.document_id.unique())
            return pd.DataFrame({"category": "a", "value": 1.0}, index=pd.Index(docs))

    class Account:
        def schema(self):
            return {"row": {"categorical": [], "numeric": ["account_numeric"]},
                    "document": {"categorical": [], "numeric": ["account_doc_numeric"]}}

        def row_inputs(self, frame):
            return pd.DataFrame({"account_numeric": 2.0}, index=frame.index)

        def document_inputs(self, frame, _rows):
            return pd.DataFrame({"account_doc_numeric": 2.0}, index=pd.Index(sorted(frame.document_id.unique())))

    features, account = Features(), Account()
    monkeypatch.setattr(resume, "source_files", lambda _root: ["synthetic-source.txt"])
    monkeypatch.setattr(resume, "load_run", lambda _raw, name: (stress[name].copy(), {}) if name in stress else
                        (dev_frames[resume.DEVELOPMENT.index(name)].copy(), {}))
    monkeypatch.setattr(resume, "folds", lambda _truth: assignment)
    monkeypatch.setattr(resume, "document_truth", lambda frame: truth.copy() if "fraud_" not in str(frame.document_id.iloc[0]) and
                        "normal_" not in str(frame.document_id.iloc[0]) else
                        pd.DataFrame({"is_fraud": [bool(frame.loc[frame.document_id == d, "is_fraud"].any())
                                                    for d in sorted(frame.document_id.unique())]},
                                     index=pd.Index(sorted(frame.document_id.unique()), name="document_id")))
    monkeypatch.setattr(resume, "make_inputs", lambda frame, _context, _account: {
        "row_context": pd.DataFrame({"value": np.arange(len(frame)), "category": "a"}, index=frame.index),
        "row_account": pd.DataFrame({"value": np.arange(len(frame)), "category": "a", "account_numeric": 2.0}, index=frame.index),
        "document_context": pd.DataFrame({"value": np.arange(frame.document_id.nunique()), "category": "a"},
                                         index=pd.Index(sorted(frame.document_id.unique()))),
        "document_account": pd.DataFrame({"value": np.arange(frame.document_id.nunique()), "category": "a", "account_doc_numeric": 2.0},
                                          index=pd.Index(sorted(frame.document_id.unique()))),
    })
    feature_fits = []
    monkeypatch.setattr(resume, "fit_features", lambda *_: (feature_fits.append(1) or (features, account)))
    monkeypatch.setattr(resume, "categorical_columns", lambda *_: ["category"])
    monkeypatch.setattr(resume, "operating_point", lambda *_: (0.5, {
        "both_90_targets_met": False, "f1": 0.5, "average_precision": 0.5, "precision": 0.5, "tp": 1}))
    monkeypatch.setattr(resume, "metrics", lambda *_: {"f1": 0.5})
    baseline = root / "outputs" / "erpsim_advanced" / "benchmark.json"
    baseline.parent.mkdir(parents=True)
    write_json(baseline, {"development": {"metrics": {"document": {"prior": {
        "f1": 0.0, "average_precision": 0.0, "tp": 0}}}, "selected": {"document": "prior"}},
        "results": {"document": {"tp": 0, "fp": 0, "fn": 0, "tn": 0}}})

    fits = []
    class FakeLearner:
        def __init__(self, _name, categorical):
            self.categorical = list(categorical)

        def fit(self, x, y):
            self.columns = list(x.columns)
            self.training_rows = len(y)
            self.training_positives = int(np.asarray(y).sum())
            fits.append((self.training_rows, self.training_positives))
            return self

        def scores(self, x):
            return np.linspace(0.2, 0.8, len(x))

        def save(self, path):
            Path(path).write_bytes(b"new-model")

    monkeypatch.setattr(resume, "Learner", FakeLearner)
    def fake_load(path):
        path = Path(path)
        if "features" in path.name:
            return features, account
        if path.stem.startswith("final_"):
            return FakeLearner("catboost_sqrt", ["category"])
        model = FakeLearner("catboost_sqrt", ["category"])
        fold, name = path.stem.split("_")[1], "_".join(path.stem.split("_")[2:])
        train_ids = truth.index[assignment != int(fold)]
        train = dev.loc[dev.document_id.isin(train_ids)]
        spec = resume.SPECS[name]
        model.columns = ["value", "category"] + (["account_numeric"] if spec[1] and spec[0] == "row" else
                                                    ["account_doc_numeric"] if spec[1] else [])
        model.training_rows = int(truth.loc[train_ids].is_fraud.size if spec[0] == "document" else len(train))
        model.training_positives = int(truth.loc[train_ids].is_fraud.sum() if spec[0] == "document" else train.is_fraud.sum())
        return model
    monkeypatch.setattr(resume.joblib, "load", fake_load)
    monkeypatch.setattr(resume.joblib, "dump", lambda _obj, path, **_kw: Path(path).write_bytes(b"features"))
    monkeypatch.setattr(resume, "finish", lambda _root, _output, report: report)

    resume.run(root, output, partial)

    assert len(fits) == 5  # the one missing fold model plus four final models
    assert (output / "fold_0_doc_source_cb.joblib").read_bytes() == (partial / "fold_0_doc_source_cb.joblib").read_bytes()
    assert len(feature_fits) == 4  # three folds plus the final reference fit
    assert (output / "fold_1_features.joblib").is_file()
    oof = pd.read_parquet(output / "oof_scores.parquet")
    row_oof = pd.read_parquet(output / "row_oof_scores.parquet")
    assert oof.shape == (9, 6) and row_oof.shape == (18, 2)
    assert np.isfinite(oof.to_numpy()).all() and np.isfinite(row_oof.to_numpy()).all()
    plan = json.loads((output / "plan.json").read_text(encoding="utf-8"))
    assert plan["resume_metadata"]["choices_changed"] is False
    assert plan["code_sha256"] and plan["source_sha256"]
    freeze = json.loads((output / "freeze.json").read_text(encoding="utf-8"))
    assert freeze["model_sha256"]


@pytest.mark.parametrize("tamper", ["source", "folds", "truth"])
def test_resume_rejects_partial_tampering_before_destination_write(tmp_path, monkeypatch, tamper):
    root = tmp_path / "project"
    partial = root / "partial"
    output = root / "complete"
    partial.mkdir(parents=True)
    for relative in resume.CODE:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("code", encoding="utf-8")
    (root / "erpsim_context" / "resume_v3.py").write_text("resume code", encoding="utf-8")
    source = root / "source.txt"
    source.write_text("trusted source", encoding="utf-8")
    original = root / "bound.txt"
    original.write_text("bound", encoding="utf-8")
    dev = pd.DataFrame([{"document_id": f"d{d}", "record_id": f"d{d}:r{r}",
                         "is_fraud": d == 0 and r == 0, "Label": "Fraud" if d == 0 else "NonFraud"}
                        for d in range(3) for r in range(2)])
    truth = pd.DataFrame({"is_fraud": [True, False, False]}, index=pd.Index(["d0", "d1", "d2"], name="document_id"))
    assignment = np.array([0, 1, 2])
    saved_assignment = assignment.copy()
    if tamper == "folds":
        saved_assignment[0] = 1
    if tamper == "truth":
        truth.loc["d0", "is_fraud"] = False
    truth.to_parquet(partial / "development_truth.parquet")
    pd.DataFrame({"document_id": ["d0", "d1", "d2"], "fold": saved_assignment}).to_parquet(partial / "folds.parquet", index=False)
    write_json(partial / "plan.json", {"version": resume.VERSION, "candidates": resume.CANDIDATES,
        "code_sha256": bind_files(root, resume.CODE), "source_sha256": {"bound.txt": resume.sha256(original)}})
    if tamper == "source":
        original.write_text("changed", encoding="utf-8")
    monkeypatch.setattr(resume, "source_files", lambda _root: ["source.txt"])
    monkeypatch.setattr(resume, "load_run", lambda *_: (dev.copy(), {}))
    monkeypatch.setattr(resume, "document_truth", lambda _frame: pd.DataFrame(
        {"is_fraud": [True, False, False]}, index=pd.Index(["d0", "d1", "d2"], name="document_id")))
    monkeypatch.setattr(resume, "folds", lambda _truth: assignment)
    with pytest.raises(ValueError):
        resume.run(root, output, partial)
    assert not output.exists()


def test_resume_rejects_completed_or_in_place_partial_checkpoint(tmp_path):
    root = tmp_path / "project"
    partial = root / "partial"
    partial.mkdir(parents=True)
    (partial / "plan.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Preserve incomplete"):
        resume.run(root, partial, partial)
    (partial / "manifest.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="separate"):
        resume.run(root, root / "out", partial)
