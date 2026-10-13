"""Fitted, label-free financial and document context features for ERPsim rows.

Peer reference statistics are learned in ``fit`` from the caller-supplied normal
training frame. Document aggregates use the run-qualified ``document_id``
created by the pinned loader. ``Belegnummer``, ``Position``, supplier/material
and chart identifiers are grouping keys or quality checks only; they are never
returned as model inputs.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np
import pandas as pd


CATEGORICAL = [
    "transaction", "account type", "debit/credit indicator", "posting key",
    "G/L transaction type", "P&L statement account type", "price control",
    "base unit of measure", "purchase order price unit", "order unit", "unit of entry",
    "terms of payment", "payment block", "tax code", "stock posting", "sales-related",
    "open item management", "line item display possible", "regular account assignment",
]

SOURCE_NUMERIC = [
    "amount in local currency", "amount", "amount_5", "total stock", "total value",
    "credit control amount", "quantity in order unit", "quantity in entry unit",
    "quantity", "cash discount base",
]

IDENTIFIER_COLUMNS = [
    "Label", "Belegnummer", "Position", "Transaktionsart", "Erfassungsuhrzeit",
    "is_fraud", "source_row", "record_id", "document_id",
]
GROUPING_ONLY = [
    "document_id", "Position", "Belegnummer", "material", "vendor", "G/L account",
    "general ledger account", "inventory account", "alternative account number",
    "cost centre", "profit center", "partner profit center", "cost element",
]

_PRESENCE_KEYS = [
    "vendor", "material", "G/L account", "general ledger account", "inventory account",
    "cost centre", "profit center", "partner profit center", "cost element",
]
_ROLE_CODES = ("S", "M", "D", "K")
_DEBIT_CREDIT = "debit/credit indicator"
_DOC_STAT_SOURCES = {
    "amount_local": "amount in local currency",
    "amount": "amount",
    "quantity": "quantity",
    "unit_local_price": "unit_local_price",
    "unit_amount_price": "unit_amount_price",
    "unit_stock_price": "unit_stock_price",
}


def _document_feature_names() -> list[str]:
    names = [
        "document_source_row_count", "document_unique_position_count",
        "document_duplicate_position_row_count", "document_missing_position_row_count",
        "document_duplicate_position_group_size", "document_financial_position_count",
        "document_debit_position_count", "document_credit_position_count",
        "document_role_type_count", "document_signed_local_net",
        "document_gross_local_amount", "document_local_net_to_gross_ratio",
        "row_local_amount_share_of_document_gross", "row_position_conflict",
        "document_position_conflict_group_count", "document_amount_conflict_position_group_count",
        "document_numeric_conflict_position_group_count",
        "document_direction_conflict_position_group_count", "document_role_conflict_position_group_count",
    ]
    for role in _ROLE_CODES:
        names.append(f"document_role_{role}_position_count")
    for output_name in _DOC_STAT_SOURCES:
        for stat in ("min", "max", "std"):
            names.append(f"document_{output_name}_{stat}")
    return names


def _row_numeric_feature_names() -> list[str]:
    names: list[str] = []
    for field in SOURCE_NUMERIC:
        key = field.replace(" ", "_")
        names.extend((f"{key}_logabs", f"{key}_missing", f"{key}_zero"))
    names.extend([
        "unit_local_price", "unit_amount_price", "unit_stock_price",
        "local_to_amount_ratio", "local_to_stock_value_ratio", "amount5_to_local_ratio",
        "discount_to_local_ratio", "quantity_to_stock_ratio", "local_amount_log_gap",
        "quantity_entry_log_gap", "quantity_order_log_gap",
    ])
    for price in ("unit_local_price", "unit_amount_price", "unit_stock_price"):
        names.extend((f"peer_{price}_log_ratio", f"peer_{price}_robust_deviation", f"peer_{price}_support_log"))
    names.extend(f"has_{key.replace(' ', '_')}_id" for key in _PRESENCE_KEYS)
    names.extend(_document_feature_names())
    return names


NUMERIC = _row_numeric_feature_names()


def feature_schema() -> dict[str, list[str]]:
    """Return stable model columns and source metadata/key exclusions."""
    forbidden = set(IDENTIFIER_COLUMNS + GROUPING_ONLY + ["Fraud_expls", "fraud_expls"])
    if set(CATEGORICAL + NUMERIC) & forbidden:
        raise AssertionError("ERPsim feature schema contains a label or identifier")
    return {
        "categorical": list(CATEGORICAL),
        "numeric": list(NUMERIC),
        "excluded": sorted(forbidden),
        "grouping_only": list(GROUPING_ONLY),
    }


def _series(frame: pd.DataFrame, name: str, *, strings: bool = False) -> pd.Series:
    if name not in frame:
        values = pd.Series(pd.NA, index=frame.index)
    else:
        values = frame[name]
    if strings:
        values = values.astype("string").str.strip().replace("", pd.NA)
    else:
        values = pd.to_numeric(values, errors="coerce")
    return values


def _safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    denominator = denominator.where(denominator.abs() > 1e-12)
    result = numerator.abs().div(denominator.abs())
    result = result.replace([np.inf, -np.inf], np.nan)
    return result.clip(upper=1e12)


def _key_text(frame: pd.DataFrame, field: str) -> pd.Series:
    values = _series(frame, field, strings=True)
    return values.mask(values.str.casefold().eq("__missing__"))


def _stable_mode(series: pd.Series) -> Any:
    values = series.dropna().astype(str)
    if values.empty:
        return pd.NA
    counts = Counter(values.tolist())
    highest = max(counts.values())
    return sorted(value for value, count in counts.items() if count == highest)[0]


def _deduplicate_document_positions(work: pd.DataFrame) -> pd.DataFrame:
    """Collapse repeated joined rows to one deterministic financial position."""
    keyed = work.loc[work["_document_key"].notna() & work["_position_key"].notna()]
    if keyed.empty:
        return keyed.copy()
    keys = ["_document_key", "_position_key"]
    numeric = [*SOURCE_NUMERIC, "unit_local_price", "unit_amount_price", "unit_stock_price"]
    retained = [*keys, *numeric, _DEBIT_CREDIT, "account type"]
    # The common case has one source row per document position. Avoid invoking
    # Python aggregation functions for every distinct row in that case.
    if not keyed.duplicated(keys, keep=False).any():
        return keyed[retained].copy()
    aggregations: dict[str, Any] = {}
    for column in numeric:
        aggregations[column] = "median"
    for column in [_DEBIT_CREDIT, "account type"]:
        if column not in aggregations:
            aggregations[column] = _stable_mode
    return keyed.groupby(keys, sort=False, dropna=True).agg(aggregations).reset_index()


def _position_conflicts(work: pd.DataFrame, valid: np.ndarray) -> pd.DataFrame:
    """Mark duplicate position groups that disagree on financial values or role."""
    names = ["any", "amount", "numeric", "direction", "role"]
    result = pd.DataFrame(np.nan, index=np.arange(len(work)), columns=names, dtype=float)
    positions = np.flatnonzero(valid)
    if not len(positions):
        return result
    local = work.iloc[positions].reset_index(drop=True)
    keys = ["_document_key", "_position_key"]
    numeric_counts = local.groupby(keys, sort=False, dropna=True)[SOURCE_NUMERIC].nunique(dropna=False)
    amount_conflict = numeric_counts[["amount in local currency", "amount"]].gt(1).any(axis=1)
    numeric_conflict = numeric_counts.gt(1).any(axis=1)
    direction_conflict = local.groupby(keys, sort=False, dropna=True)[_DEBIT_CREDIT].nunique(dropna=False).gt(1)
    role_conflict = local.groupby(keys, sort=False, dropna=True)["account type"].nunique(dropna=False).gt(1)
    flags = pd.DataFrame({
        "amount": amount_conflict.astype(float),
        "numeric": numeric_conflict.astype(float),
        "direction": direction_conflict.astype(float),
        "role": role_conflict.astype(float),
    })
    flags["any"] = flags[["numeric", "direction", "role"]].max(axis=1)
    row_keys = pd.MultiIndex.from_frame(local[keys])
    # The groupby results carry a document/position MultiIndex. Align their
    # conflict flags back to each original row without depending on row labels.
    flags.index = numeric_counts.index
    mapped = flags.reindex(row_keys)[names].to_numpy(dtype=float)
    result.iloc[positions, :] = mapped
    return result


def _group_mapped(keys: pd.DataFrame, valid: np.ndarray, values: pd.Series, operation: str) -> np.ndarray:
    result = np.full(len(keys), np.nan, dtype=float)
    positions = np.flatnonzero(valid)
    if not len(positions):
        return result
    local_keys = keys.iloc[positions].reset_index(drop=True)
    local_values = values.iloc[positions].reset_index(drop=True)
    tmp = local_keys.copy()
    tmp["_value"] = local_values.to_numpy()
    if operation == "size":
        aggregated = tmp.groupby(list(local_keys.columns), sort=False, dropna=True).size()
    elif operation == "nunique":
        aggregated = tmp.groupby(list(local_keys.columns), sort=False, dropna=True)["_value"].nunique(dropna=True)
    elif operation == "sum":
        aggregated = tmp.groupby(list(local_keys.columns), sort=False, dropna=True)["_value"].sum(min_count=1)
    else:
        raise ValueError(f"Unknown grouped operation: {operation}")
    row_keys = pd.MultiIndex.from_frame(local_keys)
    result[positions] = aggregated.reindex(row_keys).to_numpy(dtype=float)
    return result


class ContextFeatures:
    """Fit normal-only peer references and transform ERPsim rows into safe inputs."""

    MIN_PEER_SUPPORT = 8

    def fit(self, normal_train: pd.DataFrame) -> "ContextFeatures":
        if not isinstance(normal_train, pd.DataFrame):
            raise TypeError("normal_train must be a pandas DataFrame")
        self.reference: dict[str, Any] = {}
        base = self._base_features(normal_train)
        keys = self._peer_keys(normal_train)
        key_valid = keys.notna().all(axis=1)
        self.reference = {}
        for feature in ("unit_local_price", "unit_amount_price", "unit_stock_price"):
            values = np.log1p(base[feature].abs())
            usable = values.notna().to_numpy()
            global_values = values.iloc[np.flatnonzero(usable)]
            global_median = float(global_values.median()) if len(global_values) else 0.0
            global_mad = float((global_values - global_median).abs().median()) if len(global_values) else 0.0
            group_positions = np.flatnonzero(key_valid.to_numpy() & values.notna().to_numpy())
            group_frame = keys.iloc[group_positions].reset_index(drop=True)
            group_values = values.iloc[group_positions].reset_index(drop=True)
            stats: dict[tuple[str, ...], tuple[float, float, int]] = {}
            if len(group_frame):
                temp = group_frame.copy()
                temp["_value"] = group_values.to_numpy(dtype=float)
                for group_key, group in temp.groupby(list(temp.columns[:-1]), sort=False, dropna=True):
                    if not isinstance(group_key, tuple):
                        group_key = (group_key,)
                    median = float(group._value.median())
                    mad = float((group._value - median).abs().median())
                    stats[tuple(str(value) for value in group_key)] = (median, mad, int(len(group)))
            self.reference[feature] = {
                "groups": stats,
                "global_median": global_median,
                "global_mad": global_mad,
                "global_count": int(len(global_values)),
            }
        # Schema is fixed independent of observed groups, labels or split contents.
        self.columns = feature_schema()["categorical"] + feature_schema()["numeric"]
        return self

    def transform(self, frame: pd.DataFrame) -> pd.DataFrame:
        if not hasattr(self, "reference"):
            raise RuntimeError("ContextFeatures must be fitted before transform")
        if not isinstance(frame, pd.DataFrame):
            raise TypeError("frame must be a pandas DataFrame")
        base = self._base_features(frame)
        peers = self._peer_features(frame, base)
        document = self._document_features(frame, base)
        result_columns: dict[str, pd.Series | np.ndarray] = {}
        for column in CATEGORICAL:
            if column in frame:
                result_columns[column] = _series(frame, column, strings=True).fillna("__MISSING__").astype(object)
            else:
                result_columns[column] = pd.Series("__MISSING__", index=frame.index, dtype=object)
        for column in NUMERIC:
            if column in base:
                result_columns[column] = base[column]
            elif column in peers:
                result_columns[column] = peers[column]
            elif column in document:
                result_columns[column] = document[column]
            else:
                raise AssertionError(f"Feature implementation missing schema column {column}")
        result = pd.DataFrame(result_columns, index=frame.index)[self.columns]
        result.index = frame.index.copy()
        if np.isinf(result[NUMERIC].to_numpy(dtype=float)).any():
            raise AssertionError("Non-finite value escaped numeric feature guards")
        return result

    def fit_transform(self, normal_train: pd.DataFrame) -> pd.DataFrame:
        return self.fit(normal_train).transform(normal_train)

    def _base_features(self, frame: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=frame.index)
        numeric = {field: _series(frame, field) for field in SOURCE_NUMERIC}
        for field, values in numeric.items():
            key = field.replace(" ", "_")
            out[field] = values
            out[f"{key}_logabs"] = np.log1p(values.abs())
            out[f"{key}_missing"] = values.isna().to_numpy(dtype=float)
            out[f"{key}_zero"] = values.eq(0).fillna(False).to_numpy(dtype=float)
        quantity = numeric["quantity"]
        local = numeric["amount in local currency"]
        amount = numeric["amount"]
        stock = numeric["total stock"]
        total_value = numeric["total value"]
        out["unit_local_price"] = _safe_divide(local, quantity)
        out["unit_amount_price"] = _safe_divide(amount, quantity)
        out["unit_stock_price"] = _safe_divide(total_value, stock)
        out["local_to_amount_ratio"] = _safe_divide(local, amount)
        out["local_to_stock_value_ratio"] = _safe_divide(local, total_value)
        out["amount5_to_local_ratio"] = _safe_divide(numeric["amount_5"], local)
        out["discount_to_local_ratio"] = _safe_divide(numeric["cash discount base"], local)
        out["quantity_to_stock_ratio"] = _safe_divide(quantity, stock)
        out["local_amount_log_gap"] = (np.log1p(local.abs()) - np.log1p(amount.abs())).abs()
        out["quantity_entry_log_gap"] = (np.log1p(quantity.abs()) - np.log1p(numeric["quantity in entry unit"].abs())).abs()
        out["quantity_order_log_gap"] = (np.log1p(quantity.abs()) - np.log1p(numeric["quantity in order unit"].abs())).abs()
        for field in _PRESENCE_KEYS:
            out[f"has_{field.replace(' ', '_')}_id"] = _key_text(frame, field).notna().to_numpy(dtype=float)
        return out

    def _peer_keys(self, frame: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({
            "material": _key_text(frame, "material"),
            "unit": _key_text(frame, "base unit of measure"),
            "transaction": _key_text(frame, "transaction"),
        }, index=frame.index)

    def _peer_features(self, frame: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=frame.index)
        keys = self._peer_keys(frame)
        global_valid = keys.notna().all(axis=1).to_numpy()
        for feature, reference in self.reference.items():
            values = np.log1p(base[feature].abs())
            center = np.full(len(frame), reference["global_median"], dtype=float)
            mad = np.full(len(frame), reference["global_mad"], dtype=float)
            support = np.zeros(len(frame), dtype=float)
            for pos, key in enumerate(keys.itertuples(index=False, name=None)):
                if not global_valid[pos]:
                    continue
                normalized = tuple(str(value) for value in key)
                group_stat = reference["groups"].get(normalized)
                if group_stat is None:
                    continue
                median, group_mad, count = group_stat
                support[pos] = count
                if count >= self.MIN_PEER_SUPPORT:
                    center[pos], mad[pos] = median, group_mad
            log_value = values.to_numpy(dtype=float)
            delta = log_value - center
            scale_floor = 0.01 * np.maximum(np.abs(center), 1.0) + 0.01
            scale = np.maximum(1.4826 * mad, scale_floor)
            missing = ~np.isfinite(log_value) | ~global_valid
            delta[missing] = np.nan
            deviation = np.abs(delta) / scale
            deviation[missing] = np.nan
            out[f"peer_{feature}_log_ratio"] = np.clip(delta, -30, 30)
            out[f"peer_{feature}_robust_deviation"] = np.clip(deviation, 0, 1e6)
            out[f"peer_{feature}_support_log"] = np.where(global_valid, np.log1p(support), np.nan)
        return out

    def _document_features(self, frame: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame(index=frame.index, columns=_document_feature_names(), dtype=float)
        document = _key_text(frame, "document_id")
        position = _key_text(frame, "Position")
        valid_doc = document.notna().to_numpy()
        doc_keys = pd.DataFrame({"_document_key": document})
        out["document_source_row_count"] = _group_mapped(
            doc_keys, valid_doc, pd.Series(1.0, index=frame.index), "sum")

        work = pd.DataFrame(index=frame.index)
        work["_document_key"] = document
        work["_position_key"] = position
        for field in SOURCE_NUMERIC:
            work[field] = _series(frame, field).to_numpy()
        for field in ("unit_local_price", "unit_amount_price", "unit_stock_price"):
            work[field] = base[field].to_numpy()
        for field in [*CATEGORICAL, _DEBIT_CREDIT, "account type"]:
            work[field] = _series(frame, field, strings=True).to_numpy()

        pos_valid = valid_doc & position.notna().to_numpy()
        position_keys = work[["_document_key", "_position_key"]]
        pos_count = _group_mapped(position_keys, pos_valid, pd.Series(1.0, index=frame.index), "sum")
        out["document_duplicate_position_group_size"] = pos_count
        unique_positions = _group_mapped(doc_keys, pos_valid, position, "nunique")
        out["document_unique_position_count"] = unique_positions
        duplicate_rows = np.full(len(frame), np.nan, dtype=float)
        if pos_valid.any():
            counts = pos_count[pos_valid]
            dup_values = pd.Series(np.where(counts > 1, (counts - 1) / counts, 0.0), index=frame.index[pos_valid])
            duplicate_rows = _group_mapped(doc_keys, valid_doc, dup_values.reindex(frame.index), "sum")
        out["document_duplicate_position_row_count"] = duplicate_rows
        missing_position_values = pd.Series((valid_doc & position.isna().to_numpy()).astype(float), index=frame.index)
        out["document_missing_position_row_count"] = _group_mapped(doc_keys, valid_doc, missing_position_values, "sum")
        incomplete_positions = out["document_missing_position_row_count"].to_numpy(dtype=float) > 0
        for column in ("document_unique_position_count", "document_duplicate_position_row_count"):
            values = out[column].to_numpy(dtype=float).copy()
            values[incomplete_positions] = np.nan
            out[column] = values

        conflict_flags = _position_conflicts(work, pos_valid).to_numpy(dtype=float)
        conflict_names = ["any", "amount", "numeric", "direction", "role"]
        row_conflict = conflict_flags[:, 0].copy()
        out["row_position_conflict"] = row_conflict
        duplicate_size = pos_count[pos_valid]
        conflict_contributions: dict[str, np.ndarray] = {}
        for column_index, name in enumerate(conflict_names):
            contribution = np.zeros(len(frame), dtype=float)
            contribution[pos_valid] = conflict_flags[pos_valid, column_index] / duplicate_size
            conflict_contributions[name] = contribution
        for output_name, flag_name in (
            ("document_position_conflict_group_count", "any"),
            ("document_amount_conflict_position_group_count", "amount"),
            ("document_numeric_conflict_position_group_count", "numeric"),
            ("document_direction_conflict_position_group_count", "direction"),
            ("document_role_conflict_position_group_count", "role"),
        ):
            out[output_name] = _group_mapped(
                doc_keys, valid_doc,
                pd.Series(conflict_contributions[flag_name], index=frame.index), "sum")
            values = out[output_name].to_numpy(dtype=float).copy()
            values[incomplete_positions] = np.nan
            out[output_name] = values

        dedup = _deduplicate_document_positions(work)
        if not dedup.empty:
            group = dedup.groupby("_document_key", sort=False, dropna=True)
            financial_count = group.size()
            out["document_financial_position_count"] = document.map(financial_count).to_numpy(dtype=float)

            for name, source in _DOC_STAT_SOURCES.items():
                values = group[source]
                for stat in ("min", "max", "std"):
                    mapped = values.transform(stat)
                    out[f"document_{name}_{stat}"] = document.map(mapped.groupby(dedup["_document_key"]).first()).to_numpy(dtype=float)

            role_counts: dict[str, pd.Series] = {}
            for role in _ROLE_CODES:
                role_counts[role] = group["account type"].apply(lambda s, r=role: int(s.astype("string").eq(r).sum()))
                out[f"document_role_{role}_position_count"] = document.map(role_counts[role]).to_numpy(dtype=float)
            out["document_role_type_count"] = document.map(
                group["account type"].nunique(dropna=True)).to_numpy(dtype=float)

            indicator = dedup[_DEBIT_CREDIT].astype("string").str.upper()
            amount = pd.to_numeric(dedup["amount in local currency"], errors="coerce").abs()
            signed = pd.Series(np.where(indicator.eq("H"), -amount,
                                        np.where(indicator.eq("S"), amount, np.nan)), index=dedup.index)
            signed_group = signed.groupby(dedup["_document_key"], sort=False)
            debit_count = indicator.eq("S").groupby(dedup["_document_key"], sort=False).sum()
            credit_count = indicator.eq("H").groupby(dedup["_document_key"], sort=False).sum()
            signed_net = signed_group.sum(min_count=1)
            gross = amount.groupby(dedup["_document_key"], sort=False).sum(min_count=1)
            # Do not create a partial document balance if a retained position lacks
            # its debit/credit direction or local amount.
            complete = signed.notna().groupby(dedup["_document_key"], sort=False).all()
            signed_net = signed_net.where(complete)
            gross = gross.where(complete)
            out["document_debit_position_count"] = document.map(debit_count).to_numpy(dtype=float)
            out["document_credit_position_count"] = document.map(credit_count).to_numpy(dtype=float)
            out["document_signed_local_net"] = document.map(signed_net).to_numpy(dtype=float)
            out["document_gross_local_amount"] = document.map(gross).to_numpy(dtype=float)
            net_gross = signed_net.abs().div(gross.where(gross > 1e-12)).replace([np.inf, -np.inf], np.nan)
            out["document_local_net_to_gross_ratio"] = document.map(net_gross).to_numpy(dtype=float)
            row_share = _series(frame, "amount in local currency").abs().div(
                document.map(gross).where(document.map(gross).abs() > 1e-12))
            out["row_local_amount_share_of_document_gross"] = row_share.replace([np.inf, -np.inf], np.nan).to_numpy(dtype=float)
            # Any unpositioned row could contribute an unaccounted amount or role;
            # never present partial document totals as complete context.
            incomplete_columns = [
                "document_financial_position_count", "document_debit_position_count",
                "document_credit_position_count", "document_role_type_count",
                "document_signed_local_net", "document_gross_local_amount",
                "document_local_net_to_gross_ratio", "row_local_amount_share_of_document_gross",
                *(f"document_role_{role}_position_count" for role in _ROLE_CODES),
                *(f"document_{name}_{stat}" for name in _DOC_STAT_SOURCES for stat in ("min", "max", "std")),
            ]
            financial_conflict = out["document_position_conflict_group_count"].to_numpy(dtype=float) > 0
            for column in incomplete_columns:
                values = out[column].to_numpy(dtype=float).copy()
                values[incomplete_positions | financial_conflict] = np.nan
                out[column] = values
        return out

