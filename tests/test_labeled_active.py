import json

import pytest

import labeled_erp.service as service


def _selector(root, payload):
    path = root / "outputs" / "sap_ides_active.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.mark.parametrize("payload", [
    {},
    {"version": "v3", "analysis_id": "a" * 64},
    {"version": "v1", "analysis_id": "short"},
    {"version": "v1", "analysis_id": None},
    {"version": "v1", "analysis_id": "a" * 64, "extra": True},
])
def test_active_selector_rejects_malformed_or_unknown_values(tmp_path, payload):
    _selector(tmp_path, payload)
    with pytest.raises(ValueError):
        service.active_selector(tmp_path)


def test_active_review_defaults_to_v1_when_selector_is_missing(tmp_path, monkeypatch):
    calls = []

    class StubReview:
        def __init__(self, root, version="v1"):
            calls.append((root, version))
            self.report = {"analysis_id": "a" * 64}

    monkeypatch.setattr(service, "LabeledReview", StubReview)
    assert service.active_selector(tmp_path) == {"version": "v1", "analysis_id": None}
    review = service.active_review(tmp_path)
    assert calls == [(tmp_path, "v1")]
    assert review.active_selector == {"version": "v1", "analysis_id": None}


def test_active_review_rejects_valid_but_stale_analysis_identity(tmp_path, monkeypatch):
    selector = {"version": "v2", "analysis_id": "b" * 64}
    _selector(tmp_path, selector)

    class StubReview:
        def __init__(self, root, version="v1"):
            assert version == "v2"
            self.report = {"analysis_id": "a" * 64}

    monkeypatch.setattr(service, "LabeledReview", StubReview)
    with pytest.raises(ValueError, match="does not match"):
        service.active_review(tmp_path)
