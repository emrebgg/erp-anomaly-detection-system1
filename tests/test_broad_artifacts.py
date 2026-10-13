"""Read-only checks of real-data provenance and evaluation separation."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from procurement.broad_service import BroadReview
from procurement.real_data_service import RealDataReview

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def service():
    if not (ROOT / "outputs/bpi_broad_v3/manifest.json").is_file():
        pytest.skip("verified broad v3 real-data artifacts unavailable")
    source = RealDataReview(ROOT)
    return BroadReview(ROOT, lambda: source)


def test_full_source_workload_and_unlabelled_metrics(service):
    report = service.report
    assert report["source_cases"] == 251734 and report["source_events"] == 1595923
    assert sum(part["cases"] for part in report["source_workload"]) == report["source_cases"]
    assert report["real_precision"] is None and report["real_recall"] is None
    assert "development_context" in report
    packet = service.case("2000013508_00001")
    assert any(f["code"] == "clear_before_required_receipt" for f in packet["typed"]["findings"])
    assert packet["evaluation_context"]["history_complete"] is False
    assert packet["local"]["worst_gaps"]
    assert len(packet["local"]["worst_gaps"]) <= 3


def test_controlled_sets_have_disjoint_source_documents_and_conservative_history(service):
    older = json.loads((ROOT / "outputs/bpi_broad_v2/controlled_expectations.json").read_text())
    fresh = json.loads((service.output / "controlled_expectations.json").read_text())
    audit = service.source_provider().audit.set_index("case_id")
    old_docs = set(audit.loc[[row["source_case_id"] for row in older], "purchase_document"])
    new_docs = set(audit.loc[[row["source_case_id"] for row in fresh], "purchase_document"])
    assert not old_docs & new_docs
    predictions = json.loads((service.output / "controlled_predictions.json").read_text())
    for expected, pred in zip(fresh, predictions):
        if expected["kind"] == "missing_history":
            assert pred["typed"]["findings"]
            assert not pred["observed_ordering"]
        if expected["kind"] == "coverage":
            assert not pred["observed_ordering"]


def test_new_expert_sample_has_weights_for_entire_population_and_blind_source(service):
    frame = pd.read_csv(service.output / "expert_review_sample.csv", keep_default_na=False)
    assert set(frame.review_flag) == {True, False}
    assert len(frame) == service.report["expert_sample_records"] == 240
    assert np.isclose(frame.design_weight.sum(), service.report["source_cases"])
    assert frame.expert_label.eq("").all()
    packet = service.sample_evidence(str(frame.case_id.iloc[0]))
    assert not {"local", "typed", "review_candidate", "partition", "sample_stratum"} & packet.keys()
    assert packet["event_trace"]
