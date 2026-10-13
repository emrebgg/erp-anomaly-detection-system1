import pandas as pd

from labeled_erp.diagnostics import summarize_table


def test_diagnostics_counts_fp_fn_and_opposite_labels_for_exact_feature_conflicts():
    predictions = pd.DataFrame({
        "row_id": ["a", "b", "c", "d"],
        "catboost_d6_predicted": [True, False, True, False],
    })
    truth = pd.DataFrame({
        "row_id": ["a", "b", "c", "d"],
        "template_id": [5, 5, 9, 9],
        "label": [False, True, True, False],
    })
    features = pd.DataFrame({
        "TCODE": ["FBZ2", "FBZ2", "MIRO", "FBZ2"],
        "FNAME": ["NETPR", "NETPR", "NETWR", "NETPR"],
        "numeric_delta": [10.0, 10.0, 20.0, 30.0],
        "PRIVATE_IDENTIFIER": ["internal-token", "internal-token", "secret-c", "secret-d"],
    }, index=["a", "b", "c", "d"])
    raw = pd.DataFrame({
        "TCODE": ["FBZ2", "FBZ2", "MIRO", "FBZ2"],
        "FNAME": ["NETPR", "NETPR", "NETWR", "NETPR"],
    }, index=["a", "b", "c", "d"])

    result = summarize_table("changes", predictions, truth, features, raw, "catboost_d6")

    assert result["false_positive_rows"] == 1
    assert result["false_negative_rows"] == 1
    assert result["errors_by_template"] == [
        {"template_id": 5, "test_rows": 2, "positives": 1, "false_positives": 1, "false_negatives": 1},
        {"template_id": 9, "test_rows": 2, "positives": 1, "false_positives": 0, "false_negatives": 0},
    ]
    assert result["errors_by_tcode"]["groups"][0] == {
        "value": "FBZ2", "error_rows": 2, "false_positives": 1, "false_negatives": 1,
    }
    assert result["errors_by_fname"]["groups"][0] == {
        "value": "NETPR", "error_rows": 2, "false_positives": 1, "false_negatives": 1,
    }
    conflicts = result["feature_equivalence"]
    assert conflicts["classes_with_both_labels"] == 1
    assert conflicts["rows_in_conflicting_classes"] == 2
    assert conflicts["positive_rows_in_conflicts"] == 1
    assert conflicts["negative_rows_in_conflicts"] == 1
    assert conflicts["top_conflicting_groups"][0]["category_summary"] == {"TCODE": "FBZ2", "FNAME": "NETPR"}
    assert "PRIVATE_IDENTIFIER" not in conflicts["top_conflicting_groups"][0]["category_summary"]


def test_diagnostics_treats_nan_as_the_same_feature_value_and_keeps_test_labels_separate():
    predictions = pd.DataFrame({"row_id": ["x", "y"], "isolation_forest_predicted": [False, False]})
    truth = pd.DataFrame({"row_id": ["x", "y"], "template_id": [1, 2], "label": [False, True]})
    features = pd.DataFrame({"TCODE": ["MIRO", "MIRO"], "amount": [float("nan"), float("nan")]}, index=["x", "y"])
    raw = pd.DataFrame({"TCODE": ["MIRO", "MIRO"]}, index=["x", "y"])

    result = summarize_table("accounting", predictions, truth, features, raw, "isolation_forest")

    assert result["feature_equivalence"]["classes_with_both_labels"] == 1
    assert result["feature_equivalence"]["rows_in_conflicting_classes"] == 2
    assert result["errors_by_fname"] == {"available": False, "groups": []}
