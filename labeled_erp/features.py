"""Whitelisted, label-free features for the independent SAP-IDES benchmark.

Account context aggregates assume retrospective, complete-case evaluation. They
must not be used as streaming features before the corresponding case is complete.
The SAP identifiers and usernames below are grouping keys only; they are never
returned as model inputs.
"""

from __future__ import annotations

import math
import re
from typing import Any

import numpy as np
import pandas as pd


ACCOUNT_CATEGORICAL = [
    "TCODE", "BLART", "KOART", "BSCHL", "SHKZG", "SAKNR", "KTOSL", "WAERS",
    "PSWSL", "XCPDD", "XOPVW", "XZAHL", "XAUTO", "XKRES", "XHRES", "MWSKZ", "VORGN",
]
ACCOUNT_AMOUNTS = ["DMBTR", "WRBTR", "PSWBT"]
ACCOUNT_NUMERIC = [
    *[feature for name in ACCOUNT_AMOUNTS for feature in
      (name, f"{name}_logabs", f"{name}_sign", f"{name}_missing", f"{name}_parse_error")],
    "instance_record_count", "instance_document_count", "instance_user_count",
    "document_line_count", "document_positive_balance", "document_negative_balance",
]

CHANGE_CATEGORICAL = [
    "OBJECTCLAS", "TCODE", "CHANGE_IND", "TABNAME", "FNAME", "CHNGIND", "TEXT_CASE",
    "UNIT_OLD", "UNIT_NEW", "CUKY_OLD", "CUKY_NEW",
]
CHANGE_VALUES = ["VALUE_OLD", "VALUE_NEW"]
# Only fields whose business semantics are clearly monetary are parsed. VALUE_*
# also stores arbitrary master-data IDs (bank, account, vendor, etc.).
CHANGE_AMOUNT_FIELDS = {"BRTWR", "EFFWR", "NETPR", "NETWR", "RLWRT"}
CHANGE_NUMERIC = [
    "value_changed", "old_empty", "new_empty", "old_length", "new_length",
    "old_numeric", "new_numeric", "old_numeric_missing", "new_numeric_missing",
    "old_numeric_parse_error", "new_numeric_parse_error", "old_logabs", "new_logabs",
    "numeric_delta", "delta_logabs", "numeric_ratio",
]

META_COLUMNS = [
    "_row_id", "_template_id", "_instance_id", "_label", "_process_label",
    "Prozess", "LABEL", "label", "Label", "IS_FRAUD", "is_fraud",
]
ACCOUNT_GROUP_COLUMNS = ["BUKRS", "BELNR", "GJAHR"]
ACCOUNT_USER_COLUMNS = ["USNAM"]
CHANGE_EXCLUDED_COLUMNS = [
    "USERNAME", "USER_NAME", "OBJECTID", "CHANGENR", "TABKEY", "UDATE", "UTIME",
]


def _table_name(table: str) -> str:
    normalized = str(table).strip().upper()
    aliases = {"ACCOUNT": "BKPF_BSEG", "ACCOUNTING": "BKPF_BSEG", "BKPF/BSEG": "BKPF_BSEG", "BKPF_BSEG": "BKPF_BSEG",
               "CHANGE": "CDHDR", "CHANGES": "CDHDR", "CDHDR": "CDHDR", "CDHDR-CDPOS": "CDHDR"}
    try:
        return aliases[normalized]
    except KeyError:
        raise ValueError(f"Unsupported labeled ERP table: {table!r}") from None


def feature_schema(table: str) -> dict[str, list[str]]:
    """Return the stable feature columns and explicit source-column exclusions."""
    name = _table_name(table)
    if name == "BKPF_BSEG":
        features = set(ACCOUNT_CATEGORICAL + ACCOUNT_AMOUNTS)
        excluded = sorted(set(META_COLUMNS + ACCOUNT_GROUP_COLUMNS + ACCOUNT_USER_COLUMNS) |
                          {"MANDT", "BUZEI", "BUDAT", "BLDAT", "CPUDT", "CPUTM", "XBLNR"})
        numeric = list(ACCOUNT_NUMERIC)
        categorical = list(ACCOUNT_CATEGORICAL)
    else:
        features = set(CHANGE_CATEGORICAL + CHANGE_NUMERIC)
        excluded = sorted(set(META_COLUMNS + CHANGE_VALUES + CHANGE_EXCLUDED_COLUMNS) |
                          {"OBJECTID", "CHANGENR", "TABKEY", "UDATE", "UTIME"})
        numeric = list(CHANGE_NUMERIC)
        categorical = list(CHANGE_CATEGORICAL)
    # Guard the schema itself from accidentally admitting a forbidden field.
    forbidden = set(META_COLUMNS + ACCOUNT_GROUP_COLUMNS + ACCOUNT_USER_COLUMNS +
                    CHANGE_VALUES + CHANGE_EXCLUDED_COLUMNS)
    if set(categorical + numeric) & forbidden:
        raise AssertionError("Feature schema includes a label, identifier, or raw change value")
    return {"categorical": categorical, "numeric": numeric, "excluded": excluded}


def _parse_amount(value: Any) -> tuple[float, bool, bool]:
    """Parse SAP decimal text conservatively; commas are decimal when unambiguous.

    Returns value, missing, parse_error. A malformed or non-finite amount is
    represented by NaN plus a parse-error flag instead of silently becoming zero.
    """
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
        if not fraction.isdigit() or not whole:
            return np.nan, False, True
        groups = whole.split(thousands)
        if any(not group.isdigit() for group in groups) or (len(groups) > 1 and any(len(g) != 3 for g in groups[1:])):
            return np.nan, False, True
        raw = "".join(groups) + "." + fraction
    elif "," in raw:
        groups = raw.split(",")
        if any(not group.isdigit() for group in groups):
            return np.nan, False, True
        if len(groups) > 1 and all(len(group) == 3 for group in groups[1:]):
            raw = "".join(groups)
        elif len(groups) == 2:
            raw = groups[0] + "." + groups[1]
        else:
            return np.nan, False, True
    elif "." in raw:
        groups = raw.split(".")
        if any(not group.isdigit() for group in groups):
            return np.nan, False, True
        if len(groups) > 1 and all(len(group) == 3 for group in groups[1:]):
            raw = "".join(groups)
        elif len(groups) > 2:
            return np.nan, False, True
        else:
            raw = ".".join(groups)

    try:
        number = float(sign + raw)
    except ValueError:
        return np.nan, False, True
    if negative_parentheses:
        number = -abs(number)
    return (number, False, False) if math.isfinite(number) else (np.nan, False, True)


def _numeric_series(values: pd.Series) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    parsed = [_parse_amount(value) for value in values.tolist()]
    return (np.asarray([item[0] for item in parsed], dtype=float),
            np.asarray([item[1] for item in parsed], dtype=float),
            np.asarray([item[2] for item in parsed], dtype=float))


def _category(values: pd.Series) -> pd.Series:
    return values.astype("string").fillna("__MISSING__").astype(object)


def _account_features(frame: pd.DataFrame) -> pd.DataFrame:
    required = ACCOUNT_CATEGORICAL + ACCOUNT_AMOUNTS
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"BKPF_BSEG is missing required core columns: {', '.join(missing)}")
    out = pd.DataFrame(index=frame.index)
    for column in ACCOUNT_CATEGORICAL:
        out[column] = _category(frame[column])

    amounts: dict[str, np.ndarray] = {}
    for column in ACCOUNT_AMOUNTS:
        parsed, missing_flag, error_flag = _numeric_series(frame[column])
        amounts[column] = parsed
        out[column] = parsed
        out[f"{column}_logabs"] = np.log1p(np.abs(parsed))
        out[f"{column}_sign"] = np.sign(parsed)
        out[f"{column}_missing"] = missing_flag
        out[f"{column}_parse_error"] = error_flag

    size = len(frame)
    contexts = {column: np.full(size, np.nan, dtype=float) for column in ACCOUNT_NUMERIC
                if column.startswith(("instance_", "document_"))}
    work = frame.reset_index(drop=True)
    if "_instance_id" in work.columns:
        valid = work["_instance_id"].notna()
        if valid.any():
            instance_keys = ["_instance_id"] + (["_template_id"] if "_template_id" in work.columns else [])
            keyed = work[instance_keys].astype("string")
            valid_keys = valid & (work["_template_id"].notna() if "_template_id" in work.columns else True)
            key_index = pd.MultiIndex.from_frame(keyed)
            counts = keyed.loc[valid_keys].groupby(instance_keys, sort=False, dropna=True).size()
            contexts["instance_record_count"] = counts.reindex(key_index).to_numpy(dtype=float, na_value=np.nan)
            if all(column in work.columns for column in ACCOUNT_GROUP_COLUMNS):
                document_valid = work[ACCOUNT_GROUP_COLUMNS].notna().all(axis=1) & valid_keys
                document_keys = work.loc[document_valid, instance_keys + ACCOUNT_GROUP_COLUMNS].astype("string").drop_duplicates()
                docs_per_instance = document_keys.groupby(instance_keys, sort=False).size()
                contexts["instance_document_count"] = docs_per_instance.reindex(key_index).to_numpy(dtype=float, na_value=np.nan)
            if "USNAM" in work.columns:
                user_mask = valid_keys & work["USNAM"].notna()
                user_rows = keyed.loc[user_mask, instance_keys].copy()
                user_rows["USNAM"] = work.loc[user_mask, "USNAM"].astype("string").to_numpy()
                users = user_rows.groupby(instance_keys, sort=False)["USNAM"].nunique()
                contexts["instance_user_count"] = users.reindex(key_index).to_numpy(dtype=float, na_value=np.nan)

    if all(column in work.columns for column in ACCOUNT_GROUP_COLUMNS):
        doc_valid = work[ACCOUNT_GROUP_COLUMNS].notna().all(axis=1)
        group_columns = list(ACCOUNT_GROUP_COLUMNS)
        # Include template and process instance in keys; neither is a feature.
        if "_instance_id" in work.columns:
            group_columns.append("_instance_id")
        if "_template_id" in work.columns:
            group_columns.append("_template_id")
        doc_valid &= work[group_columns[len(ACCOUNT_GROUP_COLUMNS):]].notna().all(axis=1) if len(group_columns) > len(ACCOUNT_GROUP_COLUMNS) else True
        doc_index = pd.MultiIndex.from_frame(work[group_columns].astype("string"))
        doc_positions = np.flatnonzero(doc_valid.to_numpy())
        keys_valid = doc_index[doc_positions]
        doc_counts = pd.Series(np.ones(len(doc_positions), dtype=float)).groupby(keys_valid, sort=False).sum()
        line_counts = np.full(size, np.nan, dtype=float)
        line_counts[doc_positions] = doc_counts.reindex(keys_valid).to_numpy(dtype=float)
        contexts["document_line_count"] = line_counts

        # SAP SHKZG supplies debit/credit direction; fall back to source DMBTR sign.
        local_amount = amounts["DMBTR"]
        direction = work.get("SHKZG", pd.Series(index=work.index, dtype=object)).astype("string").str.upper()
        signed = np.where(direction.eq("H"), -np.abs(local_amount),
                          np.where(direction.eq("S"), np.abs(local_amount), local_amount))
        positive = np.where(np.isfinite(signed) & (signed > 0), signed, 0.0)
        negative = np.where(np.isfinite(signed) & (signed < 0), -signed, 0.0)
        positive_by_doc = pd.Series(positive[doc_positions]).groupby(keys_valid, sort=False).sum()
        negative_by_doc = pd.Series(negative[doc_positions]).groupby(keys_valid, sort=False).sum()
        positive_context = np.full(size, np.nan, dtype=float)
        negative_context = np.full(size, np.nan, dtype=float)
        positive_context[doc_positions] = positive_by_doc.reindex(keys_valid).to_numpy(dtype=float)
        negative_context[doc_positions] = negative_by_doc.reindex(keys_valid).to_numpy(dtype=float)
        contexts["document_positive_balance"] = positive_context
        contexts["document_negative_balance"] = negative_context

    for column in contexts:
        out[column] = contexts[column]
    return out


def _change_features(frame: pd.DataFrame) -> pd.DataFrame:
    required = CHANGE_CATEGORICAL + CHANGE_VALUES
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"CDHDR is missing required core columns: {', '.join(missing)}")
    out = pd.DataFrame(index=frame.index)
    for column in CHANGE_CATEGORICAL:
        out[column] = _category(frame[column])

    old_text = frame["VALUE_OLD"].astype("string").fillna("").str.strip()
    new_text = frame["VALUE_NEW"].astype("string").fillna("").str.strip()
    out["value_changed"] = old_text.ne(new_text).to_numpy(dtype=float)
    out["old_empty"] = old_text.eq("").to_numpy(dtype=float)
    out["new_empty"] = new_text.eq("").to_numpy(dtype=float)
    out["old_length"] = old_text.str.len().to_numpy(dtype=float)
    out["new_length"] = new_text.str.len().to_numpy(dtype=float)

    amount_rows = frame["FNAME"].astype("string").str.upper().isin(CHANGE_AMOUNT_FIELDS).to_numpy()
    old = np.full(len(frame), np.nan, dtype=float)
    new = np.full(len(frame), np.nan, dtype=float)
    old_missing = np.ones(len(frame), dtype=float)
    new_missing = np.ones(len(frame), dtype=float)
    # An unapproved field is intentionally suppressed, not reported as a parse
    # failure. This prevents bank/account/master-data identifiers from becoming
    # numeric magnitude features even when they happen to contain only digits.
    old_error = np.zeros(len(frame), dtype=float)
    new_error = np.zeros(len(frame), dtype=float)
    if amount_rows.any():
        old_allowed, old_na, old_bad = _numeric_series(frame.loc[amount_rows, "VALUE_OLD"])
        new_allowed, new_na, new_bad = _numeric_series(frame.loc[amount_rows, "VALUE_NEW"])
        old[amount_rows], new[amount_rows] = old_allowed, new_allowed
        old_missing[amount_rows], new_missing[amount_rows] = old_na, new_na
        old_error[amount_rows], new_error[amount_rows] = old_bad, new_bad
    out["old_numeric"] = old
    out["new_numeric"] = new
    out["old_numeric_missing"] = old_missing
    out["new_numeric_missing"] = new_missing
    out["old_numeric_parse_error"] = old_error
    out["new_numeric_parse_error"] = new_error
    out["old_logabs"] = np.log1p(np.abs(old))
    out["new_logabs"] = np.log1p(np.abs(new))
    delta = new - old
    delta[~(np.isfinite(new) & np.isfinite(old))] = np.nan
    out["numeric_delta"] = delta
    out["delta_logabs"] = np.log1p(np.abs(delta))
    ratio = np.full(len(frame), np.nan, dtype=float)
    valid = np.isfinite(old) & np.isfinite(new) & (old != 0)
    ratio[valid] = new[valid] / old[valid]
    ratio[~np.isfinite(ratio)] = np.nan
    out["numeric_ratio"] = ratio
    return out


def feature_frame(frame: pd.DataFrame, table: str) -> pd.DataFrame:
    """Build label/ID-free model inputs while preserving source row order/index.

    `BKPF_BSEG` aliases `account`; `CDHDR` aliases `change`. Only whitelisted
    columns are read into the result. `_row_id` is intentionally not copied:
    callers should retain it in a separate aligned series for prediction joins.
    """
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("frame must be a pandas DataFrame")
    name = _table_name(table)
    result = _account_features(frame) if name == "BKPF_BSEG" else _change_features(frame)
    # Positional construction above keeps duplicate indices aligned and unchanged.
    result.index = frame.index.copy()
    schema = feature_schema(name)
    expected = schema["categorical"] + schema["numeric"]
    if list(result.columns) != expected:
        raise AssertionError("Feature frame columns differ from the declared feature schema")
    return result
