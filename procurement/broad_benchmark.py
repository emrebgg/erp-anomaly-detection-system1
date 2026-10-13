"""Independent controlled test-case families for procurement detectors.

The generator reads a real reference frame and source events but does not fit a
model, inspect scores, or write artifacts. Expected family labels are returned
in a separate ``expectation`` mapping; they never enter detector case/event
IDs or raw case/event fields.
"""
from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
import pandas as pd

from .analysis import AFTER, BEFORE, CI, GR, IR, PO, TWO
from .recognition_v3 import COMPLEX_ACTIVITIES

_CASE_FIELDS = ("item_category", "goods_receipt_required", "gr_based_invoice")
_BASE_FAMILY = "unchanged_control"


def _hash_id(*parts: Any) -> str:
    payload = "\x1f".join(str(part) for part in parts).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:32]


def _timestamp(value: Any) -> pd.Timestamp:
    stamp = pd.Timestamp(value)
    if pd.isna(stamp):
        raise ValueError("source events require valid timestamps")
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    else:
        stamp = stamp.tz_convert("UTC")
    return stamp


def _json_scalar(value: Any):
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _prepare_sources(reference_frame: pd.DataFrame, events: pd.DataFrame):
    missing_cases = {"case_id", *_CASE_FIELDS} - set(reference_frame.columns)
    missing_events = {"case_id", "event_id", "activity", "timestamp"} - set(events.columns)
    if missing_cases:
        raise ValueError(f"reference_frame missing columns: {sorted(missing_cases)}")
    if missing_events:
        raise ValueError(f"events missing columns: {sorted(missing_events)}")
    if reference_frame.case_id.isna().any() or reference_frame.case_id.astype(str).duplicated().any():
        raise ValueError("reference case IDs must be present and unique")
    if events.event_id.isna().any() or events.event_id.astype(str).duplicated().any():
        raise ValueError("source event IDs must be present and unique")
    case_lookup = {str(row.case_id): row._asdict() for row in
                   reference_frame[["case_id", *_CASE_FIELDS]].itertuples(index=False)}
    event_groups = {}
    for source_id, frame in events.groupby(events.case_id.astype(str), sort=False):
        records = []
        for offset, row in enumerate(frame.to_dict("records")):
            records.append({
                "source_event_id": str(row["event_id"]),
                "activity": str(row["activity"]),
                "timestamp": _timestamp(row["timestamp"]),
                "resource": _json_scalar(row.get("resource")),
                "cumulative_net": _json_scalar(row.get("cumulative_net")),
                "source_order": int(row.get("source_order", offset) if pd.notna(row.get("source_order", offset)) else offset),
            })
        records.sort(key=lambda item: (item["timestamp"], item["source_order"], item["source_event_id"]))
        event_groups[source_id] = records
    missing_event_cases = set(event_groups) - set(case_lookup)
    if missing_event_cases:
        raise ValueError("source events include cases absent from reference_frame")
    return case_lookup, event_groups


def _index_by_activity(records):
    return {name: [index for index, event in enumerate(records) if event["activity"] == name]
            for name in {event["activity"] for event in records}}


def _simple_case(category, records, required_activities):
    if category not in {AFTER, BEFORE, TWO} or not records:
        return False
    by_activity = _index_by_activity(records)
    if not all(len(by_activity.get(activity, [])) == 1 for activity in required_activities):
        return False
    if len(by_activity.get(PO, [])) != 1:
        return False
    if any(event["activity"] in COMPLEX_ACTIVITIES for event in records):
        return False
    return True


def _plain_case(source_id: str, family: str, sample_index: int, seed: int,
                metadata: dict, records: list[dict]):
    case_id = _hash_id("case", seed, source_id, family, sample_index)
    raw_case = {
        "case_id": case_id,
        "item_category": _json_scalar(metadata["item_category"]),
        "goods_receipt_required": _json_scalar(metadata["goods_receipt_required"]),
        "gr_based_invoice": _json_scalar(metadata["gr_based_invoice"]),
        "trace_complete": False,
    }
    raw_events = []
    for index, event in enumerate(records):
        stamp = event["timestamp"]
        if not isinstance(stamp, pd.Timestamp):
            stamp = _timestamp(stamp)
        raw_events.append({
            "case_id": case_id,
            "event_id": _hash_id("event", seed, source_id, family, sample_index, index,
                                 event.get("source_event_id", "")),
            "activity": str(event["activity"]),
            "timestamp": stamp.isoformat().replace("+00:00", "Z"),
            "resource": _json_scalar(event.get("resource")),
            "cumulative_net": _json_scalar(event.get("cumulative_net")),
            "source_order": int(event.get("source_order", index)),
        })
    return case_id, raw_case, raw_events


def _mutated_records(records):
    return [dict(event) for event in records]


def build_cases(reference_frame: pd.DataFrame, events: pd.DataFrame,
                seed: int = 731, per_family: int = 40) -> list[dict]:
    """Build reproducible control, ordering, timing, and coverage cases.

    The unchanged control family contains ``2 * per_family`` cases. Every other
    family contains ``per_family`` cases. Source examples are sampled without
    replacement within each family; independent families may use the same
    underlying source trace. The returned ``expectation`` is evaluation-only.
    """
    if not isinstance(per_family, int) or isinstance(per_family, bool) or per_family < 1:
        raise ValueError("per_family must be a positive integer")
    case_lookup, event_groups = _prepare_sources(reference_frame, events)
    rng = np.random.default_rng(seed)
    sources = sorted(set(case_lookup) & set(event_groups))
    if not sources:
        raise ValueError("no source cases have events")
    activity_vocabulary = sorted({event["activity"] for case_id in sources
                                  for event in event_groups[case_id]})
    if not activity_vocabulary:
        raise ValueError("source events contain no activities")

    families: dict[str, tuple[list[str], str, str | None, str | None]] = {}
    families[_BASE_FAMILY] = (sources, "control", None, None)

    def find(predicate):
        return [case_id for case_id in sources
                if predicate(case_lookup[case_id], event_groups[case_id])]

    families["early_invoice_after_flow"] = (
        find(lambda meta, trace: meta["item_category"] == AFTER and
             bool(meta["goods_receipt_required"]) and _simple_case(meta["item_category"], trace, (PO, GR, IR))),
        "ordering", "invoice_before_required_receipt", None)
    families["clear_before_invoice"] = (
        find(lambda meta, trace: _simple_case(meta["item_category"], trace, (PO, IR, CI))),
        "ordering", "clear_before_invoice_receipt", None)
    families["missing_goods_history"] = (
        find(lambda meta, trace: meta["item_category"] in {AFTER, BEFORE} and
             bool(meta["goods_receipt_required"]) and
             _simple_case(meta["item_category"], trace, (PO, GR, IR, CI))),
        "missing_history", "clear_without_required_receipt", None)
    families["missing_invoice_history"] = (
        find(lambda meta, trace: meta["item_category"] in {AFTER, BEFORE, TWO} and
             _simple_case(meta["item_category"], trace, (PO, IR, CI))),
        "missing_history", "clear_without_invoice_receipt", None)

    timing_sources = find(lambda meta, trace: len({event["timestamp"] for event in trace}) >= 3)
    families["extended_middle_gap"] = (timing_sources, "relative_timing", None, None)
    families["compressed_middle_gap"] = (timing_sources, "relative_timing", None, None)
    sequence_sources = find(lambda meta, trace: len(trace) >= 3)
    families["known_activity_sequence_sensitivity"] = (sequence_sources, "relative_sequence", None, None)
    families["unknown_category_coverage"] = (sources, "coverage", None, "unknown_category")
    families["invalid_boolean_coverage"] = (sources, "coverage", None, "invalid_boolean")
    families["empty_log_coverage"] = (sources, "coverage", None, "empty_log")
    families["naive_time_coverage"] = (sources, "coverage", None, "naive_timestamps")

    family_sizes = {_BASE_FAMILY: 2 * per_family}
    family_sizes.update({family: per_family for family in families if family != _BASE_FAMILY})
    selected: dict[str, list[str]] = {}
    for family, (pool, _, _, _) in families.items():
        needed = family_sizes[family]
        pool = sorted(pool)
        if len(pool) < needed:
            raise ValueError(f"insufficient source cases for {family}: need {needed}, have {len(pool)}")
        choice = rng.choice(len(pool), size=needed, replace=False)
        selected[family] = [pool[index] for index in choice]

    output = []
    for family, source_ids in selected.items():
        kind, expected_code, expected_coverage = families[family][1:]
        for sample_index, source_id in enumerate(source_ids):
            metadata = dict(case_lookup[source_id])
            records = _mutated_records(event_groups[source_id])
            if family == "early_invoice_after_flow":
                by_activity = _index_by_activity(records)
                po_time = records[by_activity[PO][0]]["timestamp"]
                gr_time = records[by_activity[GR][0]]["timestamp"]
                if not po_time < gr_time:
                    raise ValueError("eligible AFTER reference trace does not have PO before GR")
                records[by_activity[IR][0]]["timestamp"] = po_time + (gr_time - po_time) / 2
            elif family == "clear_before_invoice":
                by_activity = _index_by_activity(records)
                po_time = records[by_activity[PO][0]]["timestamp"]
                invoice_time = records[by_activity[IR][0]]["timestamp"]
                if not po_time < invoice_time:
                    raise ValueError("eligible invoice reference trace does not have PO before invoice")
                records[by_activity[CI][0]]["timestamp"] = po_time + (invoice_time - po_time) / 2
            elif family == "missing_goods_history":
                records = [event for event in records if event["activity"] != GR]
            elif family == "missing_invoice_history":
                records = [event for event in records if event["activity"] != IR]
            elif family in {"extended_middle_gap", "compressed_middle_gap"}:
                unique_times = sorted({event["timestamp"] for event in records})
                adjacent = list(zip(unique_times, unique_times[1:]))
                pivot = len(adjacent) // 2
                left, right = adjacent[pivot]
                old_gap = right - left
                target_gap = pd.Timedelta(days=90) if family == "extended_middle_gap" else pd.Timedelta(microseconds=1)
                shift = target_gap - old_gap
                for event in records:
                    if event["timestamp"] >= right:
                        event["timestamp"] += shift
            elif family == "known_activity_sequence_sensitivity":
                index = int(rng.integers(1, len(records) - 1))
                existing = {event["activity"] for event in records}
                replacements = [activity for activity in activity_vocabulary if activity not in existing]
                if replacements:
                    records[index]["activity"] = replacements[int(rng.integers(0, len(replacements)))]
                else:
                    # Long-run repetition is a sensitivity perturbation only.
                    duplicate = dict(records[index])
                    duplicate["source_event_id"] = duplicate["source_event_id"] + ":copy"
                    duplicate["activity"] = records[index]["activity"]
                    records.insert(index + 1, duplicate)
            elif family == "unknown_category_coverage":
                metadata["item_category"] = "UNSEEN_PROCESS_CATEGORY"
            elif family == "invalid_boolean_coverage":
                metadata["goods_receipt_required"] = "not-a-boolean"
            elif family == "empty_log_coverage":
                records = []
            elif family == "naive_time_coverage":
                # The values remain a faithful wall-clock rendering, but the
                # missing zone is intentional and must be disclosed by the consumer.
                for event in records:
                    event["timestamp"] = event["timestamp"].tz_localize(None)

            # Keep serialized events ordered by their timestamp after mutations.
            records.sort(key=lambda event: (event["timestamp"], event["source_order"],
                                             event.get("source_event_id", "")))
            case_id, raw_case, raw_events = _plain_case(source_id, family, sample_index,
                                                        seed, metadata, records)
            output.append({
                "case": raw_case,
                "events": raw_events,
                "expectation": {
                    "family": family,
                    "kind": kind,
                    "expected_code": expected_code,
                    "expected_coverage": expected_coverage,
                    "source_case_id": source_id,
                },
            })
    return output

