"""Typed-recognition routes stay separate from model queues and review state."""
from fastapi.testclient import TestClient

from ledger_api.main import create_app
from ledger_api.recognition import RecognitionEntityNotFound, RecognitionUnavailable, TypedRecognition


def test_recognition_endpoints_are_separate_and_return_typed_unlabeled_findings(tmp_path, monkeypatch):
    class Service:
        def __init__(self, root, domain, source_provider):
            self.domain = domain

        def assert_unchanged(self):
            return None

        def report_payload(self):
            return {"analysis_id": f"{self.domain}-recognition", "real_precision": None, "real_recall": None,
                    "controlled_metrics": {"records": 4}}

        def examples(self):
            return {"analysis_id": f"{self.domain}-recognition", "total": 1,
                    "items": [{"example_id": "demo-1", "scenario": "known variation", "label_kind": "controlled_injected_deviation"}]}

        def source_findings(self, q, page, page_size, status):
            return {"analysis_id": "bpi-recognition", "items": [], "total": 0,
                    "page": page, "page_size": page_size, "query": q, "status": status}

        def example(self, example_id):
            if example_id != "demo-1":
                raise RecognitionEntityNotFound(example_id)
            return {"analysis_id": f"{self.domain}-recognition", "example_id": example_id,
                    "label_kind": "controlled_injected_deviation", "changes": []}

        def evaluate_sales_order(self, document_id):
            if document_id != "1001":
                raise RecognitionEntityNotFound(document_id)
            return {"analysis_id": "sales-recognition", "document_id": document_id,
                    "findings": [{"code": "missing_ref", "title": "Missing source reference", "severity": "high",
                                  "evidence_status": "observed_deviation", "explanation": "A source key is unresolved.",
                                  "source_event_ids": ["row-2"], "observed": {"ref": 7}, "expected": "known key",
                                  "limitations": []}], "limitations": ["No fraud labels."],
                    "checks_scope": "source_record_integrity", "verified_all_items": True,
                    "no_findings_does_not_prove_normality": True}

        def evaluate_procurement_case(self, case_id):
            if case_id != "case-1":
                raise RecognitionEntityNotFound(case_id)
            return {"analysis_id": "bpi-recognition", "case_id": case_id,
                    "findings": [{"code": "ordering", "title": "Event order review", "severity": "low",
                                  "evidence_status": "review_signal", "explanation": "Sequence needs context.",
                                  "source_event_ids": ["evt-1", "evt-2"], "observed": [], "expected": "validated order",
                                  "limitations": []}], "limitations": ["No anomaly labels."],
                    "checks_scope": "recorded_process_sequence", "source_event_count": 2,
                    "no_findings_does_not_prove_normality": True}

    monkeypatch.setattr("ledger_api.recognition.TypedRecognition", Service)
    app = create_app(tmp_path, tmp_path / "reviews.sqlite")
    client = TestClient(app)
    assert client.get("/api/sales-real/recognition-report").json()["real_precision"] is None
    assert client.get("/api/sales-real/recognition-examples").json()["total"] == 1
    example = client.get("/api/sales-real/recognition-examples/demo-1").json()
    assert example["label_kind"] == "controlled_injected_deviation"
    assert client.get("/api/sales-real/recognition-examples/not-found").status_code == 404
    packet = client.get("/api/sales-real/documents/1001/recognition").json()
    assert packet["findings"][0]["evidence_status"] == "observed_deviation"
    assert packet["verified_all_items"] is True and packet["no_findings_does_not_prove_normality"] is True
    assert client.get("/api/sales-real/documents/1002/recognition").status_code == 404

    bpi = client.get("/api/real-data/cases/case-1/recognition").json()
    assert bpi["findings"][0]["evidence_status"] == "review_signal"
    assert bpi["no_findings_does_not_prove_normality"] is True
    assert client.get("/api/real-data/cases/missing/recognition").status_code == 404
    queue = client.get("/api/real-data/recognition-source-findings?q=invoice&page=2&page_size=10&status=review_signal").json()
    assert queue["query"] == "invoice" and queue["page"] == 2 and queue["page_size"] == 10
    assert queue["status"] == "review_signal"
    assert client.get("/api/health").status_code == 200


def test_recognition_unavailable_is_503_and_does_not_claim_zero_metrics(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RecognitionUnavailable("integrity check failed")

    monkeypatch.setattr("ledger_api.recognition.TypedRecognition", fail)
    app = create_app(tmp_path, tmp_path / "reviews.sqlite")
    client = TestClient(app)
    response = client.get("/api/sales-real/recognition-report")
    assert response.status_code == 503
    assert "integrity" in response.json()["detail"]
    assert client.get("/api/health").status_code == 200


def test_complete_source_order_with_no_items_reaches_typed_empty_packet_rule():
    import pyarrow as pa

    class Dataset:
        def __init__(self, rows, schema):
            self.rows = rows
            self.schema = schema

        def to_table(self, filter=None):
            return pa.Table.from_pylist(self.rows, schema=self.schema)

    class Source:
        analysis_id = "source-v1"
        _source_files = {
            "salesdocument.parquet": Dataset([], pa.schema([("SALESDOCUMENT", pa.int64())])),
            "salesdocumentitem.parquet": Dataset([], pa.schema([("SALESDOCUMENT", pa.int64())])),
            "customer.parquet": Dataset([], pa.schema([("CUSTOMER", pa.int64()), ("ADDRESSID", pa.int64())])),
            "address.parquet": Dataset([], pa.schema([("ADDRESSID", pa.int64())])),
        }

        def _source_rows(self, table, field, value):
            assert (table, field, value) == ("salesdocument.parquet", "SALESDOCUMENT", 41)
            return [{"SALESDOCUMENT": 41}]

        def assert_unchanged(self):
            return None

    recognition = object.__new__(TypedRecognition)
    recognition.analysis_id = "recognition-v1"
    recognition.report = {"limitations": []}
    recognition.source_provider = Source
    recognition._fingerprints = {}
    from salt_audit.recognition import evaluate_order
    recognition._evaluate = evaluate_order

    result = recognition.evaluate_sales_order("41")
    assert result["verified_all_items"] is True
    assert [finding["code"] for finding in result["findings"]] == ["no_items_in_complete_packet"]
    assert result["findings"][0]["evidence_status"] == "review_signal"
    assert result["item_total"] == 0 and result["items"] == []
    assert result["header"]["SALESDOCUMENT"] == 41 and result["master_context_complete"] is True

    try:
        recognition.evaluate_sales_order("99999999999999999999999999999999")
    except RecognitionEntityNotFound:
        pass
    else:
        raise AssertionError("Out-of-range document IDs should be treated as missing, not backend errors")


def test_sales_source_checks_all_lines_and_caps_the_display_preview():
    import pyarrow as pa

    rows = [{"ID": index, "SALESDOCUMENT": 41, "SALESDOCUMENTITEM": f"{index:06d}"}
            for index in range(201)]

    class Dataset:
        def __init__(self, rows, schema):
            self.rows = rows
            self.schema = schema

        def to_table(self, filter=None):
            return pa.Table.from_pylist(self.rows, schema=self.schema)

    class Source:
        analysis_id = "source-v1"
        _source_files = {
            "salesdocument.parquet": Dataset([], pa.schema([("SALESDOCUMENT", pa.int64())])),
            "salesdocumentitem.parquet": Dataset(rows, pa.schema([
                ("ID", pa.int64()), ("SALESDOCUMENT", pa.int64()), ("SALESDOCUMENTITEM", pa.string()),
            ])),
            "customer.parquet": Dataset([], pa.schema([("CUSTOMER", pa.int64()), ("ADDRESSID", pa.int64())])),
            "address.parquet": Dataset([], pa.schema([("ADDRESSID", pa.int64())])),
        }

        def _source_rows(self, table, field, value):
            return [{"SALESDOCUMENT": 41}]

        def assert_unchanged(self):
            return None

    checked = []
    recognition = object.__new__(TypedRecognition)
    recognition.analysis_id = "recognition-v1"
    recognition.report = {"limitations": []}
    recognition.source_provider = Source
    recognition._fingerprints = {}
    recognition._evaluate = lambda header, items, customers, addresses, **kwargs: checked.append(
        (len(items), kwargs["master_data_complete"])) or []

    result = recognition.evaluate_sales_order("41")
    assert checked == [(201, True)]
    assert result["verified_all_items"] is True
    assert result["item_total"] == 201 and len(result["items"]) == 200
    assert result["items_truncated"] is True


def test_artifact_stat_guard_fails_closed_after_verified_file_changes(tmp_path):
    from ledger_api.recognition import TypedRecognition

    tracked = tmp_path / "frozen-code.py"
    tracked.write_text("version one", encoding="utf-8")

    class Source:
        def assert_unchanged(self):
            return None

    recognition = object.__new__(TypedRecognition)
    recognition.source_provider = Source
    info = tracked.stat()
    recognition._fingerprints = {str(tracked.resolve()): (info.st_size, info.st_mtime_ns)}
    tracked.write_text("version two has different bytes", encoding="utf-8")
    try:
        recognition.assert_unchanged()
    except RecognitionUnavailable as exc:
        assert "changed" in str(exc)
    else:
        raise AssertionError("Changed recognition code must invalidate the active service")


def test_procurement_source_recognition_does_not_require_sequence_bundle(tmp_path, monkeypatch):
    class PublisherSource:
        normalized_dir = tmp_path
        analysis_manifest = {"analysis_id": "publisher-snapshot"}

        def assert_unchanged(self):
            return None

    publisher = PublisherSource()
    monkeypatch.setattr("procurement.real_data_service.RealDataReview", lambda root: publisher)

    def sequence_bundle_must_not_load(*args, **kwargs):
        raise AssertionError("Typed record checks must not load sequence-ranking artifacts")

    monkeypatch.setattr("procurement.sequence_service.SequenceReviewService", sequence_bundle_must_not_load)

    class CapturingRecognition:
        def __init__(self, root, domain, source_provider):
            assert domain == "procurement"
            assert source_provider() is publisher

        def assert_unchanged(self):
            return None

        def report_payload(self):
            return {"analysis_id": "typed-report", "real_precision": None, "real_recall": None}

    monkeypatch.setattr("ledger_api.recognition.TypedRecognition", CapturingRecognition)
    client = TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite"))
    assert client.get("/api/real-data/recognition-report").status_code == 200


def test_procurement_recognition_reads_normalized_publisher_snapshot(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    normalized = tmp_path / "normalized"
    normalized.mkdir()
    pq.write_table(pa.Table.from_pylist([{"case_id": "case-1", "item_category": "invoice", "trace_complete": True}]),
                   normalized / "cases.parquet")
    pq.write_table(pa.Table.from_pylist([{"case_id": "case-1", "timestamp": "2019-01-01T00:00:00Z",
                                          "source_order": 0, "activity": "Create"}]),
                   normalized / "events.parquet")

    class PublisherSource:
        normalized_dir = normalized
        analysis_manifest = {"analysis_id": "publisher-snapshot-v2"}

        def assert_unchanged(self):
            return None

    source = PublisherSource()
    recognition = object.__new__(TypedRecognition)
    recognition.analysis_id = "typed-v3"
    recognition.report = {"limitations": []}
    recognition.source_provider = lambda: source
    recognition._fingerprints = {}
    def evaluate(case, events):
        assert case["trace_complete"] is False
        return []
    recognition._evaluate = evaluate

    packet = recognition.evaluate_procurement_case("case-1")
    assert packet["case"]["item_category"] == "invoice"
    assert packet["case"]["trace_complete"] is True
    assert packet["evaluation_context"]["trace_complete"] is False
    assert packet["source_analysis_id"] == "publisher-snapshot-v2"
    assert packet["source_event_count"] == 1
