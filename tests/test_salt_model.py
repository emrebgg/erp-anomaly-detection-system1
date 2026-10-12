import numpy as np
import pandas as pd
import pytest

from salt_audit.features import prepare_orders
from salt_audit.model import (
    NUMERIC,
    SalesProfiles,
    calibrate,
    categories,
    fit_model,
    flag_scores,
    score_batches,
)


def _source_tables(headers_dates=None, item_dates=None):
    headers_dates = headers_dates or ["2018-12-30", "2018-12-31", "2019-01-02", "2020-02-01"]
    item_dates = item_dates or [
        ["2018-12-31"],
        ["2018-12-31", "2019-01-02"],
        ["2019-01-03"],
        ["2020-02-02"],
    ]
    headers = pd.DataFrame({
        "SALESDOCUMENT": [101, 102, 103, 104],
        "CREATIONTIMESTAMP": headers_dates,
        "SALESDOCUMENTTYPE": ["TA"] * 4,
        "SALESORGANIZATION": ["SO"] * 4,
        "TRANSACTIONCURRENCY": ["EUR"] * 4,
        "CUSTOMERPAYMENTTERMS": ["N30"] * 4,
        "SHIPPINGCONDITION": ["01"] * 4,
    })
    item_rows = []
    next_id = 1001
    for document, dates in zip(headers.SALESDOCUMENT, item_dates):
        for offset, date in enumerate(dates):
            item_rows.append({
                "ID": next_id,
                "SALESDOCUMENT": document,
                "CREATIONTIMESTAMP": date,
                "PRODUCT": f"P{offset}",
                "PLANT": 0,
                "SHIPPINGPOINT": 0,
                "SOLDTOPARTY": 1,
                "SHIPTOPARTY": 1,
                "BILLTOPARTY": 1,
                "PAYERPARTY": 1,
            })
            next_id += 1
    items = pd.DataFrame(item_rows)
    customers = pd.DataFrame({"CUSTOMER": [1], "ADDRESSID": [20]})
    addresses = pd.DataFrame({"ADDRESSID": [20]})
    return headers, items, customers, addresses


def _training_frame(n=80):
    rng = np.random.default_rng(19)
    frame = pd.DataFrame(index=pd.RangeIndex(n))
    for offset, column in enumerate(NUMERIC):
        frame[column] = 1.0 + offset + rng.normal(0, 0.05, n)
    frame["SALESDOCUMENTTYPE"] = ["TA"] * (n - 5) + ["RA"] * 5
    frame["SALESORGANIZATION"] = ["SO1"] * n
    frame["TRANSACTIONCURRENCY"] = ["EUR"] * n
    frame["CUSTOMERPAYMENTTERMS"] = ["N30"] * n
    frame["SHIPPINGCONDITION"] = ["01"] * n
    frame["customer_id"] = ["0"] * n
    return frame


def test_complete_order_availability_keeps_boundary_spanning_order_outside_windows():
    headers, items, customers, addresses = _source_tables()
    orders, orphan_items = prepare_orders(headers, items, customers, addresses)
    by_doc = orders.set_index("SALESDOCUMENT")

    assert by_doc.loc[101, "partition"] == "train"
    assert by_doc.loc[102, "partition"] == "outside_window"
    assert by_doc.loc[102, "item_count"] == 2
    assert by_doc.loc[102, "available_at"] == pd.Timestamp("2019-01-02")
    assert by_doc.loc[103, "partition"] == "validation"
    assert by_doc.loc[104, "partition"] == "test"
    assert orphan_items.empty


def test_profiles_are_train_fitted_and_new_cohort_uses_global_fallback():
    train = _training_frame()
    profiles = SalesProfiles().fit(train)
    center_before = profiles.center.copy()
    scale_before = profiles.scale.copy()
    cohort_centers_before = profiles.cohort_center.copy(deep=True)

    validation = train.iloc[[0]].copy()
    validation.loc[:, "SALESDOCUMENTTYPE"] = "UNSEEN"
    validation.loc[:, "SALESORGANIZATION"] = "NEW_ORG"
    validation.loc[:, "TRANSACTIONCURRENCY"] = "ZZZ"
    validation.loc[:, NUMERIC] = 10_000
    _, score_before, _ = profiles.transform(validation)
    details = profiles.cohort_details(validation)
    _, score_after, _ = profiles.transform(validation)

    np.testing.assert_array_equal(profiles.center, center_before)
    np.testing.assert_array_equal(profiles.scale, scale_before)
    pd.testing.assert_frame_equal(profiles.cohort_center, cohort_centers_before)
    np.testing.assert_array_equal(score_before, score_after)
    assert details["support"].tolist() == [0]
    np.testing.assert_array_equal(details["center"][0], center_before)
    np.testing.assert_array_equal(details["scale"][0], scale_before)


def test_categorical_codes_remain_categories_and_zero_is_not_missing():
    frame = pd.DataFrame({
        "PLANT": pd.Series([0, 1, pd.NA], dtype="Int64"),
        "SHIPPINGCONDITION": pd.Series([0, pd.NA, 1], dtype="Int64"),
    })
    encoded = categories(frame, ["PLANT", "SHIPPINGCONDITION"])
    assert encoded.iloc[0, 0] == "0"
    assert encoded.iloc[1, 1] == "<MISSING>"
    assert encoded.iloc[0, 1] == "0"
    assert encoded.iloc[1, 0] == "1"

    train = _training_frame()
    train["PLANT"] = 0
    bundle = fit_model(train)
    predictors, _, _ = bundle["profiles"].transform(train.iloc[:3])
    assert predictors.shape == (3, len(NUMERIC) + 2)
    assert "PLANT" not in bundle["features"]


def test_score_batches_match_single_batch_predictions():
    train = _training_frame()
    bundle = fit_model(train)
    expected = score_batches(train, bundle, batch_size=len(train))
    actual = score_batches(train, bundle, batch_size=7)
    pd.testing.assert_frame_equal(actual, expected, check_exact=True)


def test_equal_validation_ties_do_not_flag_the_whole_population():
    scores = pd.DataFrame({key: np.ones(200) for key in ("isolation_forest", "cohort", "relationships")})
    thresholds = calibrate(scores)
    flags = flag_scores(scores, thresholds)
    assert all(value == 1.0 for value in thresholds.values())
    assert int(flags.to_numpy().sum()) == 0
    assert not flags.to_numpy().any()


@pytest.mark.parametrize("table,key", [
    ("headers", "SALESDOCUMENT"),
    ("items", "ID"),
    ("customers", "CUSTOMER"),
    ("addresses", "ADDRESSID"),
])
@pytest.mark.parametrize("malformation", ["duplicate", "missing"])
def test_malformed_primary_keys_fail(table, key, malformation):
    tables = list(_source_tables())
    frame = tables[{"headers": 0, "items": 1, "customers": 2, "addresses": 3}[table]].copy()
    if malformation == "duplicate":
        if len(frame) == 1:
            frame = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)
        else:
            frame.loc[frame.index[-1], key] = frame.iloc[0][key]
    else:
        frame.loc[frame.index[-1], key] = None
    tables[{"headers": 0, "items": 1, "customers": 2, "addresses": 3}[table]] = frame
    with pytest.raises(ValueError, match="primary key"):
        prepare_orders(*tables)


def test_model_contract_has_no_fake_fraud_or_outcome_labels():
    bundle = fit_model(_training_frame())
    assert bundle["fit_labels_used"] is False
    assert not {"fraud_labels", "outcome_labels", "y_train", "target_vector", "fraud_classifier"} & set(bundle)
    assert "isolation_forest" in bundle
    assert "profiles" in bundle


def test_copied_header_time_diagnostics_cannot_change_sales_model_scores():
    train = _training_frame()
    bundle = fit_model(train)
    before = score_batches(train, bundle)
    changed = train.copy()
    changed['log_span_hours'] = 1000.0
    changed['log_header_item_gap_hours'] = 1000.0
    after = score_batches(changed, bundle)
    pd.testing.assert_frame_equal(before, after)
