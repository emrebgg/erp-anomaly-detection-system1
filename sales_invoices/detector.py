"""Label-free invoice review signals for standardized retail invoice lines.

This is a research ranking tool. Its findings describe source inconsistencies or
records worth reviewing; they do not establish fraud or legal non-compliance.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


REQUIRED_COLUMNS = (
    "row_id", "invoice_id", "stock_code", "description", "quantity",
    "unit_price", "invoice_date", "customer_id", "country",
)
MIN_CONTEXT_OBSERVATIONS = 20
PRICE_RATIO_HIGH = 5.0
PRICE_RATIO_LOW = 0.2
QUANTITY_RATIO_HIGH = 10.0
QUANTITY_UPPER_QUANTILE = 0.995
CALIBRATION_QUANTILE = 0.995

_FEATURES = (
    "log_abs_total", "log_line_count", "log_stock_count", "log_repeated_count",
    "log_customer_count", "log_country_count", "log_timestamp_span_hours",
    "positive_quantity_fraction", "negative_quantity_fraction", "zero_price_fraction",
)


def _clean_text(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def _validate_lines(lines: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(lines, pd.DataFrame):
        raise TypeError("lines must be a pandas DataFrame")
    missing = set(REQUIRED_COLUMNS) - set(lines.columns)
    if missing:
        raise ValueError("Missing invoice line columns: " + ", ".join(sorted(missing)))
    if lines.empty:
        raise ValueError("Invoice line table must not be empty")
    frame = lines.copy()
    for column in ("row_id", "invoice_id", "stock_code"):
        frame[column] = _clean_text(frame[column])
        if frame[column].eq("").any():
            raise ValueError(f"{column} must be non-empty")
    frame["description"] = _clean_text(frame["description"])
    frame["customer_id"] = _clean_text(frame["customer_id"])
    frame["country"] = _clean_text(frame["country"])
    for column in ("quantity", "unit_price"):
        frame[column] = pd.to_numeric(frame[column], errors="raise")
        if not np.isfinite(frame[column].to_numpy(dtype=float)).all():
            raise ValueError(f"{column} must contain finite numbers")
    frame["invoice_date"] = pd.to_datetime(frame["invoice_date"], errors="raise")
    if frame["invoice_date"].isna().any():
        raise ValueError("invoice_date must be present")
    if frame["invoice_date"].dt.tz is not None:
        raise ValueError("invoice_date must not contain timezone information")
    return frame.reset_index(drop=True)


def _safe_iso(value: pd.Timestamp) -> str:
    return pd.Timestamp(value).isoformat()


def _finding(code: str, title: str, meaning: str, severity: str) -> dict[str, str]:
    return {"code": code, "title": title, "meaning": meaning, "severity": severity}


def _document_features(lines: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aggregate invoices and produce robust numeric features for the ranker."""
    work = lines.copy()
    # Ignore transport IDs and non-business metadata when identifying repeated lines.
    business_columns = [name for name in REQUIRED_COLUMNS if name != "row_id"]
    repeated_excess = work.duplicated(business_columns, keep="first")
    rows: list[dict] = []
    feature_rows: list[dict] = []
    line_groups = {str(key): group for key, group in work.groupby("invoice_id", sort=False)}
    for invoice_id, group in line_groups.items():
        idx = group.index
        dates = group.invoice_date
        customers = set(group.loc[group.customer_id.ne(""), "customer_id"])
        countries = set(group.loc[group.country.ne(""), "country"])
        stocks = set(group.stock_code)
        is_cancellation = invoice_id.upper().startswith("C")
        total = float((group.quantity * group.unit_price).sum())
        span_hours = float((dates.max() - dates.min()).total_seconds() / 3600.0)
        unique_dates = int(dates.nunique())
        repeated_count = int(repeated_excess.loc[idx].sum())
        zero_price_count = int(group.unit_price.eq(0).sum())
        features = {
            "log_abs_total": float(np.log1p(abs(total))),
            "log_line_count": float(np.log1p(len(group))),
            "log_stock_count": float(np.log1p(len(stocks))),
            "log_repeated_count": float(np.log1p(repeated_count)),
            "log_customer_count": float(np.log1p(len(customers))),
            "log_country_count": float(np.log1p(len(countries))),
            "log_timestamp_span_hours": float(np.log1p(max(span_hours, 0))),
            "positive_quantity_fraction": float(group.quantity.gt(0).mean()),
            "negative_quantity_fraction": float(group.quantity.lt(0).mean()),
            "zero_price_fraction": float(group.unit_price.eq(0).mean()),
        }
        feature_rows.append(features)
        first_customer = next((value for value in group.customer_id if value), "")
        first_country = next((value for value in group.country if value), "")
        negative_price_lines = group.loc[group.unit_price.lt(0)]
        observed_adjustment = (
            invoice_id.upper().startswith("A") and not negative_price_lines.empty
            and negative_price_lines.description.map(lambda value: value.strip().casefold().startswith("adjust bad debt")).all()
        )
        document_kind = ("cancellation" if invoice_id.upper().startswith("C") else
                         "observed_adjustment" if observed_adjustment else
                         "adjustment_candidate" if invoice_id.upper().startswith("A") else "sale")
        rows.append({
            "invoice_id": invoice_id,
            "invoice_date": dates.min(),
            "customer_id": first_customer,
            "country": first_country,
            "document_kind": document_kind,
            "is_cancellation": is_cancellation,
            "line_count": int(len(group)),
            "total_gbp": total,
            "_timestamp_count": unique_dates,
            "_customer_count": len(customers),
            "_country_count": len(countries),
            "_negative_price_count": int(group.unit_price.lt(0).sum()),
            "_positive_quantity_count": int(group.quantity.gt(0).sum()),
            "_zero_price_count": zero_price_count,
            "_missing_customer_count": int(group.customer_id.eq("").sum()),
            "_repeated_count": repeated_count,
            "_structural_count": 0,
        })
    docs = pd.DataFrame(rows).set_index("invoice_id", drop=False)
    features = pd.DataFrame(feature_rows, index=docs.index, columns=_FEATURES)
    return docs, features


class InvoiceDetector:
    """Fit unlabeled invoice context on training data and score invoices."""

    def __init__(self) -> None:
        self.model: IsolationForest | None = None
        self.price_context: dict[str, tuple[float, int]] = {}
        self.quantity_context: dict[str, tuple[float, int]] = {}
        self.quantity_upper_bounds: dict[str, float] = {}
        self.training_score_reference = np.array([], dtype=float)
        self.threshold = float("inf")
        self.policy: dict = {}
        self.is_fitted = False

    @staticmethod
    def _context(lines: pd.DataFrame, value: str) -> dict[str, tuple[float, int]]:
        merchandise = lines.stock_code.astype(str).map(lambda code: re.fullmatch(r"[0-9]{5}[A-Za-z]*", code) is not None)
        eligible = lines.loc[merchandise & (lines.quantity > 0) & (lines.unit_price > 0), ["stock_code", value]]
        result: dict[str, tuple[float, int]] = {}
        for stock_code, group in eligible.groupby("stock_code", sort=True):
            values = group[value].to_numpy(dtype=float)
            if len(values) >= MIN_CONTEXT_OBSERVATIONS:
                if value == "unit_price":
                    # Median on log prices is robust to multiplicative outliers.
                    reference = float(np.exp(np.median(np.log(values))))
                else:
                    reference = float(np.median(values))
                if np.isfinite(reference) and reference > 0:
                    result[str(stock_code)] = (reference, int(len(values)))
        return result

    @staticmethod
    def _raw_score(model: IsolationForest, features: pd.DataFrame) -> np.ndarray:
        return -model.score_samples(features.loc[:, _FEATURES].to_numpy(dtype=float))

    def fit(self, train_lines: pd.DataFrame, calibration_lines: pd.DataFrame) -> "InvoiceDetector":
        train = _validate_lines(train_lines)
        calibration = _validate_lines(calibration_lines)
        self.price_context = self._context(train, "unit_price")
        self.quantity_context = self._context(train, "quantity")
        self.quantity_upper_bounds = {}
        eligible = train.loc[
            train.stock_code.astype(str).map(lambda code: re.fullmatch(r"[0-9]{5}[A-Za-z]*", code) is not None)
            & (train.quantity > 0) & (train.unit_price > 0), ["stock_code", "quantity"]
        ]
        for stock_code, group in eligible.groupby("stock_code", sort=True):
            if len(group) >= MIN_CONTEXT_OBSERVATIONS:
                self.quantity_upper_bounds[str(stock_code)] = float(
                    np.quantile(group.quantity.to_numpy(dtype=float), QUANTITY_UPPER_QUANTILE)
                )

        _, train_features = _document_features(train)
        self.model = IsolationForest(random_state=42, n_jobs=2, contamination="auto")
        self.model.fit(train_features.loc[:, _FEATURES].to_numpy(dtype=float))
        self.training_score_reference = np.sort(self._raw_score(self.model, train_features))

        _, calibration_features = _document_features(calibration)
        calibration_scores = self._raw_score(self.model, calibration_features)
        quantile_threshold = float(np.quantile(calibration_scores, CALIBRATION_QUANTILE))
        # Strict comparison plus a representable margin makes constant-score
        # calibration safe: it cannot label every tied invoice as an anomaly.
        if np.all(calibration_scores == calibration_scores[0]):
            self.threshold = float(np.nextafter(quantile_threshold, np.inf))
        else:
            self.threshold = quantile_threshold
        self.policy = {
            "version": "sales_invoice_rank_v1",
            "fit_labels_used": False,
            "context_fit_population": "training lines with quantity > 0 and unit_price > 0 only",
            "context_min_observations_per_stock": MIN_CONTEXT_OBSERVATIONS,
            "context_price_reference": "exponential median of log unit prices",
            "context_fit_timing": "training partition only; caller supplies chronologically disjoint partitions",
            "product_context_stock_code_pattern": "^[0-9]{5}[A-Za-z]*$",
            "observed_adjustment_inference": "A-prefix plus every negative-price row description starting with 'Adjust bad debt'; inferred from values, not a publisher schema field",
            "price_ratio_high": PRICE_RATIO_HIGH,
            "price_ratio_low": PRICE_RATIO_LOW,
            "quantity_ratio_high": QUANTITY_RATIO_HIGH,
            "quantity_upper_quantile": QUANTITY_UPPER_QUANTILE,
            "quantity_upper_bound_comparison": "quantity > training 99.5th percentile",
            "if_random_state": 42,
            "if_n_jobs": 2,
            "calibration_quantile": CALIBRATION_QUANTILE,
            "calibration_threshold": self.threshold,
            "calibration_documents": int(len(calibration_features)),
            "price_context_stocks": len(self.price_context),
            "quantity_context_stocks": len(self.quantity_context),
            "threshold_comparison": "raw_if_score > calibration_threshold",
        }
        self.is_fitted = True
        return self

    def score(self, lines: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        if not self.is_fitted or self.model is None:
            raise RuntimeError("InvoiceDetector.fit must be called before score")
        frame = _validate_lines(lines)
        docs, features = _document_features(frame)
        raw_scores = self._raw_score(self.model, features)
        docs["raw_if_score"] = raw_scores
        docs["score"] = [float(np.searchsorted(self.training_score_reference, score, side="right") /
                               max(len(self.training_score_reference), 1)) for score in raw_scores]
        docs["flagged"] = raw_scores > self.threshold
        docs["channels"] = [[] for _ in range(len(docs))]
        docs["findings"] = [[] for _ in range(len(docs))]
        docs["price_ratio_max"] = 1.0
        docs["quantity_ratio_max"] = 1.0
        docs["structural_count"] = 0
        docs["repeated_line_count"] = docs["_repeated_count"].astype(int)

        evidence_rows: list[pd.DataFrame] = []
        for stock_code, group in frame.groupby("stock_code", sort=False):
            price_ref, price_count = self.price_context.get(str(stock_code), (np.nan, 0))
            quantity_ref, quantity_count = self.quantity_context.get(str(stock_code), (np.nan, 0))
            quantity_upper_bound = self.quantity_upper_bounds.get(str(stock_code), np.nan)
            evidence = group.copy()
            evidence["unit_price_reference"] = price_ref if price_count >= MIN_CONTEXT_OBSERVATIONS else np.nan
            evidence["price_history_count"] = price_count
            evidence["price_ratio"] = np.where(
                (price_count >= MIN_CONTEXT_OBSERVATIONS) & (group.unit_price > 0),
                group.unit_price / price_ref, np.nan)
            evidence["quantity_reference"] = quantity_ref if quantity_count >= MIN_CONTEXT_OBSERVATIONS else np.nan
            evidence["quantity_upper_bound"] = quantity_upper_bound
            evidence["quantity_ratio"] = np.where(
                (quantity_count >= MIN_CONTEXT_OBSERVATIONS) & (group.quantity > 0),
                group.quantity / quantity_ref, np.nan)
            evidence_rows.append(evidence)
        line_evidence = pd.concat(evidence_rows, ignore_index=True)

        grouped_evidence = {str(key): group for key, group in line_evidence.groupby("invoice_id", sort=False)}
        for invoice_id, row in docs.iterrows():
            invoice = grouped_evidence[str(invoice_id)]
            findings: list[dict[str, str]] = []
            channels: list[str] = []
            context_flag = False
            def add(code: str, title: str, meaning: str, severity: str, channel: str) -> None:
                findings.append(_finding(code, title, meaning, severity))
                if channel not in channels:
                    channels.append(channel)

            if row._negative_price_count:
                negative_rows = invoice.loc[invoice.unit_price.lt(0)]
                merchandise_negative_rows = negative_rows.stock_code.astype(str).map(
                    lambda code: re.fullmatch(r"[0-9]{5}[A-Za-z]*", code) is not None
                )
                if (row.document_kind not in ("cancellation", "observed_adjustment")
                        and len(negative_rows) and merchandise_negative_rows.all()):
                    add("negative_unit_price", "Negatif birim fiyat", "İptal/düzeltme olarak tanınmayan belgede ürün stok kodlu satırın fiyatı negatif; kaynak belge incelenmeli.", "high", "structural")
                else:
                    add("negative_price_review", "Negatif fiyat bağlamı", "Negatif fiyat satırı iptal/düzeltme bağlamında veya ürün stok kodu dışında; kaynak belge incelenmeli, tek başına yapısal anomali sayılmadı.", "review", "data_quality")
            if row._customer_count > 1:
                add("multiple_customers", "Birden fazla müşteri", "Tek fatura kimliğinde birden fazla müşteri kimliği bulunuyor.", "high", "structural")
            if row._country_count > 1:
                add("multiple_countries", "Birden fazla ülke", "Tek fatura kimliğinde birden fazla ülke bulunuyor.", "high", "structural")
            if row._timestamp_count > 1:
                add("inconsistent_invoice_timestamp", "Fatura tarihi tutarsız", "Aynı faturanın satırlarında birden fazla tarih var.", "high", "structural")
            if row.is_cancellation and row._positive_quantity_count > 0:
                add("cancellation_positive_quantity", "İptal işaretli belgede pozitif miktar", "C ile başlayan belge kimliğinde pozitif miktarlı satır var.", "high", "structural")
            price_ratios = invoice.price_ratio.dropna()
            quantity_ratios = invoice.quantity_ratio.dropna()
            max_price = float(price_ratios.max()) if len(price_ratios) else 1.0
            min_price = float(price_ratios.min()) if len(price_ratios) else 1.0
            max_quantity = float(quantity_ratios.max()) if len(quantity_ratios) else 1.0
            docs.at[invoice_id, "price_ratio_max"] = max(max_price, 1.0 / min_price if min_price > 0 else max_price)
            docs.at[invoice_id, "quantity_ratio_max"] = max_quantity
            if (price_ratios.ge(PRICE_RATIO_HIGH) | price_ratios.le(PRICE_RATIO_LOW)).any():
                add("product_price_deviation", "Ürün fiyatı geçmişten sapıyor", "Ürün birim fiyatı, yeterli eğitim geçmişi medyanının en az 5 katı veya en fazla beşte biri.", "review", "product_context")
                context_flag = True
            eligible_quantity = invoice.loc[invoice.quantity_ratio.ge(QUANTITY_RATIO_HIGH)]
            if len(eligible_quantity) and (
                eligible_quantity.quantity > eligible_quantity.quantity_upper_bound
            ).any():
                add("product_quantity_deviation", "Ürün miktarı geçmişten sapıyor", "Ürün miktarı yeterli eğitim geçmişi medyanının en az 10 katı ve aynı ürünün eğitim miktarlarının 99,5. yüzdelik sınırını aşıyor.", "review", "product_context")
                context_flag = True
            if row._zero_price_count:
                add("zero_unit_price", "Sıfır birim fiyat", "Sıfır fiyat veri kalitesi incelemesi gerektirebilir; tek başına anomali sayılmadı.", "review", "data_quality")
            if row._missing_customer_count:
                add("missing_customer", "Müşteri bilgisi eksik", "En az bir satırda müşteri kimliği yok; tek başına anomali sayılmadı.", "review", "data_quality")
            if row._repeated_count:
                add("repeated_line", "Tekrarlanan satır", "İş alanları aynı olan satır tekrarları bulundu; gerçek tekrar veya kopya olabilir.", "review", "data_quality")
            structural_count = sum(item["severity"] == "high" for item in findings)
            statistical_flag = bool(row.raw_if_score > self.threshold)
            if statistical_flag:
                add(
                    "statistical_outlier", "İstatistiksel sıralamada üst uç",
                    f"Ham IsolationForest anomali sıralama skoru {row.raw_if_score:.6g}; kalibrasyon eşiği {self.threshold:.6g}.",
                    "review", "statistical",
                )
            docs.at[invoice_id, "findings"] = findings
            docs.at[invoice_id, "channels"] = channels
            docs.at[invoice_id, "structural_count"] = int(structural_count)
            docs.at[invoice_id, "flagged"] = bool(statistical_flag or structural_count > 0 or context_flag)
            # The displayed value is a queue rank, not a probability. Rule
            # channels receive explicit high ranks so IF cannot bury them.
            docs.at[invoice_id, "score"] = max(
                float(row.score), 0.999 if structural_count else 0.0,
                0.995 if context_flag else 0.0,
            )
        docs["invoice_date"] = docs.invoice_date.map(_safe_iso)
        visible_columns = [
            "invoice_id", "invoice_date", "customer_id", "country", "document_kind", "is_cancellation",
            "line_count", "total_gbp", "score", "flagged", "channels", "findings",
            "raw_if_score", "price_ratio_max", "quantity_ratio_max", "structural_count",
            "repeated_line_count",
        ]
        return docs.loc[:, visible_columns], line_evidence

