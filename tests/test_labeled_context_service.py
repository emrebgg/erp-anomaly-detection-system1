import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from labeled_erp import service
from ledger_api.main import create_app


def _source(table):
    row_id = f"{table}:row:0"
    return pd.DataFrame([{
        "_row_id": row_id,
        "_template_id": 1,
        "_label": 1,
        "_process_label": 1,
        "_instance_id": None,
        "Prozess": "P2P",
        "SAFE_RAW": f"raw-{table}",
    }])


def _bundle(table, selected, feature_version):
    return {
        "selected_model": selected,
        "model_feature_versions": {selected: feature_version},
        "thresholds": {selected: 0.5},
    }


def test_v2_service_uses_each_selected_models_feature_version_and_aligns_evidence(tmp_path, monkeypatch):
    report = {"analysis_id": "a" * 64, "version": "sap_ides_context_v2", "tables": []}
    bundles = {
        "accounting": _bundle("accounting", "context_model", "context"),
        "changes": _bundle("changes", "fallback_model", "base"),
    }
    monkeypatch.setattr(service, "verify", lambda *_: report)
    monkeypatch.setattr(service, "load_table", lambda _root, table: _source(table))
    monkeypatch.setattr(service.joblib, "load", lambda path: bundles[Path(path).name.split("_primary_")[0]])

    def parquet(path):
        table = Path(path).name.split("_primary_")[0]
        row_id = f"{table}:row:0"
        if "_predictions" in str(path):
            selected = bundles[table]["selected_model"]
            return pd.DataFrame({"row_id": [row_id], f"{selected}_score": [0.8], f"{selected}_predicted": [True]})
        return pd.DataFrame({"row_id": [row_id], "template_id": [1], "label": [1], "process_label": [1]})

    monkeypatch.setattr(pd, "read_parquet", parquet)
    calls = []

    def build_features(frame, table, version):
        calls.append((table, version))
        return pd.DataFrame({"picked_version": [version], "feature_table": [table]}, index=frame.index)

    monkeypatch.setattr("labeled_erp.features_v2.feature_frame", build_features)

    review = service.LabeledReview(tmp_path, version="v2")

    assert calls == [("accounting", "context"), ("changes", "base")]
    assert review.features["accounting"].loc["accounting:row:0", "picked_version"] == "context"
    assert review.features["changes"].loc["changes:row:0", "picked_version"] == "base"
    assert review.examples("accounting", "tp")["items"][0]["row_id"] == "accounting:row:0"
    evidence = review.evidence("changes", "changes:row:0")
    assert evidence["features"] == {"picked_version": "base", "feature_table": "changes"}
    assert evidence["prediction"]["model"] == "fallback_model"
    assert evidence["truth"]["label"] is True
    assert "Fraud" not in evidence["features"]


def test_active_review_defaults_to_v1_when_selector_is_absent(tmp_path, monkeypatch):
    captured = []

    class StubReview:
        def __init__(self, root, version="v1"):
            captured.append((Path(root), version))
            self.version = version
            self.report = {"analysis_id": "a" * 64}

    monkeypatch.setattr(service, "LabeledReview", StubReview)
    review = service.active_review(tmp_path)
    assert captured == [(tmp_path, "v1")]
    assert review.active_selector == {"version": "v1", "analysis_id": None}


@pytest.mark.parametrize("payload", [
    "{broken",
    json.dumps({"version": "v3", "analysis_id": "a" * 64}),
    json.dumps({"version": "v1", "analysis_id": "short"}),
])
def test_active_selector_rejects_invalid_json_version_or_identity(tmp_path, payload):
    path = tmp_path / "outputs" / "sap_ides_active.json"
    path.parent.mkdir(parents=True)
    path.write_text(payload, encoding="utf-8")
    with pytest.raises((ValueError, json.JSONDecodeError)):
        service.active_selector(tmp_path)


def test_cached_review_rejects_active_pointer_change(tmp_path, monkeypatch):
    path = tmp_path / "outputs" / "sap_ides_active.json"
    path.parent.mkdir(parents=True)
    original = {"version": "v1", "analysis_id": "a" * 64}
    path.write_text(json.dumps(original), encoding="utf-8")
    review = service.LabeledReview.__new__(service.LabeledReview)
    review.root = tmp_path
    review.version = "v1"
    review.output = tmp_path / "outputs" / "sap_ides_labeled_v1"
    review.report = {"analysis_id": original["analysis_id"]}
    review.active_selector = original
    monkeypatch.setattr(service, "verify", lambda *_: review.report)
    review.assert_unchanged()

    path.write_text(json.dumps({"version": "v2", "analysis_id": "b" * 64}), encoding="utf-8")
    with pytest.raises(ValueError, match="Active labelled model changed"):
        review.assert_unchanged()


def test_cached_labeled_route_returns_503_after_active_pointer_changes(tmp_path, monkeypatch):
    path = tmp_path / "outputs" / "sap_ides_active.json"
    path.parent.mkdir(parents=True)
    original = {"version": "v1", "analysis_id": "a" * 64}
    path.write_text(json.dumps(original), encoding="utf-8")

    class StubReview:
        active_selector = original

        def assert_unchanged(self):
            if service.active_selector(tmp_path) != self.active_selector:
                raise ValueError("Active labelled model changed; restart the server")

        def report_payload(self):
            return {"version": "sap_ides_labeled_v1", "analysis_id": original["analysis_id"]}

    monkeypatch.setattr(service, "active_review", lambda _root: StubReview())
    with TestClient(create_app(tmp_path, tmp_path / "reviews.sqlite")) as client:
        first = client.get("/api/labeled-erp/report")
        path.write_text(json.dumps({"version": "v2", "analysis_id": "b" * 64}), encoding="utf-8")
        second = client.get("/api/labeled-erp/report")
    assert first.status_code == 200
    assert second.status_code == 503
    assert "Active labelled model changed" in second.json()["detail"]


def test_active_review_rejects_selector_identity_that_does_not_match_model(tmp_path, monkeypatch):
    path = tmp_path / "outputs" / "sap_ides_active.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"version": "v2", "analysis_id": "a" * 64}), encoding="utf-8")

    class StubReview:
        def __init__(self, root, version="v1"):
            self.report = {"analysis_id": "b" * 64}

    monkeypatch.setattr(service, "LabeledReview", StubReview)
    with pytest.raises(ValueError, match="does not match"):
        service.active_review(tmp_path)
