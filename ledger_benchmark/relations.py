"""Completed-snapshot directed-reference features for journal entries.

Only numeric aggregates are returned. Posting/reference IDs are used to join
snapshots, and GL account/user categories are used internally to calculate
frequencies and diversity counts; none are emitted as model inputs. Labels,
markings, generator flags, account names and free text are never read.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from .context import _EntrySnapshot, _entry_snapshots

RELATION_FEATURE_COLUMNS = [
    "relation_inbound_degree",
    "relation_inbound_account_diversity",
    "relation_inbound_account_set_diversity",
    "relation_inbound_user_diversity",
    "relation_inbound_amount_mismatch_fraction",
    "relation_inbound_user_mismatch_fraction",
    "relation_outgoing_declared_count",
    "relation_outgoing_resolved_count",
    "relation_outgoing_unknown_count",
    "relation_outgoing_ambiguous_count",
    "relation_outgoing_pair_train_freq_mean_log",
    "relation_outgoing_pair_train_freq_max_log",
    "relation_outgoing_pair_unseen_count",
    "relation_outgoing_pair_unseen_fraction",
    "relation_outgoing_amount_mismatch_fraction",
    "relation_outgoing_user_mismatch_fraction",
    "relation_outgoing_target_inbound_degree_mean",
    "relation_outgoing_target_inbound_degree_max",
    "relation_outgoing_target_inbound_account_diversity_mean",
    "relation_outgoing_target_inbound_user_diversity_mean",
    "relation_outgoing_target_inbound_amount_mismatch_fraction_mean",
    "relation_outgoing_target_inbound_user_mismatch_fraction_mean",
]

_PairKey = tuple[tuple[str, ...], tuple[str, ...]]


@dataclass(frozen=True)
class RelationReference:
    """TRAIN-only snapshots and directed account-set pair frequencies."""

    train_documents: dict[str, tuple[_EntrySnapshot, ...]]
    train_pair_counts: dict[_PairKey, int]
    training_cutoff_ns: int


def _versions(reference: RelationReference, batch: dict[str, _EntrySnapshot]) -> dict[str, list[_EntrySnapshot]]:
    result: dict[str, list[_EntrySnapshot]] = defaultdict(list)
    for entry_id, versions in reference.train_documents.items():
        result[entry_id].extend(versions)
    for entry_id, snapshot in batch.items():
        result[entry_id].append(snapshot)
    return result


def _same_snapshot(left: _EntrySnapshot, right: _EntrySnapshot) -> bool:
    """Compare all snapshot fields consumed below; IDs/refs are not features."""
    return (left.entry_id == right.entry_id
            and left.availability_ns == right.availability_ns
            and left.gross_amount == right.gross_amount
            and left.line_count == right.line_count
            and left.accounts == right.accounts
            and left.users == right.users
            and left.refs == right.refs)


def _eligible(versions: list[_EntrySnapshot], cutoff_ns: int) -> tuple[_EntrySnapshot | None, bool]:
    visible = [snapshot for snapshot in versions if snapshot.availability_ns <= cutoff_ns]
    if not visible:
        return None, False
    latest_ns = max(snapshot.availability_ns for snapshot in visible)
    latest = [snapshot for snapshot in visible if snapshot.availability_ns == latest_ns]
    distinct: list[_EntrySnapshot] = []
    for snapshot in latest:
        if not any(_same_snapshot(snapshot, seen) for seen in distinct):
            distinct.append(snapshot)
    if len(distinct) != 1:
        return None, True
    return distinct[0], False


def _pair_key(source: _EntrySnapshot, target: _EntrySnapshot) -> _PairKey:
    return tuple(sorted(source.accounts)), tuple(sorted(target.accounts))


def _mismatch_amount(source: _EntrySnapshot, target: _EntrySnapshot) -> bool:
    return not np.isclose(source.gross_amount, target.gross_amount, rtol=0.0, atol=0.01)


def _mismatch_user(source: _EntrySnapshot, target: _EntrySnapshot) -> bool:
    if not source.users or not target.users:
        return False
    return source.users.isdisjoint(target.users)


def fit_relations(train_lines: pd.DataFrame) -> RelationReference:
    """Fit reference-link account-pair counts and snapshots on TRAIN rows only.

    Link and pair counts use a completed TRAIN snapshot: all training source
    and target entries are available by ``training_cutoff_ns``. The cutoff and
    pair-frequency table are fixed here; validation or later history is never
    used to refit them.
    """
    docs = _entry_snapshots(train_lines)
    if not docs:
        raise ValueError("Relation reference requires at least one training entry")
    cutoff_ns = max(snapshot.availability_ns for snapshot in docs.values())
    pair_counts: Counter[_PairKey] = Counter()
    for source_id, source in docs.items():
        for target_id in source.refs:
            if target_id == source_id:
                continue
            target = docs.get(target_id)
            if target is None or target.availability_ns > cutoff_ns:
                continue
            pair_counts[_pair_key(source, target)] += 1
    return RelationReference(
        train_documents={entry_id: (snapshot,) for entry_id, snapshot in docs.items()},
        train_pair_counts=dict(pair_counts),
        training_cutoff_ns=cutoff_ns,
    )


def with_history(reference: RelationReference, historical_lines: pd.DataFrame) -> RelationReference:
    """Return a new reference with more snapshots but unchanged TRAIN pair counts."""
    additions = _entry_snapshots(historical_lines)
    versions = {entry_id: list(items) for entry_id, items in reference.train_documents.items()}
    for entry_id, snapshot in additions.items():
        existing = versions.setdefault(entry_id, [])
        if not any(_same_snapshot(snapshot, known) for known in existing):
            existing.append(snapshot)
    frozen: dict[str, tuple[_EntrySnapshot, ...]] = {}
    for entry_id, items in versions.items():
        items.sort(key=lambda item: (item.availability_ns, item.gross_amount, item.line_count,
                                     tuple(sorted(item.accounts)), tuple(sorted(item.users)),
                                     item.refs))
        frozen[entry_id] = tuple(items)
    return RelationReference(frozen, dict(reference.train_pair_counts), reference.training_cutoff_ns)


def build_relation_features(lines: pd.DataFrame, reference: RelationReference,
                            as_of: pd.Timestamp | str) -> pd.DataFrame:
    """Build fixed-schema numeric relation features at an explicit audit cutoff.

    ``lines`` must contain complete source entries for the current audit batch.
    Training and batch snapshots form the visible graph, restricted to the
    supplied cutoff. Any source entry after the cutoff is rejected. A missing,
    future-as-of, self, or ambiguous target has the same unresolved treatment;
    the output never reveals whether a later target exists. Equal availability
    is permitted because the audit is a completed snapshot.
    """
    cutoff = pd.Timestamp(as_of)
    if pd.isna(cutoff) or cutoff.tz is not None:
        raise ValueError("as_of must be a valid timezone-naive timestamp")
    cutoff_ns = int(cutoff.value)
    batch = _entry_snapshots(lines)
    if any(snapshot.availability_ns > cutoff_ns for snapshot in batch.values()):
        raise ValueError("Source entries extend beyond the declared relation audit cutoff")
    versions = _versions(reference, batch)

    # Resolve one unambiguous latest-eligible version per identity for the
    # completed graph. Ambiguous versions are omitted rather than guessed.
    visible: dict[str, _EntrySnapshot] = {}
    ambiguous_ids: set[str] = set()
    for entry_id, snapshots in versions.items():
        snapshot, ambiguous = _eligible(snapshots, cutoff_ns)
        if snapshot is not None:
            visible[entry_id] = snapshot
        elif ambiguous:
            ambiguous_ids.add(entry_id)

    inbound_sources: dict[str, list[_EntrySnapshot]] = defaultdict(list)
    for source_id, source in visible.items():
        for target_id in source.refs:
            if target_id == source_id or target_id not in visible:
                continue
            inbound_sources[target_id].append(source)

    def inbound_stats(target_id: str) -> dict[str, float]:
        sources = inbound_sources.get(target_id, [])
        target = visible.get(target_id)
        if not sources or target is None:
            return {"degree": 0.0, "account_diversity": 0.0,
                    "account_set_diversity": 0.0, "user_diversity": 0.0,
                    "amount_mismatch": 0.0, "user_mismatch": 0.0}
        return {
            "degree": float(len({source.entry_id for source in sources})),
            "account_diversity": float(len(set().union(*(source.accounts for source in sources)))),
            "account_set_diversity": float(len({source.accounts for source in sources})),
            "user_diversity": float(len(set().union(*(source.users for source in sources)))),
            "amount_mismatch": float(np.mean([_mismatch_amount(source, target) for source in sources])),
            "user_mismatch": float(np.mean([_mismatch_user(source, target) for source in sources])),
        }

    rows: list[dict[str, float | str]] = []
    for source_id, source in batch.items():
        declared = source.refs
        resolved: list[_EntrySnapshot] = []
        ambiguous_count = 0
        for target_id in declared:
            if target_id == source_id:
                continue
            if target_id in ambiguous_ids:
                ambiguous_count += 1
            elif target_id in visible:
                resolved.append(visible[target_id])
        unknown_count = len(declared) - len(resolved)
        pair_freq = [reference.train_pair_counts.get(_pair_key(source, target), 0)
                     for target in resolved]
        amount_mismatch = [_mismatch_amount(source, target) for target in resolved]
        user_mismatch = [_mismatch_user(source, target) for target in resolved]
        targets_inbound = [inbound_stats(target.entry_id) for target in resolved]
        source_inbound = inbound_stats(source_id)

        def mean(values: list[float | int]) -> float:
            return float(np.mean(values)) if values else 0.0

        logs = [float(np.log1p(value)) for value in pair_freq]
        unseen = [value == 0 for value in pair_freq]
        rows.append({
            "entry_id": source_id,
            "relation_inbound_degree": source_inbound["degree"],
            "relation_inbound_account_diversity": source_inbound["account_diversity"],
            "relation_inbound_account_set_diversity": source_inbound["account_set_diversity"],
            "relation_inbound_user_diversity": source_inbound["user_diversity"],
            "relation_inbound_amount_mismatch_fraction": source_inbound["amount_mismatch"],
            "relation_inbound_user_mismatch_fraction": source_inbound["user_mismatch"],
            "relation_outgoing_declared_count": float(len(declared)),
            "relation_outgoing_resolved_count": float(len(resolved)),
            "relation_outgoing_unknown_count": float(unknown_count),
            "relation_outgoing_ambiguous_count": float(ambiguous_count),
            "relation_outgoing_pair_train_freq_mean_log": mean(logs),
            "relation_outgoing_pair_train_freq_max_log": float(max(logs, default=0.0)),
            "relation_outgoing_pair_unseen_count": float(sum(unseen)),
            "relation_outgoing_pair_unseen_fraction": float(mean(unseen)),
            "relation_outgoing_amount_mismatch_fraction": mean(amount_mismatch),
            "relation_outgoing_user_mismatch_fraction": mean(user_mismatch),
            "relation_outgoing_target_inbound_degree_mean": mean([s["degree"] for s in targets_inbound]),
            "relation_outgoing_target_inbound_degree_max": float(max([s["degree"] for s in targets_inbound], default=0.0)),
            "relation_outgoing_target_inbound_account_diversity_mean": mean([s["account_diversity"] for s in targets_inbound]),
            "relation_outgoing_target_inbound_user_diversity_mean": mean([s["user_diversity"] for s in targets_inbound]),
            "relation_outgoing_target_inbound_amount_mismatch_fraction_mean": mean([s["amount_mismatch"] for s in targets_inbound]),
            "relation_outgoing_target_inbound_user_mismatch_fraction_mean": mean([s["user_mismatch"] for s in targets_inbound]),
        })
    if rows:
        result = pd.DataFrame(rows).set_index("entry_id")
    else:
        result = pd.DataFrame(index=pd.Index([], name="entry_id"))
    result = result.reindex(columns=RELATION_FEATURE_COLUMNS, fill_value=0.0).sort_index()
    result.index = result.index.astype(str)
    result.index.name = "entry_id"
    if result.select_dtypes(include=[np.number]).shape[1] != len(RELATION_FEATURE_COLUMNS):
        raise ValueError("Relation features must all be numeric")
    if not np.isfinite(result.to_numpy(dtype=float)).all():
        raise ValueError("Relation features must all be finite")
    return result
