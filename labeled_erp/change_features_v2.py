"""Label-free change-document features for CDHDR/CDPOS rows.

SAP change values often contain identifiers and free text. This module only
derives numeric value information for a short monetary-field allowlist and
derives generic value transitions for a short semantic flag/status allowlist.
Source identifiers are used only to construct retrospective group context and
never appear in the feature frame.
"""

from __future__ import annotations

import math
import re
from typing import Any

import numpy as np
import pandas as pd


CATEGORICAL = ["OBJECTCLAS", "TCODE", "TABNAME", "FNAME", "CHNGIND"]
NUMERIC = [
    "is_insert", "is_update", "is_delete", "is_other_change",
    "field_family_bank_payee_address_payment", "field_family_price_order",
    "field_family_status_approval", "field_family_identifier",
    "old_empty_semantic", "new_empty_semantic", "value_changed_semantic",
    "status_transition_known", "status_transition_changed",
    "status_transition_to_active", "status_transition_to_inactive",
    "amount_old", "amount_new", "amount_delta", "amount_delta_logabs",
    "amount_increased", "amount_decreased", "amount_old_missing",
    "amount_new_missing", "amount_parse_error",
    "document_change_row_count", "document_distinct_field_count",
    "document_distinct_table_count", "document_distinct_user_count",
    "document_insert_count", "document_update_count", "document_delete_count",
    "document_bank_payee_address_payment_field_count", "document_price_order_field_count",
    "document_status_approval_field_count", "document_has_bank_payee_address_payment",
    "document_has_price_order", "document_has_status_approval",
]

# Fields whose values are monetary amounts or prices (rather than IDs that
# happen to be numeric). This list deliberately excludes quantity and key fields.
AMOUNT_FIELDS = frozenset({"BRTWR", "EFFWR", "NETPR", "NETWR", "RLWRT", "WRBTR", "DMBTR"})

# Generic old/new transitions are limited to explicit SAP booleans and workflow
# status fields. Keys and master-data values never receive these features.
STATUS_FIELDS = frozenset({
    "PROCSTAT", "FRGZU", "FRGKE", "EBPP_BVSTATUS", "XEZER", "XOPVW",
    "XZAHL", "XAUTO", "XKRES", "XHRES", "WAS_PLANND",
})
BOOLEAN_FIELDS = frozenset({"XEZER", "XOPVW", "XZAHL", "XAUTO", "XKRES", "XHRES", "WAS_PLANND"})

IDENTIFIER_FIELDS = frozenset({
    "KEY", "BANKL", "BANKN", "IBAN", "ACCOUNT_ID", "ACCOUNT_TYPE", "BVTYP",
    "LIFNR", "KUNNR", "PARTNER", "PARTNER1", "PARTNER2", "KUNN2", "LIFN2",
    "MATNR", "EBELN", "EBELP", "BELNR", "BUKRS", "GJAHR", "KONTO", "SAKNR",
    "ADRNR", "PERNR", "XBLNR", "CHECK_DIGIT", "MOVE_BKVID", "BKVID",
})

_DOC_KEYS = ["_template_id", "MANDANT", "OBJECTCLAS", "OBJECTID", "CHANGENR"]


def feature_schema() -> dict[str, list[str]]:
    """Return the stable feature schema and source columns used only as keys."""
    forbidden = {
        "_row_id", "_template_id", "_instance_id", "_label", "_process_label",
        "Prozess", "LABEL", "label", "Fraud", "Fraud (2. Label)",
        "OBJECTID", "CHANGENR", "TABKEY", "MANDANT", "USERNAME", "UDATE", "UTIME",
        "VALUE_OLD", "VALUE_NEW", "PLANCHNGNR", "ACT_CHNGNO", "WAS_PLANND",
    }
    if set(CATEGORICAL + NUMERIC) & forbidden:
        # WAS_PLANND is deliberately available only through its generic boolean
        # transition. Do not permit it to appear as a categorical input.
        raise AssertionError("Feature schema contains a label, identifier, or raw value")
    return {
        "categorical": list(CATEGORICAL),
        "numeric": list(NUMERIC),
        "excluded": sorted(forbidden | {"TABKEY", "USERNAME", "UDATE", "UTIME"}),
    }


def _category(series: pd.Series | None, size: int, index: pd.Index) -> pd.Series:
    if series is None:
        values = pd.Series(pd.NA, index=index, dtype="string")
    else:
        values = series.astype("string").str.strip().replace("", pd.NA)
    return values.fillna("__MISSING__").astype(object)


def _parse_amount(value: Any) -> tuple[float, bool, bool]:
    if value is None or value is pd.NA or value is pd.NaT:
        return np.nan, True, False
    try:
        if pd.isna(value):
            return np.nan, True, False
    except (TypeError, ValueError):
        pass
    if isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_)):
        number = float(value)
        return (number, False, False) if math.isfinite(number) else (np.nan, False, True)
    raw = str(value).strip().replace("\u00a0", "").replace("\u202f", "").replace("−", "-")
    if not raw:
        return np.nan, True, False
    negative_parentheses = raw.startswith("(") and raw.endswith(")")
    if negative_parentheses:
        raw = raw[1:-1]
    raw = re.sub(r"\s+", "", raw)
    if not re.fullmatch(r"[+-]?[0-9.,]+", raw):
        return np.nan, False, True
    sign = ""
    if raw[:1] in "+-":
        sign, raw = raw[0], raw[1:]
    if not raw or not re.fullmatch(r"[0-9.,]+", raw):
        return np.nan, False, True
    if "." in raw and "," in raw:
        decimal = "." if raw.rfind(".") > raw.rfind(",") else ","
        thousands = "," if decimal == "." else "."
        whole, fraction = raw.rsplit(decimal, 1)
        groups = whole.split(thousands)
        if not fraction.isdigit() or not whole or any(not x.isdigit() for x in groups):
            return np.nan, False, True
        if len(groups) > 1 and any(len(x) != 3 for x in groups[1:]):
            return np.nan, False, True
        raw = "".join(groups) + "." + fraction
    elif "," in raw:
        groups = raw.split(",")
        if any(not x.isdigit() for x in groups):
            return np.nan, False, True
        if len(groups) > 1 and all(len(x) == 3 for x in groups[1:]):
            raw = "".join(groups)
        elif len(groups) == 2:
            raw = groups[0] + "." + groups[1]
        else:
            return np.nan, False, True
    elif "." in raw:
        groups = raw.split(".")
        if any(not x.isdigit() for x in groups):
            return np.nan, False, True
        if len(groups) > 1 and all(len(x) == 3 for x in groups[1:]):
            raw = "".join(groups)
        elif len(groups) > 2:
            return np.nan, False, True
    try:
        number = float(sign + raw)
    except ValueError:
        return np.nan, False, True
    if negative_parentheses:
        number = -abs(number)
    return (number, False, False) if math.isfinite(number) else (np.nan, False, True)


def _clean_key(frame: pd.DataFrame, columns: list[str]) -> tuple[pd.DataFrame, np.ndarray]:
    values = pd.DataFrame(index=frame.index)
    valid = np.ones(len(frame), dtype=bool)
    for column in columns:
        if column not in frame:
            values[column] = pd.Series(pd.NA, index=frame.index, dtype="string")
            valid &= False
            continue
        text = frame[column].astype("string").str.strip().replace("", pd.NA)
        values[column] = text
        valid &= text.notna().to_numpy()
    return values, valid


def _group_context(
    frame: pd.DataFrame,
    keys: list[str],
    valid: np.ndarray,
    context_names: list[str],
    aggregations: dict[str, tuple[str, str]],
) -> dict[str, np.ndarray]:
    result = {name: np.full(len(frame), np.nan, dtype=float) for name in context_names}
    positions = np.flatnonzero(valid)
    if not len(positions):
        return result
    key_values, _ = _clean_key(frame, keys)
    local = frame.iloc[positions].copy().reset_index(drop=True)
    local_keys = key_values.iloc[positions].reset_index(drop=True)
    for column in local_keys:
        local[column] = local_keys[column]
    grouped = local.groupby(keys, sort=False, dropna=True)
    for name, (column, operation) in aggregations.items():
        if operation == "size":
            values = grouped.size()
        elif operation == "nunique":
            if column not in local:
                continue
            values = grouped[column].nunique(dropna=True)
        elif operation == "sum":
            values = grouped[column].sum()
        else:
            raise ValueError(f"Unsupported aggregate: {operation}")
        row_keys = pd.MultiIndex.from_frame(local_keys)
        reindexed = values.reindex(row_keys).to_numpy(dtype=float)
        result[name][positions] = reindexed
    return result


def feature_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Create row-aligned, label/identifier-free change features.

    Document context uses (template namespace, mandant, object class, object ID,
    change number). Keys are grouping-only and incomplete keys produce missing
    context. The namespace prevents reused SAP counters in separate source
    templates from being joined. Aggregates never span multiple change documents.
    """
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame")
    out = pd.DataFrame(index=frame.index)
    for column in CATEGORICAL:
        out[column] = _category(frame[column] if column in frame else None, len(frame), frame.index)

    fname = (frame["FNAME"].astype("string").str.strip().str.upper()
             if "FNAME" in frame else pd.Series("", index=frame.index, dtype="string"))
    tabname = (frame["TABNAME"].astype("string").str.strip().str.upper()
               if "TABNAME" in frame else pd.Series("", index=frame.index, dtype="string"))
    change = (frame["CHNGIND"].astype("string").str.strip().str.upper()
              if "CHNGIND" in frame else pd.Series("", index=frame.index, dtype="string"))
    out["is_insert"] = change.isin({"I", "J"}).to_numpy(dtype=float)
    out["is_update"] = change.eq("U").to_numpy(dtype=float)
    out["is_delete"] = change.isin({"D", "E"}).to_numpy(dtype=float)
    out["is_other_change"] = (~change.isin({"I", "J", "U", "D", "E"})).to_numpy(dtype=float)

    bank_fields = fname.str.contains(r"BANK|IBAN|PAY|ADDR|ADRC|PARTNER|ACCNAME|KOINH|BVTYP|REGION", regex=True, na=False)
    bank_tables = tabname.isin({"LFBK", "BUT0BK", "ADRC", "EKPA", "BSEC"})
    price_fields = fname.isin(AMOUNT_FIELDS) | fname.str.contains(r"PRICE|PREIS|NETWR|BRTWR|RLWRT", regex=True, na=False)
    price_tables = tabname.isin({"EKKO", "EKPO"})
    status_fields = fname.isin(STATUS_FIELDS)
    identifier_fields = fname.isin(IDENTIFIER_FIELDS)
    out["field_family_bank_payee_address_payment"] = (bank_fields | bank_tables).to_numpy(dtype=float)
    out["field_family_price_order"] = (price_fields | price_tables).to_numpy(dtype=float)
    out["field_family_status_approval"] = status_fields.to_numpy(dtype=float)
    out["field_family_identifier"] = identifier_fields.to_numpy(dtype=float)

    old_raw = frame["VALUE_OLD"] if "VALUE_OLD" in frame else pd.Series(pd.NA, index=frame.index)
    new_raw = frame["VALUE_NEW"] if "VALUE_NEW" in frame else pd.Series(pd.NA, index=frame.index)
    old_text = old_raw.astype("string").fillna("").str.strip()
    new_text = new_raw.astype("string").fillna("").str.strip()
    semantic = (status_fields | fname.isin(BOOLEAN_FIELDS)) & ~identifier_fields
    amount_allowed = fname.isin(AMOUNT_FIELDS) & ~identifier_fields
    out["old_empty_semantic"] = (old_text.eq("") & semantic).to_numpy(dtype=float)
    out["new_empty_semantic"] = (new_text.eq("") & semantic).to_numpy(dtype=float)
    out["value_changed_semantic"] = (old_text.ne(new_text) & semantic).to_numpy(dtype=float)

    status_old = old_text.str.casefold()
    status_new = new_text.str.casefold()
    true_values = {"x", "1", "true", "yes", "y"}
    false_values = {"", "0", "false", "no", "n"}
    old_bool_known = status_old.isin(true_values | false_values)
    new_bool_known = status_new.isin(true_values | false_values)
    bool_fields = fname.isin(BOOLEAN_FIELDS)
    boolean_transition_known = bool_fields & old_bool_known & new_bool_known
    status_transition_known = status_fields & old_text.ne("") & new_text.ne("")
    transition_known = semantic & (boolean_transition_known | status_transition_known)
    old_active = status_old.isin(true_values)
    new_active = status_new.isin(true_values)
    out["status_transition_known"] = transition_known.to_numpy(dtype=float)
    out["status_transition_changed"] = (transition_known & status_old.ne(status_new)).to_numpy(dtype=float)
    out["status_transition_to_active"] = (boolean_transition_known & ~old_active & new_active).to_numpy(dtype=float)
    out["status_transition_to_inactive"] = (boolean_transition_known & old_active & ~new_active).to_numpy(dtype=float)

    old_values = np.full(len(frame), np.nan, dtype=float)
    new_values = np.full(len(frame), np.nan, dtype=float)
    old_missing = np.ones(len(frame), dtype=float)
    new_missing = np.ones(len(frame), dtype=float)
    parse_error = np.zeros(len(frame), dtype=float)
    allowed = amount_allowed.to_numpy(dtype=bool)
    for position in np.flatnonzero(allowed):
        old_values[position], old_na, old_bad = _parse_amount(old_raw.iloc[position])
        new_values[position], new_na, new_bad = _parse_amount(new_raw.iloc[position])
        old_missing[position], new_missing[position] = old_na, new_na
        parse_error[position] = float(old_bad or new_bad)
    delta = new_values - old_values
    finite_pair = np.isfinite(old_values) & np.isfinite(new_values) & allowed
    delta[~finite_pair] = np.nan
    out["amount_old"] = old_values
    out["amount_new"] = new_values
    out["amount_delta"] = delta
    out["amount_delta_logabs"] = np.log1p(np.abs(delta))
    out["amount_increased"] = (finite_pair & (delta > 0)).astype(float)
    out["amount_decreased"] = (finite_pair & (delta < 0)).astype(float)
    out["amount_old_missing"] = np.where(allowed, old_missing, 1.0)
    out["amount_new_missing"] = np.where(allowed, new_missing, 1.0)
    out["amount_parse_error"] = parse_error

    # Group summaries are strictly structural: identifiers, usernames and raw
    # values never enter the returned columns.
    local = pd.DataFrame(index=frame.index)
    local["FNAME"] = fname
    local["TABNAME"] = tabname
    local["USERNAME"] = frame["USERNAME"].astype("string") if "USERNAME" in frame else pd.NA
    for name in ("is_insert", "is_update", "is_delete", "field_family_bank_payee_address_payment",
                 "field_family_price_order", "field_family_status_approval"):
        local[name] = out[name].to_numpy()
    doc_keys, doc_valid = _clean_key(frame, _DOC_KEYS)
    doc_data = frame.copy()
    for col in local:
        doc_data[col] = local[col].to_numpy()
    doc_data["_template_id"] = doc_keys["_template_id"]
    doc_data["MANDANT"] = doc_keys["MANDANT"]
    doc_data["OBJECTCLAS"] = doc_keys["OBJECTCLAS"]
    doc_data["OBJECTID"] = doc_keys["OBJECTID"]
    doc_data["CHANGENR"] = doc_keys["CHANGENR"]
    doc_aggs = {
        "document_change_row_count": ("", "size"),
        "document_distinct_field_count": ("FNAME", "nunique"),
        "document_distinct_table_count": ("TABNAME", "nunique"),
        "document_distinct_user_count": ("USERNAME", "nunique"),
        "document_insert_count": ("is_insert", "sum"),
        "document_update_count": ("is_update", "sum"),
        "document_delete_count": ("is_delete", "sum"),
        "document_bank_payee_address_payment_field_count": ("field_family_bank_payee_address_payment", "sum"),
        "document_price_order_field_count": ("field_family_price_order", "sum"),
        "document_status_approval_field_count": ("field_family_status_approval", "sum"),
    }
    doc_context = _group_context(doc_data, _DOC_KEYS, doc_valid, list(doc_aggs), doc_aggs)
    for name, values in doc_context.items():
        out[name] = values
    for family, source_name in (
        ("bank_payee_address_payment", "document_bank_payee_address_payment_field_count"),
        ("price_order", "document_price_order_field_count"),
        ("status_approval", "document_status_approval_field_count"),
    ):
        count = doc_context[source_name]
        out[f"document_has_{family}"] = np.where(np.isfinite(count), (count > 0).astype(float), np.nan)

    schema = feature_schema()
    expected = schema["categorical"] + schema["numeric"]
    missing = [column for column in expected if column not in out]
    if missing:
        raise AssertionError(f"Feature frame is missing schema columns: {missing}")
    result = out[expected].copy()
    result.index = frame.index.copy()
    if result.columns.duplicated().any():
        raise AssertionError("Feature schema contains duplicate columns")
    return result

