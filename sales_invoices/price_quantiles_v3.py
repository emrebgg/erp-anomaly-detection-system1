"""Train-only conditional quantile intervals for merchandise unit prices.

Intervals are review context, not calibrated fraud probabilities or labels.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor

from .detector import _validate_lines


MIN_CONTEXT_INVOICES = 20
_MERCHANDISE = re.compile(r"[0-9]{5}[A-Za-z]*")
_BUSINESS_COLUMNS = [
    "invoice_id", "stock_code", "description", "quantity", "invoice_date",
    "unit_price", "customer_id", "country",
]
_CATEGORICAL = ["stock_code", "customer_id", "country"]
_FEATURES = [*_CATEGORICAL, "log_quantity", "month_sin", "month_cos"]
_UNKNOWN = "__UNKNOWN__"


def _eligible(frame: pd.DataFrame) -> pd.Series:
    return (
        frame.stock_code.astype(str).str.fullmatch(r"[0-9]{5}[A-Za-z]*")
        & frame.quantity.gt(0) & frame.unit_price.gt(0)
        & ~frame.invoice_id.str.upper().str.startswith(("C", "A"))
    )


def _quantity_band(quantity: pd.Series) -> pd.Series:
    return np.floor(np.log2(quantity.to_numpy(dtype=float))).clip(0, 16).astype(np.int8)


def _features(frame: pd.DataFrame) -> pd.DataFrame:
    result = pd.DataFrame(index=frame.index)
    for column in _CATEGORICAL:
        values = frame[column].fillna("").astype(str).str.strip()
        result[column] = values.mask(values.eq(""), _UNKNOWN)
    result["log_quantity"] = np.log(frame.quantity.to_numpy(dtype=float))
    months = frame.invoice_date.dt.month.to_numpy(dtype=float)
    angle = 2.0 * np.pi * (months - 1.0) / 12.0
    result["month_sin"] = np.sin(angle)
    result["month_cos"] = np.cos(angle)
    return result.loc[:, _FEATURES]


class ConditionalPriceQuantiles:
    """Two CatBoost conditional quantiles fit only on supplied training lines."""

    def __init__(self, task_type: str = "CPU", iterations: int = 350,
                 depth: int = 6, learning_rate: float = 0.06,
                 random_seed: int = 42, thread_count: int = 2) -> None:
        if task_type not in {"CPU", "GPU"}:
            raise ValueError("task_type must be CPU or GPU")
        self.task_type = task_type
        self.iterations = int(iterations)
        self.depth = int(depth)
        self.learning_rate = float(learning_rate)
        self.random_seed = int(random_seed)
        self.thread_count = int(thread_count)
        self.lower_model: CatBoostRegressor | None = None
        self.upper_model: CatBoostRegressor | None = None
        self.support_invoices: dict[str, int] = {}
        self.is_fitted = False
        self.policy: dict = {}

    def fit(self, train_lines: pd.DataFrame) -> "ConditionalPriceQuantiles":
        train = _validate_lines(train_lines)
        eligible = train.loc[_eligible(train), _BUSINESS_COLUMNS].copy()
        if eligible.empty:
            raise ValueError("Training lines contain no positive ordinary merchandise sales")
        eligible = eligible.drop_duplicates(_BUSINESS_COLUMNS).copy()
        eligible["quantity_band"] = _quantity_band(eligible.quantity)
        observations = (eligible.groupby(
            ["invoice_id", "stock_code", "quantity_band"], sort=False, as_index=False
        ).agg(
            quantity=("quantity", "median"),
            unit_price=("unit_price", "median"),
            customer_id=("customer_id", "first"),
            country=("country", "first"),
            invoice_date=("invoice_date", "first"),
        ))
        counts = observations.groupby("stock_code").invoice_id.nunique()
        self.support_invoices = {str(sku): int(n) for sku, n in counts.items()
                                  if int(n) >= MIN_CONTEXT_INVOICES}
        observations = observations[
            observations.stock_code.astype(str).isin(self.support_invoices)
        ].copy()
        if observations.empty:
            raise ValueError("No merchandise SKU has 20 distinct training invoices")
        x = _features(observations)
        y = np.log(observations.unit_price.to_numpy(dtype=float))
        params = {
            "iterations": self.iterations, "depth": self.depth,
            "learning_rate": self.learning_rate, "random_seed": self.random_seed,
            "thread_count": self.thread_count, "task_type": self.task_type,
            "cat_features": _CATEGORICAL, "verbose": False,
            "allow_writing_files": False,
        }
        self.lower_model = CatBoostRegressor(loss_function="Quantile:alpha=0.05", **params)
        self.upper_model = CatBoostRegressor(loss_function="Quantile:alpha=0.95", **params)
        self.lower_model.fit(x, y)
        self.upper_model.fit(x, y)
        self.policy = {
            "version": "conditional_price_quantiles_v3",
            "fit_timing": "training partition only; no calibration or test rows",
            "target": "log raw unit price; reported bounds transformed back to GBP unit price",
            "quantiles": [0.05, 0.95],
            "estimators": "two CatBoostRegressor quantile models",
            "parameters": {k: v for k, v in params.items() if k != "cat_features"},
            "features": _FEATURES.copy(),
            "merchandise_stock_code_pattern": "^[0-9]{5}[A-Za-z]*$",
            "eligible_population": "positive quantity and unit price; ordinary merchandise; invoice IDs not beginning C or A",
            "invoice_observation": "exact business-row deduplication; median raw unit price and quantity per distinct invoice × SKU × quantity band; first customer and country",
            "quantity_band": "floor(log2(quantity)), clipped to [0, 16]",
            "minimum_sku_support_invoices": MIN_CONTEXT_INVOICES,
            "support_unit": "distinct training invoice × SKU × quantity-band observations",
            "crossing_repair": "sort predicted lower and upper log quantiles per row",
            "nonconformity": "max(lower_log - observed_log_price, observed_log_price - upper_log, 0)",
            "interpretation": "conditional price interval context; no alert threshold, fraud probability, or label",
            "unsupported": "unknown or low-support SKU, cancellation/adjustment, non-merchandise, or nonpositive quantity/price",
        }
        self.is_fitted = True
        return self

    def score_lines(self, lines: pd.DataFrame) -> pd.DataFrame:
        if not self.is_fitted or self.lower_model is None or self.upper_model is None:
            raise RuntimeError("ConditionalPriceQuantiles.fit must be called before score_lines")
        frame = _validate_lines(lines)
        n = len(frame)
        supported = np.zeros(n, dtype=bool)
        nonconformity = np.full(n, np.nan, dtype=float)
        context = np.full(n, np.nan, dtype=float)
        lower = np.full(n, np.nan, dtype=float)
        upper = np.full(n, np.nan, dtype=float)
        counts = np.zeros(n, dtype=np.int32)
        levels = np.full(n, "unsupported", dtype=object)
        valid = _eligible(frame) & frame.stock_code.astype(str).isin(self.support_invoices)
        positions = np.flatnonzero(valid.to_numpy())
        if len(positions):
            selected = frame.iloc[positions]
            x = _features(selected)
            lo_pred = np.asarray(self.lower_model.predict(x), dtype=float).reshape(-1)
            hi_pred = np.asarray(self.upper_model.predict(x), dtype=float).reshape(-1)
            lo = np.minimum(lo_pred, hi_pred)
            hi = np.maximum(lo_pred, hi_pred)
            log_price = np.log(selected.unit_price.to_numpy(dtype=float))
            supported[positions] = True
            nonconformity[positions] = np.maximum.reduce((lo - log_price, log_price - hi,
                                                            np.zeros(len(positions))))
            lower[positions] = np.exp(lo)
            upper[positions] = np.exp(hi)
            context[positions] = np.exp((lo + hi) / 2.0)
            counts[positions] = selected.stock_code.astype(str).map(self.support_invoices).to_numpy(dtype=np.int32)
            levels[positions] = "conditional_quantile"
        return pd.DataFrame({
            "row_id": frame.row_id.to_numpy(copy=True),
            "invoice_id": frame.invoice_id.to_numpy(copy=True),
            "price_supported": supported,
            "price_nonconformity": nonconformity,
            "context_price": context,
            "price_lower": lower,
            "price_upper": upper,
            "price_support_invoices": counts,
            "price_context_level": levels,
        })
