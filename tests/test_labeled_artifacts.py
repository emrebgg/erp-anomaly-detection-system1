"""Read-only consistency checks for a completed SAP-IDES labelled experiment."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from anomaly_recognition.integrity import sha256
from labeled_erp.features import feature_frame
from labeled_erp.ingest import load_table
from labeled_erp.integrity import verify
from labeled_erp.pipeline import SPLIT, metrics


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "sap_ides_labeled_v1"


@pytest.fixture(scope="module")
def published():
    if not (OUTPUT / "manifest.json").is_file():
        pytest.skip("Completed SAP-IDES labelled experiment is not available")
    if not (OUTPUT / "manifest.sha256").is_file():
        pytest.skip("SAP-IDES labelled experiment has not finished publishing its manifest")
    report = verify(ROOT, OUTPUT)
    return report, json.loads((OUTPUT / "freeze.json").read_text(encoding="utf-8"))


def _table_summary(report, table):
    return next(item for item in report["tables"] if item["table"] == table)


def _test_rows(frame):
    return frame.loc[frame["_template_id"].isin(SPLIT["test_templates"])].copy()


def test_frozen_hashes_and_whole_template_partitions_verify(published):
    report, freeze = published
    assert report["analysis_id"] == json.loads((OUTPUT / "manifest.json").read_text())["analysis_id"]
    for filename, digest in freeze["model_sha256"].items():
        assert sha256(OUTPUT / filename) == digest
    for table in ("accounting", "changes"):
        summary = _table_summary(report, table)
        partitions = summary["partitions"]
        seen = []
        for part in ("train", "validation", "test"):
            templates = set(partitions[part]["templates"])
            assert templates == set(SPLIT[f"{part}_templates"])
            seen.append(templates)
        assert all(not seen[i] & seen[j] for i in range(3) for j in range(i + 1, 3))
        assert set.union(*seen) == set(range(1, 23))


def test_accounting_cases_do_not_cross_template_partitions(published):
    frame = load_table(ROOT, "accounting")
    frame = frame.loc[frame["_template_id"].le(22)]
    # `Prozess` is the ingestion case ID. One case must stay within one template
    # and therefore within one train/validation/test partition.
    template_counts = frame.groupby("_instance_id", dropna=False)["_template_id"].nunique()
    assert template_counts.max() == 1
    split_by_template = {template: split for split, templates in SPLIT.items()
                         for template in templates}
    case_splits = frame.assign(_split=frame["_template_id"].map(split_by_template)).groupby(
        "_instance_id", dropna=False)["_split"].nunique()
    assert case_splits.max() == 1


@pytest.mark.parametrize("table", ["accounting", "changes"])
def test_saved_model_scores_flags_and_confusion_counts_reproduce(published, table):
    report, freeze = published
    source = _test_rows(load_table(ROOT, table))
    features = feature_frame(source, table)
    predictions = pd.read_parquet(OUTPUT / f"{table}_predictions.parquet")
    truth = pd.read_parquet(OUTPUT / f"{table}_truth.parquet")
    assert predictions["row_id"].tolist() == source["_row_id"].tolist()
    assert truth["row_id"].tolist() == source["_row_id"].tolist()
    assert not {"label", "process_label", "_label", "_process_label"} & set(predictions.columns)
    assert set(truth["label"].unique()) == {0, 1}

    bundle = joblib.load(OUTPUT / f"{table}_models.joblib")
    thresholds = freeze["thresholds"][table]
    summary = _table_summary(report, table)
    assert bundle["thresholds"] == thresholds
    assert bundle["selected_model"] == freeze["selected_models"][table] == summary["selected_model"]
    for name, model in bundle["models"].items():
        if name == "isolation_forest":
            matrix = bundle["preprocessor"].transform(features)
            scores = -model.score_samples(matrix)
        else:
            scores = model.predict_proba(features)[:, 1]
        np.testing.assert_allclose(predictions[f"{name}_score"].to_numpy(), scores, rtol=1e-10, atol=1e-12)
        flags = scores >= thresholds[name]
        np.testing.assert_array_equal(predictions[f"{name}_predicted"].to_numpy(dtype=bool), flags)
        actual = metrics(truth["label"].to_numpy(), scores, thresholds[name])
        recorded = summary["model_metrics"][name]
        for field in ("records", "tp", "fp", "fn", "tn"):
            assert actual[field] == recorded[field]
        assert recorded["threshold"] == thresholds[name]

    counts = summary["per_template"]
    assert sum(item["rows"] for item in counts) == summary["test_rows"]
    assert sum(item["positives"] for item in counts) == summary["test_positives"]
    assert all(item["detected"] + item["missed"] == item["positives"] for item in counts)


def test_real_source_feature_rows_ignore_labels_and_renamed_metadata(published):
    frame = load_table(ROOT, "accounting")
    frame = frame.loc[frame["_template_id"].le(22)].copy()
    original = feature_frame(frame, "accounting")
    positive = frame.index[frame["_label"].eq(1)][0]
    negative = frame.index[frame["_label"].eq(0)][0]

    altered = frame.copy()
    altered["_row_id"] = "renamed:" + altered["_row_id"].astype("string")
    altered["_template_id"] = altered["_template_id"] + 1000
    altered["_instance_id"] = "case:" + altered["_instance_id"].astype("string")
    altered["Prozess"] = "process:" + altered["Prozess"].astype("string")
    altered["_label"] = 1 - altered["_label"]
    altered["_process_label"] = 1 - altered["_process_label"]
    altered["Fraud (2. Label)"] = 1 - pd.to_numeric(altered["Fraud (2. Label)"])
    altered["Fraud"] = 1 - pd.to_numeric(altered["Fraud"])
    mutated_features = feature_frame(altered, "accounting")
    pd.testing.assert_frame_equal(original.loc[[positive, negative]], mutated_features.loc[[positive, negative]])
