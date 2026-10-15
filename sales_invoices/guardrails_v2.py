"""Training-only global magnitude guards for sales invoice review.

These rules provide a fallback when a merchandise SKU has too little training
history for a product-specific comparison. They identify extreme source values
for review; they do not infer fraud or legal non-compliance.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .detector import MIN_CONTEXT_OBSERVATIONS, REQUIRED_COLUMNS, _validate_lines


QUANTITY_QUANTILE = 0.999
LINE_VALUE_QUANTILE = 0.9995
TIMESTAMP_TOLERANCE = pd.Timedelta(minutes=5)
_MERCHANDISE = re.compile(r"[0-9]{5}[A-Za-z]*")


def _is_merchandise(value: object) -> bool:
    return _MERCHANDISE.fullmatch(str(value).strip()) is not None


def _observed_bad_debt(lines: pd.DataFrame) -> pd.Series:
    return (lines.invoice_id.str.upper().str.startswith("A")
            & lines.unit_price.lt(0)
            & lines.description.str.strip().str.casefold().str.startswith("adjust bad debt"))


class GlobalInvoiceGuards:
    """Fit robust global merchandise magnitude thresholds on training lines."""

    def __init__(self) -> None:
        self.quantity_threshold = float("nan")
        self.line_value_threshold = float("nan")
        self.stock_observations: dict[str, int] = {}
        self.is_fitted = False
        self.policy: dict = {}

    def fit(self, train_lines: pd.DataFrame) -> "GlobalInvoiceGuards":
        train = _validate_lines(train_lines)
        merchandise = train.stock_code.map(_is_merchandise)
        positive = merchandise & train.quantity.gt(0) & train.unit_price.gt(0)
        quantity_values = train.loc[positive, "quantity"].to_numpy(dtype=float)
        value_population = merchandise & ~_observed_bad_debt(train)
        value_values = (train.loc[value_population, "quantity"].to_numpy(dtype=float)
                        * train.loc[value_population, "unit_price"].to_numpy(dtype=float))
        value_values = np.abs(value_values)
        value_values = value_values[np.isfinite(value_values) & (value_values > 0)]
        if not len(quantity_values) or not len(value_values):
            raise ValueError("Training lines need positive merchandise quantity and line-value observations")
        self.quantity_threshold = float(np.quantile(quantity_values, QUANTITY_QUANTILE))
        self.line_value_threshold = float(np.quantile(value_values, LINE_VALUE_QUANTILE))
        if (not np.isfinite(self.quantity_threshold) or self.quantity_threshold <= 0
                or not np.isfinite(self.line_value_threshold) or self.line_value_threshold <= 0):
            raise ValueError("Global guard thresholds must be finite and positive")
        eligible = train.loc[positive].groupby("stock_code", sort=False).size()
        self.stock_observations = {str(code): int(count) for code, count in eligible.items()}
        self.policy = {
            "version": "sales_invoice_global_guards_v2",
            "fit_population": "training merchandise lines only; quantity > 0 and unit_price > 0 for quantity threshold; absolute nonzero quantity*unit_price for line-value threshold",
            "merchandise_stock_code_pattern": "^[0-9]{5}[A-Za-z]*$",
            "quantity_quantile": QUANTITY_QUANTILE,
            "quantity_threshold": self.quantity_threshold,
            "global_quantity_threshold": self.quantity_threshold,
            "line_value_quantile": LINE_VALUE_QUANTILE,
            "absolute_line_value_threshold": self.line_value_threshold,
            "global_line_value_threshold": self.line_value_threshold,
            "comparison": "strict greater-than",
            "product_context_supported_at_observations": MIN_CONTEXT_OBSERVATIONS,
            "fit_timing": "training partition only; no calibration or test observations",
            "interpretation": "review magnitude extremes across products, including products without supported product-specific history; not a fraud finding",
            "timestamp_tolerance_minutes": 5,
            "timestamp_tolerance_interpretation": "same-calendar-day differences up to five minutes are a review note, not a hard structural finding; policy choice, not a publisher fact",
        }
        self.is_fitted = True
        return self

    @staticmethod
    def _add(documents: pd.DataFrame, index, finding: dict, channel: str) -> None:
        findings = list(documents.at[index, "findings"])
        if not any(item.get("code") == finding["code"] for item in findings):
            findings.append(finding)
        documents.at[index, "findings"] = findings
        channels = list(documents.at[index, "channels"])
        if channel not in channels:
            channels.append(channel)
        documents.at[index, "channels"] = channels

    def score(self, documents: pd.DataFrame, lines: pd.DataFrame) -> pd.DataFrame:
        """Enrich detector documents using frozen training thresholds.

        The arguments are copied. ``documents`` must contain the detector's
        native list-valued ``findings`` and ``channels`` columns.
        """
        if not self.is_fitted:
            raise RuntimeError("GlobalInvoiceGuards.fit must be called before score")
        missing_docs = {"invoice_id", "findings", "channels", "flagged", "score"} - set(documents.columns)
        if missing_docs:
            raise ValueError("Missing detector document columns: " + ", ".join(sorted(missing_docs)))
        frame = _validate_lines(lines)
        result = documents.copy(deep=True)
        if result.invoice_id.astype(str).duplicated().any():
            raise ValueError("Detector documents must have one row per invoice_id")
        result["invoice_id"] = result.invoice_id.astype(str)
        result["global_quantity_extreme_count"] = 0
        result["global_line_value_extreme_count"] = 0
        result["context_unsupported_extreme_count"] = 0

        merchandise = frame.stock_code.map(_is_merchandise)
        magnitude = np.abs(frame.quantity.to_numpy(dtype=float) * frame.unit_price.to_numpy(dtype=float))
        if not np.isfinite(magnitude).all():
            raise ValueError("Absolute line values must be finite")
        quantity_extreme = merchandise.to_numpy() & (np.abs(frame.quantity.to_numpy(dtype=float)) > self.quantity_threshold)
        observed_bad_debt = _observed_bad_debt(frame).to_numpy()
        value_extreme = merchandise.to_numpy() & ~observed_bad_debt & (magnitude > self.line_value_threshold)
        unsupported = frame.stock_code.map(
            lambda code: self.stock_observations.get(str(code), 0) < MIN_CONTEXT_OBSERVATIONS
        ).to_numpy()

        quantities = pd.Series(quantity_extreme, index=frame.index).groupby(frame.invoice_id, sort=False).sum()
        values = pd.Series(value_extreme, index=frame.index).groupby(frame.invoice_id, sort=False).sum()
        unsupported_hits = pd.Series((quantity_extreme | value_extreme) & unsupported,
                                     index=frame.index).groupby(frame.invoice_id, sort=False).sum()
        for index, row in result.iterrows():
            invoice_id = str(row.invoice_id)
            quantity_count = int(quantities.get(invoice_id, 0))
            value_count = int(values.get(invoice_id, 0))
            unsupported_count = int(unsupported_hits.get(invoice_id, 0))
            result.at[index, "global_quantity_extreme_count"] = quantity_count
            result.at[index, "global_line_value_extreme_count"] = value_count
            result.at[index, "context_unsupported_extreme_count"] = unsupported_count
            if quantity_count:
                self._add(result, index, {
                    "code": "global_quantity_extreme",
                    "title": "Şirket genelinde uç miktar",
                    "meaning": f"Mutlak satır miktarı eğitim dönemindeki pozitif ürün miktarlarının {QUANTITY_QUANTILE:.1%} yüzdeliğini aşıyor; ürün geçmişi yetersiz olsa da kaynak belge incelenmeli. İptal/iade miktarı mutlak büyüklükle ölçülür ve iade bağlamı korunmalıdır.",
                    "severity": "review",
                }, "company_context")
            if value_count:
                self._add(result, index, {
                    "code": "global_line_value_extreme",
                    "title": "Şirket genelinde uç satır değeri",
                    "meaning": f"Mutlak miktar × birim fiyat değeri eğitim dönemindeki ürün satırlarının {LINE_VALUE_QUANTILE:.2%} yüzdeliğini aşıyor; bu büyüklük inceleme sinyalidir, hile kanıtı değildir.",
                    "severity": "review",
                }, "company_context")

        # Soften same-day capture-time differences while retaining genuine
        # cross-day inconsistencies and all unrelated findings.
        spans = frame.groupby("invoice_id", sort=False).invoice_date.agg(["min", "max", "nunique"])
        for index, row in result.iterrows():
            invoice_id = str(row.invoice_id)
            span = spans.loc[invoice_id]
            findings = list(row.findings)
            timestamp_finding = any(item.get("code") == "inconsistent_invoice_timestamp" for item in findings)
            same_day_small_span = (span["nunique"] > 1 and span["min"].date() == span["max"].date()
                                   and span["max"] - span["min"] <= TIMESTAMP_TOLERANCE)
            if timestamp_finding and same_day_small_span:
                findings = [item for item in findings if item.get("code") != "inconsistent_invoice_timestamp"]
                result.at[index, "findings"] = findings
                self._add(result, index, {
                    "code": "minute_timestamp_variation",
                    "title": "Dakika düzeyinde tarih farkı",
                    "meaning": "Aynı gün içindeki satır zamanları beş dakika veya daha az farklı; aktarım/kayıt zamanı olabilir. Tek başına kuyruk uyarısı değildir. Beş dakika toleransı yöntem tercihidir, kaynak belgesi gerçeği değildir.",
                    "severity": "review",
                }, "data_quality")
                high_count = sum(item.get("severity") == "high" for item in result.at[index, "findings"])
                result.at[index, "structural_count"] = high_count
                if high_count == 0:
                    channels = list(result.at[index, "channels"])
                    result.at[index, "channels"] = [channel for channel in channels if channel != "structural"]
                # Keep only flags supported by findings after softening this rule.
                remaining = result.at[index, "findings"]
                known_queue_finding = any(
                    item.get("severity") == "high" or item.get("code") in {
                        "product_price_deviation", "product_quantity_deviation", "statistical_outlier",
                        "global_quantity_extreme", "global_line_value_extreme",
                    }
                    for item in remaining
                )
                result.at[index, "flagged"] = bool(known_queue_finding)
                if known_queue_finding:
                    if any(item.get("severity") == "high" for item in remaining):
                        result.at[index, "score"] = max(float(row.score), 0.999)
                    elif any(item.get("code") in {"product_price_deviation", "product_quantity_deviation",
                                                    "global_quantity_extreme", "global_line_value_extreme"}
                             for item in remaining):
                        result.at[index, "score"] = max(float(row.score), 0.995)
                else:
                    # The v1 score is already a percentile or a rule floor; if
                    # this timestamp rule supplied the only flag, remove its
                    # structural floor while preserving the bounded rank.
                    result.at[index, "score"] = min(float(row.score), 0.998)

        # Merge global guard flags after timestamp interpretation.
        for index, row in result.iterrows():
            if int(row.global_quantity_extreme_count) or int(row.global_line_value_extreme_count):
                result.at[index, "flagged"] = True
                result.at[index, "score"] = max(float(result.at[index, "score"]), 0.995)
        return result

    # Explicit name for callers that use the requested enrich terminology.
    enrich = score

