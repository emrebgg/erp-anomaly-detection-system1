"""Linked-entry (counterpart) attributes for completed-snapshot journal audits.

A user or timing inconsistency across a reference link is visible from both
linked entries. These features describe the entry on the other side of the link
so a model can tell which side carries the unusual pattern. Posting/reference
IDs only join snapshots; users and accounts are reduced to fixed TRAIN-level
indicators and frequencies. Labels, markings, generator flags, account names
and free text are never read.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .context import _EntrySnapshot, _entry_snapshots
from .relations import RelationReference, _eligible, _versions

_DAY_NS = 86_400_000_000_000
_HOUR_NS = 3_600_000_000_000
DIRECTIONS = ("outgoing", "inbound")
MEASURES = ("lag_days_mean", "lag_days_max", "weekend_fraction", "offhours_fraction",
            "hour_mean", "gross_log_mean", "signature_train_freq_log_mean",
            "user_pair_train_freq_log_mean", "user_pair_unseen_fraction")

_UserPair = tuple[tuple[str, ...], tuple[str, ...]]


@dataclass(frozen=True)
class CounterpartReference:
    """TRAIN-only user levels, account-signature counts and linked user pairs."""

    user_levels: tuple[str, ...]
    signature_counts: dict[tuple[str, ...], int]
    user_pair_counts: dict[_UserPair, int]


def counterpart_columns(reference: CounterpartReference) -> list[str]:
    return [f"counterpart_{direction}_{name}" for direction in DIRECTIONS
            for name in [*(f"user_{user}" for user in reference.user_levels), *MEASURES]]


def _users(snapshot: _EntrySnapshot) -> tuple[str, ...]:
    return tuple(sorted(snapshot.users))


def _signature(snapshot: _EntrySnapshot) -> tuple[str, ...]:
    return tuple(sorted(snapshot.accounts))


def fit_counterparts(train_lines: pd.DataFrame) -> CounterpartReference:
    """Fit counterpart norms on the completed TRAIN snapshot, without labels."""
    docs = _entry_snapshots(train_lines)
    if not docs:
        raise ValueError("Counterpart reference requires at least one training entry")
    pairs: Counter[_UserPair] = Counter()
    for source_id, source in docs.items():
        for target_id in source.refs:
            target = docs.get(target_id)
            if target is None or target_id == source_id:
                continue
            pairs[(_users(source), _users(target))] += 1
    return CounterpartReference(
        user_levels=tuple(sorted({user for doc in docs.values() for user in doc.users})),
        signature_counts=dict(Counter(_signature(doc) for doc in docs.values())),
        user_pair_counts=dict(pairs),
    )


def build_counterpart_features(lines: pd.DataFrame, relations: RelationReference,
                               reference: CounterpartReference,
                               as_of: pd.Timestamp | str) -> pd.DataFrame:
    """Describe resolved targets and visible referencing entries at an audit cutoff.

    Visibility follows :func:`ledger_benchmark.relations.build_relation_features`:
    training, supplied history and the batch form the graph, restricted to the
    cutoff; self, future-as-of and ambiguous links contribute nothing. Entries
    without a visible counterpart in a direction get zeros for that direction.
    """
    cutoff = pd.Timestamp(as_of)
    if pd.isna(cutoff) or cutoff.tz is not None:
        raise ValueError("as_of must be a valid timezone-naive timestamp")
    cutoff_ns = int(cutoff.value)
    batch = _entry_snapshots(lines)
    if any(snapshot.availability_ns > cutoff_ns for snapshot in batch.values()):
        raise ValueError("Source entries extend beyond the declared counterpart audit cutoff")
    visible: dict[str, _EntrySnapshot] = {}
    for entry_id, snapshots in _versions(relations, batch).items():
        snapshot, _ = _eligible(snapshots, cutoff_ns)
        if snapshot is not None:
            visible[entry_id] = snapshot
    inbound: dict[str, list[_EntrySnapshot]] = defaultdict(list)
    for source_id, source in visible.items():
        for target_id in source.refs:
            if target_id != source_id and target_id in visible:
                inbound[target_id].append(source)

    def describe(entry: _EntrySnapshot, others: list[_EntrySnapshot], outgoing: bool) -> list[float]:
        if not others:
            return [0.0] * (len(reference.user_levels) + len(MEASURES))
        lags = [other.availability_ns // _DAY_NS - other.document_date_ns // _DAY_NS for other in others]
        # 1970-01-01 is a Thursday, so day index + 3 gives Monday=0 weekdays.
        weekdays = [(other.availability_ns // _DAY_NS + 3) % 7 for other in others]
        hours = [(other.availability_ns % _DAY_NS) / _HOUR_NS for other in others]
        pair_counts = [reference.user_pair_counts.get(
            (_users(entry), _users(other)) if outgoing else (_users(other), _users(entry)), 0)
            for other in others]
        return [*(float(np.mean([user in other.users for other in others])) for user in reference.user_levels),
                float(np.mean(lags)), float(max(lags)),
                float(np.mean([day >= 5 for day in weekdays])),
                float(np.mean([hour < 8 or hour >= 18 for hour in hours])),
                float(np.mean(hours)),
                float(np.mean([np.log1p(other.gross_amount) for other in others])),
                float(np.mean([np.log1p(reference.signature_counts.get(_signature(other), 0)) for other in others])),
                float(np.mean(np.log1p(pair_counts))),
                float(np.mean([count == 0 for count in pair_counts]))]

    rows = {}
    for entry_id, entry in batch.items():
        targets = [visible[target_id] for target_id in entry.refs
                   if target_id != entry_id and target_id in visible]
        rows[entry_id] = describe(entry, targets, True) + describe(entry, inbound.get(entry_id, []), False)
    columns = counterpart_columns(reference)
    result = pd.DataFrame.from_dict(rows, orient="index", columns=columns, dtype=float).sort_index()
    result.index = result.index.astype(str)
    result.index.name = "entry_id"
    if not np.isfinite(result.to_numpy(dtype=float)).all():
        raise ValueError("Counterpart features must all be finite")
    return result
