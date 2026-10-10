"""Label-free user working-hours habits from link-consistent TRAIN entries.

A user's habit is estimated only from entries whose linked entries carry the
same user, so records that already show a user inconsistency do not shape the
norm. Posting/reference IDs only join snapshots; labels, markings, generator
flags, account names and free text are never read.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .context import _EntrySnapshot, _entry_snapshots

_DAY_NS = 86_400_000_000_000
_HOUR_NS = 3_600_000_000_000
HABIT_COLUMNS = ["habit_user_support", "habit_user_offhours_rate", "habit_entry_offhours"]


@dataclass(frozen=True)
class HabitReference:
    """Per user set: link-consistent TRAIN entries and how many were off-hours."""

    user_counts: dict[tuple[str, ...], tuple[int, int]]


def _offhours(snapshot: _EntrySnapshot) -> bool:
    # Same working-hours convention as the source-field QA in core: 08:00-18:00.
    hour = (snapshot.availability_ns % _DAY_NS) // _HOUR_NS
    return hour < 8 or hour >= 18


def fit_habits(train_lines: pd.DataFrame) -> HabitReference:
    """Count off-hours entries per user among link-consistent TRAIN entries."""
    docs = _entry_snapshots(train_lines)
    if not docs:
        raise ValueError("Habit reference requires at least one training entry")
    linked: dict[str, list[_EntrySnapshot]] = defaultdict(list)
    for source_id, source in docs.items():
        for target_id in source.refs:
            target = docs.get(target_id)
            if target is None or target_id == source_id:
                continue
            linked[source_id].append(target)
            linked[target_id].append(source)
    counts: dict[tuple[str, ...], list[int]] = defaultdict(lambda: [0, 0])
    for entry_id, entry in docs.items():
        others = linked.get(entry_id)
        if not others or any(other.users != entry.users for other in others):
            continue
        key = tuple(sorted(entry.users))
        counts[key][0] += 1
        counts[key][1] += int(_offhours(entry))
    return HabitReference({key: (total, off) for key, (total, off) in counts.items()})


def build_habit_features(lines: pd.DataFrame, reference: HabitReference) -> pd.DataFrame:
    """One row per entry: the user's fixed TRAIN habit and the entry's own timing."""
    rows = {}
    for entry_id, entry in _entry_snapshots(lines).items():
        total, off = reference.user_counts.get(tuple(sorted(entry.users)), (0, 0))
        # Add-one smoothing keeps the rate defined for unknown users (support 0).
        rows[entry_id] = [float(total), (off + 1) / (total + 2), float(_offhours(entry))]
    result = pd.DataFrame.from_dict(rows, orient="index", columns=HABIT_COLUMNS, dtype=float).sort_index()
    result.index = result.index.astype(str)
    result.index.name = "entry_id"
    if not np.isfinite(result.to_numpy(dtype=float)).all():
        raise ValueError("Habit features must all be finite")
    return result
