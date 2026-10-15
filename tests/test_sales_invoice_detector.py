import numpy as np
import pandas as pd

from sales_invoices.detector import InvoiceDetector


def _lines(invoice_id, *, quantity=1.0, unit_price=10.0, stock="22001", customer="customer-1",
           country="United Kingdom", date="2020-01-01", count=1, row_prefix=None,
           description=None):
    prefix = row_prefix or invoice_id
    return [{
        "row_id": f"{prefix}-{index}", "invoice_id": invoice_id,
        "stock_code": stock, "description": description or f"Product {stock}",
        "quantity": quantity, "unit_price": unit_price,
        "invoice_date": pd.Timestamp(date), "customer_id": customer,
        "country": country,
    } for index in range(count)]


def _training(count=30):
    rows = []
    for index in range(count):
        rows.extend(_lines(
            f"train-{index}", quantity=1 + (index % 4), unit_price=9 + (index % 3),
            stock="22001", customer=f"customer-{index % 5}", date=f"2020-01-{1 + index % 20:02d}",
        ))
    return pd.DataFrame(rows)


def test_benign_negative_quantity_cancellation_is_not_structural():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", quantity=1 + i % 2, unit_price=10) for i in range(12)), [])
    ))
    docs, _ = detector.score(pd.DataFrame(_lines("C-return-1", quantity=-2, unit_price=10)))
    row = docs.iloc[0]
    assert row.is_cancellation
    assert row.document_kind == "cancellation"
    assert row.total_gbp == -20
    assert row.structural_count == 0
    assert not row.flagged
    assert "cancellation_positive_quantity" not in {item["code"] for item in row.findings}


def test_zero_prices_missing_customers_and_duplicate_lines_are_not_hard_findings():
    rows = _lines("invoice-1", unit_price=0, customer="", count=2)
    rows[1]["row_id"] = "different-row-id"
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), [])
    ))
    docs, _ = detector.score(pd.DataFrame(rows))
    row = docs.iloc[0]
    assert row.structural_count == 0
    assert row.repeated_line_count == 1
    assert row.customer_id == ""
    assert {finding["severity"] for finding in row.findings} == {"review"}
    assert {
        "zero_unit_price", "missing_customer", "repeated_line"
    } <= {finding["code"] for finding in row.findings}
    assert "statistical_outlier" in {finding["code"] for finding in row.findings}


def test_hard_structure_findings_cover_conflicting_headers_and_negative_price():
    rows = _lines("invoice-1", unit_price=-5, date="2020-01-01")
    rows.extend(_lines("invoice-1", unit_price=10, customer="customer-2", country="France", date="2020-01-02"))
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), [])
    ))
    docs, _ = detector.score(pd.DataFrame(rows))
    row = docs.iloc[0]
    codes = {finding["code"] for finding in row.findings}
    assert row.structural_count == 4
    assert row.flagged
    assert {
        "negative_unit_price", "multiple_customers", "multiple_countries",
        "inconsistent_invoice_timestamp",
    } <= codes


def test_negative_price_in_bad_debt_adjustment_is_review_not_hard_error():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), [])
    ))
    docs, _ = detector.score(pd.DataFrame(_lines(
        "A506401", unit_price=-53594.36, stock="22001", description=" Adjust Bad Debt ", date="2020-01-01"
    )))
    row = docs.iloc[0]
    finding = next(item for item in row.findings if item["code"] == "negative_price_review")
    assert row.document_kind == "observed_adjustment"
    assert row.structural_count == 0
    assert finding["severity"] == "review"
    assert "negative_unit_price" not in {item["code"] for item in row.findings}


def test_negative_price_in_ordinary_sale_remains_hard_finding():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), [])
    ))
    docs, _ = detector.score(pd.DataFrame(_lines("S-001", unit_price=-5)))
    row = docs.iloc[0]
    assert row.document_kind == "sale"
    assert row.structural_count == 1
    assert "negative_unit_price" in {item["code"] for item in row.findings}


def test_a_prefix_without_observed_bad_debt_description_is_not_exempt():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), [])
    ))
    docs, _ = detector.score(pd.DataFrame(_lines("A-OTHER", unit_price=-5, stock="22001", description="Manual adjustment")))
    row = docs.iloc[0]
    assert row.document_kind == "adjustment_candidate"
    assert row.structural_count == 1
    assert "negative_unit_price" in {item["code"] for item in row.findings}


def test_negative_price_on_nonmerchandise_service_code_is_review_only():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), [])
    ))
    docs, _ = detector.score(pd.DataFrame(_lines("SVC-CREDIT", unit_price=-5, stock="AMAZONFEE")))
    row = docs.iloc[0]
    assert row.structural_count == 0
    assert "negative_price_review" in {item["code"] for item in row.findings}
    assert "negative_unit_price" not in {item["code"] for item in row.findings}


def test_c_prefix_with_positive_quantity_is_structural():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), [])
    ))
    docs, _ = detector.score(pd.DataFrame(_lines("C-credit", quantity=1, unit_price=10)))
    codes = {finding["code"] for finding in docs.iloc[0].findings}
    assert "cancellation_positive_quantity" in codes
    assert docs.iloc[0].structural_count == 1
    assert docs.iloc[0].flagged


def test_context_uses_only_training_positive_quantity_positive_price_lines():
    train = pd.DataFrame(sum((
        _lines(f"train-{i}", stock="22001", quantity=2 if i < 20 else -100,
               unit_price=10 if i < 20 else 1000) for i in range(22)
    ), []))
    calibration = pd.DataFrame(sum((_lines(f"cal-{i}", stock="22001", unit_price=10) for i in range(10)), []))
    detector = InvoiceDetector().fit(train, calibration)
    assert np.isclose(detector.price_context["22001"][0], 10.0)
    assert detector.price_context["22001"][1] == 20
    assert detector.quantity_context["22001"] == (2.0, 20)
    docs, evidence = detector.score(pd.DataFrame(_lines("test", stock="22001", quantity=20, unit_price=100)))
    assert evidence.iloc[0].price_history_count == 20
    assert np.isclose(evidence.iloc[0].price_ratio, 10)
    assert np.isclose(evidence.iloc[0].quantity_ratio, 10)
    assert evidence.iloc[0].quantity > evidence.iloc[0].quantity_upper_bound
    codes = {finding["code"] for finding in docs.iloc[0].findings}
    assert {"product_price_deviation", "product_quantity_deviation"} <= codes
    assert docs.iloc[0].flagged
    assert "product_context" in docs.iloc[0].channels
    assert docs.iloc[0].score >= 0.995


def test_moderate_price_and_subthreshold_bulk_are_not_context_findings():
    train = _training()
    calibration = pd.DataFrame(sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), []))
    detector = InvoiceDetector().fit(train, calibration)
    lines = pd.DataFrame(
        _lines("moderate", stock="22001", unit_price=15)
        + _lines("bulk", stock="22001", quantity=19, unit_price=10)
    )
    docs, _ = detector.score(lines)
    for _, row in docs.iterrows():
        codes = {finding["code"] for finding in row.findings}
        assert "product_price_deviation" not in codes
        assert "product_quantity_deviation" not in codes


def test_adjustment_and_service_stock_codes_do_not_receive_merchandise_context():
    train = pd.DataFrame(sum((_lines(f"train-{i}", stock="22001") for i in range(25)), []))
    calibration = pd.DataFrame(sum((_lines(f"cal-{i}", stock="22001") for i in range(10)), []))
    detector = InvoiceDetector().fit(train, calibration)
    docs, evidence = detector.score(pd.DataFrame(_lines("fee", stock="AMAZONFEE", unit_price=5000)))
    assert np.isnan(evidence.iloc[0].unit_price_reference)
    assert np.isnan(evidence.iloc[0].price_ratio)
    assert "product_price_deviation" not in {item["code"] for item in docs.iloc[0].findings}


def test_statistical_queue_flag_has_readable_score_and_threshold_finding():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(sum(
        (_lines(f"cal-{i}", quantity=1 + i % 2, unit_price=10) for i in range(12)), []
    )))
    unusual = pd.DataFrame(_lines("large", stock="UNKNOWN", quantity=100000, unit_price=100000, count=20))
    docs, _ = detector.score(unusual)
    row = docs.iloc[0]
    assert row.flagged
    assert row.structural_count == 0
    finding = next(item for item in row.findings if item["code"] == "statistical_outlier")
    assert "IsolationForest" in finding["meaning"]
    assert "kalibrasyon eşiği" in finding["meaning"]
    assert "statistical" in row.channels


def test_unknown_stock_has_no_fabricated_context_ratio():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", unit_price=10) for i in range(12)), [])
    ))
    docs, evidence = detector.score(pd.DataFrame(_lines("unknown", stock="NEW", unit_price=10000)))
    assert np.isnan(evidence.iloc[0].unit_price_reference)
    assert np.isnan(evidence.iloc[0].price_ratio)
    assert docs.iloc[0].price_ratio_max == 1
    assert "product_price_deviation" not in {item["code"] for item in docs.iloc[0].findings}


def test_constant_calibration_scores_never_flag_ties():
    detector = InvoiceDetector().fit(_training(), pd.DataFrame(
        sum((_lines(f"cal-{i}", quantity=1, unit_price=10) for i in range(10)), [])
    ))
    score, _ = detector.score(pd.DataFrame(_lines("same", quantity=1, unit_price=10)))
    assert not bool(score.iloc[0].flagged)
    assert detector.policy["calibration_threshold"] > 0
