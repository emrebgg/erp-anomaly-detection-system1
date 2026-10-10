"""Causal document-context features for journal-entry anomaly experiments.

This module intentionally stays separate from :mod:`ledger_benchmark.core` so
that context features can be evaluated without changing the frozen benchmark.
The source row fields ``label``, ``marking``, publisher rule flags, IDs as model
inputs, account names and free text are never emitted. ``text`` is retained in
normalized form only for pairwise comparison with an as-of-resolved referenced
entry; no text token or raw description is returned.
"""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

DOC_ID_COL = "posting_id"
_REQUIRED = {DOC_ID_COL, "entered_date", "document_date", "posting_date",
             "gl_account", "amount", "cd_flag", "user", "ref_id"}
CONTEXT_FEATURE_COLUMNS = [
    "context_account_amount_log_delta_mean",
    "context_account_amount_log_delta_max",
    "context_amount_over_account_train_q90_fraction",
    "context_account_unknown_fraction",
    "context_ref_declared_count", "context_ref_resolved_count",
    "context_ref_unknown_count", "context_ref_unknown_fraction",
    "context_ref_ambiguous_count", "context_ref_target_age_days_mean",
    "context_ref_target_age_days_max", "context_ref_amount_log_ratio_mean",
    "context_ref_amount_log_ratio_max_abs", "context_ref_amount_changed_fraction",
    "context_ref_account_jaccard_mean", "context_ref_account_compared_count",
    "context_ref_user_jaccard_mean", "context_ref_user_compared_count",
    "context_ref_text_jaccard_mean", "context_ref_text_equal_fraction",
    "context_ref_text_compared_count",
]


@dataclass(frozen=True)
class _EntrySnapshot:
    entry_id: str
    availability_ns: int
    document_date_ns: int
    posting_date_ns: int
    gross_amount: float
    signed_net: float
    line_count: int
    accounts: frozenset[str]
    users: frozenset[str]
    texts: frozenset[str]
    refs: tuple[str, ...]


@dataclass(frozen=True)
class ContextReference:
    """Training-only amount norms and a historical document lookup.

    ``train_documents`` contains only aggregates from the rows passed to
    :func:`fit_context`; it contains no labels, markings, or publisher flags.
    """

    account_amount_median: dict[str, float]
    account_amount_q90: dict[str, float]
    account_line_counts: dict[str, int]
    global_amount_median: float
    train_documents: dict[str, tuple[_EntrySnapshot, ...]]


def _scalar_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def _id(value: Any) -> str:
    value = _scalar_text(value)
    # CSV readers can stringify numeric IDs as ``123.0``; retain arbitrary
    # business identifiers such as ``invoice.0`` exactly as supplied.
    match = re.fullmatch(r"([+-]?\d+)\.0+", value)
    return match.group(1) if match else value


def _category(value: Any) -> str:
    return _scalar_text(value)


def _ref(value: Any) -> str:
    value = _id(value)
    return "" if value in {"", "0", "nan", "None", "<NA>"} else value


def _normalized_description(value: Any) -> str:
    value = _scalar_text(value)
    if not value:
        return ""
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"\w+", value, flags=re.UNICODE))


def _validate(lines: pd.DataFrame) -> pd.DataFrame:
    missing = sorted(_REQUIRED - set(lines.columns))
    if missing:
        raise ValueError(f"Context feature input is missing required columns: {missing}")
    x = lines.copy()
    x["_entry_id"] = x[DOC_ID_COL].map(_id)
    if x["_entry_id"].eq("").any():
        raise ValueError("Every context feature row requires a nonempty posting_id")
    x["_ref_id"] = x["ref_id"].map(_ref)
    x["_account"] = x["gl_account"].map(_category)
    x["_user"] = x["user"].map(_category)
    for column in ("entered_date", "document_date", "posting_date"):
        x[f"_{column}"] = pd.to_datetime(x[column], errors="raise")
        if x[f"_{column}"].isna().any():
            raise ValueError(f"Context feature input contains missing {column}")
    amount = pd.to_numeric(x["amount"], errors="raise").to_numpy(dtype=float)
    if not np.isfinite(amount).all():
        raise ValueError("Context feature input contains a non-finite amount")
    # The source amounts are currency values with at most cent precision.
    x["_amount"] = np.round(amount, 2)
    x["_abs_amount"] = np.abs(x["_amount"])
    side = x["cd_flag"].astype(str).str.upper()
    x["_signed_amount"] = np.where(side.eq("D"), x["_amount"], -x["_amount"])
    x["_gross_cents"] = np.rint(x["_abs_amount"] * 100).astype("int64")
    x["_signed_cents"] = np.rint(x["_signed_amount"] * 100).astype("int64")
    if "text" in x.columns:
        x["_description"] = x["text"].map(_normalized_description)
    else:
        x["_description"] = ""
    # A stable order makes floating aggregation independent of source-row order.
    return x.sort_values(
        ["_entry_id", "_account", "_user", "_ref_id", "_amount",
         "_entered_date", "_document_date", "_posting_date", "_description"],
        kind="mergesort",
    )


def _entry_snapshots(lines: pd.DataFrame, *, validated: bool = False) -> dict[str, _EntrySnapshot]:
    x = lines if validated else _validate(lines)
    grouped = x.groupby("_entry_id", sort=True, observed=True)
    basic = grouped.agg(
        availability=("_entered_date", "max"),
        document_date=("_document_date", "min"),
        posting_date=("_posting_date", "min"),
        gross_cents=("_gross_cents", "sum"),
        signed_cents=("_signed_cents", "sum"),
        line_count=("_amount", "size"),
    )
    accounts = grouped["_account"].agg(lambda values: frozenset(v for v in values if v))
    users = grouped["_user"].agg(lambda values: frozenset(v for v in values if v))
    texts = grouped["_description"].agg(lambda values: frozenset(v for v in values if v))
    refs = grouped["_ref_id"].agg(lambda values: tuple(sorted(set(v for v in values if v))))
    result: dict[str, _EntrySnapshot] = {}
    for key, row in basic.iterrows():
        result[str(key)] = _EntrySnapshot(
            entry_id=str(key),
            availability_ns=int(row["availability"].value),
            document_date_ns=int(row["document_date"].value),
            posting_date_ns=int(row["posting_date"].value),
            gross_amount=float(row["gross_cents"]) / 100.0,
            signed_net=float(row["signed_cents"]) / 100.0,
            line_count=int(row["line_count"]),
            accounts=accounts.loc[key], users=users.loc[key],
            texts=texts.loc[key], refs=refs.loc[key],
        )
    return result


def fit_context(train_lines: pd.DataFrame) -> ContextReference:
    """Fit account amount norms and historical document aggregates on TRAIN rows.

    This function selects only raw business fields. It does not inspect labels,
    markings, rule flags, or account names. Normalized descriptions are kept
    only so a source entry can later be compared with its referenced entry.
    """
    x = _validate(train_lines)
    medians: dict[str, float] = {}
    q90s: dict[str, float] = {}
    counts: dict[str, int] = {}
    nonempty = x["_account"].ne("")
    for account, values in x.loc[nonempty].groupby("_account", sort=True)["_abs_amount"]:
        medians[str(account)] = float(values.median())
        q90s[str(account)] = float(values.quantile(.90))
        counts[str(account)] = int(values.size)
    global_median = float(x["_abs_amount"].median()) if len(x) else 0.0
    return ContextReference(
        account_amount_median=medians,
        account_amount_q90=q90s,
        account_line_counts=counts,
        global_amount_median=global_median,
        train_documents={key: (snapshot,) for key, snapshot in _entry_snapshots(x, validated=True).items()},
    )


def with_history(reference: ContextReference, historical_lines: pd.DataFrame) -> ContextReference:
    """Return a copy with additional historical document snapshots.

    The fitted account amount norms are copied unchanged; adding history never
    recalculates or expands the training-only norms. Duplicate identities keep
    distinct availability versions so callers can resolve them as-of a declared
    audit cutoff without allowing a later version to replace an earlier one.
    """
    additions = _entry_snapshots(historical_lines)
    merged: dict[str, list[_EntrySnapshot]] = {
        key: list(value if isinstance(value, tuple) else (value,))
        for key, value in reference.train_documents.items()
    }
    for entry_id, snapshot in additions.items():
        versions = merged.setdefault(entry_id, [])
        if not any(_same_target(snapshot, known) for known in versions):
            versions.append(snapshot)
    frozen_versions: dict[str, tuple[_EntrySnapshot, ...]] = {}
    for entry_id, versions in merged.items():
        versions.sort(key=lambda item: (
            item.availability_ns, item.gross_amount, item.signed_net,
            item.line_count, tuple(sorted(item.accounts)), tuple(sorted(item.users)),
            tuple(sorted(item.texts)),
        ))
        frozen_versions[entry_id] = tuple(versions)
    return ContextReference(
        account_amount_median=dict(reference.account_amount_median),
        account_amount_q90=dict(reference.account_amount_q90),
        account_line_counts=dict(reference.account_line_counts),
        global_amount_median=reference.global_amount_median,
        train_documents=frozen_versions,
    )


def _jaccard(left: frozenset[str], right: frozenset[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _same_target(left: _EntrySnapshot, right: _EntrySnapshot) -> bool:
    """Compare only target fields consumed by context features."""
    return (left.entry_id == right.entry_id
            and left.availability_ns == right.availability_ns
            and left.document_date_ns == right.document_date_ns
            and left.posting_date_ns == right.posting_date_ns
            and left.gross_amount == right.gross_amount
            and left.signed_net == right.signed_net
            and left.line_count == right.line_count
            and left.accounts == right.accounts
            and left.users == right.users
            and left.texts == right.texts)


def _mean(values: list[float]) -> float:
    return float(np.mean(values)) if values else 0.0


def _max(values: list[float]) -> float:
    return float(max(values)) if values else 0.0


def build_context_features(lines: pd.DataFrame, reference: ContextReference,
                           as_of: pd.Timestamp | str | None = None) -> pd.DataFrame:
    """Build one numeric, label-free context row per entry in ``lines``.

    Candidate references are the union of the supplied complete batch snapshot
    and the fitted training snapshot. With ``as_of=None``, targets are resolved
    causally at each source entry's maximum ``entered_date``. With an explicit
    fixed audit cutoff, this is a retrospective completed-snapshot audit: each
    source must be available by the cutoff, and a target is usable when its
    maximum ``entered_date`` is no later than the cutoff (even if it follows
    the source entry). Equal availability is allowed. Missing, unknown, self,
    ambiguous, and unavailable-as-of references increment the same explicit
    unresolved count; no later-target-existence signal is emitted.
    """
    x = _validate(lines)
    docs = _entry_snapshots(x, validated=True)
    cutoff_ns: int | None = None
    if as_of is not None:
        cutoff = pd.Timestamp(as_of)
        if pd.isna(cutoff) or cutoff.tz is not None:
            raise ValueError("as_of must be a valid timezone-naive timestamp")
        cutoff_ns = int(cutoff.value)
        beyond = [entry_id for entry_id, doc in docs.items()
                  if doc.availability_ns > cutoff_ns]
        if beyond:
            raise ValueError("Source entries extend beyond the declared as_of audit cutoff")
    # Keep identity versions separately. At lookup time we choose the latest
    # available snapshot as-of the source; a later duplicate cannot replace an
    # already eligible historical snapshot for an earlier source.
    candidates: dict[str, list[_EntrySnapshot]] = {}
    for versions in reference.train_documents.values():
        snapshots = versions if isinstance(versions, tuple) else (versions,)
        for snapshot in snapshots:
            candidates.setdefault(snapshot.entry_id, []).append(snapshot)
    for snapshot in docs.values():
        candidates.setdefault(snapshot.entry_id, []).append(snapshot)

    # Training-only account amount deviation features.
    account = x["_account"]
    med = account.map(reference.account_amount_median).fillna(reference.global_amount_median).to_numpy(float)
    q90 = account.map(reference.account_amount_q90).fillna(np.inf).to_numpy(float)
    count = account.map(reference.account_line_counts).fillna(0).to_numpy(float)
    abs_amount = x["_abs_amount"].to_numpy(float)
    x["_amount_log_delta"] = np.log1p(abs_amount) - np.log1p(med)
    x["_amount_vs_train_q90"] = (abs_amount > q90).astype("int8")
    x["_account_unknown"] = (count == 0).astype("int8")
    grouped = x.groupby("_entry_id", sort=True, observed=True)
    account_agg = grouped.agg(
        context_account_amount_log_delta_mean=("_amount_log_delta", "mean"),
        context_account_amount_log_delta_max=("_amount_log_delta", "max"),
        context_amount_over_account_train_q90_fraction=("_amount_vs_train_q90", "mean"),
        context_account_unknown_fraction=("_account_unknown", "mean"),
    )

    rows: list[dict[str, float | str]] = []
    for entry_id, source in docs.items():
        declared = source.refs
        if not declared:
            continue
        resolved: list[_EntrySnapshot] = []
        ambiguous = 0
        for target_id in declared:
            versions = candidates.get(target_id, [])
            target_cutoff_ns = cutoff_ns if cutoff_ns is not None else source.availability_ns
            eligible = [target for target in versions
                        if target.availability_ns <= target_cutoff_ns]
            if target_id == entry_id or not eligible:
                continue
            latest_ns = max(target.availability_ns for target in eligible)
            latest = [target for target in eligible if target.availability_ns == latest_ns]
            unique_latest: list[_EntrySnapshot] = []
            for target in latest:
                if not any(_same_target(target, known) for known in unique_latest):
                    unique_latest.append(target)
            if len(unique_latest) != 1:
                ambiguous += 1
                continue
            resolved.append(unique_latest[0])

        unresolved = len(declared) - len(resolved)
        ages: list[float] = []
        amount_log_ratios: list[float] = []
        amount_changed: list[float] = []
        account_similarity: list[float] = []
        user_similarity: list[float] = []
        text_similarity: list[float] = []
        text_equal: list[float] = []
        for target in resolved:
            ages.append((source.availability_ns - target.availability_ns) / 86_400_000_000_000)
            amount_log_ratios.append(math.log1p(source.gross_amount) - math.log1p(target.gross_amount))
            amount_changed.append(float(not math.isclose(source.gross_amount, target.gross_amount,
                                                          rel_tol=0.0, abs_tol=0.01)))
            if source.accounts and target.accounts:
                account_similarity.append(_jaccard(source.accounts, target.accounts))
            if source.users and target.users:
                user_similarity.append(_jaccard(source.users, target.users))
            if source.texts and target.texts:
                text_similarity.append(_jaccard(source.texts, target.texts))
                text_equal.append(float(source.texts == target.texts))

        resolved_n = len(resolved)
        row: dict[str, float | str] = {
            "entry_id": entry_id,
            "context_ref_declared_count": float(len(declared)),
            "context_ref_resolved_count": float(resolved_n),
            "context_ref_unknown_count": float(unresolved),
            "context_ref_unknown_fraction": float(unresolved / len(declared)) if declared else 0.0,
            "context_ref_ambiguous_count": float(ambiguous),
            "context_ref_target_age_days_mean": _mean(ages),
            "context_ref_target_age_days_max": _max(ages),
            "context_ref_amount_log_ratio_mean": _mean(amount_log_ratios),
            "context_ref_amount_log_ratio_max_abs": _max([abs(v) for v in amount_log_ratios]),
            "context_ref_amount_changed_fraction": _mean(amount_changed),
            "context_ref_account_jaccard_mean": _mean(account_similarity),
            "context_ref_account_compared_count": float(len(account_similarity)),
            "context_ref_user_jaccard_mean": _mean(user_similarity),
            "context_ref_user_compared_count": float(len(user_similarity)),
            "context_ref_text_jaccard_mean": _mean(text_similarity),
            "context_ref_text_equal_fraction": _mean(text_equal),
            "context_ref_text_compared_count": float(len(text_similarity)),
        }
        rows.append(row)

    link_features = pd.DataFrame(rows).set_index("entry_id") if rows else pd.DataFrame(index=pd.Index([], name="entry_id"))
    result = account_agg.join(link_features, how="outer").sort_index()
    result.index = result.index.astype(str)
    result.index.name = "entry_id"
    result = result.reindex(columns=CONTEXT_FEATURE_COLUMNS, fill_value=0.0)
    result = result.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    # IDs are row identifiers for alignment only and never part of the numeric model matrix.
    numeric = result.select_dtypes(include=[np.number])
    if numeric.shape[1] != result.shape[1] or not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError("Context features must be finite numeric columns")
    return result
