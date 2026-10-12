from procurement.analysis import AFTER, GR, IR, CI, PO
from procurement.recognition_v2 import evaluate_case
from procurement.recognition_benchmark_v2 import _edit, _source_audit
import pandas as pd


def _event(event_id, activity, hour):
    return {"event_id": event_id, "activity": activity,
            "timestamp": f"2020-01-01T{hour:02d}:00:00+00:00", "source_order": hour}


def test_v2_messages_are_turkish_and_observed_order_remains_typed():
    events = [_event("po", PO, 1), _event("ir", IR, 2), _event("gr", GR, 3), _event("ci", CI, 4)]
    findings = evaluate_case({"item_category": AFTER, "goods_receipt_required": True,
                              "trace_complete": True}, events)
    assert findings[0]["code"] == "invoice_before_required_receipt"
    assert findings[0]["evidence_status"] == "observed_deviation"
    assert "invoice" not in findings[0]["explanation"].casefold() or "fatura" in findings[0]["explanation"].casefold()


def test_source_absence_is_review_signal_when_trace_completeness_is_unknown():
    findings = evaluate_case({"item_category": AFTER, "goods_receipt_required": True,
                              "trace_complete": False}, [_event("po", PO, 1), _event("ci", CI, 4)])
    assert {finding["code"]: finding["evidence_status"] for finding in findings} == {
        "clear_without_required_receipt": "review_signal",
        "clear_without_invoice_receipt": "review_signal",
    }


def test_heldout_remove_invoice_edit_and_review_controls_are_distinct():
    events = [_event("po", PO, 1), _event("gr", GR, 2), _event("ir", IR, 3), _event("ci", CI, 4)]
    edited, changes = _edit(events, "remove_invoice_receipt_unseen_type")
    assert [row["activity"] for row in edited] == [PO, GR, CI]
    assert changes[0]["event_ids"] == ["ir"]
    assert changes[0]["operation"] == "remove_event"
    unchanged, changes = _edit(events, "absent_history_review_control")
    assert unchanged == events
    assert changes == []


def test_source_audit_scans_full_fixture_and_does_not_promote_absence(tmp_path):
    cases = pd.DataFrame([
        {"case_id": "missing", "purchase_document": "doc-a", "item_category": AFTER,
         "goods_receipt_required": True},
        {"case_id": "order", "purchase_document": "doc-b", "item_category": AFTER,
         "goods_receipt_required": True},
    ])
    events = pd.DataFrame([
        {"case_id": "missing", "event_id": "m-po", "activity": PO,
         "timestamp": pd.Timestamp("2020-01-01", tz="UTC"), "source_order": 0},
        {"case_id": "missing", "event_id": "m-ci", "activity": CI,
         "timestamp": pd.Timestamp("2020-01-02", tz="UTC"), "source_order": 1},
        {"case_id": "order", "event_id": "o-po", "activity": PO,
         "timestamp": pd.Timestamp("2020-01-01", tz="UTC"), "source_order": 0},
        {"case_id": "order", "event_id": "o-ir", "activity": IR,
         "timestamp": pd.Timestamp("2020-01-02", tz="UTC"), "source_order": 1},
        {"case_id": "order", "event_id": "o-gr", "activity": GR,
         "timestamp": pd.Timestamp("2020-01-03", tz="UTC"), "source_order": 2},
        {"case_id": "order", "event_id": "o-ci", "activity": CI,
         "timestamp": pd.Timestamp("2020-01-04", tz="UTC"), "source_order": 3},
    ])
    report = _source_audit(tmp_path, tmp_path, cases, events)
    queue = pd.read_parquet(tmp_path / "source_findings.parquet").set_index("case_id")
    assert report["records"] == 2
    assert report["records_with_review_signal"] == 1
    assert report["records_with_observed_deviation"] == 1
    assert queue.loc["missing", "status"] == "review_signal"
    assert "clear_without_required_receipt" in queue.loc["missing", "codes"]
    assert "invoice_before_required_receipt" in queue.loc["order", "codes"]
    assert (tmp_path / "source_findings_examples.jsonl").is_file()
