import numpy as np
import pandas as pd
import pytest

from ieee_benchmark import splits


def source_frame():
    day = splits.DAY
    return pd.DataFrame({
        "TransactionDT": [10., 11., 12., 13., 10 + 120 * day, 11 + 120 * day,
                          12 + 120 * day, 13 + 120 * day, 10 + 150 * day, 11 + 150 * day,
                          12 + 150 * day, 13 + 150 * day],
        "isFraud": [0, 1, 0, 1] * 3,
        "amount": np.arange(12, dtype=float),
        "merchant": ["a"] * 12,
    }, index=pd.Index(range(100, 112), name="row_id"))


def test_fixed_relative_time_boundaries_both_classes_and_all_negatives_preserved():
    frame = source_frame()
    assignment, groups, summary = splits.split_data(frame)
    assert assignment.tolist() == ["train"] * 4 + ["validation"] * 4 + ["test"] * 4
    assert assignment.index.equals(frame.index) and groups.index.equals(frame.index)
    assert summary["time_origin"] == 10
    assert summary["train_end"] == 10 + 120 * splits.DAY
    assert summary["validation_end"] == 10 + 150 * splits.DAY
    assert summary["rows"] == {"train": 4, "validation": 4, "test": 4, "purged": 0}
    assert summary["positives"] == {"train": 2, "validation": 2, "test": 2, "purged": 0}
    assert all(value == 0 for value in summary["group_overlap"].values())
    assert frame.loc[assignment.eq("test"), "isFraud"].eq(0).sum() == 2
    for left, right in (("train", "validation"), ("train", "test"), ("validation", "test")):
        assert frame.loc[assignment.eq(left), "TransactionDT"].max() < frame.loc[assignment.eq(right), "TransactionDT"].min()


def test_equal_input_groups_purge_earlier_copies_with_all_final_test_rows_retained():
    frame = source_frame()
    # Same X, different labels, time and source IDs: grouping must ignore all three.
    frame.loc[100, "amount"] = frame.loc[108, "amount"]
    frame.loc[104, "amount"] = frame.loc[109, "amount"]
    frame.loc[101, "amount"] = frame.loc[106, "amount"]
    frame["TransactionID"] = np.arange(len(frame)) + 7000
    assignment, groups, summary = splits.split_data(frame)
    assert assignment.loc[[100, 104, 101]].eq("purged").all()
    assert groups.loc[100] == groups.loc[108]
    assert groups.loc[104] == groups.loc[109]
    assert groups.loc[101] == groups.loc[106]
    assert assignment.loc[[108, 109, 110, 111]].eq("test").all()
    assert summary["rows"]["test"] == 4 and summary["positives"]["test"] == 2
    assert all(value == 0 for value in summary["group_overlap"].values())


def test_group_membership_and_assignment_do_not_depend_on_label_values():
    original = source_frame()
    changed = original.copy()
    changed["isFraud"] = 1 - changed.isFraud
    split_a, group_a, _ = splits.split_data(original)
    split_b, group_b, _ = splits.split_data(changed)
    pd.testing.assert_series_equal(split_a, split_b)
    pd.testing.assert_series_equal(group_a, group_b)


def test_repeated_raw_missing_values_are_equal_groups():
    frame = source_frame()
    frame.loc[[100, 108], "amount"] = np.nan
    assignment, groups, _ = splits.split_data(frame)
    assert groups.loc[100] == groups.loc[108]
    assert assignment.loc[100] == "purged" and assignment.loc[108] == "test"


def test_hash_collision_is_verified_using_full_raw_values(monkeypatch):
    frame = source_frame()
    monkeypatch.setattr(splits.pd.util, "hash_pandas_object",
                        lambda raw, index: pd.Series(np.zeros(len(raw), dtype=np.uint64), index=raw.index))
    with pytest.raises(ValueError, match="collision"):
        splits.split_data(frame)


@pytest.mark.parametrize("case", ["empty", "duplicate_index", "missing_index", "missing_time",
                                  "duplicate_columns", "nan_time", "infinite_time", "negative_time",
                                  "fractional_target", "missing_class"])
def test_invalid_schema_time_labels_and_partition_adequacy_rejected(case):
    frame = source_frame()
    if case == "empty":
        frame = frame.iloc[:0]
    elif case == "duplicate_index":
        frame.index = [100] * len(frame)
    elif case == "missing_index":
        frame.index = [None] + list(range(1, len(frame)))
    elif case == "missing_time":
        frame = frame.drop(columns="TransactionDT")
    elif case == "duplicate_columns":
        frame = pd.concat([frame, frame[["isFraud"]]], axis=1)
    elif case == "nan_time":
        frame.loc[100, "TransactionDT"] = np.nan
    elif case == "infinite_time":
        frame.loc[100, "TransactionDT"] = np.inf
    elif case == "negative_time":
        frame.loc[100, "TransactionDT"] = -1
    elif case == "fractional_target":
        frame["isFraud"] = frame.isFraud.astype(float)
        frame.loc[100, "isFraud"] = .5
    else:
        frame.loc[[108, 109, 110, 111], "isFraud"] = 0
    with pytest.raises(ValueError):
        splits.split_data(frame)
