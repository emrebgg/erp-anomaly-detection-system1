from pathlib import Path

import pandas as pd
import pytest

from procurement.sequence_service import SequenceCandidateNotFound, SequenceReviewService


ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "outputs" / "bpi2019_sequence_v2"


@pytest.fixture(scope="module")
def service():
    required = [
        V2 / "freeze.json", V2 / "models.joblib", V2 / "case_scores.parquet",
        V2 / "review_candidates_top250.csv", V2 / "report.json",
        ROOT / "data" / "bpi2019" / "normalized" / "events.parquet",
    ]
    if not all(path.is_file() for path in required):
        pytest.skip("verified BPI sequence v2 artifacts are unavailable")
    return SequenceReviewService(ROOT)


def test_service_report_exposes_frozen_candidate_comparison(service):
    report = service.report()
    comparison = report["baseline_queue_comparison"]
    assert comparison == {
        "baseline_review_queue_cases": 2803,
        "new_sequence_cohort_union_cases": 2300,
        "overlap_cases": 622,
        "new_candidates_not_in_baseline_queue": 1678,
        "baseline_candidates_not_in_new_union": 2181,
        "comparison_scope": "ID-set counts only; no outcome labels or precision/recall",
    }
    assert report["real_precision"] is None
    assert report["real_recall"] is None


def test_all_candidates_are_paginated_and_query_limits_are_bounded(service):
    first = service.candidates(page=1, page_size=100)
    last = service.candidates(page=23, page_size=100)
    empty = service.candidates(page=24, page_size=100)
    assert first["total"] == last["total"] == 2300
    assert len(first["items"]) == 100
    assert len(last["items"]) == 100
    assert empty["items"] == []
    assert set(first["items"][0]) == {
        "case_id", "purchase_document", "sequence_score", "cohort_score", "channels", "partition"
    }
    assert set(first["items"][0]["channels"]).issubset({"sequence", "cohort"})
    assert service.candidates(q=first["items"][0]["case_id"], page_size=5)["total"] >= 1
    with pytest.raises(ValueError, match="page_size"):
        service.candidates(page_size=101)
    with pytest.raises(ValueError, match="query"):
        service.candidates(q="x" * 201)


def test_two_new_candidates_outside_legacy_queue_have_source_event_evidence(service):
    audit_path = ROOT / "outputs" / "bpi2019" / "audit.parquet"
    audit = pd.read_parquet(audit_path, columns=["case_id", "review_flag"])
    legacy_queue = set(audit.loc[audit.review_flag.astype(bool), "case_id"].astype(str))
    new_cases = []
    for page in range(1, 24):
        response = service.candidates(page=page, page_size=100)
        for item in response["items"]:
            if item["case_id"] not in legacy_queue:
                new_cases.append(item["case_id"])
                if len(new_cases) == 2:
                    break
        if len(new_cases) == 2:
            break
    assert len(new_cases) == 2
    for case_id in new_cases:
        evidence = service.evidence(case_id)
        assert evidence["case_id"] == case_id
        assert evidence["event_trace"]
        assert all(event["case_id"] == case_id for event in evidence["event_trace"])
        assert evidence["channels"]
        assert evidence["fraud_confirmed"] is False
        assert evidence["legal_violation_confirmed"] is False
        assert evidence["analysis_id"] == service.analysis_id
        assert any("identical timestamps" in note for note in evidence["notes"])


def test_noncandidate_id_is_not_revealed_as_evidence(service):
    noncandidate = service._scores.loc[
        ~(service._scores.sequence_candidate | service._scores.cohort_candidate), "case_id"
    ].iloc[0]
    with pytest.raises(SequenceCandidateNotFound):
        service.evidence(noncandidate)


def test_service_fails_closed_when_verified_fingerprint_changes(service):
    # Exercise the post-start stat guard on a private copy so the frozen outputs stay untouched.
    fingerprint = next(iter(service._fingerprints))
    path = Path(fingerprint)
    service._fingerprints[fingerprint] = (-1, -1)
    with pytest.raises(RuntimeError, match="changed after startup"):
        service.assert_unchanged()
    # Restore the in-memory value; no on-disk artifact was changed.
    service._fingerprints[fingerprint] = service._stat(path)
