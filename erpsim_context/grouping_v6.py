"""Label-independent document signatures and grouped development folds.

Signatures use only the frozen raw source whitelist from ``source_features_v3``.
Each document is represented by its categorical sets and label-free numeric
summaries. This matches the inputs used by document aggregation and groups
documents with equivalent source-derived aggregate inputs even when their raw
row layouts differ.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from .source_features_v3 import SOURCE_CATEGORICAL, SOURCE_NUMERIC


_CATEGORICAL = tuple(SOURCE_CATEGORICAL)
_NUMERIC = tuple(SOURCE_NUMERIC)
_FEATURES = _CATEGORICAL + _NUMERIC


def _is_missing(value: Any) -> bool:
    """Treat scalar pandas/NumPy missing values consistently."""
    if value is None or value is pd.NA or value is pd.NaT:
        return True
    try:
        result = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return bool(result) if isinstance(result, (bool, np.bool_)) else False


def _scalar(value: Any) -> Any:
    if isinstance(value, np.generic):
        value = value.item()
    return value


def _categorical_token(value: Any) -> list[str]:
    if _is_missing(value):
        return ["missing"]
    value = _scalar(value)
    if isinstance(value, bool):
        return ["bool", "1" if value else "0"]
    if isinstance(value, int):
        return ["int", str(value)]
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Categorical source values must be finite or missing")
        if value == 0:
            value = 0.0  # canonicalize negative zero
        return ["float", value.hex()]
    if isinstance(value, str):
        return ["str", value]
    if isinstance(value, bytes):
        return ["bytes", value.hex()]
    raise TypeError(f"Unsupported categorical source value type: {type(value).__name__}")


def _numeric_token(value: Any) -> list[str]:
    if _is_missing(value):
        return ["missing"]
    value = _scalar(value)
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float)):
        raise TypeError("Numeric source fields must contain numeric values or missing values")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Numeric source fields must be finite or missing")
    if number == 0:
        number = 0.0  # -0 and +0 have identical numeric meaning
    return ["number", number.hex()]


def _safe_name(value: str) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9_]", "_", value)


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    absolute_denominator = denominator.abs().where(denominator.abs() > 1e-9)
    return numerator.abs().div(absolute_denominator).replace([np.inf, -np.inf], np.nan)


def _base_numeric(rows: pd.DataFrame) -> pd.DataFrame:
    """Recreate EconomicFeatures.base numeric values without fitted references."""
    x = rows.loc[:, _NUMERIC].copy()
    for field in _NUMERIC:
        values = pd.to_numeric(x[field], errors="raise")
        if np.isinf(values.to_numpy(dtype=float, na_value=np.nan)).any():
            raise ValueError("Numeric source fields must be finite or missing")
        x[field] = values
        x["logabs_" + field] = np.log1p(values.abs())
        x["missing_" + field] = values.isna().astype(float)
    local = x["amount in local currency"]
    amount = x["amount"]
    quantity = x["quantity"]
    x["unit_local"] = _safe_ratio(local, quantity)
    x["unit_amount"] = _safe_ratio(amount, quantity)
    x["unit_stock"] = _safe_ratio(x["total value"], x["total stock"])
    x["local_amount_ratio"] = _safe_ratio(local, amount)
    x["quantity_stock_ratio"] = _safe_ratio(quantity, x["total stock"])
    x["local_stock_value_ratio"] = _safe_ratio(local, x["total value"])
    x["amount5_local_ratio"] = _safe_ratio(x["amount_5"], local)
    x["discount_local_ratio"] = _safe_ratio(x["cash discount base"], local)
    x["amount_log_gap"] = (np.log1p(local.abs()) - np.log1p(amount.abs())).abs()
    x["quantity_entry_gap"] = (quantity - x["quantity in entry unit"]).abs()
    x["quantity_order_gap"] = (quantity - x["quantity in order unit"]).abs()
    x.columns = [_safe_name(str(name)) for name in x.columns]
    return x


def _canonical_document(row_count: int, category_sets: list,
                        numeric_values: np.ndarray, schema_prefix: bytes) -> bytes:
    """Encode one summary compactly with typed, length-delimited values."""
    payload = bytearray(schema_prefix)
    payload.extend(struct.pack(">Q", row_count))
    for values in category_sets:
        payload.extend(struct.pack(">I", len(values)))
        for value in values:
            token = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            payload.extend(struct.pack(">I", len(token)))
            payload.extend(token)
    # Numeric columns and their min/max/mean/std order are fixed by the encoded
    # schema prefix. A one-byte tag distinguishes missing from every finite float.
    for value in numeric_values:
        if _is_missing(value):
            payload.append(0)
            continue
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Numeric document summaries must be finite or missing")
        if number == 0:
            number = 0.0
        payload.append(1)
        payload.extend(struct.pack(">d", number))
    return bytes(payload)


def document_groups(frame: pd.DataFrame) -> pd.Series:
    """Return deterministic group signatures indexed by sorted document ID.

    Only the v3 categorical/numeric whitelist participates in a signature.
    Labels, IDs, run names, timestamps, row order, and all other metadata are
    excluded. A digest collision with different canonical bytes is rejected.
    """
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("A non-empty raw document frame is required")
    if frame.columns.has_duplicates:
        raise ValueError("Raw frame columns must be unique")
    required = {"document_id", *_FEATURES}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Raw frame is missing required schema columns: {missing}")
    ids = frame["document_id"]
    if ids.isna().any() or ids.map(lambda value: not isinstance(value, str) or not value.strip()).any():
        raise ValueError("Run-qualified document IDs must be non-empty strings")

    ordered = frame.sort_values("document_id", kind="mergesort")
    ids_ordered = ordered["document_id"]
    grouped_cats = ordered.groupby("document_id", sort=True, dropna=False)[list(_CATEGORICAL)]
    cat_agg = grouped_cats.agg(lambda values: sorted(
        {tuple(_categorical_token(value)) for value in values},
        key=lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))))
    cat_agg = cat_agg.apply(lambda column: column.map(
        lambda values: [list(value) for value in values]))

    base = _base_numeric(ordered.loc[:, _FEATURES])
    numeric_columns = {}
    # Sort each numeric feature independently within document before mean/std.
    # This keeps summaries canonical when equivalent numeric multisets are
    # paired with different categories or arrive in a different row order.
    for field in base.columns:
        values = pd.DataFrame({"document_id": ids_ordered.to_numpy(),
                               "value": base[field].to_numpy()})
        values = values.sort_values(["document_id", "value"], kind="mergesort",
                                    na_position="last")
        stats = values.groupby("document_id", sort=True)["value"].agg(
            ["min", "max", "mean", "std"])
        for statistic in ("min", "max", "mean", "std"):
            numeric_columns[f"{field}__{statistic}"] = stats[statistic].reindex(cat_agg.index)
    numeric_agg = pd.DataFrame(numeric_columns, index=cat_agg.index)
    row_counts = ids_ordered.value_counts(sort=False).sort_index()
    schema = json.dumps([list(_CATEGORICAL), list(_NUMERIC), list(base.columns),
                         ["min", "max", "mean", "std"]], ensure_ascii=False,
                        separators=(",", ":")).encode("utf-8")
    schema_prefix = b"ERPsim-v6\x00" + struct.pack(">I", len(schema)) + schema
    category_rows = cat_agg.to_numpy()
    numeric_rows = numeric_agg.to_numpy(dtype=object)
    row_count_values = row_counts.to_numpy(dtype=np.int64)

    signatures: dict[str, str] = {}
    canonical_by_digest: dict[str, bytes] = {}
    for position, document_id in enumerate(cat_agg.index):
        canonical = _canonical_document(int(row_count_values[position]),
                                        category_rows[position].tolist(),
                                        numeric_rows[position], schema_prefix)
        digest = hashlib.sha256(canonical).hexdigest()
        previous = canonical_by_digest.get(digest)
        if previous is not None and previous != canonical:
            raise RuntimeError("SHA-256 collision between distinct document signatures")
        canonical_by_digest[digest] = canonical
        signatures[document_id] = "src-v6:" + digest
    return pd.Series(signatures, name="group_id", dtype="object").sort_index()


def _validate_aligned(groups: pd.Series, labels: pd.Series) -> tuple[pd.Series, pd.Series]:
    if not isinstance(groups, pd.Series) or not isinstance(labels, pd.Series):
        raise TypeError("groups and labels must be pandas Series indexed by document ID")
    if groups.empty or labels.empty:
        raise ValueError("At least one document is required")
    if groups.index.has_duplicates or labels.index.has_duplicates:
        raise ValueError("Document IDs must be unique in groups and labels")
    if groups.index.isna().any() or labels.index.isna().any():
        raise ValueError("Document IDs cannot be missing")
    if not groups.index.equals(labels.index):
        raise ValueError("Group signatures and labels must have exactly aligned document IDs")
    groups = groups.sort_index()
    labels = labels.sort_index()
    if groups.isna().any() or groups.map(lambda value: not isinstance(value, str) or not value).any():
        raise ValueError("Every document must have a non-empty group signature")
    if labels.isna().any():
        raise ValueError("Every document must have a label")
    values = set(labels.unique().tolist())
    if not values <= {0, 1, False, True} or len(values) != 2:
        raise ValueError("Labels must contain both binary classes 0 and 1")
    return groups, labels.astype(int)


def group_folds(groups: pd.Series, labels: pd.Series, n_splits: int = 3,
                seed: int = 42) -> pd.Series:
    """Assign each document to one deterministic stratified group fold."""
    groups, labels = _validate_aligned(groups, labels)
    if isinstance(n_splits, bool) or not isinstance(n_splits, int) or n_splits < 2:
        raise ValueError("n_splits must be an integer of at least 2")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    group_counts = groups.groupby(labels).nunique()
    if any(int(group_counts.get(cls, 0)) < n_splits for cls in (0, 1)):
        raise ValueError("Each class needs at least n_splits distinct groups")

    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    assignment = np.full(len(groups), -1, dtype=int)
    y = labels.to_numpy(dtype=int)
    group_values = groups.to_numpy()
    for fold, (train_ix, validation_ix) in enumerate(splitter.split(np.zeros(len(y)), y, group_values)):
        if set(y[train_ix]) != {0, 1} or set(y[validation_ix]) != {0, 1}:
            raise ValueError("Stratified group split could not place both classes in every train and validation fold")
        assignment[validation_ix] = fold
        if set(group_values[train_ix]) & set(group_values[validation_ix]):
            raise RuntimeError("A group signature leaked across a train/validation fold")
    if (assignment < 0).any() or set(assignment.tolist()) != set(range(n_splits)):
        raise RuntimeError("Fold assignment is incomplete")
    return pd.Series(assignment, index=groups.index, name="fold", dtype="int64")


def split_summary(groups: pd.Series, labels: pd.Series, assignments: pd.Series) -> dict:
    """Summarize document, class, group, and leakage counts by fold."""
    groups, labels = _validate_aligned(groups, labels)
    if not isinstance(assignments, pd.Series) or assignments.index.has_duplicates:
        raise ValueError("Fold assignments must be a Series with unique document IDs")
    if not assignments.index.equals(groups.index):
        raise ValueError("Fold assignments must have exactly aligned document IDs")
    if assignments.isna().any() or not pd.api.types.is_integer_dtype(assignments.dtype):
        raise ValueError("Every document must have an integer fold assignment")
    fold_values = sorted(assignments.unique().tolist())
    if len(fold_values) < 2:
        raise ValueError("At least two folds are required")

    by_fold = {}
    for fold in fold_values:
        validation = assignments.eq(fold)
        validation_groups = set(groups[validation])
        training = ~validation
        training_groups = set(groups[training])
        by_fold[int(fold)] = {
            "documents": int(validation.sum()),
            "positive_documents": int(labels[validation].sum()),
            "negative_documents": int((1 - labels[validation]).sum()),
            "groups": int(groups[validation].nunique()),
            "groups_in_training": int(len(validation_groups & training_groups)),
        }
    folds_per_group = assignments.groupby(groups).nunique()
    spanning = set(folds_per_group.index[folds_per_group.gt(1)])
    return {
        "documents": int(len(groups)),
        "groups": int(groups.nunique()),
        "groups_spanning_folds": int(len(spanning)),
        "documents_in_spanning_groups": int(groups.isin(spanning).sum()),
        "folds": by_fold,
    }
