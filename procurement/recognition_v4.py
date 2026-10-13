"""Input-aware coverage wrapper for the frozen BPI 2019 v3 process rules.

This module reports the limits of an assessment as well as its findings. A clean
result covers only the listed ordering checks on supported categories; it does
not establish that a transaction is normal, fraudulent, or unlawful.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import math
import numbers
import pandas as pd
import numpy as np

from .analysis import AFTER, BEFORE, CONSIGNMENT, TWO, GR, IR, CI
from .recognition_v3 import evaluate_case

RULE_VERSION = "bpi2019_coverage_aware_v4"
_CATEGORY = {value.strip().casefold(): value for value in (AFTER, BEFORE, TWO, CONSIGNMENT)}
_TRUE = {"true", "1", "yes", "y", "evet"}
_FALSE = {"false", "0", "no", "n", "hayir", "hayır"}
_CORE = {GR, IR, CI}
_ORDER_CHECKS = {
    AFTER: ["invoice_before_required_receipt", "clear_before_required_receipt", "clear_before_invoice_receipt"],
    BEFORE: ["clear_before_required_receipt", "clear_before_invoice_receipt"],
    TWO: ["clear_before_invoice_receipt"],
    CONSIGNMENT: ["consignment_invoice_activity"],
}
_DATE_CHECKS = {"invoice_before_required_receipt", "clear_before_required_receipt", "clear_before_invoice_receipt"}


def _issue(code: str, message: str, **details: Any) -> dict:
    return {"code": code, "message": message, **details}


def _metadata_bool(value: Any) -> tuple[bool | None, str | None]:
    if isinstance(value, (bool, np.bool_)):
        return bool(value), None
    if value is None or value is pd.NA:
        return None, "missing_goods_receipt_required"
    if isinstance(value, str):
        token = value.strip().casefold()
        if token in _TRUE:
            return True, None
        if token in _FALSE:
            return False, None
        return None, "unknown_goods_receipt_required"
    if isinstance(value, numbers.Real) and not isinstance(value, (bool, np.bool_)):
        if not math.isfinite(float(value)):
            return None, "unknown_goods_receipt_required"
        if value == 1:
            return True, None
        if value == 0:
            return False, None
    return None, "unknown_goods_receipt_required"


def _event_id(value: Any) -> str | None:
    if value is None or value is pd.NA:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return text or None


def _timestamp(value: Any) -> tuple[pd.Timestamp | None, bool, str | None]:
    if value is None or value is pd.NA:
        return None, False, "missing_timestamp"
    try:
        if pd.isna(value):
            return None, False, "missing_timestamp"
        parsed = pd.Timestamp(value)
        if pd.isna(parsed):
            return None, False, "invalid_timestamp"
        naive = parsed.tzinfo is None
        if naive:
            # Normalize only for safe comparisons. The caller still receives a
            # timezone_unspecified issue and chronology findings are downgraded.
            parsed = parsed.tz_localize("UTC")
        else:
            parsed = parsed.tz_convert("UTC")
        return parsed, naive, None
    except (TypeError, ValueError, OverflowError):
        return None, False, "invalid_timestamp"


def _possible_repeated_inversion(category: str, goods_required: bool | None,
                                 events: list[dict]) -> list[dict]:
    """Report ambiguity when any occurrence pair contradicts the expected order."""
    by_activity: dict[str, list[pd.Timestamp]] = {}
    for event in events:
        if event["activity"] in _CORE and event["_time"] is not None:
            by_activity.setdefault(event["activity"], []).append(event["_time"])
    pairs: list[tuple[str, str]] = []
    if category == AFTER and goods_required is True:
        pairs.append((GR, IR))
    if category in (AFTER, BEFORE) and goods_required is True:
        pairs.append((GR, CI))
    if category in (AFTER, BEFORE, TWO):
        pairs.append((IR, CI))
    issues = []
    for earlier, later in pairs:
        left, right = by_activity.get(earlier, []), by_activity.get(later, [])
        if len(left) > 1 or len(right) > 1:
            if left and right and max(left) > min(right):
                issues.append(_issue(
                    "repeated_event_order_ambiguous",
                    "Repeated core events contain a possible order inversion; the source has no document-level matching to resolve it.",
                    earlier_activity=earlier, later_activity=later,
                    occurrence_matching="unavailable",
                ))
    return issues


def inspect_case(case: dict, events: list[dict], *, history_complete: bool = False) -> dict:
    """Assess supported process checks and disclose unusable or incomplete context.

    ``history_complete`` is an explicit caller assertion. The case's legacy
    ``trace_complete`` field is deliberately ignored.
    """
    findings: list[dict] = []
    issues: list[dict] = []
    supported_checks: list[str] = []
    unavailable_checks: list[str] = []
    status = "assessed"

    if not isinstance(case, dict):
        return _result([], "invalid", [], ["case must be a mapping"],
                       [_issue("invalid_case", "Case must be a mapping.")])
    if not isinstance(events, list):
        return _result([], "invalid", [], ["events must be a list"],
                       [_issue("invalid_events", "Events must be a list of event mappings.")])
    if not isinstance(history_complete, bool):
        issues.append(_issue("invalid_history_completeness", "history_complete must be an explicit Boolean."))
        history_complete = False

    raw_category = case.get("item_category")
    category = _CATEGORY.get(raw_category.strip().casefold()) if isinstance(raw_category, str) else None
    if category is None:
        issues.append(_issue("unsupported_or_missing_category", "Item category is missing or outside the supported process categories."))
        unavailable_checks.append("category_specific_process_checks")
        status = "unsupported"

    goods_required, goods_issue = _metadata_bool(case.get("goods_receipt_required"))
    if goods_issue:
        issues.append(_issue(goods_issue, "Goods-receipt requirement is missing or cannot be interpreted safely."))
        unavailable_checks.append("goods_receipt_dependent_checks")
        if status != "unsupported":
            status = "partial"

    if not events:
        issues.append(_issue("empty_trace", "No events were supplied; process behavior cannot be assessed."))
        return _result([], "empty", supported_checks, unavailable_checks + ["all_event_based_checks"], issues)

    clean_events: list[dict] = []
    id_seen: set[str] = set()
    for ordinal, raw in enumerate(events):
        if not isinstance(raw, Mapping):
            issues.append(_issue("invalid_event_mapping", "Event is not a mapping.", event_position=ordinal))
            continue
        event = dict(raw)
        activity_value = event.get("activity")
        if not isinstance(activity_value, str) or not activity_value.strip():
            issues.append(_issue("invalid_activity", "Event activity is missing or is not text.", event_position=ordinal))
            continue
        activity = activity_value.strip()
        event_id = _event_id(event.get("event_id", event.get("id")))
        if event_id is None:
            issues.append(_issue("missing_event_id", "Event identifier is missing; evidence references may be incomplete.", event_position=ordinal))
        elif event_id in id_seen:
            issues.append(_issue("duplicate_event_id", "Event identifier is repeated.", event_id=event_id, event_position=ordinal))
        else:
            id_seen.add(event_id)

        parsed, naive, timestamp_issue = _timestamp(event.get("timestamp"))
        if timestamp_issue:
            issues.append(_issue(timestamp_issue, "Event timestamp is missing or invalid; chronology may be unavailable.",
                                 event_position=ordinal, event_id=event_id))
        if naive:
            issues.append(_issue("timezone_unspecified", "Naive timestamp has no declared timezone; chronology is uncertain.",
                                 event_position=ordinal, event_id=event_id))

        source_order = event.get("source_order", ordinal)
        try:
            if isinstance(source_order, (bool, np.bool_)):
                raise ValueError
            order_num = int(source_order)
            if isinstance(source_order, numbers.Real):
                if not math.isfinite(float(source_order)) or float(source_order) != order_num:
                    raise ValueError
            elif str(order_num) != str(source_order).strip():
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            issues.append(_issue("invalid_source_order", "Source order is malformed; input position is used only for stable handling.",
                                 event_position=ordinal, event_id=event_id))
            order_num = ordinal
        normalized_time = parsed.isoformat() if parsed is not None else None
        clean_events.append({"event_id": event_id, "activity": activity,
                             "timestamp": normalized_time, "source_order": order_num,
                             "_time": parsed, "_ordinal": ordinal})

    if len(clean_events) != len(events) or any(i["code"] in {"invalid_event_mapping", "invalid_activity"} for i in issues):
        status = "invalid"
    if any(i["code"] in {"missing_timestamp", "invalid_timestamp", "timezone_unspecified", "invalid_source_order",
                         "missing_event_id", "duplicate_event_id", "invalid_history_completeness"} for i in issues):
        if status == "assessed":
            status = "partial"

    if category is not None:
        supported_checks = list(_ORDER_CHECKS[category])
        if category in (AFTER, BEFORE) and goods_required is None:
            supported_checks = [code for code in supported_checks if code not in
                                {"invoice_before_required_receipt", "clear_before_required_receipt"}]
        if category in (AFTER, BEFORE) and goods_required is False:
            supported_checks = [code for code in supported_checks if code not in
                                {"invoice_before_required_receipt", "clear_before_required_receipt"}]
        unavailable_checks.extend(code for code in _ORDER_CHECKS[category] if code not in supported_checks)
        if not clean_events:
            if status != "unsupported":
                status = "invalid"
            unavailable_checks.append("all_event_based_checks")
        else:
            safe_case = dict(case)
            safe_case["item_category"] = category
            safe_case["goods_receipt_required"] = goods_required is True
            safe_case["trace_complete"] = history_complete
            legacy_events = [{k: v for k, v in row.items() if not k.startswith("_")} for row in clean_events]
            findings = evaluate_case(safe_case, legacy_events)
            # A skipped or temporally incomplete event can hide a core event,
            # alter activity counts, or change absence evidence. Findings stay
            # visible, but cannot be definitive on such an input.
            uncertain_trace_codes = {"invalid_event_mapping", "invalid_activity", "missing_timestamp",
                                     "invalid_timestamp", "timezone_unspecified"}
            if any(i["code"] in uncertain_trace_codes for i in issues):
                for finding in findings:
                    if finding["evidence_status"] == "observed_deviation":
                        finding["evidence_status"] = "review_signal"
                        finding["severity"] = "low" if finding["code"] in _DATE_CHECKS else "medium"
                        finding["limitations"] = list(finding.get("limitations", [])) + [
                            "Malformed, skipped, or temporally incomplete event data may change the relevant trace evidence; this finding requires review."]
            issues.extend(_possible_repeated_inversion(category, goods_required, clean_events))
            if any(i["code"] == "repeated_event_order_ambiguous" for i in issues) and status == "assessed":
                status = "partial"

    return _result(findings, status, supported_checks, unavailable_checks, issues)


def _result(findings, status, supported_checks, unavailable_checks, issues) -> dict:
    # Deduplicate unavailable checks while keeping stable protocol order.
    unavailable = list(dict.fromkeys(unavailable_checks))
    return {
        "findings": findings,
        "coverage": {
            "status": status,
            "supported_checks": supported_checks,
            "unavailable_checks": unavailable,
            "issues": issues,
            "no_findings_does_not_prove_normality": True,
        },
        "rule_version": RULE_VERSION,
    }
