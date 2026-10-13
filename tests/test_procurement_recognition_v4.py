import json
import numpy as np

from procurement.analysis import AFTER, BEFORE, GR, IR, CI, PO
from procurement.recognition_v4 import inspect_case


def ev(event_id, activity, timestamp, source_order=0):
    return {"event_id": event_id, "activity": activity, "timestamp": timestamp,
            "source_order": source_order}


def case(**updates):
    value = {"item_category": AFTER, "goods_receipt_required": True}
    value.update(updates)
    return value


def test_empty_trace_is_explicitly_empty_not_clean():
    result = inspect_case(case(), [])
    assert result["findings"] == []
    assert result["coverage"]["status"] == "empty"
    assert "all_event_based_checks" in result["coverage"]["unavailable_checks"]
    assert result["coverage"]["no_findings_does_not_prove_normality"] is True


def test_unknown_category_is_unsupported_and_does_not_run_business_rules():
    result = inspect_case(case(item_category="mystery flow"), [ev("0", PO, "2020-01-01Z")])
    assert result["coverage"]["status"] == "unsupported"
    assert result["coverage"]["unavailable_checks"] == ["category_specific_process_checks"]
    assert "unsupported_or_missing_category" in {item["code"] for item in result["coverage"]["issues"]}


def test_missing_or_unknown_required_metadata_does_not_suppress_partial_checks():
    events = [ev("po", PO, "2020-01-01T00:00:00Z"), ev("ci", CI, "2020-01-02T00:00:00Z")]
    for value, issue_code in [(None, "missing_goods_receipt_required"), ("sometimes", "unknown_goods_receipt_required")]:
        result = inspect_case(case(goods_receipt_required=value), events)
        assert result["coverage"]["status"] == "partial"
        assert "goods_receipt_dependent_checks" in result["coverage"]["unavailable_checks"]
        assert issue_code in {item["code"] for item in result["coverage"]["issues"]}
        assert "clear_without_invoice_receipt" in {item["code"] for item in result["findings"]}


def test_invalid_event_shapes_and_duplicate_ids_are_visible_and_json_safe():
    result = inspect_case(case(), [None, {"activity": "", "timestamp": "bad"},
                                   ev(0, PO, "not-a-date", "broken-order"),
                                   ev(0, GR, "2020-01-02T00:00:00Z")])
    codes = {item["code"] for item in result["coverage"]["issues"]}
    assert {"invalid_event_mapping", "invalid_activity", "invalid_timestamp", "invalid_source_order",
            "duplicate_event_id"} <= codes
    assert result["coverage"]["status"] == "invalid"
    json.dumps(result, allow_nan=False)


def test_naive_timestamp_downgrades_chronology_to_review_signal():
    result = inspect_case(case(), [ev("po", PO, "2020-01-01T00:00:00Z"),
                                   ev("ir", IR, "2020-01-02T00:00:00"),
                                   ev("gr", GR, "2020-01-03T00:00:00Z")])
    assert "timezone_unspecified" in {item["code"] for item in result["coverage"]["issues"]}
    chronology = [item for item in result["findings"] if item["code"] == "invoice_before_required_receipt"]
    assert chronology and chronology[0]["evidence_status"] == "review_signal"


def test_mixed_timezone_repeated_events_report_ambiguity_without_crashing():
    result = inspect_case(case(), [ev("po", PO, "2020-01-01T00:00:00Z"),
                                  ev("gr1", GR, "2020-01-02T00:00:00Z"),
                                  ev("gr2", GR, "2020-01-04T00:00:00"),
                                  ev("ir", IR, "2020-01-03T00:00:00Z"),
                                  ev("ci", CI, "2020-01-05T00:00:00Z")])
    assert result["coverage"]["status"] == "partial"
    codes = {item["code"] for item in result["coverage"]["issues"]}
    assert {"timezone_unspecified", "repeated_event_order_ambiguous"} <= codes


def test_repeated_benign_events_remain_finding_free_without_blanket_warning():
    result = inspect_case(case(), [ev("po", PO, "2020-01-01T00:00:00Z"),
                                  ev("gr1", GR, "2020-01-02T00:00:00Z"),
                                  ev("gr2", GR, "2020-01-03T00:00:00Z"),
                                  ev("ir", IR, "2020-01-04T00:00:00Z"),
                                  ev("ci", CI, "2020-01-05T00:00:00Z")])
    assert result["findings"] == []
    assert not [item for item in result["coverage"]["issues"]
                if item["code"] == "repeated_event_order_ambiguous"]
    assert result["coverage"]["status"] == "assessed"


def test_repeated_events_with_hidden_inversion_are_partial_even_if_minima_pass():
    result = inspect_case(case(), [ev("po", PO, "2020-01-01T00:00:00Z"),
                                   ev("gr1", GR, "2020-01-02T00:00:00Z"),
                                   ev("gr2", GR, "2020-01-05T00:00:00Z"),
                                   ev("ir", IR, "2020-01-03T00:00:00Z"),
                                   ev("ci", CI, "2020-01-06T00:00:00Z")])
    assert not [item for item in result["findings"] if item["code"] == "invoice_before_required_receipt"]
    assert result["coverage"]["status"] == "partial"
    assert "repeated_event_order_ambiguous" in {item["code"] for item in result["coverage"]["issues"]}


def test_case_trace_complete_cannot_override_explicit_history_flag():
    events = [ev("po", PO, "2020-01-01T00:00:00Z"), ev("ci", CI, "2020-01-02T00:00:00Z")]
    result = inspect_case(case(trace_complete=True), events, history_complete=False)
    absence = [item for item in result["findings"] if item["code"] == "clear_without_required_receipt"]
    assert absence and absence[0]["evidence_status"] == "review_signal"


def test_numpy_boolean_metadata_is_normalized_and_honored():
    result = inspect_case(case(goods_receipt_required=np.bool_(True)), [
        ev("po", PO, "2020-01-01T00:00:00Z"), ev("ir", IR, "2020-01-02T00:00:00Z"),
        ev("gr", GR, "2020-01-03T00:00:00Z"), ev("ci", CI, "2020-01-04T00:00:00Z")])
    assert result["coverage"]["status"] == "assessed"
    assert not result["coverage"]["unavailable_checks"]


def test_skipped_activity_cannot_leave_an_absence_finding_definitive():
    result = inspect_case(case(trace_complete=True), [
        ev("po", PO, "2020-01-01T00:00:00Z"), ev("ci", CI, "2020-01-02T00:00:00Z"),
        ev("bad", "", "2020-01-03T00:00:00Z")], history_complete=True)
    absence = [item for item in result["findings"] if item["code"] == "clear_without_required_receipt"]
    assert absence and absence[0]["evidence_status"] == "review_signal"
    assert result["coverage"]["status"] == "invalid"


def test_missing_timestamp_elsewhere_cannot_support_definitive_absence():
    result = inspect_case(case(), [ev("po", PO, "2020-01-01T00:00:00Z"),
                                   ev("ci", CI, "2020-01-02T00:00:00Z"),
                                   ev("other", "Change Price", None)], history_complete=True)
    absence = [item for item in result["findings"] if item["code"] == "clear_without_required_receipt"]
    assert absence and absence[0]["evidence_status"] == "review_signal"


def test_id_zero_is_a_valid_identifier_and_supported_output_is_finite():
    result = inspect_case(case(goods_receipt_required=1), [ev(0, PO, "2020-01-01T00:00:00Z"),
                                                           ev(1, IR, "2020-01-02T00:00:00Z"),
                                                           ev(2, GR, "2020-01-03T00:00:00Z"),
                                                           ev(3, CI, "2020-01-04T00:00:00Z")])
    assert result["coverage"]["status"] == "assessed"
    assert json.loads(json.dumps(result, allow_nan=False))["rule_version"].endswith("v4")


def test_ordering_inversion_still_reaches_legacy_finding_with_supported_context():
    result = inspect_case(case(), [ev("po", PO, "2020-01-01T00:00:00Z"),
                                  ev("ir", IR, "2020-01-02T00:00:00Z"),
                                  ev("gr", GR, "2020-01-03T00:00:00Z"),
                                  ev("ci", CI, "2020-01-04T00:00:00Z")])
    finding = [item for item in result["findings"] if item["code"] == "invoice_before_required_receipt"]
    assert finding and finding[0]["evidence_status"] == "observed_deviation"
