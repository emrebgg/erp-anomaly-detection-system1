"""Regression checks for the completed context study's frozen artifacts."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pandas.testing as pdt
import pytest

from anomaly_recognition.integrity import sha256
from labeled_erp.features_v2 import feature_frame
from labeled_erp.ingest import load_table
from labeled_erp.integrity import verify
from labeled_erp.pipeline import SPLIT, metrics
from labeled_erp.pipeline_v2 import (
    CODE,
    ENSEMBLE,
    FOLDS,
    SOURCE,
    TABLES,
    score_bundle,
    select_model,
    study_splits,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "sap_ides_context_v2"
MANIFEST = OUTPUT / "manifest.json"
pytestmark = pytest.mark.skipif(not MANIFEST.is_file(), reason="context v2 artifacts are not complete yet")


@pytest.fixture(scope="module")
def artifacts():
    report = verify(ROOT, OUTPUT)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    freeze = json.loads((OUTPUT / "freeze.json").read_text(encoding="utf-8"))
    return report, manifest, freeze


def _table_report(report, table):
    return next(item for item in report["tables"] if item["table"] == table)


def _study_report(report, table, study):
    table_data = _table_report(report, table)
    if study == "primary":
        return table_data
    return next(item for item in table_data["grouped_development"]["folds"] if item["fold"] == study)


def _load_frames(table):
    frame = load_table(ROOT, table)
    frame = frame.loc[frame["_template_id"].le(22)].copy()
    feature_sets = {version: feature_frame(frame, table, version) for version in ("base", "context")}
    return frame, feature_sets


def _artifact_key(table, study):
    return f"{table}_{study}"


def test_manifest_code_source_and_model_hashes_are_verified(artifacts):
    report, manifest, freeze = artifacts
    assert report["version"] == "sap_ides_context_v2"
    assert freeze["code_sha256"]
    assert freeze["source_sha256"]
    assert set(freeze["code_sha256"]) == set(CODE)
    assert set(freeze["source_sha256"]) == set(SOURCE)
    for name, digest in {**freeze["code_sha256"], **freeze["source_sha256"]}.items():
        assert sha256(ROOT / name) == digest
    assert set(freeze["model_sha256"]) == {
        f"{table}_{study}_models.joblib"
        for table in TABLES
        for study in ("primary", *(f"fold_{i}" for i in range(len(FOLDS))))
    }
    for name, digest in freeze["model_sha256"].items():
        assert sha256(OUTPUT / name) == digest
        assert manifest["files"][name] == digest
    # verify() checks every frozen source/code input and every manifest member.
    assert verify(ROOT, OUTPUT)["analysis_id"] == report["analysis_id"]


def test_primary_and_fold_splits_are_disjoint_whole_template_partitions(artifacts):
    report, _, _ = artifacts
    splits = report["splits"]
    assert splits == study_splits()
    assert set(splits) == {"primary", *(f"fold_{i}" for i in range(len(FOLDS)))}
    for split in splits.values():
        train, validation, test = (set(split[f"{part}_templates"])
                                   for part in ("train", "validation", "test"))
        assert not train & validation and not train & test and not validation & test
        assert train | validation | test == set(range(1, 23))


@pytest.mark.parametrize("table", TABLES)
def test_grouped_oof_covers_each_source_row_once(table, artifacts):
    report, _, _ = artifacts
    frame = load_table(ROOT, table)
    frame = frame.loc[frame["_template_id"].le(22), ["_row_id", "_template_id", "_label"]]
    oof = pd.read_parquet(OUTPUT / f"{table}_grouped_oof.parquet")
    assert oof["row_id"].is_unique
    assert set(oof["row_id"]) == set(frame["_row_id"])
    assert len(oof) == len(frame)
    joined = oof.merge(frame.rename(columns={"_row_id": "row_id", "_template_id": "template_id",
                                             "_label": "label"}), on="row_id", validate="one_to_one")
    assert joined["template_id_x"].equals(joined["template_id_y"])
    assert joined["label_x"].equals(joined["label_y"])
    assert set(oof["template_id"]) == set(range(1, 23))
    assert report["study_status"] == "development_after_previous_test_seen"


@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize("study", ("primary", *(f"fold_{i}" for i in range(len(FOLDS)))))
def test_thresholds_selections_and_per_template_confusions_match_saved_rows(table, study, artifacts):
    report, _, freeze = artifacts
    key = _artifact_key(table, study)
    result = _study_report(report, table, study)
    bundle = joblib.load(OUTPUT / f"{key}_models.joblib")
    assert bundle["thresholds"] == freeze["thresholds"][key]
    assert bundle["selected_model"] == freeze["selected_models"][key]
    assert select_model(result["threshold_selection"], result["validation_ap"]) == result["selected_model"]

    predictions = pd.read_parquet(OUTPUT / f"{key}_predictions.parquet")
    truth = pd.read_parquet(OUTPUT / f"{key}_truth.parquet")
    assert predictions["row_id"].is_unique and truth["row_id"].is_unique
    joined = truth.merge(predictions, on="row_id", validate="one_to_one")
    for model, threshold in bundle["thresholds"].items():
        expected = joined[f"{model}_score"].to_numpy() >= threshold
        np.testing.assert_array_equal(joined[f"{model}_predicted"].to_numpy(dtype=bool), expected)
        observed = metrics(joined["label"].to_numpy(), joined[f"{model}_score"].to_numpy(), threshold)
        assert observed == result["model_metrics"][model]

    selected = result["selected_model"]
    per_template = {int(item["template_id"]): item for item in result["per_template"]}
    for template, rows in joined.groupby("template_id", sort=False):
        y = rows["label"].to_numpy(dtype=bool)
        p = rows[f"{selected}_predicted"].to_numpy(dtype=bool)
        assert per_template[int(template)] == {
            "template_id": int(template), "rows": len(rows), "positives": int(y.sum()),
            "detected": int((y & p).sum()), "missed": int((y & ~p).sum()),
        }


@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize("study", ("primary", "fold_0"))
def test_primary_and_fold_zero_saved_scores_reproduce_from_frozen_bundle(table, study):
    frame, feature_sets = _load_frames(table)
    bundle = joblib.load(OUTPUT / f"{_artifact_key(table, study)}_models.joblib")
    split = study_splits()[study]
    test = frame["_template_id"].isin(split["test_templates"])
    expected = pd.read_parquet(OUTPUT / f"{_artifact_key(table, study)}_predictions.parquet")
    scores = score_bundle(bundle, {version: data.loc[test] for version, data in feature_sets.items()})
    assert len(expected) == int(test.sum())
    for name, values in scores.items():
        np.testing.assert_allclose(expected[f"{name}_score"], values, rtol=1e-7, atol=1e-9)


@pytest.mark.parametrize("table", TABLES)
@pytest.mark.parametrize("study", ("primary", *(f"fold_{i}" for i in range(len(FOLDS)))))
def test_ensemble_saved_score_is_equal_mean_of_context_members(table, study):
    key = _artifact_key(table, study)
    bundle = joblib.load(OUTPUT / f"{key}_models.joblib")
    predictions = pd.read_parquet(OUTPUT / f"{key}_predictions.parquet")
    members = np.column_stack([predictions[f"{member}_score"] for member in bundle["ensemble_members"]])
    np.testing.assert_allclose(predictions[f"{ENSEMBLE}_score"], members.mean(axis=1), rtol=1e-12, atol=1e-12)


@pytest.mark.parametrize("table", TABLES)
def test_primary_oof_study_provenance_and_performance_claims_are_scoped(table, artifacts):
    report, _, _ = artifacts
    assert report["study_status"] == "development_after_previous_test_seen"
    assert report["real_company_precision"] is None
    assert report["real_company_recall"] is None
    result = _table_report(report, table)
    if "real_company_precision" in result:
        assert result["real_company_precision"] is None
    if "real_company_recall" in result:
        assert result["real_company_recall"] is None


def _bijection(values, prefix):
    unique = pd.Series(values, dtype="string").dropna().unique()
    return {value: f"{prefix}{index}" for index, value in enumerate(unique)}


@pytest.mark.parametrize("table", TABLES)
def test_context_features_ignore_labels_and_bijective_identifier_renames(table):
    frame = load_table(ROOT, table)
    train_validation = set(SPLIT["train_templates"] + SPLIT["validation_templates"])
    source = frame.loc[frame["_template_id"].isin(train_validation)].copy().reset_index(drop=True)
    baseline = feature_frame(source, table, "context")
    changed = source.copy()
    id_columns = (["_row_id", "_instance_id", "BUKRS", "BELNR", "GJAHR", "USNAM", "ZZBUSPARTN", "Prozess"]
                  if table == "accounting" else
                  ["_row_id", "_instance_id", "Prozess", "MANDANT", "OBJECTID", "CHANGENR", "TABKEY", "USERNAME"])
    for column in id_columns:
        if column in changed:
            changed[column] = changed[column].map(_bijection(changed[column], column + "_"))
    changed["_template_id"] = changed["_template_id"].map({value: value + 100 for value in changed["_template_id"].unique()})
    for column in ("_label", "_process_label"):
        changed[column] = 1 - changed[column]
    for column in ("Fraud", "Fraud (2. Label)"):
        if column in changed:
            changed[column] = 1 - pd.to_numeric(changed[column]).astype(int)
    pdt.assert_frame_equal(baseline, feature_frame(changed, table, "context"))


@pytest.mark.parametrize("table", TABLES)
def test_adding_a_new_case_or_document_copy_does_not_change_existing_features(table):
    frame = load_table(ROOT, table)
    train_validation = set(SPLIT["train_templates"] + SPLIT["validation_templates"])
    source = frame.loc[frame["_template_id"].isin(train_validation)].copy().reset_index(drop=True)
    groups = (source.groupby(["_template_id", "_instance_id"], dropna=True, sort=False).size()
              if table == "accounting" else
              source.groupby(["_template_id", "MANDANT", "OBJECTCLAS", "OBJECTID", "CHANGENR"], dropna=True, sort=False).size())
    chosen = groups.index[0]
    if table == "accounting":
        mask = source["_template_id"].eq(chosen[0]) & source["_instance_id"].eq(chosen[1])
        copied = source.loc[mask].copy()
        copied["_instance_id"] = "independent-copy-instance"
        copied["BUKRS"] = "independent-copy-company"
        copied["BELNR"] = [f"independent-copy-doc-{i}" for i in range(len(copied))]
        copied["GJAHR"] = "2099"
    else:
        key_columns = ["_template_id", "MANDANT", "OBJECTCLAS", "OBJECTID", "CHANGENR"]
        mask = pd.Series(True, index=source.index)
        for column, value in zip(key_columns, chosen):
            mask &= source[column].eq(value)
        copied = source.loc[mask].copy()
        copied["OBJECTID"] = "independent-copy-object"
        copied["CHANGENR"] = "independent-copy-change"
    baseline = feature_frame(source, table, "context")
    combined = pd.concat([source, copied], ignore_index=True)
    actual = feature_frame(combined, table, "context").iloc[:len(source)].reset_index(drop=True)
    pdt.assert_frame_equal(baseline.reset_index(drop=True), actual)
