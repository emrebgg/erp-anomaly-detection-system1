import json

from procurement.analysis import AFTER, BEFORE, CONSIGNMENT, PO, GR, IR, CI
from procurement.recognition import evaluate_case


def case(category=AFTER, goods_receipt_required=True, trace_complete=True):
    return {"item_category": category, "goods_receipt_required": goods_receipt_required,
            "trace_complete": trace_complete}


def event(activity, hour, event_id=None, **extra):
    return {"activity": activity, "timestamp": f"2020-01-01T{hour:02d}:00:00Z",
            "event_id": event_id or f"{activity}:{hour}", **extra}


def test_invoice_before_gr_is_valid_in_before_gr_category():
    findings = evaluate_case(case(BEFORE), [event(PO, 1), event(IR, 2), event(GR, 3), event(CI, 4)])
    assert not [f for f in findings if f["evidence_status"] == "observed_deviation"]
    assert not findings


def test_invoice_before_gr_is_deviation_only_in_after_gr_category():
    findings = evaluate_case(case(AFTER), [event(PO, 1), event(IR, 2), event(GR, 3), event(CI, 4)])
    assert [f["code"] for f in findings] == ["invoice_before_required_receipt"]
    assert findings[0]["evidence_status"] == "observed_deviation"
    assert findings[0]["source_event_ids"] == [f"{GR}:3", f"{IR}:2"]


def test_equal_timestamps_never_create_observed_sequence_claim():
    findings = evaluate_case(case(AFTER), [event(PO, 1), event(GR, 2), event(IR, 2), event(CI, 3)])
    assert len(findings) == 1
    assert findings[0]["code"] == "simultaneous_timing"
    assert findings[0]["evidence_status"] == "review_signal"


def test_repeated_and_reversal_events_downgrade_ordering_to_review():
    repeated = evaluate_case(case(AFTER), [event(PO, 1), event(GR, 3), event(IR, 2),
                                            event(IR, 2, "IR:2b"), event(CI, 4)])
    assert repeated[0]["evidence_status"] == "review_signal"
    reversed_trace = evaluate_case(case(AFTER), [event(PO, 1), event(IR, 2), event(GR, 3),
                                                  event("Cancel Invoice Receipt", 4), event(CI, 5)])
    assert all(f["evidence_status"] == "review_signal" for f in reversed_trace)


def test_absence_requires_explicit_complete_trace_and_order_start():
    events = [event(PO, 1), event(CI, 4)]
    incomplete = evaluate_case(case(trace_complete=False), events)
    complete = evaluate_case(case(trace_complete=True), events)
    assert {f["code"]: f["evidence_status"] for f in incomplete} == {
        "clear_without_required_receipt": "review_signal",
        "clear_without_invoice_receipt": "review_signal",
    }
    assert {f["code"]: f["evidence_status"] for f in complete} == {
        "clear_without_required_receipt": "observed_deviation",
        "clear_without_invoice_receipt": "observed_deviation",
    }
    without_start = evaluate_case(case(trace_complete=True), [event(CI, 4)])
    assert all(f["evidence_status"] == "review_signal" for f in without_start)


def test_two_way_does_not_require_receipt_and_consignment_stays_review_signal():
    two_way = evaluate_case(case("2-way match", goods_receipt_required=False),
                            [event(PO, 1), event(IR, 2), event(CI, 3)])
    assert not two_way
    consignment = evaluate_case(case(CONSIGNMENT), [event(PO, 1), event(IR, 2), event(CI, 3)])
    assert len(consignment) == 1
    assert consignment[0]["code"] == "consignment_invoice_activity"
    assert consignment[0]["evidence_status"] == "review_signal"


def test_findings_are_json_primitives_with_stable_schema():
    finding = evaluate_case(case(AFTER), [event(PO, 1), event(IR, 2), event(GR, 3), event(CI, 4)])[0]
    assert set(finding) == {"code", "title", "severity", "evidence_status", "explanation",
                            "source_event_ids", "observed", "expected", "limitations"}
    json.dumps(finding, allow_nan=False)
