import pytest
from itertools import product

from ledger_api.expert_review import ExpertReviewStore


@pytest.fixture
def store(tmp_path):
    value = ExpertReviewStore(tmp_path / "outputs" / "expert_annotations.sqlite")
    binding = {
        "source_analysis_id": "source-1",
        "detector_analysis_id": "detector-1",
        "protocol_version": "v1",
        "sample_sha256": "a" * 64,
    }
    members = [
        {"entity_id": "a", "stratum": "queue", "population_count": 20, "sample_count": 2,
         "predicted_positive": True},
        {"entity_id": "b", "stratum": "queue", "population_count": 20, "sample_count": 2,
         "predicted_positive": False},
        {"entity_id": "c", "stratum": "outside", "population_count": 80, "sample_count": 2,
         "predicted_positive": True},
        {"entity_id": "d", "stratum": "outside", "population_count": 80, "sample_count": 2,
         "predicted_positive": False},
    ]
    value.configure_sample("bpi", "sample-1", binding["source_analysis_id"], binding["detector_analysis_id"],
                           binding["protocol_version"], members, binding["sample_sha256"])
    return value, binding, members


def annotate_twice(service, binding, entity, label="anomaly"):
    service.annotate("bpi", "sample-1", entity, "reviewer-a", label, "independent pass A", binding)
    service.annotate("bpi", "sample-1", entity, "reviewer-b", label, "independent pass B", binding)


def test_binding_is_immutable_and_roster_is_validated(store):
    service, binding, members = store
    assert service.configure_sample("bpi", "sample-1", **{
        "source_analysis_id": binding["source_analysis_id"],
        "detector_analysis_id": binding["detector_analysis_id"],
        "protocol_version": binding["protocol_version"], "members": members,
        "sample_sha256": binding["sample_sha256"]})["already_registered"]
    with pytest.raises(ValueError, match="immutable"):
        service.configure_sample("bpi", "sample-1", "source-2", binding["detector_analysis_id"],
                                 binding["protocol_version"], members, binding["sample_sha256"])
    with pytest.raises(ValueError, match="sample_count"):
        service.configure_sample("other", "bad", "s", "d", "v1", members[:-1], "b" * 64)


def test_annotation_history_requires_fresh_binding_and_sample_membership(store):
    service, binding, _ = store
    first = service.annotate("bpi", "sample-1", "a", "reviewer-a", "uncertain", "check", binding)
    assert first["event_id"] > 0
    assert service.history("bpi", "sample-1", "a", binding)["annotations"][0]["label"] == "uncertain"
    stale = {**binding, "detector_analysis_id": "detector-2"}
    with pytest.raises(ValueError, match="stale"):
        service.annotate("bpi", "sample-1", "a", "reviewer-b", "normal", "", stale)
    with pytest.raises(ValueError, match="member"):
        service.annotate("bpi", "sample-1", "not-sampled", "reviewer-b", "normal", "", binding)


def test_adjudication_requires_two_reviewers_and_is_invalidated_by_new_annotation(store):
    service, binding, _ = store
    service.annotate("bpi", "sample-1", "a", "same-reviewer", "anomaly", "first", binding)
    with pytest.raises(ValueError, match="two distinct"):
        service.adjudicate("bpi", "sample-1", "a", "chair", "anomaly", "protocol v1", binding)
    service.annotate("bpi", "sample-1", "a", "reviewer-b", "anomaly", "second", binding)
    result = service.adjudicate("bpi", "sample-1", "a", "chair", "anomaly", "protocol v1", binding)
    assert result["valid"] is True
    service.annotate("bpi", "sample-1", "a", "reviewer-b", "uncertain", "re-review", binding)
    history = service.history("bpi", "sample-1", "a", binding)
    assert history["adjudications"][0]["valid"] is False
    assert [item["label"] for item in history["annotations"]] == ["anomaly", "anomaly", "uncertain"]


def test_unresolved_labels_are_not_silently_normal_and_metrics_have_bounds(store):
    service, binding, _ = store
    # a is TP (weight 10), b unassessable/nonflag (weight 10), c uncertain/flag (weight 40), d normal/nonflag (weight 40)
    for entity, label in [("a", "anomaly"), ("d", "normal")]:
        annotate_twice(service, binding, entity, label)
        service.adjudicate("bpi", "sample-1", entity, "chair", label, "protocol v1", binding)
    result = service.metrics("bpi", "sample-1", binding)
    assert result["raw_confusion"] == {"tp": 1, "fp": 0, "fn": 0, "tn": 1}
    assert result["weighted_confusion"]["tp"] == 10
    assert result["label_coverage"]["weighted"] == pytest.approx(.5)
    assert result["identified_label_precision"] == 1
    assert result["identified_label_recall"] == 1
    assert result["unresolved_bounds"]["precision"] == pytest.approx([10 / 50, 1])
    assert result["unresolved_bounds"]["recall"] == pytest.approx([10 / 20, 1])
    assert result["interval_95"] is None
    assert "interval_reason" in result
    assert result["fraud_metrics_supported"] is False


def test_no_adjudications_produces_null_point_metrics_and_no_intervals(store):
    service, binding, _ = store
    result = service.metrics("bpi", "sample-1", binding)
    assert result["identified_label_precision"] is None
    assert result["identified_label_recall"] is None
    assert result["label_coverage"]["weighted"] == 0
    assert result["interval_95"] is None


def test_recall_bounds_match_all_binary_assignments_of_unresolved_rows(store):
    service, binding, _ = store
    for entity, label in (("a", "anomaly"), ("d", "normal")):
        annotate_twice(service, binding, entity, label)
        service.adjudicate("bpi", "sample-1", entity, "chair", label, "protocol v1", binding)
    result = service.metrics("bpi", "sample-1", binding)
    # b is unresolved and unflagged (weight 10); c is unresolved and flagged (weight 40).
    possible = []
    for b_positive, c_positive in product((False, True), repeat=2):
        tp = 10 + (40 if c_positive else 0)
        fn = 10 if b_positive else 0
        possible.append(tp / (tp + fn))
    assert result["unresolved_bounds"]["recall"] == pytest.approx([min(possible), max(possible)])


def test_complete_adjudicated_sample_gets_stratified_intervals_and_no_fraud_metric(store):
    service, binding, _ = store
    labels = {"a": "anomaly", "b": "normal", "c": "anomaly", "d": "normal"}
    for entity, label in labels.items():
        annotate_twice(service, binding, entity, label)
        service.adjudicate("bpi", "sample-1", entity, "chair", label, "protocol v1", binding)
    result = service.metrics("bpi", "sample-1", binding, bootstrap_replicates=50)
    assert result["label_coverage"]["weighted"] == 1
    assert result["interval_95"]["precision"] is not None
    assert "finite population correction omitted" in result["interval_method"]
    with pytest.raises(ValueError, match="fraud"):
        service.metrics("bpi", "sample-1", binding, outcome="fraud")

