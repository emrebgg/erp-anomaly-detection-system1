import pandas as pd

from procurement.analysis import AFTER, BEFORE, GR, IR, CI, PO
from procurement.recognition_v3 import evaluate_case
from procurement.recognition_benchmark_v3 import _edit, _source_audit, _type_metrics


def ev(event_id, activity, timestamp, source_order=0):
    return {"event_id": event_id, "activity": activity, "timestamp": timestamp,
            "source_order": source_order}


def test_ordered_repeated_events_do_not_create_blanket_review_noise():
    findings = evaluate_case({"item_category": AFTER, "goods_receipt_required": True}, [
        ev("po", PO, "2020-01-01T00:00:00Z"),
        ev("gr-1", GR, "2020-01-02T00:00:00Z"), ev("gr-2", GR, "2020-01-03T00:00:00Z"),
        ev("ir", IR, "2020-01-04T00:00:00Z"),
        ev("ci-1", CI, "2020-01-05T00:00:00Z"), ev("ci-2", CI, "2020-01-06T00:00:00Z"),
    ])
    assert findings == []


def test_repeated_events_with_earliest_order_inversion_are_review_only():
    findings = evaluate_case({"item_category": AFTER, "goods_receipt_required": True}, [
        ev("po", PO, "2020-01-01T00:00:00Z"),
        ev("gr-1", GR, "2020-01-03T00:00:00Z"), ev("gr-2", GR, "2020-01-04T00:00:00Z"),
        ev("ir", IR, "2020-01-02T00:00:00Z"), ev("ci", CI, "2020-01-05T00:00:00Z"),
    ])
    assert len(findings) == 1
    assert findings[0]["code"] == "invoice_before_required_receipt"
    assert findings[0]["evidence_status"] == "review_signal"


def test_missing_order_start_downgrades_simple_reversed_timing():
    findings = evaluate_case({"item_category": AFTER, "goods_receipt_required": True}, [
        ev("ir", IR, "2020-01-01T00:00:00Z"), ev("gr", GR, "2020-01-02T00:00:00Z"),
    ])
    assert {item["evidence_status"] for item in findings} == {"review_signal"}
    assert "missing_purchase_order_start" in {item["code"] for item in findings}
    assert "invoice_before_required_receipt" in {item["code"] for item in findings}


def test_after_gr_category_without_goods_receipt_flag_is_not_applied():
    findings = evaluate_case({"item_category": AFTER, "goods_receipt_required": False}, [
        ev("po", PO, "2020-01-01T00:00:00Z"), ev("ir", IR, "2020-01-02T00:00:00Z"),
        ev("gr", GR, "2020-01-03T00:00:00Z"),
    ])
    assert not [x for x in findings if x["code"] == "invoice_before_required_receipt"]


def test_unseen_removal_intervention_has_expected_event_edit():
    original = [ev("po", PO, "2020-01-01T00:00:00Z"), ev("gr", GR, "2020-01-02T00:00:00Z"),
                ev("ir", IR, "2020-01-03T00:00:00Z"), ev("ci", CI, "2020-01-04T00:00:00Z")]
    edited, changes = _edit(original, "remove_invoice_receipt_unseen_type")
    assert [row["activity"] for row in edited] == [PO, GR, CI]
    assert changes[0]["event_ids"] == ["ir"]
    finding = evaluate_case({"item_category": AFTER, "goods_receipt_required": True,
                             "trace_complete": True}, edited)
    assert [row["code"] for row in finding if row["evidence_status"] == "observed_deviation"] == [
        "clear_without_invoice_receipt"]


def test_exact_type_metrics_do_not_hide_wrong_rule_code():
    metrics = _type_metrics([{"scenario": "delete_ir", "expected_codes": ["clear_without_invoice_receipt"],
                              "predicted_codes": ["clear_without_required_receipt"]}])
    assert metrics["expected_code_recall"] == 0
    assert metrics["expected_code_precision"] == 0
    assert metrics["missed_code_fn"] == 1
    assert metrics["unexpected_code_fp"] == 1


def test_full_source_audit_keeps_missing_history_as_review_signal(tmp_path):
    cases = pd.DataFrame([
        {"case_id": "absence", "purchase_document": "doc-a", "item_category": AFTER,
         "goods_receipt_required": True},
        {"case_id": "ordering", "purchase_document": "doc-b", "item_category": AFTER,
         "goods_receipt_required": True},
    ])
    events = pd.DataFrame([
        {"case_id": "absence", "event_id": "a-po", "activity": PO,
         "timestamp": pd.Timestamp("2020-01-01", tz="UTC"), "source_order": 0},
        {"case_id": "absence", "event_id": "a-ci", "activity": CI,
         "timestamp": pd.Timestamp("2020-01-02", tz="UTC"), "source_order": 1},
        {"case_id": "ordering", "event_id": "o-po", "activity": PO,
         "timestamp": pd.Timestamp("2020-01-01", tz="UTC"), "source_order": 0},
        {"case_id": "ordering", "event_id": "o-ir", "activity": IR,
         "timestamp": pd.Timestamp("2020-01-02", tz="UTC"), "source_order": 1},
        {"case_id": "ordering", "event_id": "o-gr", "activity": GR,
         "timestamp": pd.Timestamp("2020-01-03", tz="UTC"), "source_order": 2},
    ])
    report = _source_audit(tmp_path, tmp_path, cases, events)
    queue = pd.read_parquet(tmp_path / "source_findings.parquet").set_index("case_id")
    assert report["records"] == 2
    assert report["records_with_review_signal"] == 1
    assert report["records_with_observed_deviation"] == 1
    assert queue.loc["absence", "status"] == "review_signal"
    assert queue.loc["ordering", "status"] == "observed_deviation"
    assert report["source_examples"] >= 2
