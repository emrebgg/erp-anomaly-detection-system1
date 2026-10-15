"""Optional checks of complete local IEEE bundles; no fitting or test tuning."""
from __future__ import annotations

import gc
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from anomaly_recognition.integrity import json_bytes, sha256
from ieee_benchmark.context_features_v2 import NewContextFeatures
from ieee_benchmark.features import IeeeFeatures
from ieee_benchmark.ingest import load_data
from ieee_benchmark.integrity import verify as verify_v1
from ieee_benchmark.integrity_v2 import verify as verify_v2
from ieee_benchmark import models, models_v2
from ieee_benchmark.splits import DAY, TRAIN_DAYS, VALIDATION_DAYS, split_data
from payment_benchmark.recall_policy_v2 import MODES, evaluate_policy, select_models

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = {
    "v1": ("ieee_real_recall_v1", verify_v1, models, IeeeFeatures),
    "v2": ("ieee_context_recall_v2", verify_v2, models_v2, NewContextFeatures),
}
ROWS = {"train": 414_394, "validation": 83_534, "test": 92_427, "purged": 185}
POSITIVES = {"train": 14_599, "validation": 2_850, "test": 3_213, "purged": 1}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _close(actual, expected, path="root"):
    if isinstance(expected, dict):
        assert isinstance(actual, dict) and set(actual) == set(expected), path
        for key, value in expected.items():
            _close(actual[key], value, path + "." + str(key))
    elif isinstance(expected, (list, tuple)):
        assert isinstance(actual, (list, tuple)) and len(actual) == len(expected), path
        for index, value in enumerate(expected):
            _close(actual[index], value, path + "." + str(index))
    elif isinstance(expected, (float, np.floating)):
        assert actual == pytest.approx(float(expected), rel=1e-12, abs=1e-12), path
    else:
        assert actual == expected, path


@pytest.fixture(scope="module", params=tuple(EXPERIMENTS))
def frozen(request):
    name, verifier, model_module, feature_class = EXPERIMENTS[request.param]
    output = ROOT / "outputs" / name
    if not (output / "manifest.json").is_file():
        pytest.skip("Completed frozen IEEE " + request.param + " bundle is not present")
    report = verifier(ROOT, output)
    return {"version": request.param, "output": output, "report": report,
            "freeze": _read(output / "freeze.json"), "manifest": _read(output / "manifest.json"),
            "plan": _read(output / "plan.json"), "models": model_module, "feature_class": feature_class}


@pytest.fixture(scope="module")
def source_once():
    source = ROOT / "data/ieee_cis/raw/dataset_46858.pq"
    if not source.is_file():
        pytest.skip("Local IEEE source is not present")
    frame = load_data(source)
    assignment, groups, summary = split_data(frame)
    yield frame, assignment, groups, summary
    del frame, assignment, groups, summary
    gc.collect()


def test_ieee_frozen_bytes_identity_provenance_and_model_dependencies(frozen):
    report, manifest, freeze, plan = (frozen[key] for key in ("report", "manifest", "freeze", "plan"))
    output = frozen["output"]
    identity = hashlib.sha256(json_bytes(freeze)).hexdigest()
    assert manifest["analysis_id"] == report["analysis_id"] == identity
    assert (output / "manifest.sha256").read_text(encoding="ascii").strip() == sha256(output / "manifest.json")
    assert all(freeze[key] == value for key, value in plan.items())
    assert all(report[key] == value for key, value in freeze.items())
    assert report["erp_performance"] is None and report["legal_compliance"] is None
    assert report["system2_used"] is False
    assert report["primary_policy"] == "balanced80"
    assert report["candidates"] == [*frozen["models"].CANDIDATES, *frozen["models"].ENSEMBLES]
    if frozen["version"] == "v1":
        assert report["evaluation_kind"] == "independent_real_ieee_forward_time_holdout"
    else:
        assert report["evaluation_kind"] == "reused_ieee_forward_time_development_v2"
        assert report["protocol"]["prior_test_seen"] is True
        assert report["protocol"]["independent_test"] is False
    expected_models = {name + ".joblib" for name in frozen["models"].CANDIDATES} | {"features.joblib"}
    assert set(freeze["model_sha256"]) == expected_models
    assert all(manifest["files"][name] == digest for name, digest in freeze["model_sha256"].items())
    assert {"train_features.parquet", "train_truth.parquet", "validation_features.parquet",
            "validation_truth.parquet", "splits.parquet", "validation_scores.parquet"}.issubset(freeze["development_sha256"])


def test_ieee_pinned_raw_splits_and_all_test_negatives_are_preserved(frozen, source_once):
    frame, assignment, groups, summary = source_once
    output, report = frozen["output"], frozen["report"]
    assert len(frame) == 590_540 and int(frame.isFraud.sum()) == 20_663
    assert summary == report["split_summary"]
    assert summary["rows"] == ROWS
    assert summary["positives"] == POSITIVES
    assert all(value == 0 for value in summary["group_overlap"].values())
    saved = pd.read_parquet(output / "splits.parquet")
    assert saved.index.equals(frame.index) and saved.columns.tolist() == ["split", "group"]
    assert saved.split.tolist() == assignment.tolist()
    assert saved.group.tolist() == groups.tolist()
    for partition in ROWS:
        inside = assignment.eq(partition)
        assert int(inside.sum()) == ROWS[partition]
        assert int(frame.loc[inside, "isFraud"].sum()) == POSITIVES[partition]
    group_sets = {part: set(groups[assignment.eq(part)]) for part in ("train", "validation", "test")}
    assert not group_sets["train"] & group_sets["validation"]
    assert not group_sets["train"] & group_sets["test"]
    assert not group_sets["validation"] & group_sets["test"]
    cutoff = float(frame.TransactionDT.min()) + (TRAIN_DAYS + VALIDATION_DAYS) * DAY
    original_test = frame.TransactionDT.ge(cutoff)
    assert assignment[original_test].eq("test").all()
    for partition, fields in (("train", ["isFraud"]), ("validation", ["isFraud"]),
                              ("test", ["TransactionDT", "isFraud"])):
        truth = pd.read_parquet(output / (partition + "_truth.parquet"))
        expected = frame.loc[assignment.eq(partition), fields]
        pd.testing.assert_frame_equal(truth, expected, check_dtype=False)
    test_truth = pd.read_parquet(output / "test_truth.parquet")
    assert test_truth.index.equals(frame.index[original_test])
    assert int(test_truth.isFraud.eq(0).sum()) == 89_214


def test_ieee_feature_builder_schemas_train_inputs_and_sample_transforms(frozen, source_once):
    frame, assignment, _groups, _summary = source_once
    output, report = frozen["output"], frozen["report"]
    schema = report["feature_schema"]
    builder = joblib.load(output / "features.joblib")
    assert type(builder) is frozen["feature_class"]
    assert builder.fitted_ is True
    assert builder.output_columns_ == schema["columns"]
    assert builder.categorical == schema["categorical"]
    assert builder.dropped_columns_ == schema["dropped_train_allnull"]
    assert not set(schema["columns"]) & {"TransactionDT", "isFraud", "TransactionID"}
    progress = _read(output / "progress.json")
    for partition in ("train", "validation", "test"):
        path = output / (partition + "_features.parquet")
        parquet = pq.ParquetFile(path)
        assert parquet.metadata.num_rows == ROWS[partition]
        physical_columns = parquet.schema_arrow.names
        pandas_metadata = json.loads(parquet.schema_arrow.metadata[b"pandas"])
        indexes = pandas_metadata["index_columns"]
        if indexes == ["row_id"]:
            assert physical_columns == [*schema["columns"], "row_id"]
        else:
            # A contiguous source RangeIndex is stored in Parquet metadata,
            # rather than duplicated as a physical feature column.
            assert len(indexes) == 1 and indexes[0]["kind"] == "range"
            assert indexes[0]["name"] == "row_id"
            assert physical_columns == schema["columns"]
    inputs = {name: sha256(output / name) for name in ("train_features.parquet", "train_truth.parquet")}
    for candidate in frozen["models"].CANDIDATES:
        assert progress[candidate]["inputs"] == inputs
        assert progress[candidate]["training_rows"] == ROWS["train"]
        assert progress[candidate]["training_positives"] == POSITIVES["train"]
    for partition in ("validation", "test"):
        ids = assignment.index[assignment.eq(partition)]
        sample_ids = ids[np.linspace(0, len(ids) - 1, 64, dtype=int)]
        raw = frame.loc[sample_ids].drop(columns=["isFraud", "TransactionID"], errors="ignore")
        if frozen["version"] == "v1":
            raw = raw.drop(columns="TransactionDT")
        expected = builder.transform(raw)
        stored = pd.read_parquet(output / (partition + "_features.parquet")).loc[sample_ids]
        pd.testing.assert_frame_equal(stored, expected, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
        del stored, expected
    # V2 training contexts are intentionally leave-one-out; transform(train)
    # uses the full reference and must not be asserted equal to its fit table.
    if frozen["version"] == "v2":
        assert builder.amount_references_


def test_ieee_all_native_models_scores_selection_and_metrics_reproduce(frozen):
    output, report, model_module = frozen["output"], frozen["report"], frozen["models"]
    validation_x = pd.read_parquet(output / "validation_features.parquet")
    test_x = pd.read_parquet(output / "test_features.parquet")
    validation_y = pd.read_parquet(output / "validation_truth.parquet").isFraud
    test_y = pd.read_parquet(output / "test_truth.parquet").isFraud
    validation_saved = pd.read_parquet(output / "validation_scores.parquet")
    test_saved = pd.read_parquet(output / "test_scores.parquet")
    assert validation_y.index.equals(validation_x.index) == validation_saved.index.equals(validation_x.index)
    assert test_y.index.equals(test_x.index) == test_saved.index.equals(test_x.index)
    validation, test = pd.DataFrame(index=validation_x.index), pd.DataFrame(index=test_x.index)
    for name in model_module.CANDIDATES:
        learner = joblib.load(output / (name + ".joblib"))
        expected_class = models.IeeeLearner if frozen["version"] == "v1" else models_v2.ContextLearner
        assert type(learner) is expected_class
        assert learner.name == name and learner.columns == report["feature_schema"]["columns"]
        assert learner.categorical == report["feature_schema"]["categorical"]
        assert learner.training_rows == ROWS["train"] and learner.training_positives == POSITIVES["train"]
        actual_params = learner.model.get_params()
        for key, wanted in model_module.PARAMETERS[name]["params"].items():
            assert actual_params.get(key) == wanted, (name, key)
        validation[name], test[name] = learner.scores(validation_x), learner.scores(test_x)
        del learner
        gc.collect()
    validation, test = model_module.ensemble_scores(validation), model_module.ensemble_scores(test)
    pd.testing.assert_frame_equal(validation, validation_saved, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
    pd.testing.assert_frame_equal(test, test_saved, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
    selected = select_models(validation_y, {name: validation[name] for name in validation})
    _close(selected, report["selections"])
    _close(_read(output / "validation_selection.json"), selected)
    for name in validation:
        own = select_models(validation_y, {name: validation[name]})
        _close(own, report["candidate_validation_selections"][name], name)
        for mode in MODES:
            expected = evaluate_policy(test_y, test[name], own[mode]["threshold"])
            _close(expected, report["candidate_test_metrics"][name][mode], name + "." + mode)
    for mode in MODES:
        choice = selected[mode]
        expected = evaluate_policy(test_y, test[choice["model"]], choice["threshold"])
        _close(expected, report["test_metrics"][mode], mode)
