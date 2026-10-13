from fastapi.testclient import TestClient

from ledger_api.main import create_app
from labeled_erp.service import LabeledRowNotFound


def test_labeled_report_returns_503_when_bundle_is_missing(tmp_path, monkeypatch):
    class MissingBundle:
        def __init__(self, root):
            raise FileNotFoundError("outputs/sap_ides_labeled_v1/report.json")

    monkeypatch.setattr("labeled_erp.service.LabeledReview", MissingBundle)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        response = client.get("/api/labeled-erp/report")
    assert response.status_code == 503
    assert "Etiketli SAP deneyi hazır değil" in response.json()["detail"]


def test_labeled_diagnostics_returns_503_when_artifact_is_missing(tmp_path, monkeypatch):
    class StubService:
        output = tmp_path / "outputs" / "sap_ides_labeled_v1"

        def __init__(self, root):
            pass

        def assert_unchanged(self):
            pass

        def report_payload(self):
            return {"analysis_id": "parent-v1"}

    monkeypatch.setattr("labeled_erp.service.LabeledReview", StubService)

    def missing_diagnostics(*_args):
        raise FileNotFoundError("diagnostics/report.json")

    monkeypatch.setattr("labeled_erp.diagnostic_service.read_diagnostics", missing_diagnostics)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        response = client.get("/api/labeled-erp/diagnostics")

    assert response.status_code == 503
    assert "hata incelemesi hazır değil" in response.json()["detail"]


def test_labeled_examples_reject_invalid_table_and_outcome_before_loading_service(tmp_path, monkeypatch):
    class UnexpectedService:
        def __init__(self, root):
            raise AssertionError("Validation must happen before loading the experiment")

    monkeypatch.setattr("labeled_erp.service.LabeledReview", UnexpectedService)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        bad_table = client.get("/api/labeled-erp/examples?table=ledger&outcome=fn")
        bad_outcome = client.get("/api/labeled-erp/examples?table=accounting&outcome=fraud")
    assert bad_table.status_code == 422
    assert bad_outcome.status_code == 422


def test_labeled_evidence_not_found_is_404(tmp_path, monkeypatch):
    class StubService:
        def __init__(self, root):
            pass

        def assert_unchanged(self):
            pass

        def evidence(self, table, row_id):
            raise LabeledRowNotFound(row_id)

    monkeypatch.setattr("labeled_erp.service.LabeledReview", StubService)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        response = client.get("/api/labeled-erp/evidence/accounting/not-a-row")
    assert response.status_code == 404
    assert response.json()["detail"] == "Kayıt etiketli SAP kaynağında bulunamadı."


def test_expert_only_guard_blocks_labeled_experiment_api_and_page(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERT_REVIEW_ONLY", "1")
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        report = client.get("/api/labeled-erp/report")
        page = client.get("/etiketli-erp", follow_redirects=False)
    assert report.status_code == 403
    assert page.status_code == 307
    assert page.headers["location"] == "/uzman-incelemesi"
