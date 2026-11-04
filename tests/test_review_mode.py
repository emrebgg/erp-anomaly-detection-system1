from fastapi import FastAPI
from fastapi.testclient import TestClient

from ledger_api.review_mode import ReviewOnlyGuard, review_only_enabled


def test_review_only_requires_explicit_one():
    assert review_only_enabled("1") is True
    for value in (None, "", "0", "true", "yes"):
        assert review_only_enabled(value) is False
    assert review_only_enabled(" 1 ") is True


def test_default_guard_passes_all_requests_unchanged():
    app = FastAPI()

    @app.get("/api/research")
    def research():
        return {"ok": True}

    client = TestClient(ReviewOnlyGuard(app, enabled=False))
    assert client.get("/api/research").status_code == 200
    assert client.get("/gercek-veri").status_code == 404


def test_guard_allows_health_review_api_and_reviewer_shell():
    app = FastAPI()

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/expert-review/mode")
    def mode():
        return {"review_only": True}

    @app.get("/api/client-profile")
    def profile():
        return {"mode": "research", "version": 1}

    @app.get("/api/expert-review/sample")
    def sample():
        return {"items": []}

    @app.get("/")
    def index():
        return {"page": "index"}

    @app.get("/assets/app.js")
    def asset():
        return {"page": "asset"}

    @app.get("/uzman-incelemesi")
    def reviewer():
        return {"page": "reviewer"}

    client = TestClient(ReviewOnlyGuard(app, enabled=True))
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/client-profile").json() == {"mode": "research", "version": 1}
    assert client.get("/api/expert-review/mode").json() == {"review_only": True}
    assert client.get("/api/expert-review/sample").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/uzman-incelemesi").status_code == 200


def test_guard_blocks_researcher_apis_and_redirects_researcher_pages():
    app = FastAPI()

    @app.get("/api/sales-real/files/sample.csv")
    def raw_sample():
        return {"candidate": True}

    @app.get("/api/meta")
    def meta():
        return {"datasets": []}

    client = TestClient(ReviewOnlyGuard(app, enabled=True))
    for path in ("/api/sales-real/files/sample.csv", "/api/meta", "/api/docs", "/api"):
        response = client.get(path)
        assert response.status_code == 403
        assert response.json()["detail"]
    for path in ("/gercek-veri", "/gercek-satis", "/inceleme", "/raporlar", "/unknown"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 307
        assert response.headers["location"] == "/uzman-incelemesi"
