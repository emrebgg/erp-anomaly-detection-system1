import numpy as np
import pandas as pd
import pytest

from sales_invoices.price_calibration_v3 import InvoicePriceCalibration, MIN_EFFECT


def _scores(values, supported=None, lines_per_invoice=None):
    supported = supported or [True] * len(values)
    lines_per_invoice = lines_per_invoice or [1] * len(values)
    rows = []
    for invoice_no, (value, is_supported, count) in enumerate(zip(values, supported, lines_per_invoice)):
        for line_no in range(count):
            rows.append({
                "row_id": f"I{invoice_no}:{line_no}", "invoice_id": f"I{invoice_no}",
                "price_supported": is_supported, "price_nonconformity": value,
            })
    return pd.DataFrame(rows)


def _baseline(scores, flagged_ids=()):
    return pd.DataFrame({
        "invoice_id": list(dict.fromkeys(scores.invoice_id)),
        "flagged": [invoice in set(flagged_ids) for invoice in dict.fromkeys(scores.invoice_id)],
    })


def test_primary_budget_uses_strict_cutoff_and_alerts_at_most_integer_capacity():
    scores = _scores(np.arange(100, dtype=float) / 100)
    calibrator = InvoicePriceCalibration(budget=0.01).fit(scores, _baseline(scores))

    result = calibrator.score(scores)

    assert result.price_context_flag.sum() == 1
    assert result.loc[result.price_context_flag, "invoice_id"].tolist() == ["I99"]
    assert calibrator.thresholds["1"] == pytest.approx(0.98)
    assert "not FPR" in calibrator.policy["interpretation"]


def test_ties_underfill_capacity_and_all_zero_scores_respect_effect_floor():
    tied = _scores([0.0] * 95 + [1.0] * 5)
    model = InvoicePriceCalibration(0.01).fit(tied, _baseline(tied))
    tied_result = model.score(tied)
    assert tied_result.price_context_flag.sum() == 0
    assert model.thresholds["1"] == 1.0

    zeros = _scores([0.0] * 100)
    zero_model = InvoicePriceCalibration(0.01).fit(zeros, _baseline(zeros))
    zero_result = zero_model.score(zeros)
    assert zero_result.price_context_flag.sum() == 0
    assert zero_model.thresholds["1"] == pytest.approx(MIN_EFFECT)


def test_small_population_has_zero_integer_capacity():
    scores = _scores(np.linspace(0.0, 2.0, 20))
    model = InvoicePriceCalibration(0.01).fit(scores, _baseline(scores))

    assert model.thresholds["1"] == pytest.approx(2.0)
    assert model.score(scores).price_context_flag.sum() == 0


def test_small_line_count_bucket_falls_back_to_pooled_calibration_cutoff():
    values = np.linspace(0.0, 2.49, 250)
    line_counts = [1] * 199 + [2] * 51
    scores = _scores(values, lines_per_invoice=line_counts)
    model = InvoicePriceCalibration(0.01).fit(scores, _baseline(scores))

    bucket = next(item for item in model.policy["buckets"] if item["bucket"] == "1")
    assert bucket["calibration_invoices"] == 199
    assert bucket["global_fallback"] is True
    assert model.thresholds["1"] == model.thresholds["2-5"]


def test_only_baseline_unflagged_supported_invoices_set_threshold():
    scores = _scores(np.arange(100, dtype=float) / 100)
    flagged = {f"I{i}" for i in range(90, 100)}
    model = InvoicePriceCalibration(0.1).fit(scores, _baseline(scores, flagged))

    assert model.policy["calibration_invoices"] == 90
    assert model.thresholds["1"] == pytest.approx(0.8)
    result = model.score(scores)
    assert result.loc[result.invoice_id.eq("I99"), "price_context_flag"].all()


def test_no_supported_calibration_abstains_and_serializes_null_cutoffs():
    scores = _scores([np.nan] * 3, supported=[False] * 3)
    model = InvoicePriceCalibration(0.01).fit(scores, _baseline(scores))

    assert all(np.isinf(value) for value in model.thresholds.values())
    assert all(item["threshold"] is None for item in model.policy["buckets"])
    result = model.score(scores)
    assert not result.price_context_flag.any()
    assert result.price_context_threshold.isna().all()


def test_test_scores_do_not_refit_threshold_and_line_order_is_preserved():
    calibration = _scores(np.arange(100, dtype=float) / 100)
    model = InvoicePriceCalibration(0.01).fit(calibration, _baseline(calibration))
    frozen = dict(model.thresholds)
    test = pd.DataFrame([
        {"row_id": "last", "invoice_id": "test-b", "price_supported": True,
         "price_nonconformity": 1.0},
        {"row_id": "first", "invoice_id": "test-a", "price_supported": True,
         "price_nonconformity": 0.5},
    ])
    original = test.copy(deep=True)

    result = model.score(test)

    assert result.row_id.tolist() == ["last", "first"]
    assert result.price_context_flag.tolist() == [True, False]
    assert model.thresholds == frozen
    pd.testing.assert_frame_equal(test, original)


def test_document_aggregation_uses_max_supported_score_and_count_bucket():
    scores = pd.DataFrame([
        {"row_id": "a1", "invoice_id": "A", "price_supported": True, "price_nonconformity": 0.1},
        {"row_id": "a2", "invoice_id": "A", "price_supported": False, "price_nonconformity": np.nan},
        *[{"row_id": f"b{i}", "invoice_id": "B", "price_supported": True,
           "price_nonconformity": i / 10} for i in range(3)],
        {"row_id": "c1", "invoice_id": "C", "price_supported": False, "price_nonconformity": np.nan},
    ])

    docs = InvoicePriceCalibration.documents(scores)

    assert docs.invoice_id.tolist() == ["A", "B", "C"]
    assert docs.price_nonconformity_max.tolist()[:2] == pytest.approx([0.1, 0.2])
    assert docs.price_supported_line_count.tolist() == [1, 3, 0]
    assert docs.price_count_bucket.tolist() == ["1", "2-5", "unsupported"]


def test_supported_missing_score_is_rejected():
    scores = _scores([np.nan])
    with pytest.raises(ValueError, match="cannot be missing"):
        InvoicePriceCalibration.documents(scores)
