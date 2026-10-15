import pandas as pd

from sales_invoices.guardrails_v2 import GlobalInvoiceGuards


def _lines(invoice_id="I1", quantity=1.0, price=1.0, stock="12345", date="2011-01-01 10:00:00",
           description="Widget"):
    return pd.DataFrame([{
        "row_id": f"{invoice_id}:1", "invoice_id": invoice_id, "stock_code": stock,
        "description": description, "quantity": quantity, "unit_price": price,
        "invoice_date": date, "customer_id": "42", "country": "United Kingdom",
    }])


def _documents(lines, findings=None, flagged=False, score=0.25, channels=None):
    return pd.DataFrame([{
        "invoice_id": str(lines.iloc[0].invoice_id), "findings": list(findings or []),
        "channels": list(channels or []), "flagged": flagged, "score": score,
        "structural_count": sum(item.get("severity") == "high" for item in (findings or [])),
    }])


def _train(rows=100):
    records = []
    for number in range(rows):
        records.append({
            "row_id": f"T{number}", "invoice_id": f"T{number}", "stock_code": "12345",
            "description": "Widget", "quantity": 1.0, "unit_price": 1.0,
            "invoice_date": "2010-01-01 10:00:00", "customer_id": "42", "country": "UK",
        })
    return pd.DataFrame(records)


def test_unknown_sku_extreme_is_fallback_review_and_inputs_are_unchanged():
    train = _train()
    guards = GlobalInvoiceGuards().fit(train)
    lines = _lines("I-new", quantity=1000, price=1000, stock="77777")
    docs = _documents(lines)
    original_findings = list(docs.iloc[0].findings)

    enriched = guards.enrich(docs, lines)

    assert enriched.iloc[0].flagged
    assert enriched.iloc[0].score >= 0.995
    assert {item["code"] for item in enriched.iloc[0].findings} >= {
        "global_quantity_extreme", "global_line_value_extreme"
    }
    assert "company_context" in enriched.iloc[0].channels
    assert enriched.iloc[0].context_unsupported_extreme_count == 1
    assert docs.iloc[0].findings == original_findings
    assert lines.iloc[0].quantity == 1000


def test_thresholds_are_fitted_only_from_training_and_use_strict_comparison():
    guards = GlobalInvoiceGuards().fit(_train())
    frozen = (guards.quantity_threshold, guards.line_value_threshold)
    test_line = _lines("I-test", quantity=1e12, price=1e12, stock="99999")
    guards.score(_documents(test_line), test_line)
    assert (guards.quantity_threshold, guards.line_value_threshold) == frozen

    constant = GlobalInvoiceGuards().fit(_train(rows=30))
    same_as_train = _lines("I-constant", quantity=1, price=1)
    result = constant.score(_documents(same_as_train), same_as_train).iloc[0]
    assert constant.quantity_threshold == 1
    assert constant.line_value_threshold == 1
    assert result.global_quantity_extreme_count == 0
    assert result.global_line_value_extreme_count == 0
    assert not result.flagged


def test_normal_negative_quantity_cancellation_is_not_called_an_anomaly():
    guards = GlobalInvoiceGuards().fit(_train())
    lines = _lines("C581484", quantity=-1, price=1)
    docs = _documents(lines)

    result = guards.score(docs, lines).iloc[0]

    assert not result.flagged
    assert result.global_quantity_extreme_count == 0
    assert result.global_line_value_extreme_count == 0


def test_observed_bad_debt_negative_price_is_exempt_from_global_value_guard():
    guards = GlobalInvoiceGuards().fit(_train())
    lines = _lines("A123", quantity=1, price=-1_000_000, description="Adjust bad debt")
    result = guards.score(_documents(lines), lines).iloc[0]

    assert result.global_line_value_extreme_count == 0
    assert not any(item["code"] == "global_line_value_extreme" for item in result.findings)


def test_same_day_minute_timestamp_variation_is_note_only_and_caller_is_unchanged():
    guards = GlobalInvoiceGuards().fit(_train())
    lines = pd.concat([
        _lines("I-time", date="2011-01-01 10:00:00"),
        _lines("I-time", date="2011-01-01 10:01:00").assign(row_id="I-time:2"),
    ], ignore_index=True)
    timestamp = {"code": "inconsistent_invoice_timestamp", "title": "date", "meaning": "old", "severity": "high"}
    docs = _documents(lines, findings=[timestamp], flagged=True, score=0.999, channels=["structural"])

    result = guards.score(docs, lines).iloc[0]

    codes = {item["code"] for item in result.findings}
    assert "inconsistent_invoice_timestamp" not in codes
    assert "minute_timestamp_variation" in codes
    assert result.structural_count == 0
    assert "structural" not in result.channels
    assert "data_quality" in result.channels
    assert not result.flagged
    assert docs.iloc[0].flagged
    assert docs.iloc[0].findings == [timestamp]


def test_cross_day_timestamp_discrepancy_remains_structural():
    guards = GlobalInvoiceGuards().fit(_train())
    lines = pd.concat([
        _lines("I-date", date="2011-01-01 10:00:00"),
        _lines("I-date", date="2011-01-15 10:00:00").assign(row_id="I-date:2"),
    ], ignore_index=True)
    timestamp = {"code": "inconsistent_invoice_timestamp", "title": "date", "meaning": "old", "severity": "high"}
    docs = _documents(lines, findings=[timestamp], flagged=True, score=0.999, channels=["structural"])

    result = guards.score(docs, lines).iloc[0]

    assert any(item["code"] == "inconsistent_invoice_timestamp" for item in result.findings)
    assert not any(item["code"] == "minute_timestamp_variation" for item in result.findings)
    assert result.structural_count == 1
    assert result.flagged
