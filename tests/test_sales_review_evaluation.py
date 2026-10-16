import pandas as pd
import pytest
import json
import hashlib

from sales_invoices.review_evaluation import evaluate_reviews


ANALYSIS = "frozen-analysis-123"


def _sample():
    return pd.DataFrame([
        {"invoice_id": "c1", "stratum": "candidate", "population_in_stratum": 10, "sample_in_stratum": 2},
        {"invoice_id": "c2", "stratum": "candidate", "population_in_stratum": 10, "sample_in_stratum": 2},
        {"invoice_id": "o1", "stratum": "outside_queue", "population_in_stratum": 20, "sample_in_stratum": 2},
        {"invoice_id": "o2", "stratum": "outside_queue", "population_in_stratum": 20, "sample_in_stratum": 2},
    ])


def _reviewer(reviewer_id, labels):
    return pd.DataFrame([{
        "analysis_id": ANALYSIS, "invoice_id": invoice_id, "label": label,
        "reviewer_id": reviewer_id, "note": f"private note {invoice_id}",
    } for invoice_id, label in labels.items()])


def test_stratified_weights_differ_from_naive_sample_metrics():
    labels = {"c1": "anomaly", "c2": "normal", "o1": "anomaly", "o2": "normal"}
    result = evaluate_reviews(_sample(), ANALYSIS, _reviewer("a", labels), _reviewer("b", labels))
    assert result["weighted_confusion"] == {
        "TP_candidate_anomaly": 5.0,
        "FP_candidate_normal": 5.0,
        "FN_outside_anomaly": 10.0,
        "TN_outside_normal": 10.0,
    }
    assert result["population_point_metrics"] == {"precision": 0.5, "recall": pytest.approx(1 / 3)}
    assert result["agreement_rate"] == 1.0
    assert result["weighted_assessable_coverage"] == 1.0
    assert "private note" not in str(result)
    assert "fraud" in result["interpretation"].lower()
    assert result["source_period_previously_seen"] is True
    assert "not programmatically verified" in result["blinded_review_claim"]


def test_review_row_order_does_not_change_invoice_pairing():
    labels_a = {"c1": "anomaly", "c2": "normal", "o1": "normal", "o2": "anomaly"}
    labels_b = labels_a.copy()
    a = _reviewer("a", labels_a)
    b = _reviewer("b", labels_b).iloc[::-1].reset_index(drop=True)
    result = evaluate_reviews(_sample(), ANALYSIS, a, b)
    assert result["disagreement_count"] == 0
    assert result["weighted_confusion"]["TP_candidate_anomaly"] == 5
    assert result["weighted_confusion"]["TN_outside_normal"] == 10


def test_uncertain_suppresses_population_point_metrics_but_keeps_assessable_subset():
    labels = {"c1": "anomaly", "c2": "uncertain", "o1": "anomaly", "o2": "normal"}
    result = evaluate_reviews(_sample(), ANALYSIS, _reviewer("a", labels), _reviewer("b", labels))
    assert result["unresolved_count"] == 1
    assert result["population_point_metrics"] == {"precision": None, "recall": None}
    assert result["full_population_weighted_confusion"] is None
    assert result["weighted_confusion"]["FP_candidate_normal"] == 0
    assert result["weighted_assessable_population_estimate"] == 25
    assert result["weighted_assessable_coverage"] == pytest.approx(25 / 30)
    assert result["assessable_subset_metrics"]["precision"] == 1.0


def test_every_disagreement_requires_a_distinct_third_adjudicator():
    a = _reviewer("a", {"c1": "anomaly", "c2": "normal", "o1": "normal", "o2": "normal"})
    b = _reviewer("b", {"c1": "normal", "c2": "normal", "o1": "normal", "o2": "normal"})
    with pytest.raises(ValueError, match="requires adjudication"):
        evaluate_reviews(_sample(), ANALYSIS, a, b)
    adjudication = pd.DataFrame([{
        "analysis_id": ANALYSIS, "invoice_id": "c1", "label": "anomaly",
        "reviewer_id": "third", "note": "private adjudication",
    }])
    result = evaluate_reviews(_sample(), ANALYSIS, a, b, adjudication)
    assert result["disagreement_count"] == 1
    assert result["adjudicators"] == 1
    assert result["population_point_metrics_available"] is True
    assert result["weighted_confusion"]["TP_candidate_anomaly"] == 5
    assert "third" not in str(result) and "private adjudication" not in str(result)
    with pytest.raises(ValueError, match="differ from both reviewers"):
        evaluate_reviews(_sample(), ANALYSIS, a, b,
                         adjudication.assign(reviewer_id="a"))


@pytest.mark.parametrize("case,match", [
    ("wrong_analysis", "analysis_id"), ("missing_id", "exactly match"),
    ("duplicate_id", "one nonempty row"), ("unknown_label", "labels must"),
    ("same_reviewer", "different reviewers"),
])
def test_review_validation_rejects_invalid_inputs(case, match):
    labels = {"c1": "normal", "c2": "normal", "o1": "normal", "o2": "normal"}
    a = _reviewer("a", labels)
    b = _reviewer("b", labels)
    if case == "wrong_analysis":
        a.loc[0, "analysis_id"] = "other"
    elif case == "missing_id":
        a = a.iloc[:-1]
    elif case == "duplicate_id":
        a = pd.concat([a, a.iloc[[0]]], ignore_index=True)
    elif case == "unknown_label":
        a.loc[0, "label"] = "fraud"
    elif case == "same_reviewer":
        b["reviewer_id"] = "a"
    with pytest.raises(ValueError, match=match):
        evaluate_reviews(_sample(), ANALYSIS, a, b)


def test_sample_requires_both_strata_consistent_population_and_sample_counts():
    labels = {"c1": "normal", "c2": "normal", "o1": "normal", "o2": "normal"}
    a, b = _reviewer("a", labels), _reviewer("b", labels)
    bad = _sample()
    bad.loc[0, "population_in_stratum"] = 99
    with pytest.raises(ValueError, match="constant population"):
        evaluate_reviews(bad, ANALYSIS, a, b)
    with pytest.raises(ValueError, match="candidate and outside_queue"):
        evaluate_reviews(_sample().query("stratum == 'candidate'"), ANALYSIS, a, b)
    bad_nonfinite = _sample()
    bad_nonfinite["population_in_stratum"] = bad_nonfinite.population_in_stratum.astype(object)
    bad_nonfinite.loc[0, "population_in_stratum"] = float("inf")
    with pytest.raises(ValueError, match="must contain integers"):
        evaluate_reviews(bad_nonfinite, ANALYSIS, a, b)


@pytest.mark.parametrize("labels", [
    {"c1": "anomaly", "c2": "anomaly", "o1": "normal", "o2": "normal"},
    {"c1": "normal", "c2": "normal", "o1": "normal", "o2": "normal"},
])
def test_zero_denominator_metric_is_null(labels):
    result = evaluate_reviews(_sample(), ANALYSIS, _reviewer("a", labels), _reviewer("b", labels))
    metrics = result["population_point_metrics"]
    if all(labels[x] == "normal" for x in labels):
        assert metrics == {"precision": 0.0, "recall": None}
    else:
        assert metrics["recall"] == 1.0
        assert metrics["precision"] == 1.0


def test_cli_hashes_parsed_bytes_rechecks_run_and_refuses_overwrite(tmp_path, monkeypatch):
    from sales_invoices import service as service_module
    from sales_invoices.review_evaluation import main

    analysis_id = "cli-analysis"
    frozen_dir = tmp_path / "frozen"
    frozen_dir.mkdir()
    sample_bytes = (
        "invoice_id,stratum,population_in_stratum,sample_in_stratum\\n"
        "c1,candidate,1,1\\n"
        "o1,outside_queue,1,1\\n"
    ).replace("\\n", "\n").encode()
    (frozen_dir / "review_sample.csv").write_bytes(sample_bytes)
    reviewer_a_bytes = ("analysis_id,invoice_id,label,reviewer_id,note\ncli-analysis,c1,anomaly,a,secret\ncli-analysis,o1,normal,a,secret\n").encode()
    reviewer_b_bytes = ("analysis_id,invoice_id,label,reviewer_id,note\ncli-analysis,c1,anomaly,b,secret\ncli-analysis,o1,normal,b,secret\n").encode()
    a_path, b_path = tmp_path / "a.csv", tmp_path / "b.csv"
    a_path.write_bytes(reviewer_a_bytes)
    b_path.write_bytes(reviewer_b_bytes)
    class FakeService:
        instances = []
        def __init__(self, root, version):
            self.output = frozen_dir
            self.manifest = {"analysis_id": analysis_id, "artifacts": {
                "review_sample.csv": hashlib.sha256(sample_bytes).hexdigest()}}
            self.unchanged_checks = 0
            self.instances.append(self)
        def assert_unchanged(self):
            self.unchanged_checks += 1
    monkeypatch.setattr(service_module, "SalesInvoiceService", FakeService)
    output = tmp_path / "aggregate.json"
    args = ["--root", str(tmp_path), "--version", "v3", "--reviewer-a", str(a_path),
            "--reviewer-b", str(b_path), "--output", str(output)]
    assert main(args) == 0
    aggregate = json.loads(output.read_text(encoding="utf-8"))
    assert aggregate["sample_sha256"] == hashlib.sha256(sample_bytes).hexdigest()
    assert aggregate["reviewer_a_sha256"] == hashlib.sha256(reviewer_a_bytes).hexdigest()
    assert "secret" not in output.read_text(encoding="utf-8")
    assert FakeService.instances[0].unchanged_checks == 1
    with pytest.raises(FileExistsError):
        main(args)


def test_cli_rejects_sample_bytes_not_bound_to_manifest(tmp_path, monkeypatch):
    from sales_invoices import service as service_module
    from sales_invoices.review_evaluation import main
    frozen_dir = tmp_path / "frozen"
    frozen_dir.mkdir()
    (frozen_dir / "review_sample.csv").write_text(
        "invoice_id,stratum,population_in_stratum,sample_in_stratum\nc1,candidate,1,1\no1,outside_queue,1,1\n", encoding="utf-8")
    class FakeService:
        def __init__(self, root, version):
            self.output = frozen_dir
            self.manifest = {"analysis_id": "x", "artifacts": {"review_sample.csv": "wrong"}}
    monkeypatch.setattr(service_module, "SalesInvoiceService", FakeService)
    args = ["--root", str(tmp_path), "--reviewer-a", str(tmp_path / "a"),
            "--reviewer-b", str(tmp_path / "b"), "--output", str(tmp_path / "out.json")]
    with pytest.raises(ValueError, match="do not match"):
        main(args)
