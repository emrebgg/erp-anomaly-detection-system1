"""Train-only supported price levels for conditional invoice review.

The score measures log-distance to a repeatedly observed price level in the
same product and quantity context. It is a review feature, not a probability or
fraud conclusion; alert calibration belongs to the caller.
"""
from __future__ import annotations

import re
from typing import NamedTuple

import numpy as np
import pandas as pd

from .detector import REQUIRED_COLUMNS, _validate_lines


MIN_CONTEXT_INVOICES = 20
MIN_LEVEL_INVOICES = 3
MIN_QUANTITY_BAND = 0
MAX_QUANTITY_BAND = 16
_MERCHANDISE = re.compile(r"[0-9]{5}[A-Za-z]*")
_BUSINESS_COLUMNS = [
    "invoice_id", "stock_code", "description", "quantity", "invoice_date",
    "unit_price", "customer_id", "country",
]


def _quantity_band(quantity: np.ndarray) -> np.ndarray:
    return np.floor(np.log2(quantity)).clip(MIN_QUANTITY_BAND, MAX_QUANTITY_BAND).astype(np.int8)


class _Context(NamedTuple):
    invoices: int
    prices: np.ndarray
    level_support: np.ndarray
    fallback_median: float


class SupportedPriceLevels:
    """Learn recurring exact price levels with product/quantity fallback."""

    def __init__(self) -> None:
        self._quantity_contexts: dict[tuple[str, int], _Context] = {}
        self._sku_contexts: dict[str, _Context] = {}
        self.is_fitted = False
        self.policy: dict = {}

    @staticmethod
    def _context(observations: pd.DataFrame) -> _Context:
        """Summarize one row per distinct invoice in the chosen context."""
        invoice_count = int(observations.invoice_id.nunique())
        counts = observations.groupby("unit_price", sort=True).invoice_id.nunique()
        supported = counts[counts >= MIN_LEVEL_INVOICES]
        prices = supported.index.to_numpy(dtype=float)
        support = supported.to_numpy(dtype=np.int32)
        return _Context(invoice_count, prices, support,
                        float(observations.unit_price.median()))

    def fit(self, train_lines: pd.DataFrame) -> "SupportedPriceLevels":
        train = _validate_lines(train_lines)
        ordinary = (
            train.stock_code.astype(str).str.fullmatch(r"[0-9]{5}[A-Za-z]*")
            & train.quantity.gt(0) & train.unit_price.gt(0)
            & ~train.invoice_id.str.upper().str.startswith(("C", "A"))
        )
        eligible = train.loc[ordinary, _BUSINESS_COLUMNS].copy()
        if eligible.empty:
            raise ValueError("Training lines contain no positive ordinary merchandise sales")

        # Exact business-row duplicates cannot increase invoice support. Each
        # invoice contributes at most one median price to a SKU or SKU/band.
        unique_lines = eligible.drop_duplicates(_BUSINESS_COLUMNS)
        unique_lines["quantity_band"] = _quantity_band(unique_lines.quantity.to_numpy(dtype=float))
        by_invoice_band = (unique_lines.groupby(
            ["invoice_id", "stock_code", "quantity_band"], sort=False, as_index=False
        ).unit_price.median())
        by_invoice_sku = (unique_lines.groupby(
            ["invoice_id", "stock_code"], sort=False, as_index=False
        ).unit_price.median())

        self._quantity_contexts = {}
        for (stock_code, band), observations in by_invoice_band.groupby(
                ["stock_code", "quantity_band"], sort=False):
            if len(observations) < MIN_CONTEXT_INVOICES:
                continue
            self._quantity_contexts[(str(stock_code), int(band))] = self._context(
                observations[["invoice_id", "unit_price"]]
            )

        self._sku_contexts = {}
        for stock_code, observations in by_invoice_sku.groupby("stock_code", sort=False):
            if len(observations) < MIN_CONTEXT_INVOICES:
                continue
            self._sku_contexts[str(stock_code)] = self._context(
                observations[["invoice_id", "unit_price"]]
            )

        self.policy = {
            "version": "supported_price_levels_v3",
            "fit_timing": "training partition only; no calibration or test rows",
            "eligible_population": "positive quantity and unit price, ordinary merchandise rows, invoice IDs not beginning C or A",
            "merchandise_stock_code_pattern": "^[0-9]{5}[A-Za-z]*$",
            "invoice_observation": "exact business-row duplicates removed; median price per distinct invoice × SKU × quantity band; SKU fallback uses one median per distinct invoice × SKU",
            "quantity_band": "floor(log2(quantity)), clipped to [0, 16]",
            "minimum_context_invoices": MIN_CONTEXT_INVOICES,
            "minimum_invoices_per_exact_price_level": MIN_LEVEL_INVOICES,
            "price_levels": "exact observed float prices; no penny rounding; nearest recurring supported level in absolute log distance; lower price wins exact ties",
            "fallback": "if a context has no exact price level with minimum support, use its invoice-weighted median and retain context support count",
            "context_fallback_order": "SKU × quantity band, then SKU, otherwise unsupported",
            "nonconformity": "absolute log(price / nearest supported reference); unsupported rows are NaN",
            "minimum_effect_floor": "caller should predeclare at least log(1.15) before alerting; this module does not choose a cutoff",
            "price_supported_meaning": "a supported context reference exists; it does not mean the observed price conforms",
            "cancellations_returns_zero_or_negative_prices_and_nonmerchandise": "unsupported by this model; source rules and review context remain separate",
        }
        self.is_fitted = True
        return self

    def score_lines(self, lines: pd.DataFrame) -> pd.DataFrame:
        """Return one score row per input line in original order without mutation."""
        if not self.is_fitted:
            raise RuntimeError("SupportedPriceLevels.fit must be called before score_lines")
        frame = _validate_lines(lines)
        count = len(frame)
        supported = np.zeros(count, dtype=bool)
        nonconformity = np.full(count, np.nan, dtype=float)
        reference = np.full(count, np.nan, dtype=float)
        support_count = np.zeros(count, dtype=np.int32)
        context_invoices = np.zeros(count, dtype=np.int32)
        context_level = np.full(count, "unsupported", dtype=object)
        reference_method = np.full(count, "unsupported", dtype=object)

        eligible = (
            frame.stock_code.astype(str).str.fullmatch(r"[0-9]{5}[A-Za-z]*")
            & frame.quantity.gt(0) & frame.unit_price.gt(0)
            & ~frame.invoice_id.str.upper().str.startswith(("C", "A"))
        )
        positions = np.flatnonzero(eligible.to_numpy())
        if len(positions):
            work = frame.iloc[positions][["stock_code", "quantity", "unit_price"]].copy()
            work["_position"] = positions
            work["quantity_band"] = _quantity_band(work.quantity.to_numpy(dtype=float))

            band_keys = pd.DataFrame(
                [(sku, int(band)) for sku, band in self._quantity_contexts],
                columns=["stock_code", "quantity_band"],
            )
            sku_keys = pd.DataFrame({"stock_code": list(self._sku_contexts)})
            work = work.merge(band_keys.assign(_band_supported=True),
                              on=["stock_code", "quantity_band"], how="left", sort=False)
            work = work.merge(sku_keys.assign(_sku_supported=True), on="stock_code", how="left", sort=False)
            work["_context_type"] = np.select(
                [work._band_supported.fillna(False).to_numpy(dtype=bool),
                 work._sku_supported.fillna(False).to_numpy(dtype=bool)],
                ["sku_quantity", "sku"], default="unsupported",
            )
            chosen = work[work._context_type.ne("unsupported")]
            for keys, group in chosen.groupby(["_context_type", "stock_code", "quantity_band"],
                                               sort=False, dropna=False):
                kind, stock_code, band = keys
                ctx = (self._quantity_contexts[(str(stock_code), int(band))]
                       if kind == "sku_quantity" else self._sku_contexts[str(stock_code)])
                row_positions = group._position.to_numpy(dtype=np.int64)
                observed = group.unit_price.to_numpy(dtype=float)
                supported[row_positions] = True
                context_level[row_positions] = kind
                context_invoices[row_positions] = ctx.invoices
                if len(ctx.prices):
                    observed_log = np.log(observed)
                    level_log = np.log(ctx.prices)
                    right = np.searchsorted(level_log, observed_log, side="left")
                    right = np.clip(right, 0, len(level_log) - 1)
                    left = np.clip(right - 1, 0, len(level_log) - 1)
                    left_distance = np.abs(observed_log - level_log[left])
                    right_distance = np.abs(observed_log - level_log[right])
                    # Stable tie rule: choose the lower supported price.
                    choose_right = right_distance < left_distance
                    selected = np.where(choose_right, right, left)
                    selected_prices = ctx.prices[selected]
                    selected_support = ctx.level_support[selected]
                    distances = np.abs(observed_log - np.log(selected_prices))
                    reference_method[row_positions] = "recurring_level"
                else:
                    selected_prices = np.full(len(group), ctx.fallback_median, dtype=float)
                    selected_support = np.full(len(group), ctx.invoices, dtype=np.int32)
                    distances = np.abs(np.log(observed) - np.log(ctx.fallback_median))
                    reference_method[row_positions] = "invoice_median_fallback"
                reference[row_positions] = selected_prices
                support_count[row_positions] = selected_support
                nonconformity[row_positions] = distances

        return pd.DataFrame({
            "row_id": frame.row_id.to_numpy(copy=True),
            "invoice_id": frame.invoice_id.to_numpy(copy=True),
            "price_supported": supported,
            "price_nonconformity": nonconformity,
            "context_price": reference,
            "price_lower": reference.copy(),
            "price_upper": reference.copy(),
            "price_support_invoices": support_count,
            "price_context_invoices": context_invoices,
            "price_reference_method": reference_method,
            "price_context_level": context_level,
        })

