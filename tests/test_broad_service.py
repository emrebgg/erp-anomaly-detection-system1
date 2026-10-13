import json
from pathlib import Path
from types import SimpleNamespace

import joblib
import numpy as np
import pandas as pd
import pytest

from anomaly_recognition.integrity import sha256
from procurement.analysis import AFTER, CI, GR, IR, PO
from procurement.broad_pipeline import LocalPatterns, ReviewCalibration, scored_rows, verify_run, run
from procurement.broad_service import BroadReview, BroadCaseNotFound


def test_declared_model_digest_is_checked_even_after_output_manifest(tmp_path, monkeypatch):
    output = tmp_path / "out"
    output.mkdir()
    model_path = output / "models.joblib"
    model_path.write_bytes(b"frozen model")
    (output / "freeze.json").write_text(json.dumps({"model_sha256": sha256(model_path)}))
    monkeypatch.setattr("procurement.broad_pipeline.verify_bundle", lambda *args: {"analysis_id": "a"})
    assert verify_run(tmp_path, output)["analysis_id"] == "a"
    model_path.write_bytes(b"changed model")
    with pytest.raises(ValueError, match="pre-outcome"):
        verify_run(tmp_path, output)


def test_partial_run_is_preserved_before_any_fit(tmp_path):
    output = tmp_path / "partial"
    output.mkdir()
    (output / "freeze.json").write_text("keep")
    with pytest.raises(ValueError, match="Preserve incomplete"):
        run(tmp_path, output)
    assert (output / "freeze.json").read_text() == "keep"


def test_full_trace_evaluated_before_preview_and_blind_packet_no_model(tmp_path, monkeypatch):
    output = tmp_path / "outputs/bpi_broad_v2"
    output.mkdir(parents=True)
    normalized = tmp_path / "source"
    normalized.mkdir()
    case = {"case_id": "a", "purchase_document": "doc", "item_category": AFTER,
            "goods_receipt_required": True, "gr_based_invoice": True}
    start = pd.Timestamp("2018-01-01", tz="UTC")
    activities = [PO, GR, IR, CI] + ["Change Price"]*1997
    events = pd.DataFrame({"case_id": "a", "event_id": [f"e{i}" for i in range(2001)], "activity": activities,
                           "timestamp": [start + pd.Timedelta(hours=i) for i in range(2001)], "source_order": np.arange(2001)})
    # A repeated GR beyond the preview creates an ambiguity visible only in full assessment.
    events.loc[2000, "activity"] = GR
    pd.DataFrame([case]).to_parquet(normalized / "cases.parquet", index=False)
    events.to_parquet(normalized / "events.parquet", index=False)
    train = pd.DataFrame({"case_id": [f"t{i}" for i in range(80)], "item_category": AFTER})
    sequences = {cid: ((PO,), (GR,), (IR,), (CI,)) for cid in train.case_id}
    times = {cid: tuple((start + pd.Timedelta(hours=i)).value for i in range(4)) for cid in train.case_id}
    model = LocalPatterns().fit(train, sequences, times)
    scores = scored_rows(model, train, sequences, times)
    calibration = ReviewCalibration(min_support=2).fit(scores)
    joblib.dump({"model": model, "calibration": calibration}, output / "models.joblib")
    row = {"case_id": "a", "purchase_document": "doc", "item_category": AFTER, "review_candidate": True,
           "signal_families": 1, "priority_percentile": 100.0}
    pd.DataFrame([row]).to_parquet(output / "source_scores.parquet", index=False)
    pd.DataFrame({"case_id": ["a"]}).to_csv(output / "expert_review_sample.csv", index=False)
    (output / "freeze.json").write_text(json.dumps({"code_sha256": {}, "source_sha256": {}}))
    (output / "manifest.json").write_text(json.dumps({"files": {"models.joblib": "unused"}}))
    (output / "manifest.sha256").write_text("unused")
    monkeypatch.setattr("procurement.broad_service.verify_run", lambda *args: {"analysis_id": "new", "source_analysis_id": "old", "source_cases": 1})
    source = SimpleNamespace(normalized_dir=normalized, analysis_manifest={"analysis_id": "old"}, assert_unchanged=lambda: None)
    service = BroadReview(tmp_path, lambda: source)
    result = service.case("a")
    assert result["event_count"] == 2001 and len(result["events"]) == 2000
    assert result["events_truncated"] and result["evaluation_context"]["full_source_trace_used"]
    assert any(issue["code"] == "repeated_event_order_ambiguous" for issue in result["typed"]["coverage"]["issues"])
    blind = service.sample_evidence("a")
    assert not {"local", "typed", "partition", "review_candidate"} & blind.keys()
    import io
    assert len(pd.read_csv(io.BytesIO(service.events_csv("a")))) == 2001
    with pytest.raises(BroadCaseNotFound):
        service.case("unknown")
    (output / "models.joblib").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="changed"):
        service.assert_unchanged()
    # An incomplete newer output is never silently replaced by the older run.
    (tmp_path / "outputs/bpi_broad_v3").mkdir()
    with pytest.raises(FileNotFoundError):
        BroadReview(tmp_path, lambda: source)
