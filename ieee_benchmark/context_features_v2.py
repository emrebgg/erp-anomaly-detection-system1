"""Label-free V2 context; reused evaluation is not a new independent holdout."""
from __future__ import annotations

import json
from numbers import Real

import numpy as np
import pandas as pd

from .features import IeeeFeatures, _numeric

DAY = 86400.0
D_COLUMNS = ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D10", "D11", "D12", "D13", "D14", "D15")
PREFIX = "ctx__"
CROSSES = {
    "card1_addr1": ("card1", "addr1"),
    "card1_addr1_P_emaildomain": ("card1", "addr1", "P_emaildomain"),
    "card1_card2_card3_card5_addr1": ("card1", "card2", "card3", "card5", "addr1"),
    "card1_addr1_floorOffsetD1": ("card1", "addr1", "__floorOffsetD1"),
}
REFERENCE_GROUPS = tuple(CROSSES)[:3]


def _validate(frame):
    if (not isinstance(frame, pd.DataFrame) or frame.columns.has_duplicates
            or not len(frame.columns) or any(not isinstance(c, str) or not c for c in frame.columns)):
        raise ValueError("Context predictors require unique nonempty string columns")
    if {"isFraud", "TransactionID"} & set(frame.columns):
        raise ValueError("Context predictors must not contain labels or TransactionID")
    if any(c.startswith((PREFIX, "freq__")) for c in frame.columns):
        raise ValueError("Context predictor names collide with generated features")
    if not {"TransactionDT", "TransactionAmt"}.issubset(frame.columns):
        raise ValueError("Context requires TransactionDT and TransactionAmt")
    if isinstance(frame.index, pd.MultiIndex) or not frame.index.is_unique or frame.index.hasnans:
        raise ValueError("Context row index must be unique and nonmissing")


def _nonnegative(series, *, allow_missing):
    if pd.api.types.is_bool_dtype(series.dtype):
        raise ValueError(f"{series.name} must be numeric, not boolean")
    values = _numeric(series)
    if (not allow_missing and values.isna().any()) or values.lt(0).any():
        raise ValueError(f"{series.name} must be finite and nonnegative")
    return values


def _component(value):
    # Typed JSON arrays distinguish genuine missingness from every literal
    # string, including separators, escape sequences, and '__MISSING__'.
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return ["s", stripped] if stripped else None
    if isinstance(value, (bool, np.bool_)):
        return ["b", bool(value)]
    if isinstance(value, Real):
        numeric = float(value)
        if np.isnan(numeric):
            return None
        if not np.isfinite(numeric):
            raise ValueError("Context categorical component contains infinity")
        return ["n", format(0.0 if numeric == 0 else numeric, ".17g")]
    raise ValueError("Unsupported context categorical component")


def _cross(frame, components, floor_offset):
    arrays = []
    for name in components:
        values = floor_offset if name == "__floorOffsetD1" else (
            frame[name] if name in frame else pd.Series(np.nan, index=frame.index))
        arrays.append([_component(value) for value in values])
    return pd.Series([json.dumps(list(row), ensure_ascii=True, separators=(",", ":"))
                      for row in zip(*arrays)], index=frame.index, dtype=object)


class NewContextFeatures:
    """Fit categorical counts and amount references exclusively on training X.

    TransactionDT is a publisher-relative offset: hour is modulo one day and
    weekday is a relative seven-day cycle, never an actual calendar label.
    D offsets are the literal arithmetic DT/86400 - Dn; their business/date
    interpretation is unverified. Amount cent fraction is (amount-floor)*100.

    Amount count/mean/std use nonmissing amounts and population std (ddof=0).
    Training numeric references leave out that row's amount; transform always
    uses the entire frozen training reference, independent of evaluation rows.
    A missing amount contributes no observation. Empty groups have count=0 and
    mean/std=NaN. No customer identity, history, labels, or evaluation counts.
    """

    def _augment(self, frame):
        time = _nonnegative(frame.TransactionDT, allow_missing=False)
        amount = _nonnegative(frame.TransactionAmt, allow_missing=True)
        result = frame.drop(columns="TransactionDT").copy()
        result[PREFIX + "observed_hour"] = np.mod(time, DAY) / 3600.0
        result[PREFIX + "relative_weekday"] = np.mod(np.floor(time / DAY), 7.0)
        result[PREFIX + "amount_log1p"] = np.log1p(amount)
        result[PREFIX + "amount_cent_fraction"] = np.round((amount - np.floor(amount)) * 100.0, 8)
        offsets = {}
        for name in D_COLUMNS:
            if name in frame:
                offsets[name] = time / DAY - _numeric(frame[name])
                result[PREFIX + "offset_" + name] = offsets[name]
        floor_offset = np.floor(offsets["D1"]) if "D1" in offsets else pd.Series(np.nan, index=frame.index)
        result[PREFIX + "floor_offset_D1"] = floor_offset
        for name, components in CROSSES.items():
            result[PREFIX + name] = _cross(frame, components, floor_offset)
        return result, amount

    def _fit_references(self, augmented, amount):
        self.amount_references_ = {}
        squared = amount * amount
        if np.isinf(squared.to_numpy()).any():
            raise ValueError("TransactionAmt squared overflows numeric references")
        for name in REFERENCE_GROUPS:
            table = pd.DataFrame({"group": augmented[PREFIX + name], "amount": amount, "square": squared})
            stats = table.groupby("group", sort=False).agg(count=("amount", "count"),
                                                          total=("amount", "sum"), square=("square", "sum"))
            if not np.isfinite(stats.to_numpy(dtype=float)).all():
                raise ValueError("Amount reference aggregate is non-finite")
            self.amount_references_[name] = stats

    def _append_references(self, result, augmented, amount, *, leave_one_out):
        for name in REFERENCE_GROUPS:
            key, stats = augmented[PREFIX + name], self.amount_references_[name]
            count = key.map(stats["count"]).fillna(0).to_numpy(dtype=float)
            total = key.map(stats["total"]).fillna(0).to_numpy(dtype=float)
            square = key.map(stats["square"]).fillna(0).to_numpy(dtype=float)
            if leave_one_out:
                present = amount.notna().to_numpy()
                values = amount.fillna(0).to_numpy(dtype=float)
                count = count - present.astype(float)
                total, square = total - values, square - values * values
            mean = np.divide(total, count, out=np.full(len(count), np.nan), where=count > 0)
            variance = np.divide(square, count, out=np.full(len(count), np.nan), where=count > 0) - mean * mean
            # Roundoff can make the variance of a constant group slightly
            # negative; clamp to zero. One reference observation has std=0.
            std = np.sqrt(np.maximum(variance, 0))
            result[PREFIX + "amount_count__" + name] = count
            result[PREFIX + "amount_mean__" + name] = mean
            result[PREFIX + "amount_std__" + name] = std
        return result

    def fit_transform(self, frame):
        if getattr(self, "fitted_", False):
            raise ValueError("Context transformer is already fitted")
        _validate(frame)
        if frame.empty:
            raise ValueError("Context fitting requires training rows")
        augmented, amount = self._augment(frame)
        self.base_ = IeeeFeatures()
        result = self.base_.fit_transform(augmented)
        self._fit_references(augmented, amount)
        result = self._append_references(result, augmented, amount, leave_one_out=True)
        self.source_columns_ = list(frame.columns)
        self.categorical = list(self.base_.categorical)
        self.dropped_columns_ = list(self.base_.dropped_columns_)
        self.output_columns_ = list(result.columns)
        self.fitted_ = True
        return result

    def transform(self, frame):
        if not getattr(self, "fitted_", False):
            raise ValueError("Context transformer must be fitted before transform")
        _validate(frame)
        if list(frame.columns) != self.source_columns_:
            raise ValueError("Context source columns and order must match training exactly")
        augmented, amount = self._augment(frame)
        result = self.base_.transform(augmented)
        result = self._append_references(result, augmented, amount, leave_one_out=False)
        if list(result.columns) != self.output_columns_:
            raise ValueError("Context output schema differs from training")
        return result
