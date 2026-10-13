from fastapi.testclient import TestClient

from ledger_api.main import create_app
from procurement.broad_service import BroadCaseNotFound


def test_broad_routes_require_integrity_and_validate_filters(tmp_path, monkeypatch):
    class Source:
        def __init__(self, root):
            pass

        def assert_unchanged(self):
            pass

    class Broad:
        def __init__(self, root, source_provider):
            self.report = {"analysis_id": "frozen", "real_precision": None, "real_recall": None}

        def assert_unchanged(self):
            pass

        def candidates(self, q, page, page_size, signal):
            return {"items": [], "total": 0, "query": q, "page": page, "page_size": page_size, "signal": signal}

        def case(self, case_id):
            if case_id != "known":
                raise BroadCaseNotFound(case_id)
            return {"case": {"case_id": case_id}, "typed": {"coverage": {"status": "partial"}}, "local": None}

        def events_csv(self, case_id):
            self.case(case_id)
            return b"case_id,activity\nknown,example\n"

    monkeypatch.setattr("procurement.real_data_service.RealDataReview", Source)
    monkeypatch.setattr("procurement.broad_service.BroadReview", Broad)
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        assert client.get("/api/real-data/broad-report").json()["real_precision"] is None
        page = client.get("/api/real-data/broad-candidates?q=literal&page=2&page_size=10&signal=timing").json()
        assert page["signal"] == "timing" and page["page"] == 2 and page["query"] == "literal"
        assert client.get("/api/real-data/broad-candidates?signal=fraud").status_code == 422
        assert client.get("/api/real-data/broad-candidates?page_size=101").status_code == 422
        assert client.get("/api/real-data/broad-cases/known").json()["typed"]["coverage"]["status"] == "partial"
        assert client.get("/api/real-data/broad-cases/absent").status_code == 404
        csv = client.get("/api/real-data/broad-cases/known/events.csv")
        assert csv.status_code == 200 and csv.text.count("\n") == 2
        assert client.get("/api/real-data/broad-cases/absent/events.csv").status_code == 404


def test_missing_broad_artifacts_are_unavailable_not_normal(tmp_path):
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        response = client.get("/api/real-data/broad-report")
        assert response.status_code == 503
        assert "real_precision" not in response.json()


def test_actual_app_review_mode_blocks_prediction_files(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERT_REVIEW_ONLY", "1")
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        assert client.get("/api/expert-review/mode").json() == {"review_only": True}
        assert client.get("/api/real-data/broad-report").status_code == 403
        assert client.get("/api/sales-real/files/sample.csv").status_code == 403
        assert client.get("/api/real-data/files/real-data-expert-sample.csv").status_code == 403
        assert client.get("/gercek-veri", follow_redirects=False).status_code == 307
