"""Unit and synthetic ordering checks for fixed ERPsim score fusion v4."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from erpsim_context import fusion_v4 as fusion
from erpsim_context import pipeline_fusion_v4 as pipeline
from erpsim_context.documents import document_truth
from erpsim_context.pipeline import operating_point


def _components(index):
    values = np.arange(len(index) * len(fusion.MEMBERS), dtype=float).reshape(len(index), -1)
    values = (values + 1) / (values.size + 1)
    return pd.DataFrame(values, index=index, columns=fusion.MEMBERS)


def test_align_accepts_reordering_and_rejects_missing_extra_duplicate_and_null_ids():
    original = pd.DataFrame({"score": [0.2, 0.8]}, index=pd.Index(["a", "b"], name="document_id"))
    aligned = fusion.align(original.iloc[::-1], original.index)
    np.testing.assert_array_equal(aligned.score, [0.2, 0.8])

    invalid = [
        pd.DataFrame({"score": [0.2]}, index=["a"]),
        pd.DataFrame({"score": [0.2, 0.8, 0.1]}, index=["a", "b", "c"]),
        pd.DataFrame({"score": [0.2, 0.8]}, index=["a", "a"]),
        pd.DataFrame({"score": [0.2, 0.8]}, index=["a", None]),
    ]
    for frame in invalid:
        with pytest.raises(ValueError, match="cover every unique document exactly once"):
            fusion.align(frame, original.index)


@pytest.mark.parametrize("bad", [np.nan, np.inf, -0.01, 1.01])
def test_component_frame_rejects_nonfinite_or_out_of_range_scores(bad):
    index = pd.Index(["one", "two"], name="document_id")
    parents = {
        "v2": pd.DataFrame({name: [0.1, 0.2] for name in
                            ("doc_account_cb", "row_account_cb_max", "doc_context_cb")}, index=index),
        "v3": pd.DataFrame({name: [0.3, 0.4] for name in
                            ("doc_source_cb", "row_source_account_cb_max")}, index=index),
    }
    parents["v3"].iloc[0, 0] = bad
    with pytest.raises(ValueError, match=r"finite component scores in \[0,1\]"):
        fusion.component_frame(parents, index)


def test_all_twelve_fusion_scores_follow_the_exact_fixed_formulas_and_boundary_flags():
    index = pd.Index(["d1", "d2", "d3"], name="document_id")
    members = pd.DataFrame({
        fusion.MEMBERS[0]: [0.0, 0.8, 0.3],
        fusion.MEMBERS[1]: [0.2, 0.6, 0.3],
        fusion.MEMBERS[2]: [0.4, 0.4, 0.3],
        fusion.MEMBERS[3]: [0.6, 0.2, 0.3],
        fusion.MEMBERS[4]: [1.0, 0.0, 0.3],
    }, index=index)
    scores = fusion.FusionRules().transform(members)
    assert list(scores.columns) == fusion.CANDIDATES
    for name, spec in fusion.SPECS.items():
        matrix = members[spec["members"]].to_numpy()
        expected = matrix.mean(axis=1) if spec["operation"] == "mean" else matrix.max(axis=1)
        np.testing.assert_allclose(scores[name].to_numpy(), expected, rtol=0, atol=0)

    # All component values in d3 are exactly .3, so every candidate lies on the threshold.
    flags = scores.ge(0.3)
    assert flags.loc["d3"].all()
    assert not flags.loc["d1"].all()


def test_candidate_selection_uses_fixed_tie_break_order():
    tied = {name: {"both_90_targets_met": False, "f1": 0.5,
                   "average_precision": 0.4, "precision": 0.6}
            for name in fusion.CANDIDATES}
    assert fusion.select(tied) == max(fusion.CANDIDATES)
    tied[fusion.CANDIDATES[0]]["both_90_targets_met"] = True
    assert fusion.select(tied) == fusion.CANDIDATES[0]
    with pytest.raises(ValueError, match="Every prespecified candidate"):
        fusion.select({})


def test_operating_point_uses_f1_and_inclusive_threshold_flags():
    y = np.array([1, 1, 0, 0])
    scores = np.array([0.9, 0.7, 0.7, 0.1])
    threshold, selected = operating_point(y, scores)
    # The chosen score boundary is inclusive; equality is an alarm.
    assert threshold == pytest.approx(0.7)
    assert selected["tp"] == 2
    assert selected["fp"] == 1
    assert selected["fn"] == 0
    assert selected["f1"] == pytest.approx(0.8)


def _synthetic_frame(ids, positive_ids=(), labels=None):
    labels = labels or {}
    records = []
    for document_id in ids:
        is_positive = document_id in positive_ids
        records.append({"document_id": document_id, "is_fraud": is_positive,
                        "Label": labels.get(document_id, "")})
    return pd.DataFrame(records)


def test_pipeline_freezes_dev_choice_and_model_before_stress_and_writes_full_candidate_artifacts(monkeypatch, tmp_path):
    root = tmp_path / "root"
    output = tmp_path / "fusion-output"
    (root / "outputs/erpsim_advanced").mkdir(parents=True)
    (root / "outputs/erpsim_source_v3_complete").mkdir(parents=True)
    prior = {"f1": 0.1, "average_precision": 0.1, "tp": 0}
    (root / "outputs/erpsim_advanced/benchmark.json").write_text(json.dumps({
        "development": {"selected": {"document": "old"},
                        "metrics": {"document": {"old": prior}}}}), encoding="utf-8")
    (root / "outputs/erpsim_source_v3_complete/report.json").write_text(
        json.dumps({"baseline": {"synthetic": True}}), encoding="utf-8")

    dev_ids = [f"dev-{i}" for i in range(12)]
    dev = _synthetic_frame(dev_ids, positive_ids=set(dev_ids[:6]),
                           labels={key: "scenario-dev" for key in dev_ids[:6]})
    truth = document_truth(dev)
    assignment = np.arange(len(truth)) % 3
    cached = _components(truth.index)
    stress_frames = {
        "fraud_3": _synthetic_frame(["stress-a", "stress-b", "stress-c"],
                                     {"stress-a", "stress-b"},
                                     {"stress-a": "scenario-A", "stress-b": "scenario-B"}),
        "normal_1": _synthetic_frame(["normal-a", "normal-b"]),
    }
    stress_components = {name: _components(document_truth(frame).index)
                         for name, frame in stress_frames.items()}
    for version, required in {
        "v2": ("doc_account_cb", "row_account_cb_max", "doc_context_cb"),
        "v3": ("doc_source_cb", "row_source_account_cb_max"),
    }.items():
        parent_dir = root / pipeline.PARENTS[version]
        parent_dir.mkdir(parents=True, exist_ok=True)
        for run_name, frame in stress_frames.items():
            ids = document_truth(frame).index
            component = stress_components[run_name]
            scores = {}
            for member in fusion.MEMBERS:
                member_version, model = member.split("::", 1)
                if member_version == version:
                    scores[model + "_score"] = component[member]
            pd.DataFrame(scores, index=ids).to_parquet(parent_dir / f"{run_name}_predictions.parquet")
    events = []
    dumped = []
    finished = {}

    monkeypatch.setattr(pipeline, "parent_bindings", lambda _root: (events.append("parents") or
                          ({"v2": {"analysis_id": "a"}, "v3": {"analysis_id": "b"}}, [])))
    monkeypatch.setattr(pipeline, "bind_files", lambda _root, names: {name: "synthetic-sha" for name in names})
    monkeypatch.setattr(pipeline, "development_inputs", lambda _root: (events.append("development") or
                          (dev, truth, assignment, cached)))
    monkeypatch.setattr(pipeline, "replay_development", lambda _root, _dev, _truth, _folds, scores:
                        (events.append("replay") or scores, [{"matched": True}] * 3))
    monkeypatch.setattr(pipeline, "parent_components", lambda _root, frame, fold=None:
                        (stress_components["fraud_3" if frame.document_id.iloc[0].startswith("stress")
                                           else "normal_1"], []))

    def load_stress(_root, run_name):
        events.append("stress:" + run_name)
        assert (output / "plan.json").is_file()
        assert (output / "development_selection.json").is_file()
        freeze = json.loads((output / "freeze.json").read_text(encoding="utf-8"))
        assert freeze["new_classifier_fits"] == 0
        assert freeze["model_sha256"]
        assert (output / "fusion_spec.joblib").is_file()
        assert "selected_model" in freeze
        return stress_frames[run_name]

    monkeypatch.setattr(pipeline, "stress_inputs", load_stress)
    original_dump = pipeline.joblib.dump

    def record_dump(obj, filename, *args, **kwargs):
        dumped.append(type(obj))
        return original_dump(obj, filename, *args, **kwargs)

    monkeypatch.setattr(pipeline.joblib, "dump", record_dump)

    def finish(_root, _output, report):
        events.append("finish")
        finished["report"] = report
        return report

    monkeypatch.setattr(pipeline, "finish", finish)
    report = pipeline.run(root, output)

    assert events.index("development") < events.index("replay") < events.index("stress:fraud_3")
    assert events.index("stress:fraud_3") < events.index("stress:normal_1") < events.index("finish")
    assert report["new_classifier_fits"] == 0
    assert dumped == [pipeline.FusionRules]
    assert report["candidates"] == fusion.CANDIDATES
    assert len(fusion.CANDIDATES) == 12
    for run_name, frame in stress_frames.items():
        saved_truth = pd.read_parquet(output / f"{run_name}_truth.parquet")
        expected_truth = document_truth(frame)
        pd.testing.assert_frame_equal(saved_truth, expected_truth)
        predictions = pd.read_parquet(output / f"{run_name}_predictions.parquet")
        assert len(predictions) == len(expected_truth)
        assert list(predictions.columns) == [
            column for name in fusion.CANDIDATES for column in (name + "_score", name + "_flag")]
        assert all(predictions[name + "_flag"].equals(
            predictions[name + "_score"] >= report["thresholds"][name]) for name in fusion.CANDIDATES)
    assert len(report["test"]["scenario_recall"]) == 2
    assert {item["scenario"] for item in report["test"]["scenario_recall"]} == {"scenario-A", "scenario-B"}
    assert report["test"]["positive_documents"] == 2
    assert report["normal_stress"]["positive_documents"] == 0


@pytest.mark.parametrize("failure", ["missing", "corrupt"])
def test_parent_verification_failure_leaves_no_results_or_plan(monkeypatch, tmp_path, failure):
    root = tmp_path / "root"
    output = tmp_path / "fusion-output"
    error = "parent verification failed: " + failure

    def reject_parents(_root):
        raise ValueError(error)

    monkeypatch.setattr(pipeline, "parent_bindings", reject_parents)
    with pytest.raises(ValueError, match="parent verification failed"):
        pipeline.run(root, output)
    assert not output.exists()
