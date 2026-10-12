from pathlib import Path

import pandas as pd

from procurement.analysis import AFTER, BEFORE, CI, GR, IR, PO
from procurement.recognition import evaluate_case
from procurement.recognition_benchmark import _choose_plan, _mutate


def test_document_assignment_is_disjoint_and_scenario_is_frozen_by_seed():
    def frame(prefix):
        return pd.DataFrame({
            "case_id": [f"{prefix}{i:03d}" for i in range(100)],
            "purchase_document": [f"{prefix}doc{i:03d}" for i in range(100)],
            "item_category": [AFTER if i % 2 == 0 else BEFORE for i in range(100)],
            "control_eligible": True, "control_flag": False,
            "po_count": 1, "goods_count": 1, "invoice_count": 1, "clear_count": 1,
            "time_tie_core": False, "first_po": pd.Timestamp("2018-01-01", tz="UTC"),
            "first_goods": pd.Timestamp("2018-01-02", tz="UTC"),
            "first_invoice": pd.Timestamp("2018-01-03", tz="UTC"),
            "first_clear": pd.Timestamp("2018-01-04", tz="UTC"),
            "snapshot_spread_ratio": 0.0,
        })

    splits = {"train": frame("a"), "test": frame("b")}
    one = _choose_plan(splits)
    two = _choose_plan(splits)
    assert one == two
    train_docs = {row["purchase_document"] for row in one["assignments"]["train"]}
    test_docs = {row["purchase_document"] for row in one["assignments"]["test"]}
    assert train_docs.isdisjoint(test_docs)
    assert sum(r["scenario"] != "reference_consistent_control" for r in one["assignments"]["test"]) == 25


def test_controlled_trace_edits_trigger_only_their_typed_rule():
    events = [
        {"event_id": "po", "activity": PO, "timestamp": "2020-01-01T00:00:00+00:00", "source_order": 0},
        {"event_id": "gr", "activity": GR, "timestamp": "2020-01-03T00:00:00+00:00", "source_order": 1},
        {"event_id": "ir", "activity": IR, "timestamp": "2020-01-04T00:00:00+00:00", "source_order": 2},
        {"event_id": "ci", "activity": CI, "timestamp": "2020-01-05T00:00:00+00:00", "source_order": 3},
    ]
    case = {"item_category": AFTER, "goods_receipt_required": True, "trace_complete": True}
    removed_gr, _ = _mutate(events, "remove_goods_receipt")
    findings = evaluate_case(case, removed_gr)
    assert {f["code"] for f in findings if f["evidence_status"] == "observed_deviation"} == {
        "clear_without_required_receipt"}
    moved_ir, changes = _mutate(events, "invoice_before_goods_receipt")
    findings = evaluate_case(case, moved_ir)
    assert [f["code"] for f in findings if f["evidence_status"] == "observed_deviation"] == [
        "invoice_before_required_receipt"]
    assert changes[0]["operation"] == "move_event_before"


def test_before_gr_invoice_order_is_valid_control():
    events = [
        {"event_id": "po", "activity": PO, "timestamp": "2020-01-01T00:00:00+00:00", "source_order": 0},
        {"event_id": "ir", "activity": IR, "timestamp": "2020-01-02T00:00:00+00:00", "source_order": 1},
        {"event_id": "gr", "activity": GR, "timestamp": "2020-01-03T00:00:00+00:00", "source_order": 2},
        {"event_id": "ci", "activity": CI, "timestamp": "2020-01-04T00:00:00+00:00", "source_order": 3},
    ]
    findings = evaluate_case({"item_category": BEFORE, "goods_receipt_required": True,
                              "trace_complete": True}, events)
    assert not findings
