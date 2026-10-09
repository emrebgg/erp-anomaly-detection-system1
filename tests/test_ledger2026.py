import pandas as pd
import numpy as np
import pytest
from sklearn.dummy import DummyClassifier

from ledger_benchmark.core import _metrics, _split, build_features, score_batch


def _lines():
    rows = []
    for doc, day, accounts, labels in [
        ("d1", "2023-01-01", [(1000, "D", 20), (2000, "C", 20)], (0, 0)),
        ("d2", "2023-01-02", [(1000, "D", 30), (2000, "C", 30)], (0, 0)),
        ("d3", "2024-07-01", [(3000, "D", 100), (4000, "C", 100)], (1, 7)),
    ]:
        label, marking = labels
        for i, (account, side, amount) in enumerate(accounts):
            rows.append({"posting_id": doc, "document_date": day, "posting_date": day,
                         "entered_date": f"{day} 23:00:00", "gl_account": account,
                         "gl_account_name": f"account {account}", "amount": amount,
                         "cd_flag": side, "user": "known" if doc != "d3" else "new-user",
                         "tax_rate": .19, "ref_id": "0", "text": "memo",
                         "promptly": 99, "weekend": 99, "nwh": 99,
                         "label": label, "marking": marking, "top_n": 99, "high_cash": 99})
    return pd.DataFrame(rows)


def test_labels_rule_metadata_and_row_order_do_not_change_features():
    frame = _lines()
    train = frame[frame.posting_id.isin(["d1", "d2"])]
    test = frame[frame.posting_id.eq("d3")]
    _, reference = build_features(train, fit=True)
    original, _ = build_features(test, reference)
    changed = test.copy()
    changed[["label", "marking", "promptly", "weekend", "nwh", "top_n", "high_cash"]] = -50
    permuted, _ = build_features(changed.iloc[::-1], reference)
    pd.testing.assert_frame_equal(original.sort_index(), permuted.sort_index())


def test_unseen_entity_and_pair_indicators_use_training_reference():
    frame = _lines()
    train = frame[frame.posting_id.isin(["d1", "d2"])]
    test = frame[frame.posting_id.eq("d3")]
    _, reference = build_features(train, fit=True)
    features, _ = build_features(test, reference)
    row = features.loc["d3"]
    assert row["account_unseen_sum"] == 2
    assert row["user_unseen_sum"] == 2
    assert row["account_pair_unseen_count"] == 1
    assert row["account_pair_unseen_fraction"] == 1


def test_document_features_are_numeric_and_date_derived():
    frame = _lines()
    _, reference = build_features(frame[frame.posting_id.isin(["d1", "d2"])], fit=True)
    features, _ = build_features(frame[frame.posting_id.eq("d3")], reference)
    assert "posting_is_weekend_from_date" in features.columns
    assert "entered_is_weekend_from_date" in features.columns
    assert "entered_posting_lag_days" in features.columns
    assert "entry_hour_sin" in features.columns
    assert "promptly" not in features.columns
    assert "marking" not in features.columns
    assert "posting_date" not in features.columns
    assert features.select_dtypes(include=["object", "datetime64[ns]"]).empty


@pytest.mark.parametrize("column,bad_value", [
    ("posting_id", None), ("posting_id", " "), ("cd_flag", "invalid"),
    ("document_date", None), ("entered_date", None), ("amount", np.inf),
])
def test_invalid_ledger_input_is_rejected_instead_of_silently_scored(column, bad_value):
    frame = _lines()
    _, reference = build_features(frame, fit=True)
    changed = frame.copy()
    changed[column] = changed[column].astype(object)
    changed.loc[0, column] = bad_value
    with pytest.raises(ValueError):
        build_features(changed, reference)


def test_prediction_contract_scores_one_whole_entry_without_metadata_labels():
    frame = _lines()
    train = frame[frame.posting_id.isin(["d1", "d2"])]
    test = frame[frame.posting_id.eq("d3")]
    train_x, reference = build_features(train, fit=True)
    model = DummyClassifier(strategy="constant", constant=1).fit(train_x, [0, 1])
    result = score_batch(test, {"model": model, "threshold": .5,
                                "feature_columns": list(train_x.columns),
                                "train_reference": reference})
    assert result.entry_id.tolist() == ["d3"]
    assert result.is_anomaly.tolist() == [True]
    assert "label" not in result and "marking" not in result and "text" not in result


def test_multiclass_batch_score_is_one_minus_configured_normal_probability():
    frame = _lines()
    train = frame[frame.posting_id.isin(["d1", "d2"])]
    test = frame[frame.posting_id.eq("d3")]
    train_x, reference = build_features(train, fit=True)

    class FixedProbabilities:
        def predict_proba(self, features):
            return np.tile([.2, .7, .1], (len(features), 1))

    result = score_batch(test, {"model": FixedProbabilities(), "threshold": .25,
                                "anomaly_score_mode": "1-normal", "normal_classindex": 1,
                                "feature_columns": list(train_x.columns),
                                "train_reference": reference})
    assert result.score.tolist() == pytest.approx([.3])
    assert result.is_anomaly.tolist() == [True]


def test_metric_confusion_counts_and_availability_split_are_entry_level():
    measured = _metrics(np.array([1, 1, 0, 0]), np.array([.9, .1, .8, .2]), .5)
    assert (measured["true_positive"], measured["false_positive"], measured["false_negative"]) == (1, 1, 1)
    entries = pd.DataFrame({"availability_date": pd.to_datetime(["2023-12-31", "2024-06-30", "2024-07-01"])},
                           index=["a", "b", "c"])
    train, validation, test, _ = _split(entries)
    assert train.tolist() == [True, False, False]
    assert validation.tolist() == [False, True, False]
    assert test.tolist() == [False, False, True]
