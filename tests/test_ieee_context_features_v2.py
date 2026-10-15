import json

import numpy as np
import pandas as pd
import pytest

from ieee_benchmark.context_features_v2 import NewContextFeatures, PREFIX, REFERENCE_GROUPS


def _frame():
    return pd.DataFrame({"TransactionDT": [86400., 90000., 2 * 86400., 3 * 86400.],
                         "TransactionAmt": [10., 20., 40., 99.125],
                         "card1": [1., 1., 1., 2.], "card2": [2., 2., 2., 3.],
                         "card3": [3., 3., 3., 4.], "card5": [5., 5., 5., 6.],
                         "addr1": [100., 100., 100., 200.],
                         "P_emaildomain": ["a.com", "a.com", "a.com", None],
                         "D1": [1., 1., 2., 3.], "D2": [0., np.nan, 1., 2.],
                         "unused": [np.nan] * 4}, index=pd.Index([10, 11, 12, 13], name="row_id"))


def test_context_arithmetic_excludes_raw_time_and_preserves_train_fitted_schema():
    frame = _frame()
    original = frame.copy(deep=True)
    builder = NewContextFeatures()
    result = builder.fit_transform(frame)
    pd.testing.assert_frame_equal(frame, original)
    assert "TransactionDT" not in result
    assert result[PREFIX + "observed_hour"].tolist() == [0, 1, 0, 0]
    assert result[PREFIX + "relative_weekday"].tolist() == [1, 1, 2, 3]
    assert result[PREFIX + "amount_log1p"].tolist() == pytest.approx(np.log1p(frame.TransactionAmt))
    assert result[PREFIX + "amount_cent_fraction"].tolist() == [0, 0, 0, 12.5]
    assert result[PREFIX + "offset_D1"].tolist() == pytest.approx([0, 1 / 24, 0, 0])
    assert np.isnan(result.loc[11, PREFIX + "offset_D2"])
    assert result[PREFIX + "floor_offset_D1"].tolist() == [0, 0, 0, 0]
    assert builder.dropped_columns_ == ["unused"]
    assert builder.output_columns_ == list(result.columns)
    assert PREFIX + "card1_addr1" in builder.categorical
    assert "freq__" + PREFIX + "card1_addr1" in result
    assert not set(builder.categorical) & {PREFIX + "amount_mean__" + name for name in REFERENCE_GROUPS}


def test_training_amount_references_leave_out_current_amount_and_singleton_has_no_reference():
    builder = NewContextFeatures()
    result = builder.fit_transform(_frame())
    for name in REFERENCE_GROUPS:
        assert result[PREFIX + "amount_count__" + name].tolist() == [2, 2, 2, 0]
        assert result[PREFIX + "amount_mean__" + name].iloc[:3].tolist() == [30, 25, 15]
        assert result[PREFIX + "amount_std__" + name].iloc[:3].tolist() == [10, 15, 5]
        assert np.isnan(result.loc[13, PREFIX + "amount_mean__" + name])
        assert np.isnan(result.loc[13, PREFIX + "amount_std__" + name])


def test_transform_uses_only_frozen_training_references_not_future_amounts_or_counts():
    builder = NewContextFeatures()
    train = _frame()
    builder.fit_transform(train)
    future = pd.concat([train.iloc[[0]]] * 20, ignore_index=True).set_axis(range(100, 120))
    future.TransactionAmt = 1_000_000.
    snapshots = {name: stats.copy(deep=True) for name, stats in builder.amount_references_.items()}
    counts = {name: dict(values) for name, values in builder.base_.frequency_maps_.items()}
    result = builder.transform(future)
    for name in REFERENCE_GROUPS:
        assert (result[PREFIX + "amount_count__" + name] == 3).all()
        assert result[PREFIX + "amount_mean__" + name].tolist() == pytest.approx([70 / 3] * 20)
        assert result[PREFIX + "amount_std__" + name].tolist() == pytest.approx([np.std([10, 20, 40], ddof=0)] * 20)
        pd.testing.assert_frame_equal(builder.amount_references_[name], snapshots[name])
    assert builder.base_.frequency_maps_ == counts
    one = builder.transform(future.iloc[[0]])
    pd.testing.assert_series_equal(one.iloc[0], result.iloc[0])


def test_unseen_composite_has_zero_count_and_nan_statistics_even_when_repeated_in_future():
    builder = NewContextFeatures()
    builder.fit_transform(_frame())
    future = _frame().iloc[:2].copy().set_axis([100, 101])
    future.card1 = 999.
    result = builder.transform(future)
    for name in REFERENCE_GROUPS:
        assert result[PREFIX + "amount_count__" + name].tolist() == [0, 0]
        assert result[PREFIX + "amount_mean__" + name].isna().all()
        assert result[PREFIX + "amount_std__" + name].isna().all()
        assert (result["freq__" + PREFIX + name] == 0).all()


def test_missing_amount_contributes_no_reference_and_does_not_remove_others():
    frame = _frame()
    frame.loc[11, "TransactionAmt"] = np.nan
    builder = NewContextFeatures()
    result = builder.fit_transform(frame)
    name = REFERENCE_GROUPS[0]
    assert result[PREFIX + "amount_count__" + name].tolist() == [1, 2, 1, 0]
    assert result[PREFIX + "amount_mean__" + name].iloc[:3].tolist() == [40, 25, 10]
    assert result[PREFIX + "amount_std__" + name].iloc[:3].tolist() == [0, 15, 0]


def test_crosses_escape_delimiters_types_and_genuine_missing_without_sentinel_collision():
    frame = pd.DataFrame({"TransactionDT": [86400.] * 7, "TransactionAmt": [1.] * 7,
                          "card1": ["a|b", "a", None, "__MISSING__", "x", "x", "x"],
                          "addr1": ["c", "b|c", "v", "v", None, np.nan, pd.NA]})
    result = NewContextFeatures().fit_transform(frame)
    values = result[PREFIX + "card1_addr1"]
    assert values.iloc[0] != values.iloc[1]
    assert values.iloc[2] != values.iloc[3]
    assert values.iloc[4] == values.iloc[5] == values.iloc[6]
    assert json.loads(values.iloc[2])[0] is None
    assert json.loads(values.iloc[3])[0] == ["s", "__MISSING__"]


def test_numeric_integer_float_and_signed_zero_components_are_canonical():
    frame = pd.DataFrame({"TransactionDT": [86400.] * 4, "TransactionAmt": [1.] * 4,
                          "card1": pd.Series([1, 1., -0., 0], dtype=object), "addr1": [2.] * 4})
    result = NewContextFeatures().fit_transform(frame)
    keys = result[PREFIX + "card1_addr1"]
    assert keys.iloc[0] == keys.iloc[1]
    assert keys.iloc[2] == keys.iloc[3]


def test_relative_cycle_and_offset_are_literal_arithmetic_not_calendar_labels():
    frame = _frame().iloc[:2].copy()
    frame.TransactionDT = [8 * 86400. + 12 * 3600., 9 * 86400. + 30 * 60.]
    frame.D1 = [1.5, -2.]
    result = NewContextFeatures().fit_transform(frame)
    assert result[PREFIX + "relative_weekday"].tolist() == [1, 2]
    assert result[PREFIX + "observed_hour"].tolist() == [12, .5]
    assert result[PREFIX + "offset_D1"].tolist() == pytest.approx([7, 11 + .5 / 24])
    assert result[PREFIX + "floor_offset_D1"].tolist() == [7, 11]


@pytest.mark.parametrize("column,values", [("TransactionDT", [np.nan, 1, 2, 3]),
    ("TransactionDT", [0, -1, 2, 3]), ("TransactionDT", [0, np.inf, 2, 3]),
    ("TransactionDT", [False, True, True, False]), ("TransactionAmt", [0, -1, 2, 3]),
    ("TransactionAmt", [0, np.inf, 2, 3]), ("D1", [0, np.inf, 2, 3])])
def test_invalid_numeric_inputs_are_rejected(column, values):
    frame = _frame()
    frame[column] = values
    with pytest.raises(ValueError):
        NewContextFeatures().fit_transform(frame)


def test_labels_ids_generated_collisions_schema_and_bad_indices_are_rejected():
    frame = _frame()
    for name in ["isFraud", "TransactionID", "ctx__collision", "freq__collision"]:
        with pytest.raises(ValueError):
            NewContextFeatures().fit_transform(frame.assign(**{name: 1}))
    for invalid in [frame.set_axis([1, 1, 2, 3]), frame.set_axis([1, None, 2, 3])]:
        with pytest.raises(ValueError, match="index"):
            NewContextFeatures().fit_transform(invalid)
    builder = NewContextFeatures()
    builder.fit_transform(frame)
    with pytest.raises(ValueError, match="columns and order"):
        builder.transform(frame[frame.columns[::-1]])
    with pytest.raises(ValueError, match="already fitted"):
        builder.fit_transform(frame)


def test_unfitted_empty_and_missing_optional_d_components():
    frame = pd.DataFrame({"TransactionDT": [1., 2.], "TransactionAmt": [1., 2.]})
    builder = NewContextFeatures()
    with pytest.raises(ValueError, match="before transform"):
        builder.transform(frame)
    with pytest.raises(ValueError, match="training rows"):
        builder.fit_transform(frame.iloc[:0])
    result = builder.fit_transform(frame)
    assert PREFIX + "offset_D1" not in result
    assert PREFIX + "floor_offset_D1" in builder.dropped_columns_
    assert builder.transform(frame.iloc[:0]).empty


def test_allnull_raw_column_remains_dropped_when_populated_later():
    builder = NewContextFeatures()
    builder.fit_transform(_frame())
    future = _frame().iloc[[0]].copy()
    future.unused = 100.
    result = builder.transform(future)
    assert "unused" not in result
