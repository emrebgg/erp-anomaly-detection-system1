"""Vectorized, label-free document input aggregation.

This module preserves the exact output schema and aggregation semantics of
``documents.document_inputs`` while avoiding a Python callback for every
category/document pair. It is an opt-in implementation: the frozen experiment
continues to use its hash-bound original module.
"""
from __future__ import annotations

import pandas as pd

from .documents import schema
from .features import CATEGORICAL, NUMERIC


def document_inputs(frame: pd.DataFrame, row_features: pd.DataFrame) -> pd.DataFrame:
    """Aggregate row features to documents, matching the frozen implementation."""
    if len(frame) != len(row_features) or not frame.index.equals(row_features.index):
        raise ValueError("Document input row alignment differs")
    if frame.document_id.isna().any():
        raise ValueError("A document ID is required to group joined ERP rows")

    # Use positional IDs just as the reference implementation does. This also
    # supports duplicate source indices without accidental label-based joining.
    documents = frame.document_id.to_numpy(copy=False)
    work = row_features.copy()
    work["_document"] = documents
    group = work.groupby("_document", sort=True)

    numeric = group[NUMERIC].agg(["median", "max"])
    numeric.columns = [name + "_" + stat for name, stat in numeric.columns]

    categorical_columns = {}
    for name in CATEGORICAL:
        # Cast once per feature, then deduplicate and sort before the built-in
        # string join. This is equivalent to sorted(set(values.astype(str))).
        pairs = pd.DataFrame({
            "_document": documents,
            "_value": row_features[name].astype(str).to_numpy(),
        }).drop_duplicates(["_document", "_value"])
        pairs = pairs.sort_values(["_document", "_value"], kind="stable")
        categorical_columns["set_" + name] = pairs.groupby("_document", sort=True)["_value"].agg("|".join)
    categorical = pd.DataFrame(categorical_columns)

    counts = group[CATEGORICAL].nunique().rename(columns=lambda name: "unique_" + name)
    result = pd.concat([categorical, numeric, counts], axis=1)
    spec = schema()
    return result[spec["categorical"] + spec["numeric"]]
