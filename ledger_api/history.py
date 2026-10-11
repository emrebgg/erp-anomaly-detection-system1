"""One audit scope for scoring and display; training norms stay fixed."""
from __future__ import annotations

from dataclasses import replace

import pandas as pd

from ledger_benchmark.context import _entry_snapshots, _id
from ledger_benchmark.explain import FIELDS


def scoped_bundle(bundle: dict, history_scope: str, company_id: str) -> dict:
    if history_scope not in ('isolated', 'published', 'supplied'):
        raise ValueError('Geçmiş kapsamı isolated, supplied veya published olmalı.')
    if history_scope == 'published' and company_id != 'ledger2026':
        raise ValueError('Yayınlanmış tarihçe yalnız ledger2026 şirketi için kullanılabilir.')
    result = dict(bundle)
    if history_scope != 'published':
        for name in ('context_reference', 'relation_reference'):
            if name in result:
                result[name] = replace(result[name], train_documents={})
    return result


def visible_evidence(raw: pd.DataFrame, history: pd.DataFrame, bundle: dict, cutoff: pd.Timestamp,
                     history_snapshots: dict | None = None) -> pd.DataFrame:
    """Show only complete snapshots admitted by the actual scoring references.

    A conflicting latest version is withheld, never guessed. Historical rows
    are shown only when they match the model's snapshot, not merely its ID.
    """
    batch = _entry_snapshots(raw)
    versions = {key: {snapshot} for key, snapshot in batch.items()}
    for name in ('context_reference', 'relation_reference'):
        reference = bundle.get(name)
        if reference is None:
            continue
        for key, snapshots in reference.train_documents.items():
            snapshots = snapshots if isinstance(snapshots, tuple) else (snapshots,)
            versions.setdefault(key, set()).update(snapshots)
    visible = {}
    for key, snapshots in versions.items():
        eligible = [item for item in snapshots if item.availability_ns <= cutoff.value]
        if eligible:
            latest = max(item.availability_ns for item in eligible)
            distinct = {item for item in eligible if item.availability_ns == latest}
            if len(distinct) == 1:
                visible[key] = next(iter(distinct))
    raw_ids = {key for key, item in batch.items() if visible.get(key) == item}
    frames = [raw[raw.posting_id.map(_id).isin(raw_ids)]]
    historical_ids = set(visible) - raw_ids
    if historical_ids and len(history):
        available = history[history.posting_id.map(_id).isin(historical_ids)]
        snapshots = history_snapshots if history_snapshots is not None else _entry_snapshots(available)
        matched = {key for key in historical_ids if snapshots.get(key) == visible[key]}
        frames.append(available[available.posting_id.map(_id).isin(matched)])
    normalized = []
    for frame in frames:
        frame = frame[[name for name in [*FIELDS, 'gl_account_name', 'text'] if name in frame]].copy()
        for name in ('posting_id', 'ref_id', 'gl_account', 'cd_flag', 'user', 'gl_account_name', 'text'):
            if name in frame:
                frame[name] = frame[name].fillna('').astype(str)
        for name in ('entered_date', 'document_date', 'posting_date'):
            frame[name] = pd.to_datetime(frame[name])
        for name in ('amount', 'tax_rate'):
            frame[name] = pd.to_numeric(frame[name])
        normalized.append(frame)
    return pd.concat(normalized, ignore_index=True)
