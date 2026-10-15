import numpy as np
import pandas as pd
import pytest

from ieee_benchmark.features import IeeeFeatures, MISSING


def test_training_counts_are_frozen_and_missing_unseen_are_explicit():
    train = pd.DataFrame({"card1": [1., 1., np.nan, 2.], "Amount": [2., np.nan, 4., 5.],
                          "merchant": [" x ", "x", " ", None], "all_null": [np.nan] * 4},
                         index=[10, 11, 12, 13])
    transformer = IeeeFeatures()
    fitted = transformer.fit_transform(train)
    assert transformer.categorical == ["card1", "merchant"]
    assert transformer.dropped_columns_ == ["all_null"]
    assert list(fitted.columns) == ["card1", "Amount", "merchant", "freq__card1", "freq__merchant"]
    assert fitted.card1.tolist() == ["1.0", "1.0", MISSING, "2.0"]
    assert fitted.merchant.tolist() == ["x", "x", MISSING, MISSING]
    assert fitted["freq__merchant"].tolist() == pytest.approx([np.log(3)] * 4)
    future = pd.DataFrame({"card1": [1., 99., np.nan], "Amount": [9, 10, 11],
                           "merchant": ["x", "new", ""], "all_null": [100, 101, 102]}, index=[20, 21, 22])
    scored = transformer.transform(future)
    assert scored["freq__card1"].tolist() == pytest.approx([np.log(3), 0, np.log(2)])
    assert scored["freq__merchant"].tolist() == pytest.approx([np.log(3), 0, np.log(3)])
    assert list(scored.index) == [20, 21, 22]
    assert scored.Amount.dtype == np.float64 and scored.card1.dtype == object
    assert transformer.frequency_maps_["card1"] == {"1.0": 2, MISSING: 1, "2.0": 1}
    pd.testing.assert_frame_equal(transformer.transform(train), fitted)


def test_transform_cannot_fit_distribution_or_resurrect_all_null_columns():
    features = IeeeFeatures()
    features.fit_transform(pd.DataFrame({"card1": [1., 2.], "unused": [None, None]}))
    future = pd.DataFrame({"card1": [8.] * 50, "unused": ["now populated"] * 50}, index=range(50, 100))
    transformed = features.transform(future)
    assert (transformed.freq__card1 == 0).all()
    assert "unused" not in transformed
    assert features.frequency_maps_["card1"] == {"1.0": 1, "2.0": 1}


def test_semantic_categories_string_and_category_dtypes_keep_source_order():
    frame = pd.DataFrame({"value": [1, 2], "id_12": [1., 2.], "addr2": [3., 4.],
                          "text": pd.Series(["a", None], dtype="string"),
                          "category": pd.Categorical([" z ", None]), "id_11": [1., 2.]})
    features = IeeeFeatures()
    result = features.fit_transform(frame)
    assert features.categorical == ["id_12", "addr2", "text", "category"]
    assert result.category.tolist() == ["z", MISSING]
    assert list(result.columns[:6]) == list(frame.columns)
    assert result.id_11.dtype == np.float64


def test_transform_numeric_string_conversion_and_nans_are_allowed():
    features = IeeeFeatures()
    features.fit_transform(pd.DataFrame({"V1": [1., 2.]}))
    result = features.transform(pd.DataFrame({"V1": ["3.25", None]}))
    assert result.V1.iloc[0] == 3.25 and np.isnan(result.V1.iloc[1])


@pytest.mark.parametrize("name", ["isFraud", "TransactionID", "TransactionDT", "freq__merchant"])
def test_forbidden_inputs_and_generated_name_collisions_rejected(name):
    with pytest.raises(ValueError):
        IeeeFeatures().fit_transform(pd.DataFrame({name: [1., 2.]}))


def test_exact_schema_order_and_index_validation():
    frame = pd.DataFrame({"a": [1., 2.], "b": [3., 4.]})
    features = IeeeFeatures()
    features.fit_transform(frame)
    for invalid in (frame[["b", "a"]], frame[["a"]], frame.assign(c=1)):
        with pytest.raises(ValueError, match="columns and order"):
            features.transform(invalid)
    for index in ([1, 1], [1, None]):
        with pytest.raises(ValueError, match="index"):
            features.transform(frame.set_axis(index))
    with pytest.raises(ValueError, match="column names"):
        IeeeFeatures().fit_transform(frame.set_axis(["a", "a"], axis=1))


@pytest.mark.parametrize("values", [[1., np.inf], [1., -np.inf], ["x", {"nested": 1}],
                                   ["x", [1, 2]], pd.date_range("2020-01-01", periods=2),
                                   [1 + 2j, 2 + 3j]])
def test_invalid_numeric_or_categorical_values_rejected(values):
    with pytest.raises(ValueError):
        IeeeFeatures().fit_transform(pd.DataFrame({"field": values}))


def test_transform_rejects_infinity_and_non_numeric_values_for_fitted_numeric_role():
    features = IeeeFeatures()
    features.fit_transform(pd.DataFrame({"value": [1., 2.], "card1": [1., 2.]}))
    for frame in (pd.DataFrame({"value": [np.inf], "card1": [1.]}),
                  pd.DataFrame({"value": ["bad"], "card1": [1.]}),
                  pd.DataFrame({"value": [1.], "card1": [np.inf]})):
        with pytest.raises(ValueError):
            features.transform(frame)


def test_empty_and_unfitted_or_repeated_fits_rejected_but_empty_transform_allowed():
    features = IeeeFeatures()
    with pytest.raises(ValueError, match="before transform"):
        features.transform(pd.DataFrame({"a": [1.]}))
    with pytest.raises(ValueError, match="training rows"):
        features.fit_transform(pd.DataFrame({"a": []}))
    with pytest.raises(ValueError, match="No usable"):
        features.fit_transform(pd.DataFrame({"a": [None, None]}))
    features.fit_transform(pd.DataFrame({"a": [1., 2.]}))
    assert features.transform(pd.DataFrame({"a": []})).empty
    with pytest.raises(ValueError, match="already fitted"):
        features.fit_transform(pd.DataFrame({"a": [3.]}))
