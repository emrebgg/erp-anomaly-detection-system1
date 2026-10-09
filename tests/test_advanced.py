import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from erp_benchmark.advanced import (
    EconomicFeatures,
    CANDIDATES,
    cluster_intervals,
    document_features,
    document_folds,
    operating_point,
    safe_ratio,
)
from erp_benchmark.pipeline import features_only
from sales_audit.detector import evaluate


CATEGORICAL = ["material", "base unit of measure", "transaction", "account type", "vendor"]
NUMERIC = [
    "amount in local currency",
    "amount",
    "quantity",
    "total value",
    "total stock",
    "amount_5",
    "cash discount base",
    "quantity in entry unit",
    "quantity in order unit",
]


def make_frame(document_count=30, rows_per_document=2):
    rows = []
    for doc in range(document_count):
        for position in range(rows_per_document):
            row = {
                "document_id": f"run:doc:{doc}",
                "record_id": f"run:row:{doc}:{position}",
                "source_row": doc * rows_per_document + position,
                "Label": "Fraud" if doc % 5 == 0 else "NonFraud",
                "is_fraud": doc % 5 == 0,
                "Belegnummer": str(doc),
                "Position": str(position),
                "Erfassungsuhrzeit": f"08:{position:02d}",
                "Transaktionsart": "metadata-only",
                "material": f"M{doc % 4}",
                "base unit of measure": "EA",
                "transaction": f"T{doc % 3}",
                "account type": "K",
                "vendor": f"V{doc % 6}",
                "amount in local currency": float(100 + doc + position),
                "amount": float(80 + doc + position),
                "quantity": float(position + 1),
                "total value": float(1000 + 10 * doc),
                "total stock": float(50 + doc),
                "amount_5": float(5 + doc),
                "cash discount base": float(10 + doc),
                "quantity in entry unit": float(position + 1),
                "quantity in order unit": float(position + 1),
            }
            rows.append(row)
    return pd.DataFrame(rows)


def test_metadata_and_labels_do_not_enter_economic_features():
    frame = make_frame()
    selected = features_only(frame, CATEGORICAL, NUMERIC)
    changed = frame.copy()
    changed["Label"] = "changed"
    changed["is_fraud"] = ~changed["is_fraud"]
    changed["Belegnummer"] = "different"
    changed["Position"] = "999"
    changed["Erfassungsuhrzeit"] = "23:59"
    changed["Transaktionsart"] = "different metadata"
    changed["record_id"] = "different id"
    pd.testing.assert_frame_equal(selected, features_only(changed, CATEGORICAL, NUMERIC))

    engineer = EconomicFeatures(CATEGORICAL, NUMERIC).fit(frame.loc[~frame.is_fraud])
    assert_frame_equal(engineer.transform(frame), engineer.transform(changed))


def test_document_folds_never_split_rows_from_one_document():
    frame = make_frame(document_count=30, rows_per_document=3)
    row_folds, document_folds_by_id = document_folds(frame, n_splits=3)
    assert len(row_folds) == len(frame)
    assert len(document_folds_by_id) == frame.document_id.nunique()
    assigned = pd.Series(row_folds, index=frame.document_id).groupby(level=0).nunique()
    assert assigned.eq(1).all()


def test_safe_ratio_returns_missing_for_zero_denominator_and_finite_values_elsewhere():
    result = safe_ratio(pd.Series([10.0, -6.0, 3.0]), pd.Series([0.0, -2.0, 1e-12]))
    assert np.isnan(result.iloc[0])
    assert result.iloc[1] == 3.0
    assert np.isnan(result.iloc[2])
    assert np.isfinite(result.dropna()).all()


def test_document_features_are_invariant_to_row_order():
    frame = make_frame(document_count=8, rows_per_document=3)
    rows = frame[["amount", "quantity", "vendor", "material"]].copy()
    normal, categorical = document_features(frame, rows, ["vendor", "material"])
    order = np.random.default_rng(123).permutation(len(frame))
    shuffled, shuffled_categorical = document_features(frame.iloc[order], rows.iloc[order], ["vendor", "material"])
    assert categorical == shuffled_categorical
    assert_frame_equal(normal.sort_index(), shuffled.sort_index())


def test_operating_point_meets_both_90_percent_targets_when_separable():
    y = np.r_[np.zeros(30, dtype=int), np.ones(12, dtype=int)]
    scores = np.r_[np.linspace(0.0, 0.3, 30), np.linspace(0.7, 1.0, 12)]
    threshold, metrics = operating_point(y, scores)
    assert metrics["both_90_targets_met"] is True
    assert threshold >= 0.7
    assert metrics["precision"] >= 0.9
    assert metrics["recall"] >= 0.9


def test_cluster_intervals_are_reproducible_and_bounded():
    frame = make_frame(document_count=12, rows_per_document=3)
    scores = np.where(frame.is_fraud.to_numpy(), 0.8, 0.2)
    first = cluster_intervals(frame, scores, 0.5, "row", draws=1000)
    second = cluster_intervals(frame, scores, 0.5, "row", draws=1000)
    assert first == second
    assert first["method"].startswith("1000 stratified document-cluster")
    for metric in ("precision", "recall"):
        lo, hi = first[metric]
        assert 0 <= lo <= hi <= 1


def test_cluster_intervals_reject_missing_document_classes():
    frame = make_frame(document_count=12)
    frame['is_fraud'] = False
    with pytest.raises(ValueError, match='both positive and negative'):
        cluster_intervals(frame, np.zeros(len(frame)), .5, 'row')


def test_saved_selected_outputs_are_consistent_when_present():
    root = Path(__file__).resolve().parents[1] / "outputs" / "erpsim_advanced"
    development_path = root / "development.json"
    benchmark_path = root / "benchmark.json"
    if not development_path.exists() or not benchmark_path.exists():
        pytest.skip("Advanced ERPsim evaluation outputs are not available")

    development = json.loads(development_path.read_text(encoding="utf-8"))
    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    assert development["holdout_previously_inspected"] is True
    assert set(development["selected"]) == {"row", "document"}
    for unit, model in development["selected"].items():
        assert model in CANDIDATES
        assert benchmark["results"][unit]["model"] == model
        dev_metrics = development["metrics"][unit][model]
        assert benchmark["results"][unit]["threshold"] == dev_metrics["threshold"]
        assert 0 <= benchmark["results"][unit]["precision"] <= 1
        assert 0 <= benchmark["results"][unit]["recall"] <= 1


def test_saved_artifact_row_and_document_flags_match_reported_counts_when_present():
    root = Path(__file__).resolve().parents[1] / "outputs" / "erpsim_advanced"
    report_path = root / "benchmark.json"
    predictions_path = root / "predictions.parquet"
    if not report_path.exists() or not predictions_path.exists():
        pytest.skip("Advanced ERPsim holdout outputs are not available")

    report = json.loads(report_path.read_text(encoding="utf-8"))
    predictions = pd.read_parquet(predictions_path)
    row_result = report["results"]["row"]
    row_metrics = evaluate(
        predictions["is_fraud"].astype(int),
        predictions["row_score"].to_numpy(),
        row_result["threshold"],
    )
    for key in ("tp", "fp", "fn", "tn", "alarms"):
        assert row_metrics[key] == row_result[key]
    assert int(predictions["row_flag"].sum()) == row_result["alarms"]

    doc_result = report["results"]["document"]
    document_rows = predictions.groupby("document_id").agg(
        label=("is_fraud", "max"),
        score=("document_score", "first"),
        flag=("document_flag", "first"),
        score_count=("document_score", "nunique"),
        flag_count=("document_flag", "nunique"),
    )
    assert document_rows["score_count"].le(1).all()
    assert document_rows["flag_count"].le(1).all()
    doc_metrics = evaluate(
        document_rows["label"].astype(int),
        document_rows["score"].to_numpy(),
        doc_result["threshold"],
    )
    for key in ("tp", "fp", "fn", "tn", "alarms"):
        assert doc_metrics[key] == doc_result[key]
    assert int(document_rows["flag"].sum()) == doc_result["alarms"]
