"""Train-only, label-free features for the independent IEEE-CIS experiment."""
from numbers import Real

import numpy as np
import pandas as pd
from pandas.api.types import (
    infer_dtype, is_complex_dtype, is_datetime64_any_dtype,
    is_numeric_dtype, is_object_dtype, is_string_dtype, is_timedelta64_dtype,
)


MISSING = "__MISSING__"
FORBIDDEN = frozenset({"isFraud", "TransactionID", "TransactionDT"})
SEMANTIC_CATEGORICAL = frozenset(
    [f"card{i}" for i in range(1, 7)] + ["addr1", "addr2"]
    + [f"id_{i}" for i in range(12, 39)]
)


def _validate_frame(frame):
    if not isinstance(frame, pd.DataFrame):
        raise ValueError("Predictors must be a pandas DataFrame")
    if (not frame.columns.is_unique or any(not isinstance(name, str) or not name for name in frame.columns)
            or not len(frame.columns)):
        raise ValueError("Predictor column names must be unique nonempty strings")
    forbidden = FORBIDDEN.intersection(frame.columns)
    if forbidden:
        raise ValueError(f"Forbidden predictor columns: {sorted(forbidden)}")
    if any(name.startswith("freq__") for name in frame.columns):
        raise ValueError("Predictor names must not collide with generated freq__ columns")
    missing_index = (frame.index.to_frame(index=False).isna().to_numpy().any()
                     if isinstance(frame.index, pd.MultiIndex) else frame.index.hasnans)
    if not frame.index.is_unique or missing_index:
        raise ValueError("Predictor row index must be unique and nonmissing")


def _valid_dtype(series):
    if (is_datetime64_any_dtype(series.dtype) or is_timedelta64_dtype(series.dtype)
            or is_complex_dtype(series.dtype)):
        raise ValueError(f"Unsupported predictor dtype for {series.name}")


def _canonical_categories(series):
    _valid_dtype(series)
    values = series.dropna()
    if is_numeric_dtype(values.dtype):
        if not np.isfinite(values.to_numpy(dtype=np.float64)).all():
            raise ValueError(f"Categorical predictor {series.name} contains infinity")
    else:
        inferred = infer_dtype(values, skipna=True)
        if inferred not in {"string", "unicode", "empty", "boolean", "integer", "floating"}:
            if any(not isinstance(value, (str, Real, bool, np.bool_)) for value in values):
                raise ValueError(f"Categorical predictor {series.name} contains unsupported values")
            if any(isinstance(value, Real) and not np.isfinite(value) for value in values):
                raise ValueError(f"Categorical predictor {series.name} contains infinity")
        elif inferred == "floating" and not np.isfinite(values.to_numpy(dtype=np.float64)).all():
            raise ValueError(f"Categorical predictor {series.name} contains infinity")
    result = series.astype("string").str.strip()
    return result.mask(result.isna() | result.eq(""), MISSING).astype(object)


def _numeric(series):
    _valid_dtype(series)
    try:
        values = pd.to_numeric(series, errors="raise").astype(np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"Numeric predictor {series.name} is not numeric") from exc
    if np.isinf(values.to_numpy()).any():
        raise ValueError(f"Numeric predictor {series.name} contains infinity")
    return values


class IeeeFeatures:
    """Preserve raw predictors and append log1p categorical training counts.

    All-null removal, categorical roles, and frequency maps are fitted once on
    training rows. Transform requires the exact original source column order;
    no labels, time, IDs, histories, or evaluation-distribution counts are used.
    """

    def fit_transform(self, trainframe):
        if getattr(self, "fitted_", False):
            raise ValueError("Feature transformer is already fitted")
        _validate_frame(trainframe)
        if not len(trainframe):
            raise ValueError("Feature fitting requires training rows")
        for name in trainframe:
            _valid_dtype(trainframe[name])
        self.source_columns_ = list(trainframe.columns)
        self.dropped_columns_ = [name for name in trainframe if trainframe[name].isna().all()]
        self.retained_columns_ = [name for name in trainframe if name not in self.dropped_columns_]
        if not self.retained_columns_:
            raise ValueError("No usable training predictors remain")
        self.categorical = [name for name in self.retained_columns_
                            if name in SEMANTIC_CATEGORICAL
                            or is_object_dtype(trainframe[name].dtype)
                            or is_string_dtype(trainframe[name].dtype)
                            or isinstance(trainframe[name].dtype, pd.CategoricalDtype)]
        self.frequency_maps_ = {}
        result = self._raw_transform(trainframe)
        for name in self.categorical:
            counts = result[name].value_counts(dropna=False)
            self.frequency_maps_[name] = counts.to_dict()
            result[f"freq__{name}"] = np.log1p(result[name].map(counts).to_numpy(dtype=np.float64))
        self.output_columns_ = list(result.columns)
        self.fitted_ = True
        return result

    def _raw_transform(self, frame):
        categorical = set(self.categorical)
        result = {}
        for name in self.retained_columns_:
            result[name] = (_canonical_categories(frame[name]) if name in categorical else _numeric(frame[name]))
        return pd.DataFrame(result, index=frame.index)

    def transform(self, frame):
        if not getattr(self, "fitted_", False):
            raise ValueError("Feature transformer must be fitted before transform")
        _validate_frame(frame)
        if list(frame.columns) != self.source_columns_:
            raise ValueError("Predictor source columns and order must match training exactly")
        result = self._raw_transform(frame)
        for name in self.categorical:
            counts = result[name].map(self.frequency_maps_[name]).fillna(0).to_numpy(dtype=np.float64)
            result[f"freq__{name}"] = np.log1p(counts)
        if list(result.columns) != self.output_columns_:
            raise ValueError("Transformed output schema differs from training")
        return result
