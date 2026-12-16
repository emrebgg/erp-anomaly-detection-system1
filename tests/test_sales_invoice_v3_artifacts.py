from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from sales_invoices import integrity_v2, integrity_v3
from sales_invoices.pipeline_v2 import unpack
from sales_invoices.price_calibration_v3 import InvoicePriceCalibration, enrich_documents
from tests.sales_invoice_frozen_paths import follow_outputs_link


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "sales_invoices_v3"


@pytest.fixture(autouse=True, scope="module")
def _outputs_may_be_a_junction():
    with follow_outputs_link(ROOT):
        yield


@pytest.fixture(scope="module")
def audit_bundle():
    if not (OUTPUT / "manifest.json").exists():
        pytest.skip("Optional frozen V3 bundle is not present")
    manifest = integrity_v3.verify_run(ROOT, OUTPUT)
    parent_output = ROOT / manifest["parent"]["path"]
    parent_manifest = integrity_v2.verify_run(ROOT, parent_output)
    assert parent_manifest["analysis_id"] == manifest["parent"]["analysis_id"]

    source_lines = pd.read_parquet(parent_output / "lines.parquet")
    augmented_lines = pd.read_parquet(OUTPUT / "lines.parquet")
    source_docs = unpack(pd.read_parquet(parent_output / "documents.parquet"))
    augmented_docs = unpack(pd.read_parquet(OUTPUT / "documents.parquet"))
    stored_price_scores = {
        name: pd.read_parquet(OUTPUT / f"price_scores_{name}.parquet")
        for name in ("supported_levels", "conditional_quantiles")
    }
    paired_changes = pd.read_parquet(OUTPUT / "controlled" / "paired_price_changes.parquet")
    paired_scores = pd.read_parquet(OUTPUT / "controlled" / "paired_price_scores.parquet")
    models_bundle = joblib.load(OUTPUT / "price_models.joblib")
    test_lines = source_lines.loc[source_lines.partition.eq("test")].copy()
    computed = {}
    calibrated = {}
    for name, model in models_bundle["models"].items():
        raw = model.score_lines(test_lines)
        scored = models_bundle["calibrations"][name][0.01].score(raw)
        stored = stored_price_scores[name].loc[
            stored_price_scores[name].row_id.isin(test_lines.row_id)
        ].sort_values("row_id").reset_index(drop=True)
        computed[name] = raw.sort_values("row_id").reset_index(drop=True)
        calibrated[name] = scored.sort_values("row_id").reset_index(drop=True)
        assert len(computed[name]) == len(test_lines)
        assert len(stored) == len(test_lines)
        for column in ("price_supported", "price_context_level", "price_reference_method"):
            if column in stored and column in computed[name]:
                assert computed[name][column].tolist() == stored[column].tolist(), (name, column)
        for column in ("price_nonconformity", "context_price", "price_lower", "price_upper",
                       "price_support_invoices"):
            if column in stored and column in computed[name]:
                np.testing.assert_allclose(computed[name][column], stored[column], rtol=1e-9, atol=1e-10,
                                           equal_nan=True, err_msg=f"{name}.{column}")
    primary_lines = augmented_lines.loc[augmented_lines.partition.eq("test")].sort_values(
        "row_id", kind="stable").reset_index(drop=True)
    calibrated_primary = calibrated["supported_levels"]
    assert primary_lines.row_id.tolist() == calibrated_primary.row_id.tolist()
    assert primary_lines.price_context_flag.astype(bool).tolist() == calibrated_primary.price_context_flag.astype(bool).tolist()
    for column in ("price_context_threshold", "price_nonconformity", "context_price", "price_lower",
                   "price_upper", "price_support_invoices"):
        np.testing.assert_allclose(primary_lines[column], calibrated_primary[column], rtol=1e-9, atol=1e-10,
                                   equal_nan=True, err_msg=f"augmented primary {column}")
    return {
        "manifest": manifest, "parent_manifest": parent_manifest,
        "parent_output": parent_output, "source_lines": source_lines,
        "augmented_lines": augmented_lines, "source_docs": source_docs,
        "augmented_docs": augmented_docs, "stored_price_scores": stored_price_scores,
        "paired_changes": paired_changes, "paired_scores": paired_scores,
        "models_bundle": models_bundle, "test_lines": test_lines, "computed": computed,
        "calibrated": calibrated,
    }


def test_v3_preserves_parent_source_rows_and_inherits_model_identity(audit_bundle):
    parent = audit_bundle["source_lines"]
    augmented = audit_bundle["augmented_lines"]
    manifest = audit_bundle["manifest"]
    assert manifest["parent"]["analysis_id"]
    parent_artifacts = audit_bundle["parent_manifest"]["artifacts"]
    assert manifest["artifacts"]["model.joblib"] == parent_artifacts["model.joblib"]
    assert manifest["artifacts"]["guardrails.joblib"] == parent_artifacts["guardrails.joblib"]
    assert set(parent.columns).issubset(augmented.columns)
    left = parent.sort_values("row_id", kind="stable").reset_index(drop=True)
    right = augmented.loc[:, parent.columns].sort_values("row_id", kind="stable").reset_index(drop=True)
    pd.testing.assert_frame_equal(left, right, check_dtype=True, check_exact=True)


def test_v3_recomputed_all_test_line_scores_match_frozen_scores(audit_bundle):
    for name, actual in audit_bundle["computed"].items():
        expected = audit_bundle["stored_price_scores"][name].loc[
            audit_bundle["stored_price_scores"][name].row_id.isin(audit_bundle["test_lines"].row_id)
        ].sort_values("row_id").reset_index(drop=True)
        assert actual.row_id.tolist() == expected.row_id.tolist()
        for column in ("price_supported", "price_context_level", "price_reference_method"):
            if column not in actual or column not in expected:
                continue
            assert actual[column].tolist() == expected[column].tolist()
        np.testing.assert_allclose(actual.price_nonconformity, expected.price_nonconformity,
                                   rtol=1e-9, atol=1e-10, equal_nan=True)
    augmented = audit_bundle["augmented_lines"].loc[
        audit_bundle["augmented_lines"].partition.eq("test")
    ].sort_values("row_id", kind="stable").reset_index(drop=True)
    calibrated_primary = audit_bundle["calibrated"]["supported_levels"]
    assert augmented.row_id.tolist() == calibrated_primary.row_id.tolist()
    assert augmented.price_context_flag.astype(bool).tolist() == calibrated_primary.price_context_flag.astype(bool).tolist()


def test_v3_candidate_totals_match_recomputed_one_percent_calibration(audit_bundle):
    report = json.loads((OUTPUT / "report.json").read_text(encoding="utf-8"))
    model_reports = {item["name"]: item for item in report["price_context_experiment"]["models"]}
    baseline = audit_bundle["source_docs"].loc[:, ["invoice_id", "partition", "flagged"]]
    test_ids = set(baseline.loc[baseline.partition.eq("test"), "invoice_id"])
    for model_name, lines in audit_bundle["calibrated"].items():
        documents = InvoicePriceCalibration.documents(lines)
        flags = lines.groupby("invoice_id", sort=False).price_context_flag.any()
        documents["price_alert"] = documents.invoice_id.map(flags).fillna(False).astype(bool)
        documents = documents.merge(baseline, on="invoice_id", validate="one_to_one")
        test = documents.loc[documents.partition.eq("test")]
        operating_point = next(point for point in model_reports[model_name]["operating_points"]
                               if point["budget"] == 0.01)
        assert int(test.price_supported_line_count.gt(0).sum()) == operating_point["test_supported_invoices"]
        assert int(test.price_alert.sum()) == operating_point["test_price_alerts"]
        assert int((test.price_alert & ~test.flagged.astype(bool)).sum()) == operating_point["test_new_candidates"]
        assert set(test.invoice_id) == test_ids


def test_v3_test_document_enrichment_reproduces_frozen_decisions(audit_bundle):
    source_docs = audit_bundle["source_docs"]
    test_ids = set(audit_bundle["test_lines"].invoice_id)
    baseline_test = source_docs.loc[source_docs.invoice_id.isin(test_ids)].copy()
    primary_lines = audit_bundle["calibrated"]["supported_levels"]
    recomputed = enrich_documents(baseline_test, primary_lines)
    frozen = audit_bundle["augmented_docs"].loc[
        audit_bundle["augmented_docs"].partition.eq("test")
    ].set_index("invoice_id")
    recomputed = recomputed.set_index("invoice_id")
    assert set(recomputed.index) == set(frozen.index)
    assert recomputed.flagged.astype(bool).to_dict() == frozen.flagged.astype(bool).to_dict()
    np.testing.assert_allclose(recomputed.score, frozen.score, rtol=1e-12, atol=1e-12)
    assert recomputed.price_context_count.astype(int).to_dict() == frozen.price_context_count.astype(int).to_dict()
    for invoice_id in recomputed.index:
        assert [item["code"] for item in recomputed.at[invoice_id, "findings"]] == [
            item["code"] for item in frozen.at[invoice_id, "findings"]
        ]


def test_v3_subtle_price_hits_recompute_as_new_target_flags(audit_bundle):
    changes = pd.read_parquet(audit_bundle["parent_output"] / "controlled" / "changes.parquet")
    subtle = changes.loc[changes.scenario.eq("subtle_price_up")].copy()
    if subtle.empty:
        pytest.skip("Parent bundle has no subtle-price injected changes")
    source_lines = audit_bundle["source_lines"]
    grouped = {invoice_id: frame for invoice_id, frame in source_lines[
        source_lines.invoice_id.isin(subtle.source_invoice_id)
    ].groupby("invoice_id", sort=False)}
    edits = []
    target_ids = {}
    row_ids_by_invoice = source_lines.groupby("invoice_id", sort=False).row_id.agg(list).to_dict()
    for change in subtle.itertuples():
        frame = grouped[change.source_invoice_id].copy()
        offset = frame.index[frame.row_id.eq(change.original_target_row_id)][0]
        after = json.loads(change.after_json)
        for column in ("stock_code", "quantity", "unit_price", "invoice_date", "customer_id", "country"):
            if column in after:
                value = after[column]
                if column in {"quantity", "unit_price"}:
                    value = float(value)
                elif column == "invoice_date":
                    value = pd.Timestamp(value)
                frame.at[offset, column] = value
        frame["unit_price"] = frame.unit_price.astype(float)
        frame["quantity"] = frame.quantity.astype(float)
        frame["invoice_id"] = change.synthetic_invoice_id
        frame["row_id"] = [f"{change.synthetic_invoice_id}:{i}" for i in range(len(frame))]
        target_ids[change.synthetic_invoice_id] = (
            f"{change.synthetic_invoice_id}:"
            f"{row_ids_by_invoice[change.source_invoice_id].index(change.original_target_row_id)}"
        )
        edits.append(frame)
    edited = pd.concat(edits, ignore_index=True)
    model = audit_bundle["models_bundle"]["models"]["supported_levels"]
    calibration = audit_bundle["models_bundle"]["calibrations"]["supported_levels"][0.01]
    changed_flags = calibration.score(model.score_lines(edited)).set_index("row_id").price_context_flag
    original_flags = audit_bundle["calibrated"]["supported_levels"].set_index("row_id").price_context_flag
    actual_new = {}
    for invoice_id, row_id in target_ids.items():
        source_id = subtle.loc[subtle.synthetic_invoice_id.eq(invoice_id), "original_target_row_id"].iloc[0]
        actual_new[invoice_id] = bool(changed_flags.loc[row_id] and not original_flags.loc[source_id])

    parent_docs = pd.read_parquet(audit_bundle["parent_output"] / "controlled" / "scores.parquet")
    parent_docs = unpack(parent_docs).set_index("invoice_id")
    expected_codes = {row.synthetic_invoice_id: row.expected_finding for row in subtle.itertuples()}
    inherited_hits = {
        invoice_id: expected_codes[invoice_id] in {finding["code"] for finding in parent_docs.loc[invoice_id, "findings"]}
        for invoice_id in expected_codes
    }
    expected_hits = {invoice_id: inherited_hits[invoice_id] or actual_new[invoice_id] for invoice_id in expected_codes}
    report = json.loads((OUTPUT / "controlled_report.json").read_text(encoding="utf-8"))
    scenario = next(item for item in report["scenarios"] if item["code"] == "subtle_price_up")
    assert scenario["new_target_price_findings"] == sum(actual_new.values())
    assert scenario["detected"] == sum(expected_hits.values())
    assert scenario["changed"] == len(subtle)
    assert report["real_precision"] is None and report["real_recall"] is None


def test_v3_paired_price_outcomes_match_recomputed_raw_factors(audit_bundle):
    changes = audit_bundle["paired_changes"]
    if changes.empty:
        pytest.skip("Frozen V3 bundle has no paired-price experiment")
    scores = audit_bundle["paired_scores"]
    source_lines = audit_bundle["source_lines"]
    grouped = {invoice_id: frame for invoice_id, frame in source_lines[
        source_lines.invoice_id.isin(changes.source_invoice_id)
    ].groupby("invoice_id", sort=False)}
    edits = []
    target_source = {}
    source_offsets = source_lines.groupby("invoice_id", sort=False).row_id.agg(list).to_dict()
    for row in changes.itertuples():
        frame = grouped[row.source_invoice_id].copy()
        target = frame.index[frame.row_id.eq(row.original_target_row_id)][0]
        frame.at[target, "unit_price"] = float(row.before_price) * float(row.factor)
        frame["invoice_id"] = row.synthetic_invoice_id
        frame["row_id"] = [f"{row.synthetic_invoice_id}:{i}" for i in range(len(frame))]
        target_source[row.synthetic_invoice_id] = (
            row.original_target_row_id,
            f"{row.synthetic_invoice_id}:{source_offsets[row.source_invoice_id].index(row.original_target_row_id)}",
        )
        edits.append(frame)
    edited = pd.concat(edits, ignore_index=True)

    for model_name, model in audit_bundle["models_bundle"]["models"].items():
        calibration = audit_bundle["models_bundle"]["calibrations"][model_name][0.01]
        calculated = calibration.score(model.score_lines(edited)).set_index("row_id")
        baseline_scores = audit_bundle["calibrated"][model_name].set_index("row_id")
        stored = scores.loc[scores.model.eq(model_name)].set_index("synthetic_invoice_id")
        assert set(stored.index) == set(target_source)
        for invoice_id, (source_row_id, target_row_id) in target_source.items():
            actual = bool(calculated.loc[target_row_id, "price_context_flag"])
            baseline = bool(baseline_scores.loc[source_row_id, "price_context_flag"])
            record = stored.loc[invoice_id]
            assert actual is bool(record.detected)
            assert baseline is bool(record.baseline_price_alert)
            assert (actual and not baseline) is bool(record.newly_detected)
    report = json.loads((OUTPUT / "report.json").read_text(encoding="utf-8"))
    assert report["real_precision"] is None and report["real_recall"] is None
