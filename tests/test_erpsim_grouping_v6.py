import numpy as np
import pandas as pd
import pytest

from erpsim_context.source_features_v3 import SOURCE_CATEGORICAL, SOURCE_NUMERIC
from erpsim_context.grouping_v6 import document_groups, group_folds, split_summary


def _raw_frame():
    rows = []
    for i in range(12):
        row = {name: f"cat-{j}-{i % 3}" for j, name in enumerate(SOURCE_CATEGORICAL)}
        row.update({name: float((i + 1) * (j + 2)) for j, name in enumerate(SOURCE_NUMERIC)})
        row["document_id"] = f"run-{i % 2}:doc-{i}"
        row["is_fraud"] = i % 2
        row["Label"] = "metadata"
        row["Erfassungsuhrzeit"] = f"{i:02}:00"
        rows.append(row)
    return pd.DataFrame(rows)


def test_signatures_ignore_labels_metadata_and_row_order():
    frame = _raw_frame()
    expected = document_groups(frame)
    changed = frame.sample(frac=1, random_state=91).copy()
    changed["is_fraud"] = 1 - changed["is_fraud"]
    changed["Label"] = "changed"
    changed["Erfassungsuhrzeit"] = "different"
    changed["document_id"] = changed["document_id"].str.replace("run-", "other-run-", regex=False)
    actual = document_groups(changed)
    expected.index = expected.index.str.replace("run-", "other-run-", regex=False)
    pd.testing.assert_series_equal(actual.sort_index(), expected.sort_index())


def test_signature_preserves_row_multiplicity_and_normalizes_zero():
    frame = _raw_frame().iloc[:2].copy()
    frame.loc[frame.index[0], SOURCE_NUMERIC[0]] = -0.0
    frame.loc[frame.index[1], SOURCE_NUMERIC[0]] = 0.0
    frame.loc[frame.index[1], SOURCE_CATEGORICAL[0]] = frame.loc[frame.index[0], SOURCE_CATEGORICAL[0]]
    a = pd.concat([frame.iloc[[0]], frame.iloc[[1]]], ignore_index=True)
    b = a.iloc[::-1].copy()
    b["document_id"] = "run-b:doc-b"
    a["document_id"] = "run-a:doc-a"
    duplicate_groups = document_groups(pd.concat([a, b], ignore_index=True))
    assert duplicate_groups.loc["run-a:doc-a"] == duplicate_groups.loc["run-b:doc-b"]
    extra = pd.concat([b, b.iloc[[0]]], ignore_index=True)
    extra["document_id"] = "run-c:doc-c"
    changed_groups = document_groups(pd.concat([a, extra], ignore_index=True))
    assert changed_groups.loc["run-a:doc-a"] != changed_groups.loc["run-c:doc-c"]


def test_signature_groups_equivalent_aggregates_with_different_row_pairings():
    left = _raw_frame().iloc[:2].copy()
    right = left.copy()
    right[SOURCE_NUMERIC] = right[SOURCE_NUMERIC].iloc[::-1].to_numpy()
    left["document_id"] = "run-left:doc-1"
    right["document_id"] = "run-right:doc-9"
    groups = document_groups(pd.concat([left, right], ignore_index=True))
    assert groups.loc["run-left:doc-1"] == groups.loc["run-right:doc-9"]


def test_group_folds_are_deterministic_and_keep_identical_documents_together():
    frame = _raw_frame()
    # Pair equivalent documents from opposite runs; their labels stay aligned.
    clone = frame.iloc[[0, 1]].copy()
    clone["document_id"] = clone["document_id"].str.replace("run-0", "clone", regex=False)
    frame = pd.concat([frame, clone], ignore_index=True)
    groups = document_groups(frame)
    labels = frame.groupby("document_id", sort=True).is_fraud.max()
    folds = group_folds(groups, labels)
    pd.testing.assert_series_equal(folds, group_folds(groups, labels))
    together = pd.DataFrame({"group": groups, "fold": folds}).groupby("group").fold.nunique()
    assert together.max() == 1
    summary = split_summary(groups, labels, folds)
    assert summary["groups_spanning_folds"] == 0
    assert sum(v["documents"] for v in summary["folds"].values()) == len(labels)
    assert all(v["positive_documents"] and v["negative_documents"] for v in summary["folds"].values())


def test_malformed_raw_schema_or_ids_are_rejected():
    frame = _raw_frame()
    with pytest.raises(ValueError, match="missing required schema"):
        document_groups(frame.drop(columns=[SOURCE_NUMERIC[0]]))
    with pytest.raises(ValueError, match="columns must be unique"):
        document_groups(pd.concat([frame, frame[[SOURCE_NUMERIC[0]]]], axis=1))
    frame.loc[0, "document_id"] = None
    with pytest.raises(ValueError, match="IDs must be non-empty"):
        document_groups(frame)


def test_alignment_and_insufficient_positive_groups_are_rejected():
    groups = pd.Series(["a", "b", "c", "d", "e", "f"], index=list("abcdef"))
    labels = pd.Series([0, 0, 0, 0, 1, 1], index=list("abcdef"))
    with pytest.raises(ValueError, match="aligned document IDs"):
        group_folds(groups, labels.rename(index={"a": "z"}))
    with pytest.raises(ValueError, match="at least n_splits distinct groups"):
        group_folds(groups, labels)
    with pytest.raises(ValueError, match="aligned document IDs"):
        split_summary(groups, labels, pd.Series([0] * 6, index=list("abcdeg")))


def test_two_fold_split_and_shuffled_alignment_validation():
    groups = pd.Series([f"g{i}" for i in range(8)], index=list("abcdefgh"))
    labels = pd.Series([0, 1, 0, 1, 0, 1, 0, 1], index=list("abcdefgh"))
    folds = group_folds(groups, labels, n_splits=2, seed=42)
    assert set(folds.unique()) == {0, 1}
    assert all(labels[folds.eq(fold)].nunique() == 2 for fold in (0, 1))
    with pytest.raises(ValueError, match="exactly aligned"):
        group_folds(groups, labels.iloc[::-1], n_splits=2)
