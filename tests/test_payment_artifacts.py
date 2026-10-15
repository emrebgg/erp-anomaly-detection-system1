"""Optional end-to-end checks for a frozen local payment benchmark run."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from payment_benchmark.ingest import load_data
from payment_benchmark.integrity import verify
from payment_benchmark.metrics import evaluate, operating_point
from payment_benchmark.pipeline import choose
from payment_benchmark.splits import FEATURE_COLUMNS, split_data
from erpsim_context.models_v5 import CANDIDATES, PARAMETERS


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "card_payments_v1"
MANIFEST = OUTPUT / "manifest.json"


def _require_frozen_run():
    if not MANIFEST.is_file():
        pytest.skip("Frozen card-payment artifacts are not present")


def _assert_nested_close(actual, expected, path="root"):
    if isinstance(expected, dict):
        assert isinstance(actual, dict), path
        assert set(actual) == set(expected), path
        for key, value in expected.items():
            _assert_nested_close(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, (float, np.floating)):
        assert actual == pytest.approx(float(expected), rel=1e-12, abs=1e-12), path
    else:
        assert actual == expected, path


@pytest.fixture(scope="module")
def frozen_artifacts():
    _require_frozen_run()
    with MANIFEST.open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    report = verify(ROOT, OUTPUT)
    freeze = json.loads((OUTPUT / "freeze.json").read_text(encoding="utf-8"))
    plan = json.loads((OUTPUT / "plan.json").read_text(encoding="utf-8"))
    return {"manifest": manifest, "report": report, "freeze": freeze, "plan": plan}


@pytest.fixture(scope="module")
def raw_and_split(frozen_artifacts):
    source_rel = next(name for name in frozen_artifacts["plan"]["source_sha256"] if name.endswith(".arff"))
    raw = load_data(ROOT / Path(source_rel))
    assignment, groups, summary = split_data(raw)
    return raw, assignment, groups, summary


def test_frozen_manifest_and_split_match_pinned_source(frozen_artifacts, raw_and_split):
    raw, assignment, groups, summary = raw_and_split
    report = frozen_artifacts["report"]
    manifest = frozen_artifacts["manifest"]
    assert manifest["analysis_id"] == report["analysis_id"]
    assert report["split_summary"] == summary

    stored = pd.read_parquet(OUTPUT / "splits.parquet")
    assert stored.index.equals(raw.index)
    assert stored.columns.tolist() == ["split", "group"]
    assert stored["split"].tolist() == assignment.tolist()
    assert stored["group"].tolist() == groups.tolist()

    expected_rows = {"train": 144_786, "validation": 46_285, "test": 92_576}
    expected_positives = {"train": 281, "validation": 96, "test": 115}
    for partition, count in expected_rows.items():
        mask = assignment.eq(partition)
        assert int(mask.sum()) == count
        assert int(raw.loc[mask, "Class"].sum()) == expected_positives[partition]
    assert int((assignment == "purged").sum()) == len(raw) - sum(expected_rows.values())

    # Every row in the final time window remains in test, including negatives.
    raw_test = raw["Time"] >= 129_600
    stored_test_truth = pd.read_parquet(OUTPUT / "test_truth.parquet")
    assert assignment[raw_test].eq("test").all()
    assert stored_test_truth.index.equals(raw.index[raw_test])
    assert int(stored_test_truth["Class"].eq(0).sum()) == int(raw.loc[raw_test, "Class"].eq(0).sum())

    group_sets = {name: set(groups[assignment.eq(name)]) for name in ("train", "validation", "test")}
    assert not (group_sets["train"] & group_sets["validation"])
    assert not (group_sets["train"] & group_sets["test"])
    assert not (group_sets["validation"] & group_sets["test"])


def test_all_saved_feature_tables_use_only_the_29_declared_predictors(frozen_artifacts):
    assert frozen_artifacts["plan"]["feature_columns"] == list(FEATURE_COLUMNS)
    for name in ("train_features.parquet", "validation_features.parquet", "test_features.parquet"):
        features = pd.read_parquet(OUTPUT / name)
        assert features.columns.tolist() == list(FEATURE_COLUMNS)
        assert len(features.columns) == 29
        assert "Time" not in features and "Class" not in features
        assert all(pd.api.types.is_numeric_dtype(dtype) for dtype in features.dtypes)
        assert np.isfinite(features.to_numpy(dtype=float)).all()


def test_all_five_models_match_frozen_parameters_and_train_only_schema(frozen_artifacts):
    assert set(CANDIDATES) == set(frozen_artifacts["report"]["validation_metrics"])
    train_truth = pd.read_parquet(OUTPUT / "train_truth.parquet")["Class"]
    train_features = pd.read_parquet(OUTPUT / "train_features.parquet")
    assert train_features.index.equals(train_truth.index)
    assert len(train_features) == 144_786
    assert int(train_truth.sum()) == 281

    for name in CANDIDATES:
        learner = joblib.load(OUTPUT / f"final_{name}.joblib")
        assert learner.name == name
        assert learner.training_rows == len(train_features)
        assert learner.training_positives == int(train_truth.sum())
        assert learner.columns == list(FEATURE_COLUMNS)
        assert learner.categorical == []
        assert learner.feature_schema == {
            "columns": list(FEATURE_COLUMNS),
            "categorical": [],
            "categorical_indices": [],
            "categorical_dtype": "normalized_string_with_missing_sentinel",
            "numeric": list(FEATURE_COLUMNS),
            "numeric_dtype": "float64_with_nan",
        }
        actual_params = learner.model.get_params()
        for key, expected in PARAMETERS[name]["params"].items():
            # CatBoost omits explicit None parameters when serializing.
            if expected is not None:
                assert key in actual_params, f"{name} missing parameter {key}"
            assert actual_params.get(key) == expected, f"{name}.{key}: {actual_params.get(key)} != {expected}"


def test_validation_selection_and_test_metrics_reproduce_from_frozen_models(frozen_artifacts):
    report = frozen_artifacts["report"]
    validation_x = pd.read_parquet(OUTPUT / "validation_features.parquet")
    validation_y = pd.read_parquet(OUTPUT / "validation_truth.parquet")["Class"]
    test_x = pd.read_parquet(OUTPUT / "test_features.parquet")
    test_y = pd.read_parquet(OUTPUT / "test_truth.parquet")["Class"]
    saved_validation = pd.read_parquet(OUTPUT / "validation_predictions.parquet")
    saved_test = pd.read_parquet(OUTPUT / "test_predictions.parquet")
    selection = json.loads((OUTPUT / "validation_selection.json").read_text(encoding="utf-8"))
    assert saved_validation.index.equals(validation_x.index)
    assert saved_test.index.equals(test_x.index)
    assert test_y.index.equals(test_x.index)
    assert selection["selected_model"] == report["selected_model"]
    assert selection["thresholds"] == report["thresholds"]
    assert selection["validation_metrics"] == report["validation_metrics"]

    reproduced_validation = {}
    reproduced_test = {}
    for name in CANDIDATES:
        learner = joblib.load(OUTPUT / f"final_{name}.joblib")
        validation_scores = learner.scores(validation_x)
        test_scores = learner.scores(test_x)
        np.testing.assert_allclose(saved_validation[name + "_score"], validation_scores, rtol=1e-12, atol=1e-12)
        np.testing.assert_array_equal(saved_validation[name + "_flag"], validation_scores >= report["thresholds"][name])
        np.testing.assert_allclose(saved_test[name + "_score"], test_scores, rtol=1e-12, atol=1e-12)
        np.testing.assert_array_equal(saved_test[name + "_flag"], test_scores >= report["thresholds"][name])

        threshold, validation_metrics = operating_point(validation_y, validation_scores)
        assert threshold == pytest.approx(report["thresholds"][name], rel=1e-12, abs=1e-12)
        _assert_nested_close(validation_metrics, report["validation_metrics"][name], name + ".validation")
        reproduced_validation[name] = validation_metrics
        reproduced_test[name] = evaluate(test_y, test_scores, report["thresholds"][name])
        _assert_nested_close(reproduced_test[name], report["test_metrics"][name], name + ".test")

    assert choose(reproduced_validation) == report["selected_model"]
