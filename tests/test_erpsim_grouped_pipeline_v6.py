from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from erpsim_context import pipeline_grouped_v6 as pipeline


def test_decision_metrics_use_fold_decisions_and_count_positive_groups_once():
    result = pipeline.decision_metrics([1, 1, 1, 0, 0], [1, 0, 1, 1, 0], ["a", "a", "b", "c", "d"])
    assert (result["tp"], result["fp"], result["fn"], result["tn"]) == (2, 1, 1, 1)
    assert result["positive_groups"] == result["detected_positive_groups"] == 2
    assert result["positive_group_recall"] == 1
    assert result["recall"] == pytest.approx(2 / 3)
    assert not result["both_90_targets_met"]


@pytest.mark.parametrize("labels,flags,groups", [([], [], []), ([1], [np.nan], ["a"]),
    ([1], [1], [None]), ([1, 0], [1], ["a"]), ([2], [1], ["a"])])
def test_decision_metrics_reject_invalid_or_incomplete_decisions(labels, flags, groups):
    with pytest.raises(ValueError):
        pipeline.decision_metrics(labels, flags, groups)


def test_both90_requires_three_true_positives():
    assert not pipeline.decision_metrics([1, 1, 0], [1, 1, 0], ["a", "b", "c"])["both_90_targets_met"]
    assert pipeline.decision_metrics([1, 1, 1, 0], [1, 1, 1, 0], list("abcd"))["both_90_targets_met"]


def test_choice_uses_predeclared_order_and_covers_the_whole_family():
    summary = {name: {"both_90_targets_met": False, "f1": .5, "average_precision": .4, "precision": .6}
               for name in pipeline.CANDIDATES}
    preferred = pipeline.CANDIDATES[0]
    summary[preferred]["both_90_targets_met"] = True
    assert pipeline.choose(summary) == preferred
    with pytest.raises(ValueError):
        pipeline.choose({preferred: summary[preferred]})


def test_candidate_oof_rejects_missing_scores_or_misaligned_truth():
    truth = pd.DataFrame({"is_fraud": [0, 1]}, index=["a", "b"])
    scores = pd.DataFrame(.5, index=truth.index, columns=pipeline.CANDIDATES)
    with pytest.raises(ValueError):
        pipeline.select_oof(truth.iloc[::-1], scores)
    scores.iloc[0, 0] = np.nan
    with pytest.raises(ValueError):
        pipeline.select_oof(truth, scores)


def test_relational_inputs_preserve_source_order_and_reject_overlap():
    source = pd.DataFrame({"s": [1., 2.]}, index=["b", "a"])
    relation = pd.DataFrame({"r": [3., 4.]}, index=["a", "b"])
    actual = pipeline.inputs_for(source, relation, {"relational": True})
    assert actual.r.tolist() == [4., 3.]
    with pytest.raises(ValueError):
        pipeline.inputs_for(source, relation.rename(columns={"r": "s"}), {"relational": True})


class ToyContext:
    def fit(self, normal):
        assert not normal.is_fraud.any()
        self.normal_ids = sorted(normal.document_id.unique())
        return self

    def document_inputs(self, frame):
        return frame.groupby("document_id", sort=True)[["value"]].mean()

    def schema(self):
        return {"document": {"categorical": [], "numeric": ["value"]}}


class ToyLearner:
    def __init__(self, name, categorical):
        self.name = name

    def fit(self, data, labels):
        assert data.index.equals(labels.index)
        self.train_ids = data.index.tolist()
        return self

    def scores(self, data):
        assert not set(data.index) & set(self.train_ids)
        return data.value.to_numpy()

    def save(self, path):
        joblib.dump(self, path)


def test_nested_run_never_fits_outer_validation_and_can_verify_completed_bundle(monkeypatch, tmp_path):
    raw = pd.DataFrame({"document_id": [f"d{i:02d}" for i in range(48)],
        "is_fraud": [i % 4 == 0 for i in range(48)], "value": [.8 if i % 4 == 0 else .1 for i in range(48)]})
    raw["Label"] = np.where(raw.is_fraud, "SyntheticScenario", "NonFraud")
    (tmp_path / "source.txt").write_text("synthetic", encoding="utf8")
    (tmp_path / "code.py").write_text("# synthetic", encoding="utf8")
    monkeypatch.setattr(pipeline, "DEVELOPMENT", ["toy"])
    monkeypatch.setattr(pipeline, "CODE", ["code.py"])
    monkeypatch.setattr(pipeline, "development_sources", lambda root: ["source.txt"])
    monkeypatch.setattr(pipeline, "load_run", lambda *args: (raw.copy(), [], []))
    monkeypatch.setattr(pipeline, "SourceFeatures", ToyContext)
    monkeypatch.setattr(pipeline, "DocumentLearner", ToyLearner)
    monkeypatch.setattr(pipeline, "document_groups", lambda frame: pd.Series(
        {doc: doc for doc in sorted(frame.document_id)}, name="group_id"))
    monkeypatch.setattr(pipeline, "relational_inputs", lambda frame: frame.groupby("document_id", sort=True).value.mean().to_frame("relation"))
    output = tmp_path / "bundle"
    report = pipeline.run(tmp_path, output)
    assert report["nested"]["metrics"]["records"] == 48
    assert report["nested"]["metrics"]["tp"] == 12
    assert report["nested"]["metrics"]["fp"] == report["nested"]["metrics"]["fn"] == 0
    assert report["completed_fits"] == 40
    predictions = pd.read_parquet(output / "nested_predictions.parquet")
    candidate_decisions = pd.read_parquet(output / "candidate_nested_decisions.parquet")
    candidate_scores = pd.read_parquet(output / "outer_candidate_oof.parquet")
    groups = pd.read_parquet(output / "groups.parquet")
    for outer in range(3):
        for model in pipeline.CANDIDATES:
            fitted = joblib.load(output / f"outer_{outer}_{model}.joblib")
            held_ids = groups.index[groups.fold == outer]
            assert not set(fitted.train_ids) & set(held_ids)
        choice = pipeline.read(output / f"outer_{outer}_selection.json")
        held = predictions.loc[groups.fold == outer]
        assert set(held.model) == {choice["selected_model"]}
        assert np.all(held.threshold == choice["thresholds"][choice["selected_model"]])
        for candidate in pipeline.CANDIDATES:
            assert np.all(candidate_decisions.loc[held_ids, candidate + "_threshold"] == choice["thresholds"][candidate])
            np.testing.assert_array_equal(candidate_decisions.loc[held_ids, candidate + "_flag"],
                candidate_scores.loc[held_ids, candidate] >= choice["thresholds"][candidate])
    assert set(report["candidate_nested_metrics"]) == set(pipeline.CANDIDATES)
    monkeypatch.setattr(pipeline, "load_run", lambda *args: pytest.fail("Completed bundle must not read raw rows"))
    assert pipeline.run(tmp_path, output)["analysis_id"] == report["analysis_id"]
    (output / "nested_predictions.parquet").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="artifact differs"):
        pipeline.verify(tmp_path, output)


def test_partial_feature_cache_rejects_modified_matrix(monkeypatch, tmp_path):
    frame = pd.DataFrame({"document_id": ["a", "b", "c"], "is_fraud": [False, True, False], "value": [.1, .9, .2]})
    truth = pipeline.document_truth(frame.assign(Label=["NonFraud", "Synthetic", "NonFraud"]))
    train, held = truth.index[:2], truth.index[2:]
    monkeypatch.setattr(pipeline, "SourceFeatures", ToyContext)
    state = {}
    pipeline.stage_inputs(frame, truth, train, held, tmp_path, "stage", state)
    (tmp_path / "stage_training_source.parquet").write_bytes(b"changed")
    with pytest.raises(ValueError, match="checkpoint differs"):
        pipeline.stage_inputs(frame, truth, train, held, tmp_path, "stage", state)


def test_base_development_checkpoint_is_write_once_and_rejects_tampering(tmp_path):
    frame = pd.DataFrame({"x": [1.]}, index=["a"])
    state = {}
    pipeline.save_development_frames(tmp_path, {"inputs.parquet": frame}, state)
    pipeline.save_development_frames(tmp_path, {"inputs.parquet": frame}, state)
    (tmp_path / "inputs.parquet").write_bytes(b"modified")
    with pytest.raises(ValueError, match="Development checkpoint differs"):
        pipeline.save_development_frames(tmp_path, {"inputs.parquet": frame}, state)


def test_model_checkpoint_binds_relational_values_not_only_schema(monkeypatch, tmp_path):
    x = pd.DataFrame({"value": [.1, .9], "relation": [0., 1.]}, index=["a", "b"])
    labels = pd.Series([0, 1], index=x.index)
    name = pipeline.CANDIDATES[1]
    state = {}
    monkeypatch.setattr(pipeline, "DocumentLearner", ToyLearner)
    pipeline.fit_one(name, x, labels, [], tmp_path, "stage", state)
    pipeline.fit_one(name, x, labels, [], tmp_path, "stage", state)
    changed = x.copy()
    changed.loc["b", "relation"] += 1
    with pytest.raises(ValueError, match="Model checkpoint differs"):
        pipeline.fit_one(name, changed, labels, [], tmp_path, "stage", state)


def test_split_assertion_rejects_crossing_group_and_missing_class():
    groups = pd.Series(["a", "a", "b", "c"], index=list("1234"))
    labels = pd.Series([1, 1, 0, 0], index=groups.index)
    crossing = pd.Series([0, 1, 0, 1], index=groups.index)
    with pytest.raises(ValueError, match="Group leakage"):
        pipeline.checked_split(groups, labels, crossing, 2)
    isolated = pd.Series([0, 0, 1, 1], index=groups.index)
    with pytest.raises(ValueError, match="missing validation class"):
        pipeline.checked_split(groups, labels, isolated, 2)
