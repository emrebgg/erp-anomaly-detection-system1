"""Optional reconstruction of the full, unpublished V6 experiment artifacts."""
import hashlib
import os
import shutil
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from anomaly_recognition.integrity import sha256
from erp_benchmark.pipeline import load_run
from erpsim_context.documents import document_truth
from erpsim_context.grouping_v6 import document_groups, group_folds
from erpsim_context.models_v5 import PARAMETERS, DocumentLearner
from erpsim_context.pipeline_grouped_v6 import (CANDIDATES, DEVELOPMENT, SPECS, checked_split,
    decision_metrics, inputs_for, read, select_oof, verify)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs/erpsim_grouped_v6_complete"
pytestmark = pytest.mark.skipif(not (OUTPUT / "manifest.json").is_file(), reason="Full grouped V6 model bundle not available")


@pytest.fixture(scope="module")
def artifacts():
    report = verify(ROOT, OUTPUT)
    truth = pd.read_parquet(OUTPUT / "development_truth.parquet")
    groups = pd.read_parquet(OUTPUT / "groups.parquet")
    relation = pd.read_parquet(OUTPUT / "development_relational_features.parquet")
    return report, truth, groups, relation


def stages(truth, groups):
    for outer in range(3):
        train_ids = truth.index[groups.fold != outer]
        validation_ids = truth.index[groups.fold == outer]
        inner = group_folds(groups.loc[train_ids, "group"], truth.loc[train_ids].is_fraud, 2, 42)
        for fold in range(2):
            yield f"outer_{outer}_inner_{fold}", train_ids[inner != fold], train_ids[inner == fold]
        yield f"outer_{outer}", train_ids, validation_ids
    yield "final", truth.index, truth.index[:0]


def test_all_40_fits_bind_exact_inputs_and_reproduce_saved_stage_scores(artifacts):
    report, truth, groups, relation = artifacts
    progress = read(OUTPUT / "progress.json")
    assert report["completed_fits"] == 40
    fitted = 0
    for prefix, train_ids, validation_ids in stages(truth, groups):
        train = pd.read_parquet(OUTPUT / f"{prefix}_training_source.parquet")
        validation = pd.read_parquet(OUTPUT / f"{prefix}_validation_source.parquet")
        saved = pd.read_parquet(OUTPUT / f"{prefix}_scores.parquet")
        assert train.index.equals(train_ids) and validation.index.equals(validation_ids)
        assert not set(train_ids) & set(validation_ids)
        assert not set(groups.loc[train_ids, "group"]) & set(groups.loc[validation_ids, "group"])
        categorical = progress[prefix + "_inputs"]["categorical"]
        for name, spec in SPECS.items():
            key = prefix + "_" + name
            path = OUTPUT / (key + ".joblib")
            model = joblib.load(path)
            assert isinstance(model, DocumentLearner) and model.name == spec["learner"]
            assert model.training_rows == len(train_ids)
            assert model.training_positives == int(truth.loc[train_ids].is_fraud.sum())
            expected_params = PARAMETERS[spec["learner"]]["params"]
            assert all(model.model.get_params().get(k) == v for k, v in expected_params.items())
            x = inputs_for(train, relation, spec)
            assert model.columns == list(x.columns) and model.categorical == categorical
            input_hash = hashlib.sha256(x.to_parquet(index=True)).hexdigest()
            assert progress[key]["input_sha256"] == input_hash
            assert progress[key]["model_sha256"] == sha256(path)
            if len(validation_ids):
                np.testing.assert_allclose(model.scores(inputs_for(validation, relation, spec)), saved[name], rtol=0, atol=1e-12)
            fitted += 1
    assert fitted == 40


def test_inner_selection_and_outer_decisions_reconstruct_without_new_choices(artifacts):
    report, truth, groups, _relation = artifacts
    candidate_scores = pd.read_parquet(OUTPUT / "outer_candidate_oof.parquet")
    decisions = pd.read_parquet(OUTPUT / "candidate_nested_decisions.parquet")
    nested = pd.read_parquet(OUTPUT / "nested_predictions.parquet")
    assert nested.index.equals(truth.index) and candidate_scores.index.equals(truth.index)
    for outer in range(3):
        train_ids = truth.index[groups.fold != outer]
        validation_ids = truth.index[groups.fold == outer]
        inner_scores = pd.read_parquet(OUTPUT / f"outer_{outer}_inner_oof.parquet")
        recomputed = select_oof(truth.loc[train_ids], inner_scores)
        frozen_choice = report["nested"]["folds"][outer]
        assert recomputed["selected_model"] == frozen_choice["selected_model"]
        assert recomputed["thresholds"] == frozen_choice["thresholds"]
        assert recomputed["model_metrics"] == frozen_choice["model_metrics"]
        name = recomputed["selected_model"]
        assert nested.loc[validation_ids, "model"].eq(name).all()
        assert nested.loc[validation_ids, "threshold"].eq(recomputed["thresholds"][name]).all()
        np.testing.assert_allclose(nested.loc[validation_ids, "score"], candidate_scores.loc[validation_ids, name], rtol=0, atol=0)
        for candidate in CANDIDATES:
            assert decisions.loc[validation_ids, candidate + "_threshold"].eq(recomputed["thresholds"][candidate]).all()
            np.testing.assert_array_equal(decisions.loc[validation_ids, candidate + "_flag"],
                candidate_scores.loc[validation_ids, candidate].ge(recomputed["thresholds"][candidate]))
    assert decision_metrics(truth.is_fraud, nested.flag, groups.group) == report["nested"]["metrics"]
    for candidate in CANDIDATES:
        assert decision_metrics(truth.is_fraud, decisions[candidate + "_flag"], groups.group) == report["candidate_nested_metrics"][candidate]
    assert select_oof(truth, candidate_scores) == report["deployment_selection"]


def test_raw_development_labels_all_negatives_and_group_paydas_are_preserved(artifacts):
    report, truth, groups, _relation = artifacts
    raw = pd.concat([load_run(ROOT / "data/erpsim/raw", name)[0] for name in DEVELOPMENT], ignore_index=True)
    expected = document_truth(raw)
    for field in ("is_fraud", "source_rows", "positive_source_rows"):
        pd.testing.assert_series_equal(truth[field], expected[field])
    assert len(raw) == 108545 and len(truth) == 32558
    assert int(truth.is_fraud.sum()) == 18 and int((~truth.is_fraud).sum()) == 32540
    assert report["grouping"]["groups"] == groups.group.nunique()
    pd.testing.assert_series_equal(document_groups(raw).rename("group"), groups.group, check_dtype=False)
    assert checked_split(groups.group, truth.is_fraud, groups.fold, 3)["groups_spanning_folds"] == 0
    assert not any("fraud_3" in name or "normal_1" in name for name in report["source_sha256"])


def test_tampering_is_rejected_in_copy_without_changing_frozen_original(artifacts, tmp_path):
    report, *_ = artifacts
    cloned = tmp_path / "copy"
    cloned.mkdir()
    for path in OUTPUT.iterdir():
        if path.is_file():
            try:
                os.link(path, cloned / path.name)
            except OSError:
                shutil.copyfile(path, cloned / path.name)
    assert verify(ROOT, cloned)["analysis_id"] == report["analysis_id"]
    changed = cloned / "nested_predictions.parquet"
    changed.unlink()  # Break the hard link BEFORE changing bytes.
    changed.write_bytes(b"changed-copy-only")
    with pytest.raises(ValueError, match="artifact differs"):
        verify(ROOT, cloned)
    assert verify(ROOT, OUTPUT)["analysis_id"] == report["analysis_id"]
