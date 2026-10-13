import re

import pandas as pd
import pytest

from procurement.analysis import AFTER, CI, GR, IR, PO
from procurement.broad_benchmark import build_cases
from procurement.recognition_v3 import evaluate_case


def _source(count=80):
    cases = []
    events = []
    start = pd.Timestamp("2019-01-01T00:00:00Z")
    for index in range(count):
        case_id = f"real-{index:04d}"
        cases.append({
            "case_id": case_id,
            "item_category": AFTER,
            "goods_receipt_required": True,
            "gr_based_invoice": True,
            "purchase_document": f"po-{index}",
        })
        for order, (activity, hours) in enumerate(((PO, 0), (GR, 2), (IR, 4), (CI, 6))):
            events.append({
                "case_id": case_id,
                "event_id": f"source-event-{index}-{order}",
                "activity": activity,
                "timestamp": start + pd.Timedelta(days=index, hours=hours),
                "resource": f"user-{order}",
                "cumulative_net": float(order + 1),
                "source_order": order,
            })
    return pd.DataFrame(cases), pd.DataFrame(events)


def _family_cases(cases, family):
    return [case for case in cases if case["expectation"]["family"] == family]


def test_builder_returns_balanced_isolated_families_and_redacts_input_ids():
    reference, events = _source()
    generated = build_cases(reference, events, seed=10, per_family=4)
    family_counts = {}
    for item in generated:
        expectation = item["expectation"]
        family_counts[expectation["family"]] = family_counts.get(expectation["family"], 0) + 1
        raw = {**item["case"], **(item["events"][0] if item["events"] else {})}
        assert "family" not in raw and "expected_code" not in raw and "label" not in raw
        assert "source_case_id" not in raw
        assert re.fullmatch(r"[0-9a-f]{32}", item["case"]["case_id"])
        assert all(re.fullmatch(r"[0-9a-f]{32}", event["event_id"]) for event in item["events"])
    assert family_counts["unchanged_control"] == 8
    assert len(family_counts) == 12
    assert len(generated) == 8 + 11 * 4


def test_builder_is_deterministic_for_seed_and_changes_selection_for_other_seed():
    reference, events = _source()
    first = build_cases(reference, events, seed=731, per_family=2)
    repeated = build_cases(reference, events, seed=731, per_family=2)
    other = build_cases(reference, events, seed=732, per_family=2)
    assert first == repeated
    assert [item["case"]["case_id"] for item in first] != [item["case"]["case_id"] for item in other]


def test_ordering_and_missing_history_expectations_match_typed_rules():
    reference, events = _source()
    generated = build_cases(reference, events, per_family=4)
    for family, expected_code in (
        ("early_invoice_after_flow", "invoice_before_required_receipt"),
        ("clear_before_invoice", "clear_before_invoice_receipt"),
        ("missing_goods_history", "clear_without_required_receipt"),
        ("missing_invoice_history", "clear_without_invoice_receipt"),
    ):
        examples = _family_cases(generated, family)
        assert all(item["expectation"]["expected_code"] == expected_code for item in examples)
        for item in examples:
            findings = evaluate_case(item["case"], item["events"])
            assert expected_code in {finding["code"] for finding in findings}
            if family.startswith("missing_"):
                finding = next(finding for finding in findings if finding["code"] == expected_code)
                assert finding["evidence_status"] == "review_signal"


def test_relative_timing_families_preserve_order_and_apply_expected_gap():
    reference, events = _source()
    generated = build_cases(reference, events, per_family=3)
    source_events = events.set_index("case_id")
    for family, expected_gap in (("extended_middle_gap", pd.Timedelta(days=90)),
                                 ("compressed_middle_gap", pd.Timedelta(microseconds=1))):
        for item in _family_cases(generated, family):
            expectation = item["expectation"]
            raw = item["events"]
            source = source_events.loc[expectation["source_case_id"]].sort_values("timestamp")
            original = list(source.timestamp.drop_duplicates())
            changed = [pd.Timestamp(event["timestamp"]) for event in raw]
            changed_unique = sorted(set(changed))
            assert len(changed_unique) == len(original)
            assert [event["activity"] for event in raw] == [
                activity for _, activity in sorted(zip(source.timestamp, source.activity))
            ]
            old_gaps = [right - left for left, right in zip(original, original[1:])]
            new_gaps = [right - left for left, right in zip(changed_unique, changed_unique[1:])]
            selected = len(old_gaps) // 2
            assert new_gaps[selected] == expected_gap
            assert all(gap > pd.Timedelta(0) for gap in new_gaps)


def test_coverage_families_are_explicitly_described_and_naive_time_stays_naive():
    reference, events = _source()
    generated = build_cases(reference, events, per_family=2)
    expected = {
        "unknown_category_coverage": "unknown_category",
        "invalid_boolean_coverage": "invalid_boolean",
        "empty_log_coverage": "empty_log",
        "naive_time_coverage": "naive_timestamps",
    }
    for family, coverage in expected.items():
        examples = _family_cases(generated, family)
        assert len(examples) == 2
        for item in examples:
            assert item["expectation"]["kind"] == "coverage"
            assert item["expectation"]["expected_coverage"] == coverage
    assert _family_cases(generated, "unknown_category_coverage")[0]["case"]["item_category"] == "UNSEEN_PROCESS_CATEGORY"
    assert _family_cases(generated, "invalid_boolean_coverage")[0]["case"]["goods_receipt_required"] == "not-a-boolean"
    assert all(not item["events"] for item in _family_cases(generated, "empty_log_coverage"))
    naive = _family_cases(generated, "naive_time_coverage")[0]["events"][0]["timestamp"]
    assert not naive.endswith("Z") and "+" not in naive


def test_raises_when_a_required_source_family_is_too_small():
    reference, events = _source(count=3)
    with pytest.raises(ValueError, match="insufficient source cases"):
        build_cases(reference, events, per_family=2)

