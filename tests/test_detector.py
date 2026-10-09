import pandas as pd
import numpy as np
import pytest
from sales_audit.synthetic import generate_partition
from sales_audit.detector import prepare, validate_input, tune_threshold, FEATURES


@pytest.fixture
def frames():
    t, e, _ = generate_partition("test", 100, 42, "2026-07-01")
    return t, e


def test_services_and_approved_discounts_are_not_process_violations(frames):
    t, e = frames
    t.loc[0, ["shipment_required", "discount_approved"]] = [False, True]
    t.loc[0, "discount_rate"] = .30
    e = e[~((e.case_id == t.loc[0, "case_id"]) & (e.activity == "shipment_recorded"))]
    prepared, _, _, _ = prepare(t, e)
    assert not prepared.loc[0, "shipment_missing"]
    assert not prepared.loc[0, "unauthorized_discount"]


def test_missing_shipment_and_prebilling_exception(frames):
    t, e = frames
    t.loc[0, ["shipment_required", "prebilling_allowed", "case_closed"]] = [True, False, True]
    e = e[~((e.case_id == t.loc[0, "case_id"]) & e.activity.isin(["shipment_recorded", "order_cancelled"]))]
    prepared, _, _, _ = prepare(t, e)
    assert prepared.loc[0, "shipment_missing"]
    t.loc[0, "prebilling_allowed"] = True
    assert not prepare(t, e)[0].loc[0, "shipment_missing"]


def test_duplicate_transport_event_does_not_change_features(frames):
    t, e = frames
    original = prepare(t, e)[2]
    replayed = prepare(t, pd.concat([e, e.iloc[[0]]], ignore_index=True))[2]
    pd.testing.assert_frame_equal(original, replayed)


def test_conflicting_event_id_is_rejected(frames):
    t, e = frames
    retry = e.iloc[[0]].copy()
    retry["activity"] = "unexpected"
    with pytest.raises(ValueError, match="çelişkili"):
        validate_input(t, pd.concat([e, retry], ignore_index=True))


def test_labels_never_enter_features(frames):
    t, e = frames
    original = prepare(t, e)[2]
    t["is_anomaly"] = 1
    t["scenario"] = "secret_label"
    result = prepare(t, e)[2]
    assert list(result.columns) == FEATURES
    pd.testing.assert_frame_equal(original, result)


def test_threshold_can_suppress_all_scores():
    cutoff, info = tune_threshold(np.array([0, 0, 1, 1]), np.array([.1, .2, .8, .9]))
    assert .2 < cutoff <= .8
    assert info["precision_target_met"]


def test_invalid_boolean_rejected(frames):
    t, e = frames
    t["case_closed"] = "unknown"
    with pytest.raises(ValueError, match="case_closed"):
        prepare(t, e)


def test_duplicate_invoice_scoped_to_company_and_year(frames):
    t, e = frames
    t.loc[0:1, "invoice_number"] = "SHARED"
    t.loc[0:1, "company_id"] = "A"
    t.loc[0:1, "fiscal_year"] = 2026
    assert prepare(t, e)[0].loc[0:1, "duplicate_invoice"].all()
    t.loc[1, "company_id"] = "B"
    assert not prepare(t, e)[0].loc[0:1, "duplicate_invoice"].any()
