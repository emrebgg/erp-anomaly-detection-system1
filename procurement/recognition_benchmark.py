"""Frozen controlled-intervention check for typed BPI process findings.

Labels in this experiment identify deliberate edits to complete recorded traces;
they are not fraud labels or expert judgments about real BPI cases.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from anomaly_recognition.integrity import (
    begin_bundle, classification_metrics, finish_bundle, sha256, verify_bundle, write_json,
)
from .analysis import AFTER, BEFORE, CI, GR, IR, PO, extract
from .benchmark import reference_candidates, split_documents
from .recognition import evaluate_case

VERSION = "bpi2019_typed_controlled_interventions_v1"
DEFAULT_OUTPUT = Path("outputs/bpi_recognition_v1")
MAX_CASES_PER_PARTITION = 500
MUTATION_FRACTION = 0.25
SEED = 20261012


def _source_paths(root: Path) -> dict[str, Path]:
    base = root / "data" / "bpi2019" / "normalized"
    return {"cases": base / "cases.parquet", "events": base / "events.parquet"}


def _relative(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _choose_plan(splits: dict[str, pd.DataFrame]) -> dict:
    assignments = {}
    for partition in ("train", "test"):
        candidates = reference_candidates(splits[partition]).sort_values("case_id", kind="stable")
        if len(candidates) < 80:
            raise ValueError(f"Not enough reference-consistent {partition} cases: {len(candidates)}")
        candidates = candidates.sample(
            n=min(MAX_CASES_PER_PARTITION, len(candidates)), random_state=SEED + (0 if partition == "train" else 1)
        ).sort_values("case_id", kind="stable")
        rng = np.random.default_rng(SEED + (10 if partition == "train" else 11))
        positive_indices = set(rng.choice(len(candidates), max(1, int(len(candidates) * MUTATION_FRACTION)), replace=False))
        entries = []
        for i, row in enumerate(candidates.itertuples(index=False)):
            scenario = "reference_consistent_control"
            if i in positive_indices:
                options = ["remove_goods_receipt", "clear_before_invoice"]
                if row.item_category == AFTER:
                    options.append("invoice_before_goods_receipt")
                scenario = str(rng.choice(options))
            entries.append({"case_id": str(row.case_id), "purchase_document": str(row.purchase_document),
                            "scenario": scenario})
        assignments[partition] = entries
    train_docs = {row["purchase_document"] for row in assignments["train"]}
    test_docs = {row["purchase_document"] for row in assignments["test"]}
    if train_docs & test_docs:
        raise ValueError("Document leakage across development/evaluation samples")
    return {
        "schema_version": 1,
        "version": VERSION,
        "seed": SEED,
        "rules_version": "bpi2019_typed_observed_deviations_v1",
        "sample_policy": {"split_documents": "procurement.benchmark.split_documents; train vs fixed later test window",
                          "max_cases_per_partition": MAX_CASES_PER_PARTITION,
                          "mutation_fraction": MUTATION_FRACTION,
                          "control_source": "strict reference_candidates; not expert-confirmed normal"},
        "assignments": assignments,
    }


def _event_dicts(frame: pd.DataFrame) -> list[dict]:
    rows = []
    for record in frame.sort_values(["timestamp", "source_order"], kind="stable").to_dict("records"):
        timestamp = pd.Timestamp(record["timestamp"])
        rows.append({"event_id": str(record["event_id"]), "activity": str(record["activity"]),
                     "timestamp": timestamp.isoformat(), "source_order": int(record["source_order"])})
    return rows


def _mutate(events: list[dict], scenario: str) -> tuple[list[dict], list[dict]]:
    if scenario == "reference_consistent_control":
        return [dict(row) for row in events], []
    changed = [dict(row) for row in events]
    by_name: dict[str, list[dict]] = {}
    for row in changed:
        by_name.setdefault(row["activity"], []).append(row)
    if scenario == "remove_goods_receipt":
        removed = [row for row in changed if row["activity"] == GR]
        if not removed:
            raise ValueError("Frozen intervention lacks a goods receipt")
        changed = [row for row in changed if row["activity"] != GR]
        change = [{"operation": "remove_event", "event_ids": [row["event_id"] for row in removed],
                   "activity": GR}]
    elif scenario in {"clear_before_invoice", "invoice_before_goods_receipt"}:
        target = IR if scenario == "invoice_before_goods_receipt" else CI
        bounds = [pd.Timestamp(row["timestamp"]) for row in by_name.get(PO, [])]
        later = GR if scenario == "invoice_before_goods_receipt" else IR
        bounds += [pd.Timestamp(row["timestamp"]) for row in by_name.get(later, [])]
        if not bounds or target not in by_name or not by_name[target]:
            raise ValueError(f"Frozen {scenario} intervention lacks required events")
        start = min(pd.Timestamp(row["timestamp"]) for row in by_name[PO])
        end = min(pd.Timestamp(row["timestamp"]) for row in by_name[later])
        if end <= start:
            raise ValueError(f"Frozen {scenario} intervention has no positive interval")
        new_time = start + (end - start) * 0.5
        changed_ids = []
        for row in changed:
            if row["activity"] == target:
                row["timestamp"] = new_time.isoformat()
                changed_ids.append(row["event_id"])
        change = [{"operation": "move_event_before", "event_ids": changed_ids,
                   "activity": target, "new_timestamp": new_time.isoformat()}]
    else:
        raise ValueError(f"Unknown frozen scenario: {scenario}")
    return changed, change


def _case_payload(row: pd.Series) -> dict:
    return {"case_id": str(row["case_id"]), "purchase_document": str(row["purchase_document"]),
            "item_category": str(row["item_category"]),
            "goods_receipt_required": bool(row["goods_receipt_required"]),
            "trace_complete": True}


def _build_outputs(root: Path, output: Path, plan: dict, features: pd.DataFrame, ordered_events: pd.DataFrame):
    lookup = features.set_index("case_id", drop=False)
    event_groups = {str(key): group for key, group in ordered_events.groupby("case_id", sort=False)}
    examples, prediction_rows, audit_codes = [], [], {}
    for partition in ("train", "test"):
        for assignment in plan["assignments"][partition]:
            original_id = assignment["case_id"]
            case = _case_payload(lookup.loc[original_id])
            source_events = _event_dicts(event_groups[original_id])
            source_findings = evaluate_case(case, source_events)
            audit_codes[original_id] = source_findings
            pair_id = f"{partition}:{original_id}"
            for member, is_edited in (("source", False), ("intervention", assignment["scenario"] != "reference_consistent_control")):
                trace, changes = _mutate(source_events, assignment["scenario"] if is_edited else "reference_consistent_control")
                findings = evaluate_case(case, trace)
                predicted = any(finding["evidence_status"] == "observed_deviation" for finding in findings)
                expected = bool(is_edited)
                scenario = assignment["scenario"] if is_edited else "reference_consistent_control"
                example_id = f"{pair_id}:{member}"
                row = {"example_id": example_id, "pair_id": pair_id, "partition": partition,
                       "case_id": original_id, "purchase_document": case["purchase_document"],
                       "member": member, "scenario": scenario,
                       "expected_positive": expected, "predicted_positive": bool(predicted),
                       "finding_codes": ";".join(f["code"] for f in findings),
                       "finding_statuses": ";".join(f["evidence_status"] for f in findings)}
                prediction_rows.append(row)
                examples.append({"example_id": example_id, "domain": "procurement", "scenario": scenario,
                                 "label_kind": "controlled_intervention" if expected else "predefined_hard_control",
                                 "case": case, "events": trace, "changes": changes, "findings": findings})
    if len(examples) != len(prediction_rows):
        raise AssertionError("example/prediction count mismatch")
    predictions = pd.DataFrame(prediction_rows)
    predictions.to_csv(output / "predictions.csv", index=False, encoding="utf-8-sig")
    (output / "examples.json").write_text(json.dumps(examples, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    source_audit = {"population": "Sampled source traces used in paired controlled evaluation; not the complete source log.",
        "records": len(audit_codes),
        "finding_counts": {}, "records_with_observed_deviation": 0, "records_with_review_signal": 0}
    for findings in audit_codes.values():
        if any(f["evidence_status"] == "observed_deviation" for f in findings):
            source_audit["records_with_observed_deviation"] += 1
        if any(f["evidence_status"] == "review_signal" for f in findings):
            source_audit["records_with_review_signal"] += 1
        for finding in findings:
            source_audit["finding_counts"][finding["code"]] = source_audit["finding_counts"].get(finding["code"], 0) + 1
    eval_rows = predictions[predictions.partition.eq("test")].to_dict("records")
    controlled_metrics = classification_metrics(eval_rows)
    controlled_metrics["development"] = classification_metrics(
        predictions[predictions.partition.eq("train")].to_dict("records"))
    report = {
        "version": VERSION,
        "evaluation_kind": "controlled_record_interventions",
        "real_precision": None,
        "real_recall": None,
        "rule_catalog": [
            {"code": "invoice_before_required_receipt", "meaning": "AFTER-GR invoice entered before required goods receipt"},
            {"code": "clear_before_required_receipt", "meaning": "invoice cleared before required goods receipt"},
            {"code": "clear_before_invoice_receipt", "meaning": "invoice cleared before invoice receipt"},
            {"code": "clear_without_required_receipt", "meaning": "clear recorded while required receipt absent from declared complete trace"},
            {"code": "clear_without_invoice_receipt", "meaning": "clear recorded while invoice receipt absent from declared complete trace"},
            {"code": "consignment_invoice_activity", "meaning": "invoice activity on consignment line; review only"},
            {"code": "simultaneous_timing", "meaning": "same timestamp prevents ordering conclusion; review only"},
        ],
        "source_audit": source_audit,
        "controlled_metrics": controlled_metrics,
        "counts": {"examples": len(examples), "pairs": len(plan["assignments"]["train"]) + len(plan["assignments"]["test"]),
                   "development_pairs": len(plan["assignments"]["train"]),
                   "evaluation_pairs": len(plan["assignments"]["test"]),
                   "controlled_interventions_evaluation": int(predictions.loc[predictions.partition.eq("test"), "expected_positive"].sum())},
        "limitations": [
            "BPI Challenge 2019 has no verified fraud, legal violation, or expert-normal labels; real precision/recall are unavailable.",
            "Metrics measure sensitivity to specified controlled edits and specificity on reference-consistent hard controls only.",
            "Reference-consistent controls are not expert-confirmed normal cases.",
            "Development and evaluation are disjoint by purchase document under fixed temporal windows; edited and source traces remain paired within a partition.",
            "Complete means complete within the normalized publisher XES trace, not proof that all ERP history or external invoices are present.",
            "Multiple invoices, goods receipts, cancellations, reversals, and changed lines are downgraded to review signals because no document-level matching is available.",
            "No finding establishes fraud, illegality, monetary misstatement, or a Turkish-law violation.",
        ],
    }
    return report


def verify_benchmark(root: Path, output: Path | None = None) -> dict:
    root = Path(root).resolve()
    return verify_bundle(root, Path(output or root / DEFAULT_OUTPUT))


def run_benchmark(root: Path, output: Path | None = None) -> dict:
    root = Path(root).resolve()
    output = Path(output or root / DEFAULT_OUTPUT).resolve()
    source_paths = _source_paths(root)
    for path in source_paths.values():
        if not path.is_file():
            raise FileNotFoundError(f"Normalized BPI source is required: {path}")
    cases = pd.read_parquet(source_paths["cases"])
    events = pd.read_parquet(source_paths["events"])
    features, ordered_events = extract(cases, events)
    splits, split_report = split_documents(features)
    plan = _choose_plan(splits)
    plan["split_summary"] = split_report
    plan["source_sha256"] = {
        _relative(root, path): sha256(path) for path in source_paths.values()
    }
    code_paths = [Path(__file__).resolve(), Path(__file__).with_name("recognition.py").resolve(),
                  (root / "anomaly_recognition" / "integrity.py").resolve()]
    plan["code_sha256"] = {_relative(root, path): sha256(path) for path in code_paths}
    existing = begin_bundle(root, output, plan)
    if existing is not None:
        return existing
    report = _build_outputs(root, output, plan, features, ordered_events)
    return finish_bundle(root, output, report, ["predictions.csv", "examples.json"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    print(json.dumps(run_benchmark(args.root, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
