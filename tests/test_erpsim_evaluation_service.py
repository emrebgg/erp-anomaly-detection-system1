
import pandas as pd
import pytest

from erpsim_context.documents import document_truth
from erpsim_context.pipeline import metrics
from erpsim_context.service import ErpsimReview


@pytest.fixture
def evaluation():
    source = pd.DataFrame(
        {
            "document_id": ["doc-1", "doc-1", "doc-2", "doc-3"],
            "record_id": ["r1", "r2", "r3", "r4"],
            "is_fraud": [True, True, False, True],
            "Label": ["Fraud: invoice", "Fraud: invoice", "NonFraud", "Fraud: vendor"],
        }
    )
    truth = document_truth(source)
    predictions = pd.DataFrame(
        {"model_score": [0.9, 0.2, 0.8]}, index=truth.index
    )
    threshold = 0.5
    actual = metrics(truth.is_fraud, predictions.model_score.to_numpy(), threshold)
    report = {
        "candidates": ["model"],
        "thresholds": {"model": threshold},
        "test": {
            "rows": len(source),
            "documents": len(truth),
            "positive_documents": int(truth.is_fraud.sum()),
            "positive_rows": int(truth.positive_source_rows.sum()),
            "model_metrics": {"model": actual},
        },
    }
    review = ErpsimReview.__new__(ErpsimReview)
    review.source = source
    review.truth = truth
    review.predictions = predictions
    review.report = report
    return review


def test_validate_evaluation_accepts_source_truth_and_report(evaluation):
    evaluation._validate_evaluation()


@pytest.mark.parametrize(
    "mutation",
    [
        "publisher_label",
        "truth_is_fraud",
        "truth_source_rows",
        "truth_positive_source_rows",
        "truth_positive_scenarios",
    ],
)
def test_validate_evaluation_rejects_publisher_truth_changes(evaluation, mutation):
    if mutation == "publisher_label":
        evaluation.source.loc[0, "Label"] = "Fraud: altered"
    elif mutation == "truth_is_fraud":
        evaluation.truth.loc["doc-1", "is_fraud"] = False
    elif mutation == "truth_source_rows":
        evaluation.truth.loc["doc-1", "source_rows"] += 1
    elif mutation == "truth_positive_source_rows":
        evaluation.truth.loc["doc-1", "positive_source_rows"] -= 1
    else:
        evaluation.truth.at["doc-1", "positive_scenarios"] = ["Fraud: altered"]

    with pytest.raises(ValueError, match="publisher truth differs"):
        evaluation._validate_evaluation()


@pytest.mark.parametrize(
    "field",
    ["rows", "documents", "positive_documents", "positive_rows"],
)
def test_validate_evaluation_rejects_tampered_population(evaluation, field):
    evaluation.report["test"][field] += 1
    with pytest.raises(ValueError, match="population differs"):
        evaluation._validate_evaluation()


@pytest.mark.parametrize("field", ["records", "tp", "fp", "fn", "tn", "alarms"])
def test_validate_evaluation_rejects_tampered_confusion_counts(evaluation, field):
    evaluation.report["test"]["model_metrics"]["model"][field] += 1
    with pytest.raises(ValueError, match="confusion counts differ"):
        evaluation._validate_evaluation()


@pytest.mark.parametrize("field", ["precision", "recall", "f1", "average_precision"])
def test_validate_evaluation_rejects_tampered_float_metrics(evaluation, field):
    evaluation.report["test"]["model_metrics"]["model"][field] += 0.01
    with pytest.raises(ValueError, match="reported metric differs"):
        evaluation._validate_evaluation()


def test_validate_evaluation_allows_absent_optional_model_metrics(evaluation):
    evaluation.report["test"].pop("model_metrics")
    evaluation._validate_evaluation()


@pytest.mark.parametrize("field", ["precision_interval95", "recall_interval95"])
@pytest.mark.parametrize("replacement", [None, [0.0], [0.0, 1.0]])
def test_validate_evaluation_rejects_tampered_intervals(evaluation, field, replacement):
    evaluation.report["test"]["model_metrics"]["model"][field] = replacement
    with pytest.raises(ValueError, match="reported interval differs"):
        evaluation._validate_evaluation()


def test_validate_evaluation_recomputes_scenario_recall(evaluation):
    evaluation.report["selected_model"] = "model"
    evaluation.predictions["model_flag"] = evaluation.predictions.model_score >= 0.5
    scenarios = [
        {"scenario": "Fraud: invoice", "positive_documents": 1,
         "detected_documents": 1, "recall": 1.0, "positive_source_rows": 2},
        {"scenario": "Fraud: vendor", "positive_documents": 1,
         "detected_documents": 1, "recall": 1.0, "positive_source_rows": 1},
    ]
    evaluation.report["test"]["scenario_recall"] = scenarios
    evaluation._validate_evaluation()
    scenarios[1]["detected_documents"] = 0
    with pytest.raises(ValueError, match="scenario recall differs"):
        evaluation._validate_evaluation()
