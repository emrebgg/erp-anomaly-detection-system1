import numpy as np
import pandas as pd
import pytest

from payment_benchmark import splits


def _row(time, label, amount, v1=0.0):
    values = {f"V{i}": 0.0 for i in range(1, 29)}
    values["V1"] = v1
    values.update(Time=time, Class=label, Amount=amount)
    return values


def _frame(rows):
    return pd.DataFrame(rows, index=pd.Index(range(100, 100 + len(rows)), name="row_id"))


def _balanced_windows():
    return _frame([
        _row(10, 0, 1), _row(20, 1, 2),
        _row(86_400, 0, 3), _row(86_401, 1, 4),
        _row(129_600, 0, 5), _row(129_601, 1, 6),
    ])


def test_feature_groups_ignore_time_label_row_id_and_normalize_signed_zero():
    frame = _frame([_row(1, 0, -0.0), _row(2, 1, 0.0)])
    first = splits.feature_groups(frame)
    changed = frame.copy()
    changed["Time"] = [129_600, 86_400]
    changed["Class"] = [1, 0]
    changed.index = [900, 901]
    second = splits.feature_groups(changed)
    assert first.iloc[0] == first.iloc[1]
    assert second.tolist() == first.tolist()

    almost_equal = frame.copy()
    almost_equal.loc[almost_equal.index[1], "Amount"] = np.nextafter(0.0, 1.0)
    assert splits.feature_groups(almost_equal).nunique() == 2


def test_exact_window_boundaries_assign_to_later_partition():
    assignment, _, summary = splits.split_data(_balanced_windows())
    assert assignment.tolist() == ["train", "train", "validation", "validation", "test", "test"]
    assert summary["time_bounds"] == {
        "train": {"min": 10.0, "max": 20.0},
        "validation": {"min": 86_400.0, "max": 86_401.0},
        "test": {"min": 129_600.0, "max": 129_601.0},
        "purged": None,
    }


def test_earlier_duplicates_are_quarantined_and_every_test_row_is_kept():
    rows = [
        _row(10, 0, 1), _row(20, 1, 2), _row(30, 0, 7),
        _row(86_400, 0, 1), _row(86_401, 1, 3), _row(86_402, 0, 8),
        _row(129_600, 0, 1), _row(129_601, 1, 1), _row(129_602, 0, 4),
    ]
    assignment, groups, summary = splits.split_data(_frame(rows))
    assert assignment.tolist() == ["purged", "train", "train", "purged", "validation", "validation", "test", "test", "test"]
    assert summary["purge_counts_by_reason"] == {
        "train_duplicate_of_validation": 0,
        "train_duplicate_of_test": 1,
        "validation_duplicate_of_test": 1,
    }
    assert summary["row_counts"] == {"train": 2, "validation": 2, "test": 3, "purged": 2}
    assert summary["positive_counts"]["test"] == 1
    assert groups.index.equals(assignment.index)
    assert sum(summary["row_counts"].values()) == summary["total_rows"]
    assert set(summary["cross_partition_group_counts"].values()) == {0}


def test_later_feature_duplicate_purge_is_transductive_and_label_independent():
    frame = _frame([
        _row(10, 0, 1), _row(20, 1, 2), _row(30, 0, 7),
        _row(86_400, 0, 3), _row(86_401, 1, 4),
        _row(129_600, 0, 1), _row(129_601, 1, 5), _row(129_602, 0, 6),
    ])
    original, _, _ = splits.split_data(frame)
    # Reversing the later duplicate's label cannot change its purge decision.
    relabeled = frame.copy()
    relabeled.loc[relabeled.index[4], "Class"] = 1
    changed, _, _ = splits.split_data(relabeled)
    assert original.tolist() == changed.tolist()
    assert original.iloc[0] == "purged"


def test_validation_duplicate_purges_train_and_opposite_label_group_is_counted():
    rows = [
        _row(10, 0, 1), _row(20, 1, 2), _row(30, 0, 7),
        _row(86_400, 1, 1), _row(86_401, 0, 3),
        _row(129_600, 0, 4), _row(129_601, 1, 5),
    ]
    assignment, _, summary = splits.split_data(_frame(rows))
    assert assignment.tolist() == ["purged", "train", "train", "validation", "validation", "test", "test"]
    assert summary["purge_counts_by_reason"]["train_duplicate_of_validation"] == 1
    assert summary["mixed_label_group_count"] == 1


def test_sha256_collision_with_distinct_vectors_is_rejected(monkeypatch):
    class ConstantDigest:
        def hexdigest(self):
            return "collision"

    monkeypatch.setattr(splits.hashlib, "sha256", lambda _: ConstantDigest())
    frame = _frame([_row(1, 0, 1), _row(2, 1, 2)])
    with pytest.raises(ValueError, match="collision"):
        splits.feature_groups(frame)


def test_missing_retained_class_is_infeasible():
    frame = _balanced_windows()
    frame.loc[frame["Time"] < 86_400, "Class"] = 0
    with pytest.raises(ValueError, match="train partition must contain both"):
        splits.split_data(frame)


def test_schema_and_non_finite_values_are_rejected():
    frame = _balanced_windows().assign(row_id_column=123)
    with pytest.raises(ValueError, match="unexpected columns"):
        splits.feature_groups(frame)
    frame = _balanced_windows()
    frame["Amount"] = frame["Amount"].astype(float)
    frame.loc[frame.index[0], "Amount"] = np.inf
    with pytest.raises(ValueError, match="non-finite"):
        splits.split_data(frame)


def test_missing_row_id_is_rejected():
    frame = _balanced_windows()
    frame.index = pd.Index([100, 101, 102, 103, 104, None], name="row_id")
    with pytest.raises(ValueError, match="row_id values must not be missing"):
        splits.feature_groups(frame)
