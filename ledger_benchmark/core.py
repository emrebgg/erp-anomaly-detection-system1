from __future__ import annotations

import hashlib
import itertools
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import (average_precision_score, f1_score, precision_score,
                             recall_score, roc_auc_score)
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

DATASET_ID = "10.5281/zenodo.22014653"
RECORD_ID = "22014653"
CSV_NAME = "journal_entries_4203.csv"
CSV_BYTES = 31_127_872
CSV_MD5 = "d7659d06a9bde1c4133ba7caeffe2a4c"
CSV_URL = f"https://zenodo.org/api/records/{RECORD_ID}/files/{CSV_NAME}/content"
LABEL_COL = "label"
MARKING_COL = "marking"
DOC_ID_COL = "posting_id"
EXCLUDED = ["posting_id", "ref_id", "gl_account_name", "text", "promptly",
            "weekend", "nwh", "label", "marking", "top_n", "high_cash"]
RANDOM_SEED = 20261009


def download_dataset(output: Path, *, allow_download: bool = True,
                    source_path: Path | None = None) -> dict[str, Any]:
    """Fetch the pinned Zenodo artifact and verify its published size/MD5."""
    metadata_response = requests.get(f"https://zenodo.org/api/records/{RECORD_ID}", timeout=30)
    metadata_response.raise_for_status()
    record = metadata_response.json()
    record_file = next((f for f in record.get("files", []) if f.get("key") == CSV_NAME), None)
    if not record_file or record_file.get("size") != CSV_BYTES or record_file.get("checksum") != f"md5:{CSV_MD5}":
        raise ValueError("Zenodo metadata no longer matches the pinned CSV size/checksum")
    if record.get("metadata", {}).get("doi") != DATASET_ID or record.get("metadata", {}).get("license", {}).get("id") != "cc-by-4.0":
        raise ValueError("Zenodo metadata no longer matches the pinned DOI/license")
    output.mkdir(parents=True, exist_ok=True)
    target = source_path.resolve() if source_path is not None else output / CSV_NAME
    if not target.exists() or target.stat().st_size != CSV_BYTES:
        if source_path is not None:
            raise ValueError(f"External dataset file does not match pinned size: {target}")
        if not allow_download:
            raise FileNotFoundError(f"Missing pinned dataset file: {target}")
        temp = target.with_suffix(target.suffix + ".download")
        digest = hashlib.md5()
        size = 0
        with requests.get(CSV_URL, stream=True, timeout=(15, 120)) as response:
            response.raise_for_status()
            with temp.open("wb") as handle:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        handle.write(chunk)
                        digest.update(chunk)
                        size += len(chunk)
        if size != CSV_BYTES or digest.hexdigest() != CSV_MD5:
            temp.unlink(missing_ok=True)
            raise ValueError(f"Zenodo file integrity mismatch: bytes={size}, md5={digest.hexdigest()}")
        temp.replace(target)
    digest = hashlib.md5(target.read_bytes()).hexdigest()
    if target.stat().st_size != CSV_BYTES or digest != CSV_MD5:
        raise ValueError(f"Cached dataset integrity mismatch: bytes={target.stat().st_size}, md5={digest}")
    return {"title": "DIB General Ledger Data", "record_id": RECORD_ID,
            "doi": DATASET_ID, "record_url": f"https://zenodo.org/records/{RECORD_ID}",
            "article_doi": "10.1016/j.dib.2026.113257", "record_version": "v2",
            "creators": [c.get("name") for c in record.get("metadata", {}).get("creators", [])],
            "access_right": record.get("metadata", {}).get("access_right"),
            "url": CSV_URL,
            "file": CSV_NAME, "bytes": CSV_BYTES, "md5": CSV_MD5,
            "license": "CC BY 4.0", "license_id": "cc-by-4.0",
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}


def load_dataset(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, sep=";", dtype={DOC_ID_COL: "string", "ref_id": "string"},
                        low_memory=False)
    required = {DOC_ID_COL, "document_date", "posting_date", "entered_date", "gl_account",
                "amount", "cd_flag", "user", "tax_rate", "ref_id", LABEL_COL, MARKING_COL}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")
    if frame[DOC_ID_COL].isna().any() or frame[LABEL_COL].isna().any():
        raise ValueError("Document IDs and labels must be present")
    return frame


def _pairs(accounts: list[str]) -> list[tuple[str, str]]:
    vals = sorted(set(accounts))
    return list(itertools.combinations(vals, 2))


@dataclass
class TrainReference:
    account_counts: dict[str, int]
    user_counts: dict[str, int]
    pair_counts: dict[str, int]
    account_levels: list[str]
    user_levels: list[str]
    tax_levels: list[str]
    numeric_policy: str = "legacy"


def _key(value: Any) -> str:
    return str(value).strip()


def canonical_lines(lines: pd.DataFrame) -> pd.DataFrame:
    """Give every entry one fixed line order before scoring.

    Float sums depend on the order of their terms, so a balanced entry can sum
    to 0 or to 1e-15 depending on how its lines arrive, and tree models can
    split on that noise. Entries keep their first-appearance order; inside an
    entry debits come first, then larger amounts. The source ledger already has
    this order except for its credit-first reversal entries. Fitting still uses
    the source order so published models stay reproducible; validation of the
    fields is left to the feature builders.
    """
    amount = pd.to_numeric(lines["amount"], errors="coerce").to_numpy(dtype=float)
    credit = lines["cd_flag"].astype(str).str.strip().str.upper().ne("D").to_numpy()
    order = np.lexsort((lines["user"].map(_key).to_numpy(dtype=str), lines["gl_account"].map(_key).to_numpy(dtype=str),
                        -amount, credit, pd.factorize(lines[DOC_ID_COL].astype(str))[0]))
    return lines.iloc[order]


LEGACY_NUMERIC_POLICY = "legacy"
CENTS_NUMERIC_POLICY = "cents_v1"


def prepare_cents_lines(lines: pd.DataFrame) -> pd.DataFrame:
    """Canonicalize a ledger and normalize currency to validated integer cents."""
    if "amount" not in lines:
        raise ValueError("Cents preprocessing requires an amount column")
    amount = pd.to_numeric(lines["amount"], errors="raise").to_numpy(dtype=np.float64)
    if not np.isfinite(amount).all():
        raise ValueError("Non-finite amount")
    with np.errstate(over='ignore', invalid='ignore'):
        scaled = amount * 100.0
    cents_float = np.rint(scaled)
    if not np.isfinite(scaled).all() or not np.isfinite(cents_float).all():
        raise ValueError("Amounts exceed the finite cents range")
    if np.any(np.abs(scaled - cents_float) > 1e-7):
        raise ValueError("cents_v1 requires amounts with at most cent precision")
    limit = np.iinfo(np.int64).max // max(1, len(amount))
    # int64.max itself rounds upward as float64; reject the boundary too so an
    # astype(int64) can never wrap at the representational edge.
    float_limit = float(limit)
    exact_float_limit = float(2**53 - 1)
    if (np.any(cents_float >= float_limit) or np.any(cents_float <= -float_limit)
            or np.any(np.abs(cents_float) > exact_float_limit)):
        raise ValueError("Amount totals exceed the safe int64 cents range")
    result = lines.copy()
    result["amount"] = cents_float.astype(np.int64) / 100.0
    return canonical_lines(result)


def _build_reference(train_lines: pd.DataFrame, numeric_policy: str = LEGACY_NUMERIC_POLICY) -> TrainReference:
    account_counts = train_lines["gl_account"].map(_key).value_counts().to_dict()
    user_counts = train_lines["user"].map(_key).value_counts().to_dict()
    pair_counts: dict[str, int] = {}
    train_account_sets = train_lines.groupby(DOC_ID_COL, sort=False)["gl_account"].unique()
    for accounts in train_account_sets:
        for a, b in _pairs([_key(v) for v in accounts]):
            p = f"{a}\x1f{b}"
            pair_counts[p] = pair_counts.get(p, 0) + 1
    return TrainReference(
        account_counts=account_counts,
        user_counts=user_counts,
        pair_counts=pair_counts,
        account_levels=sorted(account_counts),
        user_levels=sorted(user_counts),
        tax_levels=sorted(train_lines["tax_rate"].map(_key).unique()),
        numeric_policy=numeric_policy,
    )


def build_features(lines: pd.DataFrame, train_reference: TrainReference | None = None,
                   *, fit: bool = False, numeric_policy: str | None = None) -> tuple[pd.DataFrame, TrainReference]:
    """Make one label-free feature row per journal entry.

    IDs are only used for grouping and reference linking. The generator's marking,
    label, rule flags, names and free text are never read by this function.
    """
    if numeric_policy is None:
        numeric_policy = (getattr(train_reference, "numeric_policy", LEGACY_NUMERIC_POLICY)
                          if train_reference is not None else LEGACY_NUMERIC_POLICY)
    if numeric_policy not in {LEGACY_NUMERIC_POLICY, CENTS_NUMERIC_POLICY}:
        raise ValueError(f"Unknown numeric preprocessing policy: {numeric_policy}")

    required = [DOC_ID_COL, "document_date", "posting_date", "entered_date", "gl_account",
                "amount", "cd_flag", "user", "tax_rate", "ref_id"]
    missing = sorted(set(required) - set(lines.columns))
    if missing:
        raise ValueError(f"Missing required ledger fields: {', '.join(missing)}")
    if lines.empty:
        raise ValueError("No ledger posting lines were supplied")
    x = lines[required].copy()
    if x[DOC_ID_COL].isna().any() or x[DOC_ID_COL].astype(str).str.strip().eq("").any():
        raise ValueError("Every posting line requires a non-empty posting_id")
    sides = x["cd_flag"].astype(str).str.strip().str.upper()
    if not sides.isin(["D", "C"]).all():
        raise ValueError("cd_flag must be D (debit) or C (credit)")
    x["cd_flag"] = sides
    for col in ("document_date", "posting_date"):
        x[col] = pd.to_datetime(x[col], errors="raise")
    x["entered_date"] = pd.to_datetime(x["entered_date"], errors="raise")
    if x[["document_date", "posting_date", "entered_date"]].isna().any().any():
        raise ValueError("Document, posting and entered dates must all be present")
    x["amount"] = pd.to_numeric(x["amount"], errors="raise")
    x["tax_rate"] = pd.to_numeric(x["tax_rate"], errors="raise")
    if not np.isfinite(x[["amount", "tax_rate"]].to_numpy(dtype=float)).all():
        raise ValueError("Non-finite amount or tax rate")
    if numeric_policy == CENTS_NUMERIC_POLICY:
        x = prepare_cents_lines(x)
        # Conversion occurs only after amount finiteness, cent precision, and
        # integer-range validation in prepare_cents_lines.
        x["amount_cents"] = np.rint(x["amount"].to_numpy(dtype=np.float64) * 100.0).astype(np.int64)
    if fit:
        train_reference = _build_reference(x, numeric_policy)
    if train_reference is None:
        raise ValueError("Pass a training-only reference or set fit=True on training rows")
    reference_policy = getattr(train_reference, "numeric_policy", LEGACY_NUMERIC_POLICY)
    if reference_policy != numeric_policy:
        raise ValueError(f"Feature policy {numeric_policy!r} does not match fitted reference {reference_policy!r}")
    x["acct"] = x["gl_account"].map(_key)
    x["usr"] = x["user"].map(_key)
    x["tax"] = x["tax_rate"].map(_key)
    x["is_debit"] = x["cd_flag"].astype(str).str.upper().eq("D").astype("int8")
    x["is_credit"] = x["cd_flag"].astype(str).str.upper().eq("C").astype("int8")
    if numeric_policy == CENTS_NUMERIC_POLICY:
        x["debit_cents"] = x["amount_cents"] * x["is_debit"]
        x["credit_cents"] = x["amount_cents"] * x["is_credit"]
        x["signed_cents"] = x["amount_cents"] * (2 * x["is_debit"] - 1)
        x["abs_cents"] = x["amount_cents"].abs()
    x["debit_amount"] = x["amount"] * x["is_debit"]
    x["credit_amount"] = x["amount"] * x["is_credit"]
    x["signed_amount"] = np.where(x["is_debit"].eq(1), x["amount"], -x["amount"])
    x["abs_amount"] = x["amount"].abs()
    x["log_abs_amount"] = np.log1p(x["abs_amount"])
    x["ref_present"] = x["ref_id"].fillna("0").astype(str).str.strip().ne("0").astype("int8")

    grouped = x.groupby(DOC_ID_COL, sort=False)
    agg = grouped.agg(
        document_date=("document_date", "min"), posting_date=("posting_date", "min"),
        entered_date=("entered_date", "max"), line_count=("amount", "size"),
        amount_sum=("amount", "sum"), amount_mean=("amount", "mean"), amount_std=("amount", "std"),
        amount_min=("amount", "min"), amount_max=("amount", "max"), amount_abs_max=("abs_amount", "max"),
        log_amount_sum=("log_abs_amount", "sum"), debit_sum=("debit_amount", "sum"),
        credit_sum=("credit_amount", "sum"), debit_lines=("is_debit", "sum"),
        credit_lines=("is_credit", "sum"), signed_net=("signed_amount", "sum"),
        abs_gross=("abs_amount", "sum"), ref_present_lines=("ref_present", "sum"),
        unique_accounts=("acct", "nunique"),
        unique_users=("usr", "nunique"), unique_tax_rates=("tax", "nunique"),
    )
    agg["amount_std"] = agg["amount_std"].fillna(0.0)
    if numeric_policy == CENTS_NUMERIC_POLICY:
        # Monetary sums reduce integer cents before returning to currency units.
        cents = grouped["amount_cents"].sum()
        debit_cents = grouped["debit_cents"].sum()
        credit_cents = grouped["credit_cents"].sum()
        signed_cents = grouped["signed_cents"].sum()
        gross_cents = grouped["abs_cents"].sum()
        agg["amount_sum"] = cents.astype(np.float64) / 100.0
        agg["amount_mean"] = cents.astype(np.float64) / agg["line_count"] / 100.0
        agg["amount_std"] = grouped["amount_cents"].std().fillna(0.0) / 100.0
        agg["amount_min"] = grouped["amount_cents"].min() / 100.0
        agg["amount_max"] = grouped["amount_cents"].max() / 100.0
        agg["amount_abs_max"] = grouped["abs_cents"].max() / 100.0
        agg["debit_sum"] = debit_cents.astype(np.float64) / 100.0
        agg["credit_sum"] = credit_cents.astype(np.float64) / 100.0
        agg["signed_net"] = signed_cents.astype(np.float64) / 100.0
        agg["abs_gross"] = gross_cents.astype(np.float64) / 100.0
    agg["credit_debit_ratio"] = agg["credit_sum"] / agg["debit_sum"].clip(lower=1e-9)
    agg["balance_abs"] = agg["signed_net"].abs()
    agg["balance_ratio"] = agg["balance_abs"] / agg["abs_gross"].clip(lower=1e-9)
    doc_day = agg["document_date"].dt.normalize()
    posting_day = agg["posting_date"].dt.normalize()
    entered_day = agg["entered_date"].dt.normalize()
    agg["posting_document_lag_days"] = (posting_day - doc_day).dt.days.clip(-3650, 3650)
    agg["entered_posting_lag_days"] = (entered_day - posting_day).dt.days.clip(-3650, 3650)
    agg["entered_document_lag_days"] = (entered_day - doc_day).dt.days.clip(-3650, 3650)
    agg["entered_posting_lag_hours"] = ((agg["entered_date"] - posting_day).dt.total_seconds() / 3600).clip(-87600, 87600)
    agg["entered_document_lag_hours"] = ((agg["entered_date"] - doc_day).dt.total_seconds() / 3600).clip(-87600, 87600)
    agg["document_month"] = agg["posting_date"].dt.month
    agg["document_day"] = agg["posting_date"].dt.day
    agg["posting_weekday_sin"] = np.sin(2 * np.pi * agg["posting_date"].dt.dayofweek / 7)
    agg["posting_weekday_cos"] = np.cos(2 * np.pi * agg["posting_date"].dt.dayofweek / 7)
    agg["posting_is_weekend_from_date"] = agg["posting_date"].dt.dayofweek.ge(5).astype("int8")
    agg["entered_weekday_sin"] = np.sin(2 * np.pi * agg["entered_date"].dt.dayofweek / 7)
    agg["entered_weekday_cos"] = np.cos(2 * np.pi * agg["entered_date"].dt.dayofweek / 7)
    agg["entered_is_weekend_from_date"] = agg["entered_date"].dt.dayofweek.ge(5).astype("int8")
    agg["posting_month_sin"] = np.sin(2 * np.pi * (agg["posting_date"].dt.month - 1) / 12)
    agg["posting_month_cos"] = np.cos(2 * np.pi * (agg["posting_date"].dt.month - 1) / 12)
    agg["entry_hour_sin"] = np.sin(2 * np.pi * agg["entered_date"].dt.hour / 24)
    agg["entry_hour_cos"] = np.cos(2 * np.pi * agg["entered_date"].dt.hour / 24)

    # Fixed category columns come only from the training partition.
    for source, levels, prefix in (("acct", train_reference.account_levels, "acct_lines"),
                                   ("usr", train_reference.user_levels, "user_lines"),
                                   ("tax", train_reference.tax_levels, "tax_lines")):
        counts = pd.crosstab(x[DOC_ID_COL], x[source]).reindex(
            index=agg.index, columns=levels, fill_value=0)
        counts.columns = [f"{prefix}_{value}" for value in counts.columns]
        agg = agg.join(counts)

    # Train-only entity and pair frequencies; unknown and rare entities are explicit.
    acct_freq = x["acct"].map(train_reference.account_counts).fillna(0).to_numpy(float)
    user_freq = x["usr"].map(train_reference.user_counts).fillna(0).to_numpy(float)
    for label, freq, vals in (("account", acct_freq, x["acct"].to_numpy()),
                              ("user", user_freq, x["usr"].to_numpy())):
        x[f"{label}_train_freq_log"] = np.log1p(freq)
        x[f"{label}_unseen"] = (freq == 0).astype("int8")
        sf = x.groupby(DOC_ID_COL, sort=False)[f"{label}_train_freq_log"].agg(["min", "mean", "max", "sum"])
        sf.columns = [f"{label}_freq_{c}" for c in sf.columns]
        agg = agg.join(sf)
        unseen = x.groupby(DOC_ID_COL, sort=False)[f"{label}_unseen"].agg(["sum", "mean"])
        unseen.columns = [f"{label}_unseen_{c}" for c in unseen.columns]
        agg = agg.join(unseen)

    pair_rows = []
    account_sets = grouped["acct"].unique()
    for doc_id, accounts in account_sets.items():
        pairs = _pairs([_key(v) for v in accounts])
        freqs = [train_reference.pair_counts.get(f"{a}\x1f{b}", 0) for a, b in pairs]
        pair_rows.append((doc_id, len(pairs), sum(v == 0 for v in freqs),
                          float(np.mean(np.log1p(freqs))) if freqs else 0.0,
                          int(max(freqs, default=0))))
    pair_df = pd.DataFrame(pair_rows, columns=[DOC_ID_COL, "account_pair_count", "account_pair_unseen_count",
                                               "account_pair_train_freq_mean_log", "account_pair_train_freq_max"])
    pair_df = pair_df.set_index(DOC_ID_COL)
    pair_df["account_pair_unseen_fraction"] = pair_df["account_pair_unseen_count"] / pair_df["account_pair_count"].clip(lower=1)
    agg = agg.join(pair_df)

    # Reference values are identifiers, never inputs. Only a linkage-existence bit is retained.
    agg["ref_present_fraction"] = agg["ref_present_lines"] / agg["line_count"].clip(lower=1)
    agg = agg.drop(columns=["ref_present_lines", "entered_date",
                            "document_date", "posting_date"])
    agg.index = agg.index.astype(str)
    agg.index.name = "entry_id"
    agg = agg.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return agg, train_reference


def _metrics(y: np.ndarray, scores: np.ndarray, threshold: float) -> dict[str, float]:
    pred = scores >= threshold
    tp = int(np.sum((y == 1) & pred))
    fp = int(np.sum((y == 0) & pred))
    fn = int(np.sum((y == 1) & ~pred))
    return {"average_precision": float(average_precision_score(y, scores)),
            "roc_auc": float(roc_auc_score(y, scores)),
            "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred, zero_division=0)),
            "f1": float(f1_score(y, pred, zero_division=0)),
            "threshold": float(threshold), "flagged": int(pred.sum()),
            "meets_precision_recall_90": bool(precision_score(y, pred, zero_division=0) >= .90 and recall_score(y, pred, zero_division=0) >= .90),
            "true_positive": tp, "false_positive": fp, "false_negative": fn}


def _best_f1_threshold(y: np.ndarray, scores: np.ndarray) -> float:
    from sklearn.metrics import precision_recall_curve
    precision, recall, thresholds = precision_recall_curve(y, scores)
    if len(thresholds) == 0:
        return 0.5
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    feasible = np.flatnonzero((precision[:-1] >= .90) & (recall[:-1] >= .90))
    pool = feasible if len(feasible) else np.arange(len(thresholds))
    return float(thresholds[int(pool[np.nanargmax(f1[pool])])])


def _confidence(y: np.ndarray, pred: np.ndarray, seed: int = RANDOM_SEED, n: int = 400) -> dict[str, list[float]]:
    rng = np.random.default_rng(seed)
    values = {"precision": [], "recall": []}
    positive = np.flatnonzero(y == 1)
    negative = np.flatnonzero(y == 0)
    for _ in range(n):
        # Stratified entry-level bootstrap keeps the rare positive class represented.
        ids = np.concatenate([rng.choice(positive, len(positive), replace=True),
                              rng.choice(negative, len(negative), replace=True)])
        yy, pp = y[ids], pred[ids]
        values["precision"].append(precision_score(yy, pp, zero_division=0))
        values["recall"].append(recall_score(yy, pp, zero_division=0))
    return {k: [float(np.quantile(v, .025)), float(np.quantile(v, .975))] for k, v in values.items()}


def _split(entries: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    dates = pd.to_datetime(entries["availability_date"])
    train = dates.lt("2024-01-01").to_numpy()
    val = dates.between("2024-01-01", "2024-06-30 23:59:59").to_numpy()
    test = dates.ge("2024-07-01").to_numpy()
    if not (train.sum() and val.sum() and test.sum()) or (train | val | test).sum() != len(entries):
        raise ValueError("Unexpected dates; no silent fallback from the prespecified temporal split")
    if (set(entries.index[train]) & set(entries.index[val])) or (set(entries.index[train]) & set(entries.index[test])) or (set(entries.index[val]) & set(entries.index[test])):
        raise AssertionError("Journal IDs cross temporal partitions")
    meta = {"kind": "whole-journal availability-date chronological holdout",
            "availability_date": "maximum entered_date across all posting lines in the journal",
            "train": "availability before 2024-01-01",
            "validation": "availability 2024-01-01 through 2024-06-30 inclusive",
            "test": "availability on or after 2024-07-01",
            "postings_grouped_by": DOC_ID_COL}
    return train, val, test, meta


def _source_metadata_qa(train_lines: pd.DataFrame) -> dict[str, Any]:
    """Check date semantics against excluded source flags on training rows only."""
    entered = pd.to_datetime(train_lines["entered_date"], errors="raise")
    document = pd.to_datetime(train_lines["document_date"], errors="raise")
    lag = (entered.dt.normalize() - document.dt.normalize()).dt.days
    promptly_expected = np.where(lag <= 9, 1, np.where(lag <= 29, 2, 3))
    weekend_expected = entered.dt.dayofweek.ge(5).to_numpy()
    nwh_expected = (entered.dt.hour.lt(8) | entered.dt.hour.ge(18)).to_numpy()
    return {
        "rows": int(len(train_lines)),
        "scope": "training rows only; comparisons are data-quality checks and these source flags are excluded from every feature set",
        "promptly_bucketed_entry_minus_document_day_lag_match": float(np.mean(promptly_expected == train_lines["promptly"].to_numpy())),
        "weekend_flag_vs_entered_date_weekend_match": float(np.mean(weekend_expected == train_lines["weekend"].ne(0).to_numpy())),
        "nwh_flag_vs_entered_hour_08_to_18_match": float(np.mean(nwh_expected == train_lines["nwh"].to_numpy().astype(bool))),
    }


def run_benchmark(data_path: Path, output: Path) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=True)
    lines = load_dataset(data_path)
    for field in (LABEL_COL, MARKING_COL):
        if (lines.groupby(DOC_ID_COL, sort=False)[field].nunique(dropna=False) > 1).any():
            raise ValueError(f"{field} must be constant within a journal entry")
    # Metadata audit only: label counts never enter transform, fitting or threshold selection.
    entries = lines.drop_duplicates(DOC_ID_COL).set_index(DOC_ID_COL)
    entries["posting_date"] = pd.to_datetime(entries["posting_date"], errors="raise")
    availability = lines.assign(_entered=pd.to_datetime(lines["entered_date"], errors="raise")).groupby(
        DOC_ID_COL, sort=False)["_entered"].max()
    entries["availability_date"] = availability.reindex(entries.index)
    y = entries[LABEL_COL].to_numpy(dtype=int)
    if not np.isin(y, [0, 1]).all():
        raise ValueError("Expected binary generator label")
    markings = entries[MARKING_COL].to_numpy(dtype=int)
    train_mask, val_mask, test_mask, split_meta = _split(entries)
    if int(train_mask.sum() + val_mask.sum() + test_mask.sum()) != len(entries):
        raise AssertionError("Temporal partition sizes do not reconcile")
    if int(y[train_mask].sum() + y[val_mask].sum() + y[test_mask].sum()) != int(y.sum()):
        raise AssertionError("Positive labels do not reconcile across temporal partitions")
    train_ids = set(entries.index[train_mask].astype(str))
    val_ids = set(entries.index[val_mask].astype(str))
    test_ids = set(entries.index[test_mask].astype(str))
    train_lines = lines.loc[lines[DOC_ID_COL].astype(str).isin(train_ids)].copy()
    val_lines = lines.loc[lines[DOC_ID_COL].astype(str).isin(val_ids)].copy()
    test_lines = lines.loc[lines[DOC_ID_COL].astype(str).isin(test_ids)].copy()
    metadata_qa = _source_metadata_qa(train_lines)
    x_train, ref = build_features(train_lines, fit=True)
    x_val, _ = build_features(val_lines, ref)
    x_test, _ = build_features(test_lines, ref)
    x_train = x_train.reindex(entries.index[train_mask].astype(str))
    x_val = x_val.reindex(entries.index[val_mask].astype(str))
    x_test = x_test.reindex(entries.index[test_mask].astype(str))
    # M3 diagnosis is restricted to the training and validation partitions; no
    # later-period features or labels are consulted for this analysis.
    tv_mask = train_mask | val_mask
    tv_ids = entries.index[tv_mask].astype(str)
    tv_x = pd.concat([x_train, x_val]).reindex(tv_ids)
    tv_marks = markings[tv_mask]
    tv_y = y[tv_mask]
    m3 = tv_marks == 3
    normal = tv_y == 0
    m3_distributions = {}
    for col in ("posting_document_lag_days", "entered_posting_lag_days",
                "entered_document_lag_days", "entered_posting_lag_hours",
                "entered_document_lag_hours"):
        vals = tv_x[col]
        m3_distributions[col] = {
            "normal_median": float(vals[normal].median()),
            "normal_p90": float(vals[normal].quantile(.90)),
            "m3_median": float(vals[m3].median()) if m3.any() else None,
            "m3_min": float(vals[m3].min()) if m3.any() else None,
            "m3_max": float(vals[m3].max()) if m3.any() else None,
        }
    normal_hashes = set(pd.util.hash_pandas_object(tv_x.loc[normal].astype("float64"), index=False).tolist())
    m3_hashes = pd.util.hash_pandas_object(tv_x.loc[m3].astype("float64"), index=False)
    m3_diagnosis = {
        "scope": "training and 2024 H1 validation only; H2 test features and labels excluded",
        "normal_entries": int(normal.sum()), "m3_entries": int(m3.sum()),
        "m3_by_partition": {"train": int(np.sum((markings == 3) & train_mask)),
                            "validation": int(np.sum((markings == 3) & val_mask))},
        "lag_distributions_days_and_hours": m3_distributions,
        "m3_rows_with_exact_engineered_feature_vector_matching_normal": int(m3_hashes.isin(normal_hashes).sum()),
        "m3_distinct_engineered_vectors": int(m3_hashes.nunique()),
    }
    # Freeze all split/feature/selection decisions before first test scoring.
    frozen = {"dataset_doi": DATASET_ID, "dataset_md5": CSV_MD5, "random_seed": RANDOM_SEED,
              "split": split_meta, "feature_columns": list(x_train.columns),
              "excluded_fields": EXCLUDED,
              "target": LABEL_COL, "label_semantics": "generator-marked synthetic anomalies, not real-fraud truth",
              "source_metadata_qa_train_only": metadata_qa,
              "m3_diagnosis_train_validation_only": m3_diagnosis,
              "test_holdout_status": "development reuse: the same data file's later-period labels were inspected in an earlier prototype; this final run uses revised availability-date partitions and features, so it is not a pristine blind test",
              "holdout_previously_inspected": True,
              "selection": "on validation only, prefer candidates whose selected threshold has both P>=0.90 and R>=0.90; among feasible candidates maximize F1 then AP; if none feasible, maximize F1 then AP",
              "multiclass_target": "marking (0=normal; 1-8=synthetic anomaly type), target only and never an input feature",
              "candidates": {"lightgbm": {"n_estimators": 350, "num_leaves": 15, "learning_rate": 0.04},
                             "xgboost": {"n_estimators": 300, "max_depth": 4, "learning_rate": 0.05},
                             "extra_trees": {"n_estimators": 200, "min_samples_leaf": 2},
                             "lightgbm_marking_depth4": {"n_estimators": 350, "num_leaves": 15, "max_depth": 4, "class_weight": "balanced"},
                             "lightgbm_marking_depth6": {"n_estimators": 350, "num_leaves": 31, "max_depth": 6, "class_weight": "balanced"}},
              "test_labels_opened": False}
    (output / "frozen_choices.json").write_text(json.dumps(frozen, indent=2), encoding="utf-8")

    y_train, y_val = y[train_mask], y[val_mask]
    pos_weight = max(1.0, (len(y_train) - int(y_train.sum())) / max(1, int(y_train.sum())))
    candidates = {
        "lightgbm": LGBMClassifier(n_estimators=350, num_leaves=15, learning_rate=.04,
                                   max_depth=-1, class_weight="balanced", random_state=RANDOM_SEED,
                                   n_jobs=4, verbosity=-1),
        "xgboost": XGBClassifier(n_estimators=300, max_depth=4, learning_rate=.05,
                                 min_child_weight=3, subsample=.85, colsample_bytree=.9,
                                 reg_lambda=4, scale_pos_weight=pos_weight, objective="binary:logistic",
                                 eval_metric="aucpr", tree_method="hist", random_state=RANDOM_SEED,
                                 n_jobs=4),
        "extra_trees": ExtraTreesClassifier(n_estimators=200, min_samples_leaf=2, max_features=.8,
                                            class_weight="balanced_subsample", random_state=RANDOM_SEED,
                                            n_jobs=4),
        "lightgbm_marking_depth4": LGBMClassifier(n_estimators=350, num_leaves=15, max_depth=4,
                                                  learning_rate=.04, class_weight="balanced",
                                                  objective="multiclass", random_state=RANDOM_SEED,
                                                  n_jobs=4, verbosity=-1),
        "lightgbm_marking_depth6": LGBMClassifier(n_estimators=350, num_leaves=31, max_depth=6,
                                                  learning_rate=.04, class_weight="balanced",
                                                  objective="multiclass", random_state=RANDOM_SEED,
                                                  n_jobs=4, verbosity=-1),
    }
    validation: dict[str, Any] = {}
    fitted = {}
    normal_class_index: dict[str, int] = {}
    for name, model in candidates.items():
        print(f"Fitting {name} on {len(y_train):,} training entries…", flush=True)
        if name.startswith("lightgbm_marking_"):
            model.fit(x_train, markings[train_mask])
            normal_class_index[name] = list(model.classes_).index(0)
            scores = 1.0 - model.predict_proba(x_val)[:, normal_class_index[name]]
        else:
            model.fit(x_train, y_train)
            scores = model.predict_proba(x_val)[:, 1]
        threshold = _best_f1_threshold(y_val, scores)
        validation[name] = _metrics(y_val, scores, threshold)
        fitted[name] = model
        print(f"{name} validation F1={validation[name]['f1']:.3f} P={validation[name]['precision']:.3f} R={validation[name]['recall']:.3f}", flush=True)
    selected = max(validation, key=lambda n: (validation[n]["meets_precision_recall_90"],
                                              validation[n]["f1"], validation[n]["average_precision"], n))
    threshold = validation[selected]["threshold"]
    frozen["selected_model"] = selected
    frozen["selected_threshold"] = threshold
    frozen["anomaly_score_mode"] = "1-normal" if selected in normal_class_index else "positive"
    frozen["normal_classindex"] = normal_class_index.get(selected)
    frozen["selection_frozen_before_test"] = True
    frozen["validation_metrics"] = validation
    (output / "frozen_choices.json").write_text(json.dumps(frozen, indent=2), encoding="utf-8")

    # The test set is scored once, after model and threshold were selected on validation.
    y_test = y[test_mask]
    if selected in normal_class_index:
        test_scores = 1.0 - fitted[selected].predict_proba(x_test)[:, normal_class_index[selected]]
    else:
        test_scores = fitted[selected].predict_proba(x_test)[:, 1]
    test_metrics = _metrics(y_test, test_scores, threshold)
    test_metrics["meets_precision_recall_90"] = bool(test_metrics["precision"] >= .90 and test_metrics["recall"] >= .90)
    test_pred = test_scores >= threshold
    test_marks = markings[test_mask]
    per_type = []
    for marking in sorted(set(test_marks) - {0}):
        mask = test_marks == marking
        per_type.append({"marking": int(marking), "support": int(mask.sum()),
                         "detected": int(np.sum(test_pred & mask)),
                         "recall": float(np.sum(test_pred & mask) / max(1, mask.sum()))})
    confidence = _confidence(y_test, test_pred)
    frozen["test_labels_opened"] = True
    frozen["test_evaluation_completed"] = True
    (output / "frozen_choices.json").write_text(json.dumps(frozen, indent=2), encoding="utf-8")
    pred_df = x_test.copy()
    pred_df.insert(0, "entry_id", pred_df.index.astype(str))
    pred_df["label"] = y_test
    pred_df["marking"] = test_marks
    pred_df["score"] = test_scores
    pred_df["is_anomaly"] = test_pred
    pred_df["flag"] = test_pred
    pred_df["partition"] = "test"
    pred_df.to_parquet(output / "predictions.parquet", index=False)
    joblib.dump({"model": fitted[selected], "model_name": selected, "threshold": threshold,
                 "feature_columns": list(x_train.columns), "train_reference": ref,
                 "dataset_doi": DATASET_ID,
                 "anomaly_score_mode": "1-normal" if selected in normal_class_index else "positive",
                 "normal_classindex": normal_class_index.get(selected),
                 "positive_classindex": 1}, output / "models.joblib")

    def split_summary(mask: np.ndarray) -> dict[str, Any]:
        yy = y[mask]
        return {"entries": int(mask.sum()), "positives": int(yy.sum()),
                "positive_rate": float(yy.mean()),
                "availability_years": sorted(set(entries.loc[mask, "availability_date"].dt.year.tolist()))}
    report = {
        "dataset": {"name": "DIB General Ledger Data", "doi": DATASET_ID, "zenodo_record": RECORD_ID,
                    "license": "CC BY 4.0", "file": CSV_NAME, "bytes": CSV_BYTES,
                    "md5": CSV_MD5, "sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
                    "posting_lines": int(len(lines)), "journal_entries": int(len(entries)),
                    "positive_entries": int(y.sum()), "label_semantics": "synthetic generator anomaly markings; not confirmed real fraud"},
        "protocol": {"type": "temporal whole-entry holdout", "split": split_meta,
                     "train": split_summary(train_mask), "validation": split_summary(val_mask),
                     "test": split_summary(test_mask), "grouping": DOC_ID_COL,
                     "test_holdout_status": frozen["test_holdout_status"]},
        "validation_metrics": validation, "selected_model": selected,
        "m3_diagnosis_train_validation_only": m3_diagnosis,
        "thresholds": {selected: float(threshold)}, "metrics": {selected: test_metrics},
        "holdout_previously_inspected": True,
        "initial_result_history": "outputs/ledger2026/history/initial_timestamp_features.json preserves the earlier posting-date split and initial timestamp feature set; outputs/ledger2026/history/binary_model_refinement_base.json preserves the pre-multiclass binary benchmark. Both are development results, not pristine independent test estimates.",
        "per_type": per_type, "confidence_95": confidence,
        "source_metadata_qa_train_only": metadata_qa,
        "limitations": ["All rows and labels are synthetic and come from one fictional company.",
                        "The target is generator-marked audit anomalies, not real-world fraud.",
                        "Temporal holdout measures transfer within this generator and fictional ledger only.",
                        "The later-period holdout was inspected in an earlier prototype; final numbers are experimental and not a pristine blind-test estimate.",
                        "Rule metadata, IDs, free text, and account names are excluded from model features.",
                        "Date-derived lag, weekend, and off-hours features overlap with semantics used by the generator's anomaly markings."],
        "system2_used": False,
    }
    report["frozen_choices_sha256"] = hashlib.sha256((output / "frozen_choices.json").read_bytes()).hexdigest()
    (output / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_report(report, output / "report.md")
    return report


def write_report(report: dict[str, Any], path: Path) -> None:
    ds, protocol = report["dataset"], report["protocol"]
    m = report["metrics"][report["selected_model"]]
    lines = ["# DIB General Ledger benchmark", "",
             f"Dataset: [Zenodo {ds['doi']}](https://doi.org/{ds['doi']}); license {ds['license']}; "
             f"{ds['journal_entries']:,} journal entries, {ds['posting_lines']:,} posting lines.", "",
             "This is a fully synthetic ledger. Labels identify generator-marked anomalies, not confirmed real-world fraud.", "",
             f"Selected on validation only: **{report['selected_model']}**, threshold `{report['thresholds'][report['selected_model']]:.6g}`.",
             f"Holdout status: {protocol['test_holdout_status']}",
             "Earlier prototype metrics are preserved at `outputs/ledger2026/history/initial_timestamp_features.json`; the pre-multiclass binary comparison is at `outputs/ledger2026/history/binary_model_refinement_base.json`.",
             f"Test split: {protocol['test']['entries']:,} whole journal entries, {protocol['test']['positives']:,} positives.", "",
             "## Test metrics", "",
             f"Precision {m['precision']:.3f}; recall {m['recall']:.3f}; F1 {m['f1']:.3f}; "
             f"average precision {m['average_precision']:.3f}; ROC-AUC {m['roc_auc']:.3f}; flags {m['flagged']:,}.", "",
             f"The 90% precision and 90% recall target was {'met' if m['meets_precision_recall_90'] else 'not met'} on this holdout.", "",
             "## Validation model selection", "", "| Model | AP | Precision | Recall | F1 | Selected |", "|---|---:|---:|---:|---:|:---:|"]
    lines.extend(f"| {name} | {metrics['average_precision']:.3f} | {metrics['precision']:.3f} | {metrics['recall']:.3f} | {metrics['f1']:.3f} | {'yes' if name == report['selected_model'] else ''} |"
                 for name, metrics in report["validation_metrics"].items())
    lines.extend([
             "Entry-level stratified bootstrap 95% intervals:", "",
             f"Precision {report['confidence_95']['precision'][0]:.3f}–{report['confidence_95']['precision'][1]:.3f}; "
             f"recall {report['confidence_95']['recall'][0]:.3f}–{report['confidence_95']['recall'][1]:.3f}.", "",
             "## Training-only source-field QA", "",
             "Excluded publisher flags were compared with date semantics on training rows only; they are never model features.",
             f"`promptly` bucket mapping matched entry-minus-document date lag in {report['source_metadata_qa_train_only']['promptly_bucketed_entry_minus_document_day_lag_match']:.1%} of training lines; weekend flag matched entered-date weekends in {report['source_metadata_qa_train_only']['weekend_flag_vs_entered_date_weekend_match']:.1%}; `nwh` matched entered hours outside 08:00–18:00 in {report['source_metadata_qa_train_only']['nwh_flag_vs_entered_hour_08_to_18_match']:.1%}.", "",
             "## M3 diagnosis using training and validation only", "",
             f"Among {report['m3_diagnosis_train_validation_only']['normal_entries']:,} normal entries and {report['m3_diagnosis_train_validation_only']['m3_entries']:,} M3 entries, {report['m3_diagnosis_train_validation_only']['m3_by_partition']['train']} M3 were in training and {report['m3_diagnosis_train_validation_only']['m3_by_partition']['validation']} in validation. Exact engineered-vector matches between M3 and normal were {report['m3_diagnosis_train_validation_only']['m3_rows_with_exact_engineered_feature_vector_matching_normal']} of {report['m3_diagnosis_train_validation_only']['m3_entries']} M3 entries. Lag summaries: `{json.dumps(report['m3_diagnosis_train_validation_only']['lag_distributions_days_and_hours'], sort_keys=True)}`.",
             "This is a diagnosis on the same development partitions used for candidate selection; it is not an independent test estimate.", "",
             "## Per-marking test recall", "", "| Marking | Support | Detected | Recall |", "|---:|---:|---:|---:|"]
    )
    lines.extend(f"| M{r['marking']} | {r['support']} | {r['detected']} | {r['recall']:.3f} |" for r in report["per_type"])
    lines.extend(["", "## Scope and limitations", ""])
    lines.extend(f"- {item}" for item in report["limitations"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def score_batch(lines: pd.DataFrame, bundle: dict[str, Any]) -> pd.DataFrame:
    """Score uploaded ledger lines with the frozen model and training-only encodings."""
    features, _ = build_features(lines, bundle["train_reference"])
    features = features.reindex(columns=bundle["feature_columns"], fill_value=0.0)
    probabilities = bundle["model"].predict_proba(features)
    if bundle.get("anomaly_score_mode", "positive") == "1-normal":
        scores = 1.0 - probabilities[:, int(bundle["normal_classindex"])]
    else:
        scores = probabilities[:, int(bundle.get("positive_classindex", 1))]
    result = features.copy()
    result.insert(0, "entry_id", result.index.astype(str))
    result["score"] = scores
    result["is_anomaly"] = scores >= float(bundle["threshold"])
    result["flag"] = result["is_anomaly"]
    return result


def load_bundle(path: Path) -> dict[str, Any]:
    bundle = joblib.load(path)
    if bundle.get("dataset_doi") != DATASET_ID:
        raise ValueError("Model bundle is not from the pinned DIB benchmark")
    return bundle
