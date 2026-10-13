import csv
import json
from pathlib import Path

import pytest

from ledger_api.expert_review import ExpertReviewStore
from ledger_api.expert_source import ExpertSampleUnavailable, FrozenExpertSamples


class FakeProvider:
    def __init__(self, root: Path, domain: str, *, missing=False):
        self.output_dir = root / "outputs"
        self.output_dir.mkdir(parents=True)
        self.domain = domain
        self.calls = 0
        self.missing = missing
        if domain == "sales":
            self.source_manifest_path = root / "source_manifest.json"
            self.run = {"analysis_id": "sales-detector-v1"}
            source = {"analysis_id": "sales-source-v1"}
            sample_rows = [
                {"document_id": "001", "partition": "hidden", "candidate": "True", "stratum": "train | candidate"},
                {"document_id": "002", "partition": "hidden", "candidate": "False", "stratum": "train | outside_queue"},
            ]
            protocol = {"sample_size": 2, "strata": [
                {"stratum": "train | candidate", "population": 5, "sample": 1},
                {"stratum": "train | outside_queue", "population": 10, "sample": 1},
            ]}
        else:
            self.normalized_dir = root / "normalized"
            self.normalized_dir.mkdir()
            self.analysis_manifest = {"analysis_id": "bpi-detector-v1"}
            self.output_dir = root / "outputs"
            self.output_dir.mkdir(exist_ok=True)
            self.normalized_dir.joinpath("manifest.json").write_text(json.dumps({"sha256": "bpi-source-v1"}), encoding="utf-8")
            self.source_manifest_path = self.normalized_dir / "manifest.json"
            source = {"sha256": "bpi-source-v1"}
            sample_rows = [
                {"case_id": "01", "review_flag": "True", "sample_stratum": "queue | cat", "stratum_population_size": "8", "stratum_sample_size": "1"},
                {"case_id": "02", "review_flag": "False", "sample_stratum": "outside | cat", "stratum_population_size": "12", "stratum_sample_size": "1"},
            ]
            protocol = {"schema_version": "1.0", "total_sample": 2, "strata": [
                {"stratum": "queue | cat", "population_size": 8, "sample_size": 1},
                {"stratum": "outside | cat", "population_size": 12, "sample_size": 1},
            ]}
        self.source_manifest_path.write_text(json.dumps(source), encoding="utf-8")
        if not missing:
            with (self.output_dir / "expert_review_sample.csv").open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=list(sample_rows[0]))
                writer.writeheader(); writer.writerows(sample_rows)
            (self.output_dir / "expert_review_protocol.json").write_text(json.dumps(protocol), encoding="utf-8")

    def assert_unchanged(self):
        self.calls += 1

    def sample_evidence(self, entity_id):
        return {"entity_id": entity_id, "header": {"amount": 123, "score": 0.8},
                "partition": "validation", "candidate": True,
                "limitations": ["source snapshot"]}


@pytest.fixture(params=["sales", "procurement"])
def setup(tmp_path, request):
    domain = request.param
    provider = FakeProvider(tmp_path / domain, domain)
    store = ExpertReviewStore(tmp_path / "expert_annotations.sqlite")
    samples = FrozenExpertSamples(tmp_path, lambda: provider, lambda: provider, store)
    return domain, provider, store, samples


def test_roster_has_only_entity_ids_and_evidence_hides_selection_cues(setup):
    domain, provider, _, samples = setup
    roster = samples.sample(domain)
    assert roster["total"] == 2
    assert all(set(item) == {"entity_id"} for item in roster["items"])
    binding = {key: roster[key] for key in (
        "sample_id", "source_analysis_id", "detector_analysis_id", "protocol_version", "sample_sha256")}
    evidence = samples.evidence(domain, roster["items"][0]["entity_id"], binding)
    assert evidence["entity_id"] == roster["items"][0]["entity_id"]
    assert evidence["header"] == {"amount": 123}
    assert not {"candidate", "partition", "score"} & set(evidence)
    assert evidence["expert_review_binding"]["sample_id"] == roster["sample_id"]
    assert provider.calls >= 2


def test_annotations_adjudication_and_metrics_are_bound_to_frozen_sample(setup):
    domain, _, _, samples = setup
    roster = samples.sample(domain)
    entity = roster["items"][0]["entity_id"]
    payload = {"expectedbinding": {key: roster[key] for key in (
        "sample_id", "source_analysis_id", "detector_analysis_id", "protocol_version", "sample_sha256")},
        "reviewer_id": "reviewer-a", "label": "anomaly", "note": "source reviewed"}
    samples.annotate(domain, entity, payload)
    samples.annotate(domain, entity, {**payload, "reviewer_id": "reviewer-b"})
    adjudication = samples.adjudicate(domain, entity, {
        **payload, "adjudicator_id": "chair", "protocol_note": "Protocol v1", "label": "anomaly"})
    assert adjudication["valid"] is True
    history = samples.history(domain, entity, payload["expectedbinding"])
    assert history["adjudications"][0]["valid"] is True
    result = samples.metrics(domain, payload["expectedbinding"])
    assert result["binding"]["detector_analysis_id"] == roster["detector_analysis_id"]
    assert result["fraud_metrics_supported"] is False
    with pytest.raises(ValueError, match="stale"):
        samples.history(domain, entity, {**payload["expectedbinding"], "detector_analysis_id": "old"})


def test_missing_source_sample_fails_closed(tmp_path):
    provider = FakeProvider(tmp_path / "missing", "sales", missing=True)
    samples = FrozenExpertSamples(tmp_path, lambda: provider, lambda: provider,
                                  ExpertReviewStore(tmp_path / "review.sqlite"))
    with pytest.raises(ExpertSampleUnavailable, match="missing"):
        samples.sample("sales")


def test_invalid_boolean_and_protocol_count_fail_closed(tmp_path):
    provider = FakeProvider(tmp_path / "bad", "sales")
    sample_path = provider.output_dir / "expert_review_sample.csv"
    sample_path.write_text("document_id,partition,candidate,stratum\n001,x,maybe,train | candidate\n002,x,false,train | outside_queue\n", encoding="utf-8")
    samples = FrozenExpertSamples(tmp_path, lambda: provider, lambda: provider,
                                  ExpertReviewStore(tmp_path / "review.sqlite"))
    with pytest.raises(ExpertSampleUnavailable, match="strict boolean"):
        samples.sample("sales")


def test_expert_review_api_keeps_sample_routes_separate_and_checks_binding(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from ledger_api.main import create_app
    import salt_audit.service

    provider = FakeProvider(tmp_path / "api", "sales")
    monkeypatch.setattr(salt_audit.service, "SalesAuditService", lambda root: provider)
    app = create_app(tmp_path, tmp_path / "old-review-store.sqlite")
    with TestClient(app) as client:
        roster_response = client.get("/api/expert-review/sales/sample")
        assert roster_response.status_code == 200
        roster = roster_response.json()
        assert all(set(item) == {"entity_id"} for item in roster["items"])
        binding = {key: roster[key] for key in (
        "sample_id", "source_analysis_id", "detector_analysis_id", "protocol_version", "sample_sha256")}
        evidence = client.get(f"/api/expert-review/sales/sample/001/evidence", params=binding)
        assert evidence.status_code == 200
        assert "candidate" not in evidence.json() and "partition" not in evidence.json()
        assert client.get("/api/expert-review/sales/sample/absent/evidence", params=binding).status_code == 404
        stale = {**binding, "detector_analysis_id": "old-detector"}
        assert client.get("/api/expert-review/sales/sample/001/evidence", params=stale).status_code == 409
        for reviewer in ("one", "two"):
            result = client.put("/api/expert-review/sales/sample/001/annotations", json={
                "expectedbinding": binding, "reviewer_id": reviewer, "label": "anomaly", "note": "check"})
            assert result.status_code == 200
        result = client.post("/api/expert-review/sales/sample/001/adjudication", json={
            "expectedbinding": binding, "adjudicator_id": "chair", "label": "anomaly",
            "protocol_note": "Protocol v1"})
        assert result.status_code == 200
        assert result.json()["valid"] is True
        metrics = client.get("/api/expert-review/sales/sample/metrics", params=binding)
        assert metrics.status_code == 200
        assert metrics.json()["fraud_metrics_supported"] is False


def test_expert_review_api_reports_unavailable_frozen_sample_as_503(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from ledger_api.main import create_app
    import salt_audit.service

    provider = FakeProvider(tmp_path / "api-missing", "sales", missing=True)
    monkeypatch.setattr(salt_audit.service, "SalesAuditService", lambda root: provider)
    with TestClient(create_app(tmp_path, tmp_path / "old-review-store.sqlite")) as client:
        response = client.get("/api/expert-review/sales/sample")
        assert response.status_code == 503
        assert "missing" in response.json()["detail"].lower()

