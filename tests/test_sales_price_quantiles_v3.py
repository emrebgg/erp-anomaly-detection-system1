import pickle

import numpy as np
import pandas as pd
import pytest

from sales_invoices.price_quantiles_v3 import ConditionalPriceQuantiles


def _rows(n=24):
    rows = []
    for i in range(n):
        rows.append({
            "row_id": f"r{i}", "invoice_id": f"I{i:04d}", "stock_code": "23123",
            "description": "item", "quantity": 1 + (i % 3),
            "unit_price": 2.0 + (i % 5) * 0.1,
            "invoice_date": pd.Timestamp("2010-01-01") + pd.Timedelta(days=i),
            "customer_id": None if i == 0 else f"C{i % 4}",
            "country": "UK" if i % 2 else "",
        })
    return pd.DataFrame(rows)


def _model():
    return ConditionalPriceQuantiles(iterations=8, depth=3, thread_count=1)


def test_fit_uses_distinct_invoice_support_and_scores_only_supported_sales():
    train = _rows()
    # Exact duplicate rows cannot inflate support.
    train = pd.concat([train, train.iloc[[0]]], ignore_index=True)
    model = _model().fit(train)
    assert model.support_invoices == {"23123": 24}

    score = _rows(1)
    score.loc[0, ["row_id", "invoice_id"]] = ["known", "known"]
    extra = score.iloc[0].copy()
    extra["row_id"], extra["invoice_id"], extra["stock_code"] = "unknown", "unknown", "99999"
    extra2 = score.iloc[0].copy()
    extra2["row_id"], extra2["invoice_id"], extra2["stock_code"] = "cancel", "C123", "23123"
    extra3 = score.iloc[0].copy()
    extra3["row_id"], extra3["invoice_id"], extra3["quantity"] = "return", "return", -1
    result = model.score_lines(pd.DataFrame([score.iloc[0], extra, extra2, extra3]))
    assert result.price_supported.tolist() == [True, False, False, False]
    assert result.price_context_level.tolist() == ["conditional_quantile", "unsupported", "unsupported", "unsupported"]
    assert result.loc[1:, "price_nonconformity"].isna().all()
    assert result.loc[1:, "context_price"].isna().all()
    assert result.price_support_invoices.tolist() == [24, 0, 0, 0]
    assert result.loc[0, "price_lower"] <= result.loc[0, "context_price"] <= result.loc[0, "price_upper"]


def test_quantile_crossing_is_repaired_and_nonconformity_uses_ordered_bounds():
    model = _model().fit(_rows())

    class Prediction:
        def __init__(self, value):
            self.value = value

        def predict(self, frame):
            return np.full(len(frame), self.value)

    model.lower_model = Prediction(np.log(4.0))
    model.upper_model = Prediction(np.log(2.0))
    row = _rows(1)
    row.loc[0, "unit_price"] = 3.0
    result = model.score_lines(row).iloc[0]
    assert result.price_lower == pytest.approx(2.0)
    assert result.price_upper == pytest.approx(4.0)
    assert result.context_price == pytest.approx(np.sqrt(8.0))
    assert result.price_nonconformity == pytest.approx(0.0)


def test_model_serialization_preserves_scores_and_training_only_fit():
    training = _rows()
    model = _model().fit(training)
    test = _rows(2)
    before = model.score_lines(test)
    restored = pickle.loads(pickle.dumps(model))
    after = restored.score_lines(test)
    pd.testing.assert_frame_equal(before, after)
    # Scoring extreme values does not mutate the fitted training support.
    test.loc[0, "unit_price"] = 50000
    restored.score_lines(test)
    assert restored.support_invoices == {"23123": 24}


def test_fit_rejects_data_without_supported_product_history():
    with pytest.raises(ValueError, match="20 distinct training invoices"):
        _model().fit(_rows(19))
