"""Leakage-resistant temporal splits for the ULB credit-card benchmark.

Only the original anonymized predictors and transaction amount define feature
identity. Time chooses a split window; labels and row identifiers never enter
the feature signature.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Any

import numpy as np
import pandas as pd


FEATURE_COLUMNS = tuple([*(f"V{i}" for i in range(1, 29)), "Amount"])
REQUIRED_COLUMNS = frozenset(("Time", "Class", *FEATURE_COLUMNS))
TRAIN_END_SECONDS = 86_400.0
VALIDATION_END_SECONDS = 129_600.0


def _validate_frame(frame: pd.DataFrame) -> None:
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame")
    if not frame.index.is_unique:
        raise ValueError("frame index must contain unique row_id values")
    if frame.index.hasnans:
        raise ValueError("frame index row_id values must not be missing")
    if frame.columns.has_duplicates:
        raise ValueError("frame columns must be unique")
    missing = REQUIRED_COLUMNS.difference(frame.columns)
    extra = set(frame.columns).difference(REQUIRED_COLUMNS)
    if missing or extra:
        details = []
        if missing:
            details.append(f"missing columns: {sorted(missing)}")
        if extra:
            details.append(f"unexpected columns: {sorted(extra)}")
        raise ValueError("invalid payment benchmark schema (" + "; ".join(details) + ")")

    for column in REQUIRED_COLUMNS:
        values = frame[column]
        if not pd.api.types.is_numeric_dtype(values.dtype) or pd.api.types.is_bool_dtype(values.dtype):
            raise ValueError(f"{column} must be numeric; categorical data is not supported")
        numeric = values.to_numpy(dtype=np.float64, na_value=np.nan)
        if not np.isfinite(numeric).all():
            raise ValueError(f"{column} contains a missing or non-finite value")
    labels = frame["Class"].to_numpy()
    if not np.isin(labels, (0, 1)).all():
        raise ValueError("Class must contain only binary 0/1 labels")
    if (frame["Time"].to_numpy(dtype=np.float64) < 0).any():
        raise ValueError("Time must be non-negative seconds")


def _canonical_feature_bytes(values: np.ndarray) -> bytes:
    """Encode an exact feature vector as little-endian float64, folding signed zero."""
    canonical = np.asarray(values, dtype="<f8").copy()
    canonical[canonical == 0.0] = 0.0  # -0.0 and +0.0 have identical feature identity.
    return canonical.tobytes(order="C")


def feature_groups(frame: pd.DataFrame) -> pd.Series:
    """Return stable SHA-256 identities for exact V1..V28+Amount vectors.

    No rounding is performed. If a SHA-256 digest is ever observed for two
    different canonical vectors, fail instead of merging those rows.
    """
    _validate_frame(frame)
    digests: list[str] = []
    canonical_by_digest: dict[str, bytes] = {}
    features = frame.loc[:, FEATURE_COLUMNS].to_numpy(dtype=np.float64, copy=False)
    for vector in features:
        canonical = _canonical_feature_bytes(vector)
        digest = hashlib.sha256(canonical).hexdigest()
        previous = canonical_by_digest.setdefault(digest, canonical)
        if previous != canonical:
            raise ValueError(f"SHA-256 feature-group collision detected for digest {digest}")
        digests.append(digest)
    return pd.Series(digests, index=frame.index, name="feature_group", dtype="object")


def split_data(frame: pd.DataFrame) -> tuple[pd.Series, pd.Series, dict[str, Any]]:
    """Assign rows to chronological train/validation/test sets with duplicate purging.

    Time windows are [0, 24h), [24h, 36h), and [36h, end). Every test row is
    retained. If a feature group occurs in a later window, its earlier rows
    are quarantined, with test taking precedence over validation. Labels are
    used only for diagnostics and retained-class feasibility checks. Duplicate
    purging uses all rows' timestamps and feature vectors, including later
    windows, so the purge decision is transductive with respect to later X;
    labels do not influence which rows are quarantined.
    """
    _validate_frame(frame)
    groups = feature_groups(frame)
    times = frame["Time"].to_numpy(dtype=np.float64)
    labels = frame["Class"].to_numpy(dtype=np.int64)

    assignment_values = np.full(len(frame), "purged", dtype=object)
    raw_window = np.empty(len(frame), dtype=object)
    raw_window[times < TRAIN_END_SECONDS] = "train"
    raw_window[(times >= TRAIN_END_SECONDS) & (times < VALIDATION_END_SECONDS)] = "validation"
    raw_window[times >= VALIDATION_END_SECONDS] = "test"
    assignment_values[:] = raw_window

    positions_by_group: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for position, (digest, window) in enumerate(zip(groups.to_numpy(), raw_window)):
        positions_by_group[digest][window].append(position)

    purge_counts = {
        "train_duplicate_of_validation": 0,
        "train_duplicate_of_test": 0,
        "validation_duplicate_of_test": 0,
    }
    for by_window in positions_by_group.values():
        if by_window.get("test"):
            train_positions = by_window.get("train", [])
            validation_positions = by_window.get("validation", [])
            assignment_values[train_positions] = "purged"
            assignment_values[validation_positions] = "purged"
            purge_counts["train_duplicate_of_test"] += len(train_positions)
            purge_counts["validation_duplicate_of_test"] += len(validation_positions)
        elif by_window.get("validation"):
            train_positions = by_window.get("train", [])
            assignment_values[train_positions] = "purged"
            purge_counts["train_duplicate_of_validation"] += len(train_positions)

    assignment = pd.Series(assignment_values, index=frame.index, name="split", dtype="object")
    # This verifies both complete accounting and the no-cross-partition invariant.
    if int(assignment.isin(("train", "validation", "test", "purged")).sum()) != len(frame):
        raise RuntimeError("split assignment failed to account for every row")
    kept_windows = ("train", "validation", "test")
    group_sets = {name: set(groups[assignment == name]) for name in kept_windows}
    overlap_counts = {
        "train_validation": len(group_sets["train"] & group_sets["validation"]),
        "train_test": len(group_sets["train"] & group_sets["test"]),
        "validation_test": len(group_sets["validation"] & group_sets["test"]),
    }
    if any(overlap_counts.values()):
        raise RuntimeError("feature-group leakage remains after purging")

    retained_positions = {name: np.flatnonzero(assignment_values == name) for name in kept_windows}
    time_bounds: dict[str, dict[str, float] | None] = {}
    for name, positions in retained_positions.items():
        if len(positions) == 0:
            raise ValueError(f"retained {name} partition is empty")
        selected_times = times[positions]
        time_bounds[name] = {"min": float(selected_times.min()), "max": float(selected_times.max())}
        if not (labels[positions] == 0).any() or not (labels[positions] == 1).any():
            raise ValueError(f"retained {name} partition must contain both Class labels 0 and 1")
    purged_positions = np.flatnonzero(assignment_values == "purged")
    time_bounds["purged"] = (
        {"min": float(times[purged_positions].min()), "max": float(times[purged_positions].max())}
        if len(purged_positions)
        else None
    )
    if not (
        time_bounds["train"]["max"] < time_bounds["validation"]["min"]
        and time_bounds["validation"]["max"] < time_bounds["test"]["min"]
    ):
        raise ValueError("retained partitions do not have strict chronological time intervals")

    row_counts = {name: int((assignment == name).sum()) for name in (*kept_windows, "purged")}
    positive_counts = {
        name: int(labels[assignment_values == name].sum()) for name in (*kept_windows, "purged")
    }
    mixed_label_groups = 0
    labels_by_group: dict[str, set[int]] = defaultdict(set)
    for digest, label in zip(groups.to_numpy(), labels):
        labels_by_group[digest].add(int(label))
    mixed_label_groups = sum(len(group_labels) > 1 for group_labels in labels_by_group.values())

    summary: dict[str, Any] = {
        "row_counts": row_counts,
        "positive_counts": positive_counts,
        "time_bounds": time_bounds,
        "cross_partition_group_counts": overlap_counts,
        "purge_counts_by_reason": purge_counts,
        "mixed_label_group_count": int(mixed_label_groups),
        "total_rows": int(len(frame)),
    }
    return assignment, groups, summary
