"""Typed, conservative observed-process findings for BPI 2019 purchase traces.

The rules interpret only documented high-level flow distinctions. They do not
infer fraud, illegality, monetary mismatch, or completeness that the source does
not supply. Absence becomes an observed deviation only when the caller explicitly
marks the extracted trace complete; otherwise it remains a review signal.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

import pandas as pd

from .analysis import AFTER, BEFORE, CI, CONSIGNMENT, GR, IR, PO, TWO

RULE_VERSION = "bpi2019_typed_observed_deviations_v3"
SUPPORTED = {AFTER, BEFORE, TWO, CONSIGNMENT}
NORMAL_INVOICE_FLOW = {AFTER, BEFORE, TWO}
GOODS_MATCH_FLOW = {AFTER, BEFORE}
COMPLEX_ACTIVITIES = {
    "Change Price", "Change Quantity", "Change Currency",
    "Cancel Goods Receipt", "Cancel Invoice Receipt", "Cancel Subsequent Invoice",
    "Record Subsequent Invoice", "Delete Purchase Order Item", "Reactivate Purchase Order Item",
}

_TITLES = {
    "invoice_before_required_receipt": "Fatura girişi gerekli mal kabulden önce",
    "clear_before_required_receipt": "Fatura kapatma gerekli mal kabulden önce",
    "clear_before_invoice_receipt": "Fatura girişi görülmeden önce kapatma",
    "clear_without_required_receipt": "Kapatma var, gerekli mal kabul izde yok",
    "clear_without_invoice_receipt": "Kapatma var, fatura girişi izde yok",
    "consignment_invoice_activity": "Konsinye kaleminde fatura olayı",
    "simultaneous_timing": "Eşzamanlı olaylarda sıra belirlenemiyor",
    "missing_purchase_order_start": "İzde sipariş kalemi başlangıcı yok",
}


def _bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().casefold() in {"true", "1", "yes", "evet"}
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    return bool(value)


def _timestamp(value: Any):
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
        parsed = pd.Timestamp(value)
        if parsed.tzinfo is None:
            parsed = parsed.tz_localize("UTC")
        else:
            parsed = parsed.tz_convert("UTC")
        return parsed
    except (TypeError, ValueError, OverflowError):
        return None


def _json_time(value):
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    return str(value)


def _event_id(event):
    value = event.get("event_id", event.get("id"))
    return None if value is None else str(value)


def _event_observation(event):
    return {
        "activity": str(event["activity"]),
        "timestamp": _json_time(event.get("timestamp")),
        "event_id": _event_id(event),
    }


def _finding(code: str, severity: str, status: str, explanation: str,
             observed: list[dict], expected: str, limitations: list[str] | None = None):
    return {
        "code": code,
        "title": _TITLES[code],
        "severity": severity,
        "evidence_status": status,
        "explanation": explanation,
        "source_event_ids": [value["event_id"] for value in observed if value.get("event_id") is not None],
        "observed": observed,
        "expected": expected,
        "limitations": limitations or [],
    }


def _comparison(case, by_activity, earlier: str, later: str, code: str, expected: str,
                explanation: str, complex_trace: bool, history_incomplete: bool,
                ties: set[tuple[str, str]]):
    left, right = by_activity.get(earlier, []), by_activity.get(later, [])
    if not left or not right:
        return None
    left_time = min((event["_parsed_timestamp"] for event in left if event["_parsed_timestamp"] is not None), default=None)
    right_time = min((event["_parsed_timestamp"] for event in right if event["_parsed_timestamp"] is not None), default=None)
    incomplete_timestamp = any(event["_parsed_timestamp"] is None for event in left + right)
    observed = [_event_observation(value) for value in left + right]
    repeated = len(left) != 1 or len(right) != 1
    if left_time is None or right_time is None or incomplete_timestamp:
        return _finding(
            code, "low", "review_signal", "Zaman damgaları eksik veya geçersiz; olay sırası güvenilir biçimde belirlenemiyor.",
            observed, expected,
            ["Eksik ya da hatalı zaman damgaları zamansal süreç sapması sonucuna dayanak olamaz."],
        )
    if left_time == right_time:
        pair = tuple(sorted((earlier, later)))
        if pair in ties:
            return None
        ties.add(pair)
        return _finding(
            "simultaneous_timing", "low", "review_signal",
            "İki temel olay aynı zaman damgasını taşıyor; kayıt sırası zamansal öncelik göstermez.",
            observed, expected,
            ["Aynı zaman damgasındaki olaylar eşzamanlı kabul edilir."],
        )
    if left_time < right_time:
        return None
    review_only = repeated or complex_trace or history_incomplete
    limitations = []
    if repeated:
        limitations.append("Tekrarlanan olaylarda belge düzeyinde eşleştirme bulunmadığından olası sıra tersliği inceleme sinyalidir.")
    if complex_trace:
        limitations.append("İptal, tekrar veya değişiklik olayı görüldü; olayları belge düzeyinde eşleştirmek gerekir.")
    if history_incomplete:
        limitations.append("Sipariş başlangıcı izde görünmediğinden önceki olay geçmişi eksik olabilir.")
    return _finding(
        code, "medium" if review_only else "high",
        "review_signal" if review_only else "observed_deviation",
        explanation if not review_only else explanation + " Kayıt belge düzeyinde inceleme gerektirir.",
        observed, expected, limitations,
    )


def evaluate_case(case: dict, events: list[dict]) -> list[dict]:
    """Return typed findings from one full case record and its observed events.

    ``trace_complete`` is optional and defaults to false. It must come from a
    trusted extraction contract; it is never guessed from the events present.
    """
    if not isinstance(case, dict):
        raise TypeError("case must be a mapping")
    if not isinstance(events, list):
        raise TypeError("events must be a list of event mappings")
    prepared = []
    for event in events:
        if not isinstance(event, dict) or not event.get("activity"):
            continue
        item = dict(event)
        item["activity"] = str(item["activity"])
        item["_parsed_timestamp"] = _timestamp(item.get("timestamp"))
        prepared.append(item)
    by_activity: dict[str, list[dict]] = {}
    for event in prepared:
        by_activity.setdefault(event["activity"], []).append(event)
    for values in by_activity.values():
        values.sort(key=lambda event: (event["_parsed_timestamp"] is None,
                                       event["_parsed_timestamp"] or pd.Timestamp.max.tz_localize("UTC"),
                                       int(event.get("source_order", 0) or 0)))

    category = str(case.get("item_category", ""))
    goods_required = _bool(case.get("goods_receipt_required"))
    trace_complete = _bool(case.get("trace_complete", False))
    complex_trace = any(event["activity"] in COMPLEX_ACTIVITIES for event in prepared)
    findings = []
    ties: set[tuple[str, str]] = set()

    if prepared and not by_activity.get(PO):
        findings.append(_finding(
            "missing_purchase_order_start", "low", "review_signal",
            "Olay izinde satın alma kalemi oluşturma olayı görünmüyor; kapsam dışı başlangıç veya eksik geçmiş mümkün.",
            [_event_observation(event) for event in prepared[:3]],
            "Sipariş başlangıcı izde bulunmalı ya da başlangıcın kapsam dışında olduğu doğrulanmalı.",
            ["Başlangıç olayının yokluğu tek başına süreç ihlali kanıtı değildir."],
        ))

    has_order_start = bool(by_activity.get(PO))

    if category == AFTER and goods_required:
        item = _comparison(
            case, by_activity, GR, IR, "invoice_before_required_receipt",
            "Mal kabul (Record Goods Receipt) fatura girişinden önce olmalı.",
            "3-yollu, fatura mal kabulden sonra akışında fatura girişi mal kabulden önce kaydedilmiş.",
            complex_trace, not has_order_start, ties,
        )
        if item:
            findings.append(item)

    if category in GOODS_MATCH_FLOW and goods_required:
        item = _comparison(
            case, by_activity, GR, CI, "clear_before_required_receipt",
            "Gerekli mal kabul fatura kapatılmadan önce olmalı.",
            "Kapatma olayı gerekli mal kabul olayından önce kaydedilmiş.", complex_trace, not has_order_start, ties,
        )
        if item:
            findings.append(item)

    if category in NORMAL_INVOICE_FLOW:
        item = _comparison(
            case, by_activity, IR, CI, "clear_before_invoice_receipt",
            "Fatura girişi fatura kapatılmadan önce olmalı.",
            "Kapatma olayı fatura girişinden önce kaydedilmiş.", complex_trace, not has_order_start, ties,
        )
        if item:
            findings.append(item)

    clear_events = by_activity.get(CI, [])
    invoice_events = by_activity.get(IR, [])
    goods_events = by_activity.get(GR, [])
    if clear_events and category in GOODS_MATCH_FLOW and goods_required and not goods_events:
        complete = trace_complete and has_order_start and not complex_trace
        findings.append(_finding(
            "clear_without_required_receipt", "high" if complete else "medium",
            "observed_deviation" if complete else "review_signal",
            "Fatura kapatma görülüyor ancak gerekli mal kabul olayı bu tam izde bulunmuyor." if complete
            else "Fatura kapatma görülüyor ancak mal kabul olayı bu izde yok; eksik geçmiş veya iptal olabilir.",
            [_event_observation(event) for event in clear_events],
            "Mal kabul olayı görünür olmalı; iz tam değilse dış belge/geçmiş doğrulanmalı.",
            ([] if complete else ["İz tamlığı ve olay iptalleri doğrulanmadan olay yokluğu kesin bulgu değildir."]),
        ))
    if clear_events and category in NORMAL_INVOICE_FLOW and not invoice_events:
        complete = trace_complete and has_order_start and not complex_trace
        findings.append(_finding(
            "clear_without_invoice_receipt", "high" if complete else "medium",
            "observed_deviation" if complete else "review_signal",
            "Fatura kapatma görülüyor ancak fatura girişi bu tam izde bulunmuyor." if complete
            else "Fatura kapatma görülüyor ancak fatura girişi bu izde yok; eksik geçmiş veya ayrı kayıt mümkün.",
            [_event_observation(event) for event in clear_events],
            "Fatura girişi kapatmadan önce görünür olmalı; iz tam değilse kaynak belge doğrulanmalı.",
            ([] if complete else ["İz tamlığı ve iptal/sonraki fatura olayları doğrulanmadan olay yokluğu kesin bulgu değildir."]),
        ))
    if category == CONSIGNMENT and (invoice_events or clear_events):
        matched = invoice_events + clear_events
        findings.append(_finding(
            "consignment_invoice_activity", "medium", "review_signal",
            "Konsinye kaleminde fatura/kapatma olayı görünüyor; bu kategori için PO düzeyindeki fatura ayrı süreçte ele alınır.",
            [_event_observation(event) for event in matched],
            "Konsinye faturası PO düzeyinde beklenmez; kalem ve ayrı fatura süreci çapraz kontrol edilmeli.",
            ["Kayıt ilişkisi ve ayrı konsinye süreci olmadan otomatik ihlal sonucu çıkarılamaz."],
        ))
    return findings
