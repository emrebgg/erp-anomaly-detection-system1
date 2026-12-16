"""Independent checks against already frozen invoice artifacts; never refits."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from sales_invoices import integrity
from tests.sales_invoice_frozen_paths import follow_outputs_link


ROOT = Path(__file__).resolve().parents[1]
V1 = ROOT / "outputs" / "sales_invoices_v1"
V2 = ROOT / "outputs" / "sales_invoices_v2"


@pytest.fixture(autouse=True, scope="module")
def _outputs_may_be_a_junction():
    with follow_outputs_link(ROOT):
        yield


def _load_controlled(output: Path):
    changes = pd.read_parquet(output / "controlled" / "changes.parquet")
    scores = pd.read_parquet(output / "controlled" / "scores.parquet")
    report = json.loads((output / "controlled_report.json").read_text(encoding="utf-8"))
    return changes, scores, report


def _assert_control_report_matches_rows(changes: pd.DataFrame, scores: pd.DataFrame, report: dict):
    scenario_rows = {row["code"]: row for row in report["scenarios"]}
    assert set(changes.scenario) == set(scenario_rows)
    assert set(scores.scenario) == set(scenario_rows)
    assert len(changes) == report["changed_invoices"]
    assert len(scores) == report["changed_invoices"]
    assert len(changes) == len(scores)
    assert changes.synthetic_invoice_id.is_unique
    assert scores.invoice_id.is_unique
    assert set(changes.synthetic_invoice_id) == set(scores.invoice_id)

    for code, scenario in scenario_rows.items():
        changed = changes.loc[changes.scenario.eq(code)]
        outcomes = scores.loc[scores.scenario.eq(code)]
        assert len(changed) == scenario["changed"]
        assert len(outcomes) == scenario["changed"]
        assert set(changed.expected_finding) == {scenario["expected_finding"]}
        expected = scenario["expected_finding"]
        detected = outcomes.findings_json.map(
            lambda value: expected in {finding["code"] for finding in json.loads(value)}
        )
        assert detected.sum() == scenario["detected"]
        assert np.array_equal(outcomes.intended_finding_detected.astype(bool).to_numpy(), detected.to_numpy())
    assert report["detected_changes"] == sum(row["detected"] for row in scenario_rows.values())
    assert report["real_precision"] is None
    assert report["real_recall"] is None


@pytest.mark.skipif(not (V1 / "manifest.json").is_file(), reason="frozen v1 invoice artifacts are not in this checkout")
def test_v1_manifest_source_and_frozen_partition_populations():
    manifest = integrity.verify_run(ROOT, V1)
    report = json.loads((V1 / "report.json").read_text(encoding="utf-8"))
    documents = pd.read_parquet(V1 / "documents.parquet")
    partitions = {name: set(documents.loc[documents.partition.eq(name), "invoice_id"].astype(str))
                  for name in ("train", "calibration", "test")}

    # Identity is recomputed by the verifier. JSON line endings and model
    # serialization can differ across platforms for a fresh valid run.
    assert len(manifest["analysis_id"]) == 64
    assert manifest["source"]["sha256"] == report["source"]["source_sha256"]
    assert report["source"]["canonical_rows"] == 1_044_848
    assert report["population"]["invoices"] == len(documents) == 53_628
    assert len(partitions["test"]) == 9_441
    assert report["candidate_count"] == int(documents.loc[documents.partition.eq("test"), "flagged"].sum()) == 1_009
    assert not (partitions["train"] & partitions["calibration"])
    assert not (partitions["train"] & partitions["test"])
    assert not (partitions["calibration"] & partitions["test"])
    assert report["real_precision"] is None and report["real_recall"] is None


@pytest.mark.skipif(not (V1 / "manifest.json").is_file(), reason="frozen v1 invoice artifacts are not in this checkout")
def test_v1_saved_model_reproduces_every_test_invoice_and_context_without_refitting():
    integrity.verify_run(ROOT, V1)
    model = joblib.load(V1 / "model.joblib")
    stored_lines = pd.read_parquet(V1 / "lines.parquet")
    test_lines = stored_lines.loc[stored_lines.partition.eq("test")].copy()
    recomputed, line_context = model.score(test_lines)
    stored_docs = pd.read_parquet(V1 / "documents.parquet")
    expected = stored_docs.loc[stored_docs.partition.eq("test")].set_index("invoice_id")
    actual = recomputed.set_index("invoice_id")

    assert set(actual.index) == set(expected.index)
    for field in ("flagged", "structural_count", "repeated_line_count"):
        assert actual[field].astype(bool).equals(expected[field].astype(bool)) if field == "flagged" else actual[field].equals(expected[field])
    for field in ("score", "raw_if_score", "price_ratio_max", "quantity_ratio_max"):
        assert np.allclose(actual[field], expected[field], rtol=0, atol=1e-12, equal_nan=True)
    for invoice_id in actual.index:
        assert actual.at[invoice_id, "channels"] == json.loads(expected.at[invoice_id, "channels_json"])
        assert actual.at[invoice_id, "findings"] == json.loads(expected.at[invoice_id, "findings_json"])

    evidence = line_context.set_index("row_id").sort_index()
    frozen_lines = stored_lines.loc[stored_lines.partition.eq("test")].set_index("row_id").sort_index()
    assert set(evidence.index) == set(frozen_lines.index)
    for field in ("unit_price_reference", "price_history_count", "price_ratio", "quantity_reference",
                  "quantity_ratio", "quantity_upper_bound"):
        assert np.allclose(evidence[field], frozen_lines[field], rtol=0, atol=1e-12, equal_nan=True)

    # This already-seen source pair motivates the separately frozen v2 guard;
    # the v1 artifact preserves what the original detector did with it.
    if {"581483", "C581484"}.issubset(set(actual.index)):
        assert not bool(actual.at["581483", "flagged"])
        assert not bool(actual.at["C581484", "flagged"])


@pytest.mark.skipif(not (V1 / "manifest.json").is_file(), reason="frozen v1 invoice artifacts are not in this checkout")
def test_v1_controlled_counts_match_changes_scores_and_intended_findings():
    integrity.verify_run(ROOT, V1)
    changes, scores, report = _load_controlled(V1)
    _assert_control_report_matches_rows(changes, scores, report)
    real_test_docs = pd.read_parquet(V1 / "documents.parquet")
    test_docs = real_test_docs.loc[real_test_docs.partition.eq("test")]
    assert report["control_invoices"] == len(test_docs)
    assert report["alerted_controls"] == int(test_docs.flagged.sum())


@pytest.mark.skipif(not (V2 / "manifest.json").is_file(), reason="frozen v2 invoice artifacts are not in this checkout")
def test_v2_manifest_binds_parent_and_preserves_v1_source_model_and_prior_test_scope():
    from sales_invoices.integrity_v2 import verify_run as verify_v2

    manifest = verify_v2(ROOT, V2)
    parent = integrity.verify_run(ROOT, V1)
    report = json.loads((V2 / "report.json").read_text(encoding="utf-8"))
    assert manifest["parent"]["analysis_id"] == parent["analysis_id"]
    assert manifest["artifacts"]["lines.parquet"] == parent["artifacts"]["lines.parquet"]
    assert manifest["artifacts"]["model.joblib"] == parent["artifacts"]["model.joblib"]
    assert report["prior_test_seen"] is True
    assert report["independent_test"] is False
    assert report["real_precision"] is None and report["real_recall"] is None


@pytest.mark.skipif(not (V2 / "manifest.json").is_file(), reason="frozen v2 invoice artifacts are not in this checkout")
def test_v2_guardrails_reproduce_test_findings_from_inherited_model_and_lines():
    from sales_invoices.integrity_v2 import verify_run as verify_v2

    verify_v2(ROOT, V2)
    base_model = joblib.load(V2 / "model.joblib")
    guards = joblib.load(V2 / "guardrails.joblib")
    lines = pd.read_parquet(V2 / "lines.parquet")
    test_lines = lines.loc[lines.partition.eq("test")].copy()
    base_docs, _ = base_model.score(test_lines)
    recomputed = guards.enrich(base_docs.reset_index(drop=True), test_lines).set_index("invoice_id")
    stored = pd.read_parquet(V2 / "documents.parquet")
    expected = stored.loc[stored.partition.eq("test")].set_index("invoice_id")

    assert set(recomputed.index) == set(expected.index)
    for field in ("flagged", "structural_count", "global_quantity_extreme_count", "global_line_value_extreme_count"):
        assert recomputed[field].equals(expected[field])
    for field in ("score", "raw_if_score"):
        assert np.allclose(recomputed[field], expected[field], rtol=0, atol=1e-12, equal_nan=True)
    for invoice_id in recomputed.index:
        assert recomputed.at[invoice_id, "channels"] == json.loads(expected.at[invoice_id, "channels_json"])
        assert recomputed.at[invoice_id, "findings"] == json.loads(expected.at[invoice_id, "findings_json"])

    # A focused source regression check: v2 guard findings reach the unseen SKU
    # invoice and its near-immediate opposing-quantity C-prefixed document.
    for invoice_id in ("581483", "C581484"):
        if invoice_id in recomputed.index:
            assert bool(recomputed.at[invoice_id, "flagged"])
            assert any(finding["code"] in {"global_quantity_extreme", "global_line_value_extreme"}
                       for finding in recomputed.at[invoice_id, "findings"])


@pytest.mark.skipif(not (V2 / "manifest.json").is_file(), reason="frozen v2 invoice artifacts are not in this checkout")
def test_v2_controlled_scenarios_match_separate_change_labels():
    from sales_invoices.integrity_v2 import verify_run as verify_v2

    verify_v2(ROOT, V2)
    changes, scores, report = _load_controlled(V2)
    _assert_control_report_matches_rows(changes, scores, report)
    assert len(report["scenarios"]) == 10
    assert report["changed_invoices"] == len(changes) == 800
    assert report["scenarios"][-1]["code"] == "new_product_quantity"
    assert report["scenarios"][-1]["expected_finding"] == "global_quantity_extreme"
