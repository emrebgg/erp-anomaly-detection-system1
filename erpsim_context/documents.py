"""Label-free document inputs, with publisher outcomes kept separately."""
from __future__ import annotations

import numpy as np
import pandas as pd
from .features import CATEGORICAL, NUMERIC


def schema():
    return {
        "categorical": ["set_" + name for name in CATEGORICAL],
        "numeric": [name + "_" + stat for name in NUMERIC for stat in ("median", "max")]
                   + ["unique_" + name for name in CATEGORICAL],
    }


def document_inputs(frame: pd.DataFrame, row_features: pd.DataFrame) -> pd.DataFrame:
    if len(frame) != len(row_features) or not frame.index.equals(row_features.index):
        raise ValueError("Document input row alignment differs")
    if frame.document_id.isna().any():
        raise ValueError("A document ID is required to group joined ERP rows")
    work = row_features.copy()
    work["_document"] = frame.document_id.to_numpy()
    group = work.groupby("_document", sort=True)
    numeric = group[NUMERIC].agg(["median", "max"])
    numeric.columns = [name + "_" + stat for name, stat in numeric.columns]
    # Each unique role/category is counted once; repeated joins cannot change sets.
    categorical = pd.DataFrame({
        "set_" + name: group[name].agg(lambda values: "|".join(sorted(set(values.astype(str)))))
        for name in CATEGORICAL
    })
    counts = group[CATEGORICAL].nunique().rename(columns=lambda name: "unique_" + name)
    result = pd.concat([categorical, numeric, counts], axis=1)
    spec = schema()
    return result[spec["categorical"] + spec["numeric"]]


def document_truth(frame: pd.DataFrame) -> pd.DataFrame:
    group = frame.groupby("document_id", sort=True)
    result = pd.DataFrame({"is_fraud": group.is_fraud.max().astype(bool),
                           "source_rows": group.size(),
                           "positive_source_rows": group.is_fraud.sum().astype(int)})
    positive = frame.loc[frame.is_fraud]
    labels = positive.groupby("document_id").Label.agg(lambda values: sorted(set(values.astype(str))))
    result["positive_scenarios"] = [labels.get(key, []) for key in result.index]
    if result.index.duplicated().any() or not np.isin(result.is_fraud, [0, 1]).all():
        raise ValueError("Invalid publisher document labels")
    return result
