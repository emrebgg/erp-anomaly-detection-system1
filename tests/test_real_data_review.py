import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd
import pytest

from procurement.analysis import AFTER, BEFORE, CONSIGNMENT, PO, GR, IR, CI, TWO, extract
from procurement import ingest, real_data_export
from procurement.real_data_service import RealDataReview, ReviewCaseNotFound

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_real_api_integrity_blinded_sample_downloads_and_versioned_reviews(real_review_root, monkeypatch):
    from fastapi.testclient import TestClient
    from ledger_api.main import create_app
    from ledger_api import reviews
    from procurement import real_data_service
    root, _ = real_review_root
    service = RealDataReview(root, code_root=PROJECT_ROOT)
    expected_process = int(service.audit.loc[service.audit.review_flag, "control_flag"].sum())
    expected_statistical = int(service.audit.loc[service.audit.review_flag, "isolation_forest_flag"].sum())
    monkeypatch.setattr(real_data_service, 'RealDataReview', lambda *_: service)
    database = root / 'isolated-reviews.sqlite'
    with TestClient(create_app(root, database)) as client:
        summary = client.get('/api/real-data').json()
        assert summary['real_precision'] is None and summary['real_recall'] is None
        sample = client.get('/api/real-data/review-sample').json()
        assert sample['total'] == 2
        assert all(set(item) == {'case_id', 'purchase_document', 'process_category'} for item in sample['items'])
        packet = client.get('/api/real-data/review-sample/ordinary/evidence').json()
        assert packet['blinded_review'] is True and packet['event_trace']
        assert not {'model_scores', 'shap', 'evidence', 'review_flag', 'review_status'} & set(packet)
        assert client.get('/api/real-data/review-sample/not-in-sample/evidence').status_code == 404
        assert client.get('/api/files/real-data-expert-sample.csv').status_code == 200
        assert client.get('/api/files/real-data-expert-protocol.json').status_code == 200
        scope = 'bpi2019-' + summary['analysis_id']
        # An earlier model's decision must not become this frozen analysis's decision.
        reviews.save(database, 'bpi2019-older-analysis', 'candidate', 'normal', 'older', 'old-reviewer')
        assert client.get('/api/real-data/candidates/candidate/evidence').json()['expert_review'] is None
        response = client.put('/api/real-data/candidates/candidate/review', json={
            'verdict': 'uncertain', 'note': 'Independent documents needed', 'reviewer': 'expert'})
        assert response.status_code == 200
        assert reviews.for_dataset(database, scope)['candidate']['reviewer'] == 'expert'
        evidence = client.get('/api/real-data/candidates/candidate/evidence').json()
        assert evidence['fraud_confirmed'] is False and evidence['legal_violation_confirmed'] is False
        assert client.delete('/api/real-data/candidates/candidate/review', params={'reviewer': 'second'}).status_code == 204
        history = client.get('/api/real-data/candidates/candidate/review-history').json()['items']
        assert [event['action'] for event in history] == ['create', 'delete']
        (service.normalized_dir / 'events.parquet').write_bytes(b'changed after initialization')
        assert client.get('/api/real-data/review-sample/ordinary/evidence').status_code == 503
        assert client.get('/api/files/real-data-expert-sample.csv').status_code == 503


def _source_trace(case_id, category, activities):
    case = {
        "case_id": case_id,
        "purchase_document": f"doc-{case_id}",
        "item": "1",
        "item_type": "Standard",
        "item_category": category,
        "company": "co",
        "vendor": "vendor-a",
        "vendor_name": "vendor-a",
        "source_system": "ERP",
        "spend_area": "raw materials",
        "sub_spend_area": "chemicals",
        "spend_classification": "NPR",
        "document_type": "PO",
        "goods_receipt_required": category in {AFTER, BEFORE, CONSIGNMENT},
        "gr_based_invoice": category == AFTER,
    }
    rows = []
    for order, (activity, day) in enumerate(activities):
        rows.append({
            "case_id": case_id,
            "event_id": f"{case_id}:{order}",
            "activity": activity,
            "timestamp": pd.Timestamp("2018-02-01", tz="UTC") + pd.Timedelta(days=day),
            "resource": "user_001",
            "user": "user_001",
            "cumulative_net": 100.0,
            "source_order": order,
        })
    return case, rows


@pytest.fixture
def real_review_root(tmp_path, monkeypatch):
    root = tmp_path
    data = root / "data" / "bpi2019"
    normalized = data / "normalized"
    output = root / "outputs" / "bpi2019"
    (data / "raw").mkdir(parents=True)
    normalized.mkdir(parents=True)
    output.mkdir(parents=True)

    raw = data / "raw" / "BPI_Challenge_2019.xes"
    raw.write_bytes(b"tiny publisher test fixture")
    raw_bytes = raw.read_bytes()
    monkeypatch.setattr(ingest, "PUBLISHER_FILE_NAME", raw.name)
    monkeypatch.setattr(ingest, "PUBLISHER_FILE_SIZE", len(raw_bytes))
    monkeypatch.setattr(ingest, "PUBLISHER_FILE_MD5", hashlib.md5(raw_bytes).hexdigest())
    monkeypatch.setattr(ingest, "PUBLISHER_FILE_DOWNLOAD_URL", "https://example.test/publisher-file")
    monkeypatch.setattr(real_data_export, "EXPECTED_CASES", 2)
    (data / "raw" / "metadata.json").write_text(json.dumps({"files": [{
        "name": raw.name, "size": len(raw_bytes), "computed_md5": hashlib.md5(raw_bytes).hexdigest(),
        "download_url": "https://example.test/publisher-file",
    }]}), encoding="utf-8")
    manifest = {
        "dataset": "BPI Challenge 2019",
        "citation": "van Dongen, B.F. (2019), BPI Challenge 2019. 4TU.ResearchData.",
        "doi": "https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1",
        "source_page": "https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/",
        "license": "CC BY 4.0",
        "md5": hashlib.md5(raw_bytes).hexdigest(),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "raw_bytes": len(raw_bytes),
        "cases": 2,
        "events": 8,
        "purchase_documents": 2,
        "activities": 4,
        "labels_available": False,
    }
    (normalized / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    exceptional, exceptional_events = _source_trace("candidate", AFTER, [(PO, 0), (IR, 1), (GR, 1), (CI, 2)])
    ordinary, ordinary_events = _source_trace("ordinary", BEFORE, [(PO, 0), (IR, 1), (GR, 2), (CI, 3)])
    cases, events = pd.DataFrame([exceptional, ordinary]), pd.DataFrame(exceptional_events + ordinary_events)
    frame, ordered = extract(cases, events)
    frame["isolation_forest_score"] = [0.9, 0.1]
    frame["isolation_forest_flag"] = [True, False]
    frame["xgboost_score"] = [0.8, 0.2]
    frame["xgboost_flag"] = [True, False]
    frame["lightgbm_score"] = [0.7, 0.3]
    frame["lightgbm_flag"] = [True, False]
    frame["if_percentile"] = [0.99, 0.25]
    frame["review_flag"] = frame.control_flag | frame.isolation_forest_flag
    frame["priority"] = [100.0, 1.0]
    frame["supervised_scope"] = [True, True]
    frame.to_parquet(output / "audit.parquet", index=False)
    ordered.to_parquet(normalized / "events.parquet", index=False)
    (output / "summary.json").write_text(json.dumps({
        "control_flagged_cases": int(frame.control_flag.sum()),
        "statistical_flagged_cases": int(frame.isolation_forest_flag.sum()),
        "real_precision": None,
        "real_recall": None,
    }), encoding="utf-8")
    joblib.dump({"thresholds": {"isolation_forest": 0.5, "xgboost": 0.5, "lightgbm": 0.5}}, output / "models.joblib")
    model_bundle = joblib.load(output / "models.joblib")
    model_bundle["experiment_thresholds"] = {"isolation_forest": 0.5}
    joblib.dump(model_bundle, output / "models.joblib")
    real_data_export.freeze_analysis(root, code_root=PROJECT_ROOT)
    return root, manifest


def test_summary_and_candidates_keep_unlabelled_truth_claims_explicit(real_review_root):
    root, _ = real_review_root
    service = RealDataReview(root, code_root=PROJECT_ROOT)
    summary = service.summary()
    assert summary["source_integrity"]["verified"] is True
    assert summary["real_precision"] is None and summary["real_recall"] is None
    assert summary["confirmed_fraud_count"] is None
    assert summary["dataset"]["labels_available"] is False
    assert summary["analysis_id"] == summary["source_integrity"]["analysis_id"]

    page = service.candidates(q="vendor-a", channel="all", page=1, page_size=10)
    assert page["total"] == 1 and len(page["candidates"]) == 1
    candidate = page["candidates"][0]
    assert candidate["case_id"] == "candidate"
    assert candidate["fraud_confirmed"] is False
    assert candidate["legal_violation_confirmed"] is False
    assert candidate["review_status"] == "unreviewed_candidate"


def test_candidate_queries_reuse_precomputed_sorted_channel_and_search_views(real_review_root, monkeypatch):
    root, _ = real_review_root
    service = RealDataReview(root, code_root=PROJECT_ROOT)
    expected_process = int(service.audit.loc[service.audit.review_flag, "control_flag"].sum())
    expected_statistical = int(service.audit.loc[service.audit.review_flag, "isolation_forest_flag"].sum())

    def unexpected_resort(*args, **kwargs):
        raise AssertionError("candidate queries must not sort the full candidate table")

    monkeypatch.setattr(pd.DataFrame, "sort_values", unexpected_resort)
    assert service.summary()["candidate_count"] == 1
    assert service.candidates(channel="all")["candidates"][0]["case_id"] == "candidate"
    assert service.candidates(channel="process")["total"] == expected_process
    assert service.candidates(channel="all", q="vendor-a")["total"] == 1
    assert service.candidates(channel="statistical", q="doc-candidate")["total"] == expected_statistical
    assert service.candidates(channel="all", q="no-such-case")["total"] == 0
    assert service.candidates(channel="all", q="candidate\0vendor-a")["total"] == 0
    assert service._audit_by_case.index.is_unique


def test_evidence_returns_one_trace_and_marks_tied_timestamps_uncertain(real_review_root):
    root, _ = real_review_root
    packet = RealDataReview(root, code_root=PROJECT_ROOT).evidence("candidate")
    assert packet["fraud_confirmed"] is False
    assert packet["analysis_id"]
    assert packet["legal_violation_confirmed"] is False
    assert packet["labels_available"] is False
    assert packet["case_context"]["process_category"] == AFTER
    assert packet["flow_guard"].startswith("3-way after-GR")
    assert packet["event_trace"][1]["timestamp_tied"] is True
    assert packet["event_trace"][2]["timestamp_tied"] is True
    assert packet["timestamp_tie_groups"][0]["event_ids"] == ["candidate:1", "candidate:2"]
    assert "do not establish order" in packet["temporal_order_note"]


def test_unflagged_source_case_is_not_an_evidence_candidate(real_review_root):
    root, _ = real_review_root
    with pytest.raises(ReviewCaseNotFound):
        RealDataReview(root, code_root=PROJECT_ROOT).evidence("ordinary")


def test_source_hash_mismatch_fails_closed(real_review_root):
    root, _ = real_review_root
    source = root / "data" / "bpi2019" / "raw" / "BPI_Challenge_2019.xes"
    source.write_bytes(b"modified source")
    with pytest.raises(ValueError, match="pinned publisher"):
        RealDataReview(root, code_root=PROJECT_ROOT)


def test_corrupted_processed_parquet_fails_closed(real_review_root):
    root, _ = real_review_root
    events = root / "data" / "bpi2019" / "normalized" / "events.parquet"
    events.write_bytes(b"corrupted parquet")
    with pytest.raises(ValueError, match="events_parquet_sha256"):
        RealDataReview(root, code_root=PROJECT_ROOT)


def test_model_thresholds_must_match_frozen_analysis(real_review_root):
    root, _ = real_review_root
    output = root / "outputs" / "bpi2019"
    model_path = output / "models.joblib"
    model = joblib.load(model_path)
    model["thresholds"]["isolation_forest"] = 0.75
    joblib.dump(model, model_path)

    frozen_path = output / "analysis_manifest.json"
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    frozen["processed_files"]["models_joblib_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
    frozen["analysis_id"] = real_data_export._analysis_id(frozen)
    summary_path = output / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["analysis_id"] = frozen["analysis_id"]
    summary_path.write_text(json.dumps(summary), encoding="utf-8")
    frozen["summary_sha256"] = hashlib.sha256(summary_path.read_bytes()).hexdigest()
    frozen_path.write_text(json.dumps(frozen), encoding="utf-8")
    with pytest.raises(ValueError, match="Model thresholds"):
        RealDataReview(root, code_root=PROJECT_ROOT)


def test_expert_sample_has_alarm_and_nonalarm_strata_with_blank_labels(real_review_root):
    root, _ = real_review_root
    output = root / "outputs" / "bpi2019"
    sample = pd.read_csv(output / "expert_review_sample.csv", keep_default_na=False)
    protocol = json.loads((output / "expert_review_protocol.json").read_text(encoding="utf-8"))
    assert set(sample.population_group) == {"system_candidate_queue", "outside_candidate_queue"}
    assert sample.inclusion_probability.between(0, 1).all()
    assert (sample.design_weight - 1 / sample.inclusion_probability).abs().max() < 1e-10
    assert sample[["expert_anomaly_label", "fraud_label", "reviewer_verdict", "reviewer_id", "reviewer_notes"]].eq("").all().all()
    assert protocol["label_fields_blank"] is True
    assert protocol["total_sample"] == len(sample)


@pytest.mark.parametrize("case_id", ["candidate", "ordinary"])
def test_blinded_sample_evidence_allows_sampled_alarm_and_nonalarm_without_queue_cues(real_review_root, case_id):
    root, _ = real_review_root
    packet = RealDataReview(root, code_root=PROJECT_ROOT).sample_evidence(case_id)
    assert packet["blinded_review"] is True
    assert packet["case_id"] == case_id
    assert packet["event_trace"]
    assert packet["process_context"]["item_category"] in {AFTER, BEFORE}
    assert packet["labels_available"] is False
    hidden = {
        "model_scores", "shap", "evidence", "control_flags", "finding_types",
        "review_status", "population_group", "sample_stratum", "inclusion_probability",
        "fraud_confirmed", "legal_violation_confirmed",
    }
    assert hidden.isdisjoint(packet)
    assert all(hidden.isdisjoint(event) for event in packet["event_trace"])
    assert "system_candidate_queue" not in json.dumps(packet)
    assert "outside_candidate_queue" not in json.dumps(packet)


def test_blinded_sample_evidence_rejects_cases_outside_frozen_sample(real_review_root):
    root, _ = real_review_root
    with pytest.raises(ReviewCaseNotFound):
        RealDataReview(root, code_root=PROJECT_ROOT).sample_evidence("not-in-sample")


def test_service_rejects_event_parquet_mutation_after_constructor(real_review_root):
    root, _ = real_review_root
    service = RealDataReview(root, code_root=PROJECT_ROOT)
    service.assert_unchanged()
    events = root / "data" / "bpi2019" / "normalized" / "events.parquet"
    with events.open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="changed after startup"):
        service.evidence("candidate")


@pytest.mark.parametrize("category,expected", [
    (AFTER, "3-way after-GR"),
    (BEFORE, "3-way before-GR"),
    (TWO, "2-way flow"),
    (CONSIGNMENT, "Consignment flow"),
])
def test_process_flow_guardrail_descriptions(category, expected):
    assert RealDataReview._flow_guard(category).startswith(expected)
