import joblib
import numpy as np
import pandas as pd

from sales_invoices.price_levels_v3 import SupportedPriceLevels


def _line(invoice, price=10.0, quantity=2.0, stock="12345", row=None, date="2010-01-01 10:00:00"):
    return {
        "row_id": row or f"{invoice}:1", "invoice_id": invoice, "stock_code": stock,
        "description": "Widget", "quantity": quantity, "invoice_date": pd.Timestamp(date),
        "unit_price": price, "customer_id": "42", "country": "United Kingdom",
    }


def _train_levels():
    return pd.DataFrame([
        *[_line(f"R{i:03d}", price=10.0) for i in range(24)],
        *[_line(f"W{i:03d}", price=20.0) for i in range(24)],
    ])


def test_recurring_retail_and_wholesale_levels_are_both_supported():
    model = SupportedPriceLevels().fit(_train_levels())
    lines = pd.DataFrame([_line("test-retail", 10.0), _line("test-wholesale", 20.0)])

    scores = model.score_lines(lines)

    assert scores.price_supported.tolist() == [True, True]
    assert scores.price_nonconformity.tolist() == [0.0, 0.0]
    assert scores.context_price.tolist() == [10.0, 20.0]
    assert scores.price_context_level.tolist() == ["sku_quantity", "sku_quantity"]
    assert scores.price_support_invoices.tolist() == [24, 24]
    assert scores.price_context_invoices.tolist() == [48, 48]
    assert scores.price_reference_method.tolist() == ["recurring_level", "recurring_level"]


def test_novel_double_price_has_log_distance_to_nearest_recurring_level():
    model = SupportedPriceLevels().fit(_train_levels())
    scores = model.score_lines(pd.DataFrame([_line("novel", 40.0)]))

    row = scores.iloc[0]
    assert row.price_supported
    assert row.context_price == row.price_lower == row.price_upper == 20.0
    assert np.isclose(row.price_nonconformity, np.log(2.0))
    assert row.price_nonconformity > np.log(1.15)


def test_quantity_band_falls_back_to_supported_sku_context():
    train = pd.DataFrame([
        *[_line(f"Q2-{i}", price=10.0, quantity=2.0) for i in range(10)],
        *[_line(f"Q8-{i}", price=10.0, quantity=8.0) for i in range(10)],
    ])
    model = SupportedPriceLevels().fit(train)

    scores = model.score_lines(pd.DataFrame([
        _line("new-q2", price=10.0, quantity=2.0),
        _line("new-q8", price=10.0, quantity=8.0),
    ]))

    assert scores.price_context_level.tolist() == ["sku", "sku"]
    assert scores.price_support_invoices.tolist() == [20, 20]
    assert scores.price_nonconformity.tolist() == [0.0, 0.0]


def test_unknown_sku_returns_and_nonpositive_rows_remain_unsupported():
    model = SupportedPriceLevels().fit(_train_levels())
    lines = pd.DataFrame([
        _line("unknown", price=10.0, stock="99999X"),
        _line("C-return", price=10.0, quantity=-2.0),
        _line("A-adjustment", price=10.0, quantity=2.0),
        _line("zero-price", price=0.0),
        _line("service", price=10.0, stock="POST"),
    ])

    scores = model.score_lines(lines)

    assert scores.price_supported.tolist() == [False] * len(lines)
    assert scores.price_nonconformity.isna().all()
    assert scores.context_price.isna().all()
    assert scores.price_context_level.tolist() == ["unsupported"] * len(lines)
    assert scores.price_context_invoices.tolist() == [0] * len(lines)
    assert scores.price_reference_method.tolist() == ["unsupported"] * len(lines)


def test_exact_fractional_price_is_not_rounded():
    exact = 1.23456789
    train = pd.DataFrame([_line(f"F{i}", price=exact) for i in range(20)])
    model = SupportedPriceLevels().fit(train)
    scores = model.score_lines(pd.DataFrame([_line("fractional", price=exact)]))

    assert scores.iloc[0].context_price == exact
    assert scores.iloc[0].price_nonconformity == 0.0


def test_distinct_invoice_support_ignores_repeated_duplicate_rows():
    rows = [_line(f"D{i}", price=10.0) for i in range(19)]
    rows.extend(_line("D0", price=10.0, row=f"D0-copy-{i}") for i in range(50))
    model = SupportedPriceLevels().fit(pd.DataFrame(rows))

    score = model.score_lines(pd.DataFrame([_line("new", 10.0)])).iloc[0]

    assert not score.price_supported
    assert np.isnan(score.price_nonconformity)
    assert score.price_context_level == "unsupported"


def test_unlevelled_context_uses_invoice_weighted_median_with_support():
    train = pd.DataFrame([_line(f"U{i}", price=10.0 + i) for i in range(20)])
    model = SupportedPriceLevels().fit(train)
    score = model.score_lines(pd.DataFrame([_line("new", 20.0)])).iloc[0]

    assert score.price_supported
    assert score.context_price == 19.5
    assert score.price_support_invoices == 20
    assert score.price_context_invoices == 20
    assert score.price_reference_method == "invoice_median_fallback"
    assert np.isfinite(score.price_nonconformity)


def test_training_is_nonmutating_and_serialized_model_reproduces_scores(tmp_path):
    train = _train_levels()
    original = train.copy(deep=True)
    model = SupportedPriceLevels().fit(train)
    lines = pd.DataFrame([_line("test", 30.0, row="test:original")])
    before = lines.copy(deep=True)
    expected = model.score_lines(lines)
    path = tmp_path / "price_levels.joblib"
    joblib.dump(model, path)
    restored = joblib.load(path)
    actual = restored.score_lines(lines)

    pd.testing.assert_frame_equal(train, original)
    pd.testing.assert_frame_equal(lines, before)
    pd.testing.assert_frame_equal(actual, expected)
    assert restored.policy == model.policy
    assert "training partition only" in model.policy["fit_timing"]
