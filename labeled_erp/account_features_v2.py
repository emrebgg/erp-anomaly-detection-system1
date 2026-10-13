"""Richer, label-free retrospective features for SAP accounting line items.

Case and document context is computed only after the full case is available.
Private SAP identifiers and the publisher's template/instance identifiers are
used to form groups; none of their values are returned as model inputs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .features import (
    ACCOUNT_AMOUNTS,
    ACCOUNT_GROUP_COLUMNS,
    META_COLUMNS,
    _category,
    _numeric_series,
    feature_frame as base_feature_frame,
    feature_schema as base_feature_schema,
)


# These are explicit SAP codes/flags, rather than identifiers: UMSKZ marks
# special G/L treatment, BSTAT is document status, XREVERSAL marks reversal,
# and XZAHL marks payment transactions. BLART is SAP's document type (RE is
# the standard vendor-invoice type, KZ the standard vendor-payment type).
EXTRA_CATEGORICAL = ["UMSKZ", "BSTAT", "XREVERSAL"]
NUMERIC_CONTEXT = [
    "case_distinct_tcode_count", "case_tcode_row_count",
    "document_distinct_tcode_count", "document_tcode_row_count",
    "case_debit_line_count", "case_credit_line_count",
    "case_debit_amount", "case_credit_amount", "case_debit_credit_ratio",
    "document_debit_line_count", "document_credit_line_count",
    "document_debit_amount", "document_credit_amount", "document_debit_credit_ratio",
    "case_tcode_debit_line_count", "case_tcode_credit_line_count",
    "case_tcode_debit_amount", "case_tcode_credit_amount",
    "document_tcode_debit_line_count", "document_tcode_credit_line_count",
    "document_tcode_debit_amount", "document_tcode_credit_amount",
    "case_asset_line_count", "case_customer_line_count", "case_vendor_line_count",
    "case_material_line_count", "case_gl_line_count",
    "document_asset_line_count", "document_customer_line_count",
    "document_vendor_line_count", "document_material_line_count", "document_gl_line_count",
    "case_distinct_user_count", "document_distinct_user_count",
    "case_user_row_count", "document_user_row_count",
    "case_distinct_counterparty_count", "document_distinct_counterparty_count",
    "document_counterparty_coverage", "document_counterparty_consistency",
    "case_payment_amount", "case_invoice_amount", "case_payment_invoice_ratio",
    "document_payment_amount", "document_invoice_amount", "document_payment_invoice_ratio",
]
ROLE_CODES = {"A": "asset", "D": "customer", "K": "vendor", "M": "material", "S": "gl"}
ROLE_DIRECTION_CONTEXT = [
    f"{scope}_{role}_{side}_line_count"
    for scope in ("case", "document")
    for role in ROLE_CODES.values()
    for side in ("debit", "credit")
]
NUMERIC_CONTEXT = NUMERIC_CONTEXT[:20] + ROLE_DIRECTION_CONTEXT + NUMERIC_CONTEXT[20:]

EXTRA_EXCLUDED = [
    "MANDT", "BUKRS", "BELNR", "GJAHR", "BUZEI", "Prozess", "Prozess_händisch",
    "Fraud", "Fraud (2. Label)", "USNAM", "ZZBUSPARTN", "PARGB", "VBUND",
    "BUDAT", "BLDAT", "CPUDT", "CPUTM", "XBLNR", "Unnamed: 0",
]


def feature_schema() -> dict[str, list[str]]:
    """Return the stable v2 model schema and all source fields kept out of it."""
    base = base_feature_schema("accounting")
    categorical = list(base["categorical"]) + EXTRA_CATEGORICAL
    numeric = list(base["numeric"]) + NUMERIC_CONTEXT
    excluded = sorted(set(base["excluded"]) | set(EXTRA_EXCLUDED))
    if set(categorical + numeric) & set(excluded):
        raise AssertionError("Feature schema includes an excluded source field")
    return {"categorical": categorical, "numeric": numeric, "excluded": excluded}


def _safe_divide(numerator: np.ndarray, denominator: np.ndarray) -> np.ndarray:
    result = np.full(len(numerator), np.nan, dtype=float)
    valid = np.isfinite(numerator) & np.isfinite(denominator) & (denominator != 0)
    result[valid] = numerator[valid] / denominator[valid]
    result[~np.isfinite(result)] = np.nan
    return result


def _transform(work: pd.DataFrame, keys: list[str], values: pd.Series,
               operation: str) -> np.ndarray:
    """Group transform aligned by row position, leaving unavailable context NaN."""
    output = np.full(len(work), np.nan, dtype=float)
    group_keys = list(dict.fromkeys(["_template_id", "_instance_id", *keys]))
    if not set(group_keys).issubset(work.columns):
        return output
    valid = work[group_keys].notna().all(axis=1)
    if not valid.any():
        return output
    subset = work.loc[valid, group_keys].copy()
    subset["__v2_value"] = values.to_numpy()[valid.to_numpy()]
    grouped = subset.groupby(group_keys, sort=False, dropna=True)["__v2_value"]
    if operation == "nunique":
        calculated = grouped.transform("nunique")
    elif operation == "count":
        calculated = grouped.transform("count")
    elif operation == "size":
        calculated = subset.groupby(group_keys, sort=False, dropna=True)["__v2_value"].transform("size")
    elif operation == "sum":
        calculated = grouped.transform("sum", min_count=1)
    elif operation == "mean":
        calculated = grouped.transform("mean")
    else:
        raise ValueError(f"Unsupported group operation: {operation}")
    output[np.flatnonzero(valid.to_numpy())] = calculated.to_numpy(dtype=float)
    return output


def feature_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Build line-level features with complete-case document and case context.

    Core categories and amount parsing match ``labeled_erp.features``. Context
    aggregates are unavailable (NaN) unless template, instance, and grouping
    identifiers are all present. ``ZZBUSPARTN`` is used only as a private
    counterparty key; only counts/consistency summaries are emitted.
    """
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame")
    base = base_feature_frame(frame, "accounting")
    result = base.copy()
    work = frame.reset_index(drop=True).copy()
    # The pinned CSV reader preserves empty cells as empty strings. Treat blank
    # group/identity keys as unavailable context, just like pandas nulls.
    for column in ("_template_id", "_instance_id", *ACCOUNT_GROUP_COLUMNS,
                   "USNAM", "ZZBUSPARTN"):
        if column in work.columns:
            work[column] = work[column].replace(r"^\s*$", pd.NA, regex=True)
    n = len(work)
    if not {"_template_id", "_instance_id"}.issubset(work.columns):
        for column in ("instance_record_count", "instance_document_count", "instance_user_count",
                       "document_line_count", "document_positive_balance", "document_negative_balance"):
            result[column] = np.nan
    else:
        case_valid = work[["_template_id", "_instance_id"]].notna().all(axis=1).to_numpy()
        for column in ("instance_record_count", "instance_document_count", "instance_user_count"):
            result.loc[~case_valid, column] = np.nan
        document_columns = ["_template_id", "_instance_id", *ACCOUNT_GROUP_COLUMNS]
        document_context_columns = ("document_line_count", "document_positive_balance",
                                    "document_negative_balance")
        if set(document_columns).issubset(work.columns):
            document_valid = work[document_columns].notna().all(axis=1).to_numpy()
            for column in document_context_columns:
                result.loc[~document_valid, column] = np.nan
            if document_valid.any():
                case_columns = ["_template_id", "_instance_id"]
                unique_documents = work.loc[document_valid, case_columns + ACCOUNT_GROUP_COLUMNS].drop_duplicates()
                document_counts = unique_documents.groupby(case_columns, sort=False, dropna=True).size()
                case_index = pd.MultiIndex.from_frame(work[case_columns])
                document_count_values = document_counts.reindex(case_index).to_numpy(dtype=float, na_value=np.nan)
                result["instance_document_count"] = np.where(case_valid, document_count_values, np.nan)
        else:
            result[list(document_context_columns)] = np.nan
            result["instance_document_count"] = np.nan
    for column in EXTRA_CATEGORICAL:
        values = work[column] if column in work else pd.Series(pd.NA, index=work.index)
        result[column] = _category(values).to_numpy()

    result = result.reset_index(drop=True)
    values = {column: result[column].to_numpy(dtype=float) for column in ACCOUNT_AMOUNTS}
    dmbtr = values["DMBTR"]

    # SHKZG is the authoritative debit/credit marker (S debit, H credit); use
    # the signed local amount only when the marker is unavailable or unknown.
    direction = work.get("SHKZG", pd.Series(pd.NA, index=work.index)).astype("string").str.strip().str.upper()
    signed = np.where(direction.eq("S"), np.abs(dmbtr),
                      np.where(direction.eq("H"), -np.abs(dmbtr), dmbtr))
    debit = np.where(np.isfinite(signed) & (signed > 0), signed, np.nan)
    credit = np.where(np.isfinite(signed) & (signed < 0), -signed, np.nan)
    debit_line = np.where(np.isfinite(signed), (signed > 0).astype(float), np.nan)
    credit_line = np.where(np.isfinite(signed), (signed < 0).astype(float), np.nan)

    tcode = work.get("TCODE", pd.Series(pd.NA, index=work.index)).astype("string").str.strip().str.upper()
    blart = work.get("BLART", pd.Series(pd.NA, index=work.index)).astype("string").str.strip().str.upper()
    account_type = work.get("KOART", pd.Series(pd.NA, index=work.index)).astype("string").str.strip().str.upper()
    user = work.get("USNAM", pd.Series(pd.NA, index=work.index))
    partner = work.get("ZZBUSPARTN", pd.Series(pd.NA, index=work.index))
    case_keys = ["_instance_id"]
    doc_keys = ACCOUNT_GROUP_COLUMNS

    def add(name: str, keys: list[str], series: pd.Series, operation: str) -> np.ndarray:
        out = _transform(work, keys, series.reset_index(drop=True), operation)
        result[name] = out
        return out

    # Transaction activity and concentration use the actual transaction code,
    # but return only contextual frequencies and distinct counts.
    add("case_distinct_tcode_count", case_keys, tcode, "nunique")
    add("case_tcode_row_count", case_keys, tcode, "count")
    add("document_distinct_tcode_count", doc_keys, tcode, "nunique")
    add("document_tcode_row_count", doc_keys, tcode, "count")

    for scope, keys in (("case", case_keys), ("document", doc_keys)):
        for name, amount in (("debit", debit), ("credit", credit)):
            add(f"{scope}_{name}_line_count", keys,
                pd.Series(debit_line if name == "debit" else credit_line), "sum")
            add(f"{scope}_{name}_amount", keys, pd.Series(amount), "sum")
        debit_total = result[f"{scope}_debit_amount"].to_numpy(dtype=float)
        credit_total = result[f"{scope}_credit_amount"].to_numpy(dtype=float)
        result[f"{scope}_debit_credit_ratio"] = _safe_divide(debit_total, credit_total)

    # KOART encodes the account role. Fixed standard SAP role codes provide
    # case/document role mix without exposing account or counterparty numbers.
    for scope, keys in (("case", case_keys), ("document", doc_keys)):
        for code, role in ROLE_CODES.items():
            role_rows = account_type.eq(code).fillna(False).astype(float).where(account_type.notna())
            add(f"{scope}_{role}_line_count", keys, role_rows, "sum")
            role_match = account_type.eq(code).fillna(False).to_numpy(dtype=bool)
            for side, direction_line in (("debit", debit_line), ("credit", credit_line)):
                known = np.isfinite(direction_line) & account_type.notna().to_numpy()
                role_side = np.where(known & role_match & (direction_line > 0), 1.0,
                                     np.where(known, 0.0, np.nan))
                add(f"{scope}_{role}_{side}_line_count", keys, pd.Series(role_side), "sum")

    for scope, group_keys in (("case", ["_instance_id", "TCODE"]),
                              ("document", [*doc_keys, "TCODE"])):
        for side, amount, direction_line in (("debit", debit, debit_line),
                                             ("credit", credit, credit_line)):
            add(f"{scope}_tcode_{side}_line_count", group_keys,
                pd.Series(direction_line), "sum")
            add(f"{scope}_tcode_{side}_amount", group_keys,
                pd.Series(amount), "sum")

    # Identity values remain private grouping keys. Counts are null when source
    # identity context is absent; they are never silently treated as zero.
    for name, keys, operation in (
        ("case_distinct_user_count", case_keys, "nunique"),
        ("document_distinct_user_count", doc_keys, "nunique"),
        ("case_user_row_count", case_keys, "count"),
        ("document_user_row_count", doc_keys, "count"),
        ("case_distinct_counterparty_count", case_keys, "nunique"),
        ("document_distinct_counterparty_count", doc_keys, "nunique"),
    ):
        source_name = "USNAM" if "user" in name else "ZZBUSPARTN"
        if source_name in work.columns:
            add(name, keys, user if source_name == "USNAM" else partner, operation)
        else:
            result[name] = np.nan
    result["instance_user_count"] = result["case_distinct_user_count"]
    if "ZZBUSPARTN" in work.columns:
        partner_present = partner.notna().astype(float)
        add("document_counterparty_coverage", doc_keys,
            pd.Series(partner_present), "mean")
    else:
        result["document_counterparty_coverage"] = np.nan
    # Fraction of identified lines carrying the most common partner in the
    # document. A document with no partner identity has unavailable consistency.
    valid_partner = partner.notna()
    if "ZZBUSPARTN" in work.columns and valid_partner.any():
        keys_all = ["_template_id", "_instance_id", *doc_keys]
        if set(keys_all).issubset(work.columns):
            valid_group = work[keys_all].notna().all(axis=1) & valid_partner
            partner_groups = work.loc[valid_group, keys_all + ["ZZBUSPARTN"]]
            counts = partner_groups.groupby(keys_all + ["ZZBUSPARTN"], dropna=True, sort=False).size()
            max_counts = counts.groupby(level=list(range(len(keys_all)))).max()
            group_index = pd.MultiIndex.from_frame(work[keys_all])
            aligned_max = max_counts.reindex(group_index).to_numpy(dtype=float, na_value=np.nan)
            identified_rows = np.flatnonzero(valid_group.to_numpy())
            identified_keys = pd.MultiIndex.from_frame(work.loc[valid_group, keys_all])
            line_count = work.loc[valid_group].groupby(keys_all, dropna=True, sort=False).size().reindex(identified_keys).to_numpy(dtype=float)
            consistency = np.full(n, np.nan, dtype=float)
            consistency[identified_rows] = aligned_max[identified_rows] / line_count
            result["document_counterparty_consistency"] = consistency
        else:
            result["document_counterparty_consistency"] = np.nan
    else:
        result["document_counterparty_consistency"] = np.nan

    # SAP's XZAHL is the explicit payment marker. BLART RE and KZ identify
    # standard vendor invoice and payment documents, respectively.
    xzahl = work.get("XZAHL", pd.Series(pd.NA, index=work.index)).astype("string").str.strip().str.upper()
    payment_mask = (xzahl.eq("X") | blart.eq("KZ")).fillna(False).to_numpy(dtype=bool)
    invoice_mask = blart.eq("RE").fillna(False).to_numpy(dtype=bool)
    payment_amount = np.where(payment_mask & np.isfinite(dmbtr), np.abs(dmbtr), np.nan)
    invoice_amount = np.where(invoice_mask & np.isfinite(dmbtr), np.abs(dmbtr), np.nan)
    for scope, keys in (("case", case_keys), ("document", doc_keys)):
        payment_total = add(f"{scope}_payment_amount", keys, pd.Series(payment_amount), "sum")
        invoice_total = add(f"{scope}_invoice_amount", keys, pd.Series(invoice_amount), "sum")
        result[f"{scope}_payment_invoice_ratio"] = _safe_divide(payment_total, invoice_total)

    # Reassert exact stable order, then retain duplicate/non-default input index.
    schema = feature_schema()
    expected = schema["categorical"] + schema["numeric"]
    result = result.loc[:, expected]
    if list(result.columns) != expected:
        raise AssertionError("Feature frame columns differ from the declared v2 schema")
    result.index = frame.index.copy()
    return result
