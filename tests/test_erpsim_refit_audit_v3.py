from pathlib import Path

import pytest

from erpsim_context import audit_v3


def test_run_refuses_audit_output_inside_experiment(tmp_path):
    experiment = tmp_path / "experiment"
    experiment.mkdir()
    with pytest.raises(ValueError, match="separate"):
        audit_v3.run(tmp_path, experiment, experiment / "audit")


def test_run_preserves_existing_audit_output(tmp_path):
    output = tmp_path / "experiment"
    output.mkdir()
    audit = tmp_path / "audit"
    audit.mkdir()
    sentinel = audit / "keep.txt"
    sentinel.write_text("existing", encoding="utf-8")

    with pytest.raises(ValueError, match="already exists"):
        audit_v3.run(tmp_path, output, audit)

    assert sentinel.read_text(encoding="utf-8") == "existing"


def test_run_rejects_corrupt_bundle_without_writing_report(tmp_path, monkeypatch):
    output = tmp_path / "experiment"
    output.mkdir()
    audit = tmp_path / "audit"

    def reject_bundle(_root, _output):
        raise ValueError("corrupt frozen bundle")

    monkeypatch.setattr(audit_v3, "verify", reject_bundle)
    with pytest.raises(ValueError, match="corrupt frozen bundle"):
        audit_v3.run(tmp_path, output, audit)
    assert not audit.exists()


def test_run_refits_each_fold_and_reconstructs_oof_without_bundle_writes(tmp_path, monkeypatch):
    import json
    import pandas as pd

    from erpsim_context import pipeline_v3

    root = tmp_path / "root"
    output = root / "outputs" / "experiment"
    output.mkdir(parents=True)
    audit = root / "outputs" / "audit"
    documents = [f"doc-{i}" for i in range(6)]
    source = pd.DataFrame({
        "document_id": documents,
        "is_fraud": [False, True, False, True, False, True],
        "score": [0.1, 0.9, 0.2, 0.8, 0.3, 0.7],
    })
    assignments = [0, 1, 2, 0, 1, 2]
    truth = pd.DataFrame({"is_fraud": source.is_fraud.to_numpy()}, index=pd.Index(documents, name="document_id"))
    saved_folds = pd.DataFrame({"document_id": documents, "fold": assignments})
    saved_oof = pd.DataFrame({
        "candidate": source.score.to_numpy(),
        "rowmodel_max": source.score.to_numpy(),
        "rowmodel_top2": source.score.to_numpy(),
    }, index=truth.index)
    saved_row_oof = pd.DataFrame(
        {"rowmodel": source.score.to_numpy()},
        index=pd.Index([f"record-{i}" for i in range(6)], name="record_id"),
    )
    source["record_id"] = saved_row_oof.index.to_list()

    class FakeLearner:
        def __init__(self, _name, _categorical):
            pass

        def fit(self, _x, _y):
            return self

        def scores(self, x):
            return x.score.to_numpy(dtype=float)

    monkeypatch.setattr(audit_v3, "verify", lambda _root, _out: {"version": "erpsim_source_v3", "analysis_id": "id-1"})
    monkeypatch.setattr(audit_v3, "read", lambda _path: {"version": "erpsim_source_v3"})
    monkeypatch.setattr(audit_v3, "_bindings", lambda *_args: {"bound": "stable"})
    monkeypatch.setattr(audit_v3, "load_run", lambda *_args: (source, [], []))
    monkeypatch.setattr(
        audit_v3.pd,
        "read_parquet",
        lambda path: saved_folds.copy() if "folds" in str(path)
        else saved_row_oof.copy() if "row_oof_scores" in str(path) else saved_oof.copy(),
    )
    monkeypatch.setattr(audit_v3.joblib, "load", lambda _path: FakeLearner("fake", []))
    monkeypatch.setattr(pipeline_v3, "DEVELOPMENT", ["dev"])
    monkeypatch.setattr(pipeline_v3, "SPECS", {
        "model": ("document", False, "fake"),
        "rowmodel": ("row", False, "fake"),
    })
    monkeypatch.setattr(pipeline_v3, "CANDIDATES", ["candidate", "rowmodel_max", "rowmodel_top2"])
    monkeypatch.setattr(pipeline_v3, "document_truth", lambda _frame: truth.copy())
    monkeypatch.setattr(pipeline_v3, "folds", lambda _truth: __import__("numpy").array(assignments))
    monkeypatch.setattr(pipeline_v3, "fit_features", lambda *_args: (object(), object()))
    monkeypatch.setattr(pipeline_v3, "make_inputs", lambda frame, *_args: {
        "document_context": frame.set_index("document_id"),
        "row_context": frame.copy(),
    })
    monkeypatch.setattr(pipeline_v3, "input_key", lambda spec: spec[0] + "_context")
    monkeypatch.setattr(pipeline_v3, "categorical_columns", lambda *_args: [])
    monkeypatch.setattr(pipeline_v3, "Learner", FakeLearner)
    monkeypatch.setattr(
        pipeline_v3,
        "score_candidates",
        lambda frame, inputs, model, name, spec: (
            ({"candidate": pd.Series(model.scores(inputs["document_context"]), index=inputs["document_context"].index)}
             if spec[0] == "document" else
             {f"{name}_max": pd.Series(model.scores(inputs["row_context"]), index=frame.document_id.to_numpy()),
              f"{name}_top2": pd.Series(model.scores(inputs["row_context"]), index=frame.document_id.to_numpy())}),
            None if spec[0] == "document" else model.scores(inputs["row_context"]),
        ),
    )

    result = audit_v3.run(root, output, audit)
    saved_report = json.loads((audit / "report.json").read_text(encoding="utf-8"))
    assert result["passed"] is True
    assert result["fold_classifier_fits"] == 6
    assert len(result["fold_score_comparisons"]) == 6
    assert result["oof_candidate_comparisons"]["candidate"]["matched"] is True
    assert result["row_oof_comparisons"]["rowmodel"]["matched"] is True
    assert saved_report["analysis_id"] == "id-1"
    assert sorted(path.name for path in output.iterdir()) == []
