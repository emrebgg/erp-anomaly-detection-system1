"""Publisher-verified, label-free BPI source audit plus paired edit checks.

The publisher log has no adjudicated fraud/anomaly outcomes. The only metrics in
this module use a frozen, predeclared intervention label (an edit we ourselves
apply to a recorded trace). Source-population findings are counts and review
signals, never precision/recall estimates.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from anomaly_recognition.integrity import (
    begin_bundle, classification_metrics, finish_bundle, sha256, verify_bundle,
)
from .analysis import AFTER, BEFORE, CI, CONSIGNMENT, GR, IR, PO, TWO, extract
from .benchmark import reference_candidates, split_documents
from .recognition_v3 import evaluate_case
from .real_data_service import RealDataReview

VERSION = "bpi2019_typed_controlled_interventions_v3"
DEFAULT_OUTPUT = Path("outputs/bpi_recognition_v3")
SEED = 20261013
MAX_REFERENCE_CASES = 240
CONTROL_CAP_PER_KIND = 80
MUTATION_FRACTION = 0.25

RULE_CODES = (
    "invoice_before_required_receipt", "clear_before_required_receipt",
    "clear_before_invoice_receipt", "clear_without_required_receipt",
    "clear_without_invoice_receipt", "consignment_invoice_activity",
    "simultaneous_timing", "missing_purchase_order_start",
)


def _paths(root: Path) -> tuple[dict[str, Path], list[Path]]:
    data = root / "data" / "bpi2019"
    source = {
        "publisher_xes": data / "raw" / "BPI_Challenge_2019.xes",
        "publisher_metadata": data / "raw" / "metadata.json",
        "normalized_manifest": data / "normalized" / "manifest.json",
        "cases_parquet": data / "normalized" / "cases.parquet",
        "events_parquet": data / "normalized" / "events.parquet",
        "verified_analysis_manifest": root / "outputs" / "bpi2019" / "analysis_manifest.json",
    }
    code = [
        root / "procurement" / "recognition_v3.py",
        root / "procurement" / "recognition_benchmark_v3.py",
        root / "procurement" / "analysis.py",
        root / "procurement" / "benchmark.py",
        root / "procurement" / "ingest.py",
        root / "procurement" / "real_data_service.py",
        root / "procurement" / "real_data_export.py",
        root / "anomaly_recognition" / "integrity.py",
    ]
    return source, code


def _rel(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _sample_ids(frame: pd.DataFrame, count: int, seed: int, used: set[str] | None = None) -> list[str]:
    used = used or set()
    eligible = frame[~frame.case_id.astype(str).isin(used)].copy()
    eligible = eligible.sort_values("case_id", kind="stable")
    if eligible.empty or count <= 0:
        return []
    selected = eligible.sample(n=min(count, len(eligible)), random_state=seed)
    return selected.case_id.astype(str).sort_values().tolist()


def _build_plan(splits: dict[str, pd.DataFrame], split_summary: dict) -> dict:
    assignments: dict[str, list[dict]] = {"train": [], "test": []}
    for partition, seed_offset in (("train", 0), ("test", 100)):
        frame = splits[partition].copy()
        candidates = reference_candidates(frame)
        candidates = candidates[candidates.goods_receipt_required.astype(bool)]
        base_ids = _sample_ids(candidates, MAX_REFERENCE_CASES, SEED + seed_offset)
        rng = np.random.default_rng(SEED + seed_offset + 10)
        positive_n = max(1, int(len(base_ids) * MUTATION_FRACTION))
        pos_positions = set(rng.choice(len(base_ids), positive_n, replace=False)) if base_ids else set()
        for idx, case_id in enumerate(base_ids):
            row = frame.loc[frame.case_id.astype(str).eq(case_id)].iloc[0]
            scenario = "reference_consistent_hard_control"
            if idx in pos_positions:
                options = ["remove_goods_receipt", "clear_before_invoice"]
                if row.item_category == AFTER:
                    options.append("invoice_before_goods_receipt")
                if partition == "test":
                    options.append("remove_invoice_receipt_unseen_type")
                scenario = str(rng.choice(options))
            expected_codes = {
                "remove_goods_receipt": ["clear_without_required_receipt"],
                "clear_before_invoice": ["clear_before_invoice_receipt", "clear_before_required_receipt"],
                "invoice_before_goods_receipt": ["invoice_before_required_receipt"],
                "remove_invoice_receipt_unseen_type": ["clear_without_invoice_receipt"],
            }.get(scenario, [])
            assignments[partition].append({"case_id": case_id,
                "purchase_document": str(row.purchase_document), "scenario": scenario,
                "trace_complete": True, "expected_positive": bool(expected_codes),
                "expected_codes": expected_codes})

        used = set(base_ids)
        # Cases expressing documented, non-deviant process variants are explicit controls.
        before_valid = frame[
            frame.item_category.eq(BEFORE) & frame.po_count.eq(1) & frame.goods_count.eq(1)
            & frame.invoice_count.eq(1) & frame.clear_count.eq(1) & frame.rework_count.eq(0)
            & frame.first_po.lt(frame.first_invoice) & frame.first_invoice.lt(frame.first_goods)
            & frame.first_goods.lt(frame.first_clear) & ~frame.time_tie_core
        ]
        two_way_valid = frame[
            frame.item_category.eq(TWO) & frame.po_count.eq(1) & frame.goods_count.eq(0)
            & frame.invoice_count.eq(1) & frame.clear_count.eq(1) & frame.rework_count.eq(0)
            & frame.first_po.lt(frame.first_invoice) & frame.first_invoice.lt(frame.first_clear)
            & ~frame.time_tie_core
        ]
        ties = frame[frame.time_tie_core & frame.po_count.gt(0)]
        reversals = frame[frame.rework_count.gt(0) & frame.po_count.gt(0)]
        # No source absence is called a deviation: the original trace gets an incomplete-history flag.
        absent_history = frame[
            frame.clear_count.gt(0) & (frame.goods_count.eq(0) | frame.invoice_count.eq(0))
        ]
        control_frames = [
            ("valid_before_gr_invoice_first_control", before_valid, SEED + seed_offset + 20),
            ("valid_two_way_without_goods_receipt_control", two_way_valid, SEED + seed_offset + 21),
            ("same_timestamp_review_control", ties, SEED + seed_offset + 22),
            ("reversal_or_rework_review_control", reversals, SEED + seed_offset + 23),
            ("absent_history_review_control", absent_history, SEED + seed_offset + 24),
        ]
        for kind, pool, seed in control_frames:
            ids = _sample_ids(pool, CONTROL_CAP_PER_KIND, seed, used)
            for case_id in ids:
                row = frame.loc[frame.case_id.astype(str).eq(case_id)].iloc[0]
                assignments[partition].append({"case_id": case_id,
                "purchase_document": str(row.purchase_document), "scenario": kind,
                "trace_complete": False, "expected_positive": False, "expected_codes": []})
            used.update(ids)

    train_docs = {r["purchase_document"] for r in assignments["train"]}
    test_docs = {r["purchase_document"] for r in assignments["test"]}
    if train_docs & test_docs:
        raise ValueError("V3 development and evaluation purchase documents overlap")
    return {
        "schema_version": 1,
        "version": VERSION,
        "seed": SEED,
        "rules_version": "bpi2019_typed_observed_deviations_v3",
        "protocol": {
            "split": "fixed procurement.benchmark.split_documents; later test window is evaluation only",
            "controlled_sample": "up to 240 reference-consistent source traces per partition; 25% assigned edits",
            "hard_controls": ["valid BEFORE invoice-before-GR", "valid TWO-way without GR",
                              "same-time ordering ambiguity", "reversal/rework", "absent history downgraded"],
            "known_test_type": "remove_invoice_receipt_unseen_type is reserved for test partition",
            "selection_tuning": "none; rules fixed before any v3 findings or metrics are computed",
            "not_blind": "V3 follows previously observed BPI experiments and is not a fresh blind test",
        },
        "split_summary": split_summary,
        "assignments": assignments,
    }


def _event_records(frame: pd.DataFrame) -> list[dict]:
    result = []
    for row in frame.sort_values(["timestamp", "source_order"], kind="stable").to_dict("records"):
        result.append({"event_id": str(row["event_id"]), "activity": str(row["activity"]),
                       "timestamp": pd.Timestamp(row["timestamp"]).isoformat(),
                       "source_order": int(row["source_order"])})
    return result


def _edit(events: list[dict], scenario: str) -> tuple[list[dict], list[dict]]:
    changed = [dict(row) for row in events]
    if scenario in {"reference_consistent_hard_control", "valid_before_gr_invoice_first_control",
                    "valid_two_way_without_goods_receipt_control", "same_timestamp_review_control",
                    "reversal_or_rework_review_control", "absent_history_review_control"}:
        return changed, []
    by_activity: dict[str, list[dict]] = {}
    for row in changed:
        by_activity.setdefault(row["activity"], []).append(row)
    if scenario == "remove_goods_receipt":
        removed = [r for r in changed if r["activity"] == GR]
        changed = [r for r in changed if r["activity"] != GR]
        if not removed:
            raise ValueError("Frozen removal scenario lacks GR")
        return changed, [{"operation": "remove_event", "event_ids": [r["event_id"] for r in removed], "activity": GR}]
    if scenario == "remove_invoice_receipt_unseen_type":
        removed = [r for r in changed if r["activity"] == IR]
        changed = [r for r in changed if r["activity"] != IR]
        if not removed:
            raise ValueError("Frozen removal scenario lacks IR")
        return changed, [{"operation": "remove_event", "event_ids": [r["event_id"] for r in removed], "activity": IR}]
    if scenario in {"clear_before_invoice", "invoice_before_goods_receipt"}:
        target = IR if scenario == "invoice_before_goods_receipt" else CI
        bounds = [GR] if scenario == "invoice_before_goods_receipt" else [IR, GR]
        if not by_activity.get(PO) or not all(by_activity.get(bound) for bound in bounds) or not by_activity.get(target):
            raise ValueError(f"Frozen {scenario} scenario lacks required events")
        start = min(pd.Timestamp(x["timestamp"]) for x in by_activity[PO])
        end = min(pd.Timestamp(x["timestamp"]) for bound in bounds for x in by_activity[bound])
        if end <= start:
            raise ValueError(f"No time interval for frozen {scenario} scenario")
        new_time = (start + (end - start) * .5).isoformat()
        ids = []
        for row in changed:
            if row["activity"] == target:
                row["timestamp"] = new_time
                ids.append(row["event_id"])
        return changed, [{"operation": "move_event_before", "event_ids": ids,
                          "activity": target, "new_timestamp": new_time}]
    raise ValueError(f"Unknown frozen scenario: {scenario}")


def _payload(row: pd.Series, trace_complete: bool) -> dict:
    return {"case_id": str(row.case_id), "purchase_document": str(row.purchase_document),
            "item_category": str(row.item_category),
            "goods_receipt_required": bool(row.goods_receipt_required),
            "trace_complete": bool(trace_complete)}


def _type_metrics(rows: list[dict]) -> dict:
    def tally(part):
        tp = fp = fn = 0
        exact = 0
        positive_records = 0
        for row in part:
            expected = set(row["expected_codes"])
            predicted = set(row["predicted_codes"])
            tp += len(expected & predicted)
            fp += len(predicted - expected)
            fn += len(expected - predicted)
            positive_records += bool(expected)
            exact += expected == predicted
        return {"records": len(part), "expected_code_tp": tp, "unexpected_code_fp": fp,
                "missed_code_fn": fn,
                "expected_code_precision": tp / (tp + fp) if tp + fp else None,
                "expected_code_recall": tp / (tp + fn) if tp + fn else None,
                "exact_expected_code_set_records": exact,
                "exact_expected_code_set_rate": exact / len(part) if part else None,
                "positive_records": positive_records}
    result = tally(rows)
    result["by_scenario"] = {scenario: tally([row for row in rows if row["scenario"] == scenario])
                             for scenario in sorted({row["scenario"] for row in rows})}
    return result


def _run_controlled(root: Path, output: Path, plan: dict, features: pd.DataFrame, events: pd.DataFrame) -> tuple[dict, list[dict]]:
    case_lookup = features.set_index(features.case_id.astype(str), drop=False)
    event_groups = {str(key): group for key, group in events.groupby("case_id", sort=False)}
    examples, prediction_rows = [], []
    for partition in ("train", "test"):
        for item in plan["assignments"][partition]:
            case_id = item["case_id"]
            source_case = _payload(case_lookup.loc[case_id], item["trace_complete"])
            source_events = _event_records(event_groups[case_id])
            source_findings = evaluate_case(source_case, source_events)
            example_specs = [("source", source_events, [], False)]
            if item["expected_positive"]:
                edited_events, changes = _edit(source_events, item["scenario"])
                # Controlled interventions have complete traces by construction; absence is the defined edit.
                example_specs.append(("intervention", edited_events, changes, True))
            for member, trace, changes, expected in example_specs:
                findings = source_findings if member == "source" else evaluate_case(
                    {**source_case, "trace_complete": True}, trace)
                finding_codes = sorted({f["code"] for f in findings})
                observed_codes = sorted({f["code"] for f in findings if f["evidence_status"] == "observed_deviation"})
                review_codes = sorted({f["code"] for f in findings if f["evidence_status"] == "review_signal"})
                predicted = any(f["evidence_status"] == "observed_deviation" for f in findings)
                example_id = f"{partition}:{case_id}:{member}"
                prediction_rows.append({"example_id": example_id, "partition": partition,
                    "case_id": case_id, "purchase_document": item["purchase_document"],
                    "member": member, "scenario": item["scenario"],
                    "predicted_positive": bool(predicted), "finding_codes": ";".join(finding_codes),
                    "observed_deviation_codes": ";".join(observed_codes),
                    "review_signal_codes": ";".join(review_codes),
                    "finding_statuses": ";".join(sorted({f["evidence_status"] for f in findings}))})
                examples.append({"example_id": example_id, "domain": "procurement", "scenario": item["scenario"],
                    "label_kind": "controlled_intervention" if expected else "process_definition_or_ambiguity_control",
                    "case": source_case, "events": trace, "changes": changes, "findings": findings})
    pred_path = output / "predictions.csv"
    pd.DataFrame(prediction_rows).to_csv(pred_path, index=False, encoding="utf-8-sig")
    # Prediction rows are now durable before intervention labels are opened for metric calculation.
    predictions = pd.read_csv(pred_path, keep_default_na=False)
    label_rows = []
    for partition in ("train", "test"):
        for item in plan["assignments"][partition]:
            label_rows.append({"source_example_id": f"{partition}:{item['case_id']}:source",
                "intervention_example_id": f"{partition}:{item['case_id']}:intervention",
                "partition": partition, "scenario": item["scenario"],
                "expected_positive": bool(item["expected_positive"]),
                "expected_codes": json.dumps(item["expected_codes"], ensure_ascii=False)})
    labels_path = output / "controlled_labels.csv"
    pd.DataFrame(label_rows).to_csv(labels_path, index=False, encoding="utf-8-sig")
    labels = pd.read_csv(labels_path)
    evaluation_rows = []
    for label in labels[labels.partition.eq("test")].to_dict("records"):
        target_id = label["intervention_example_id"] if label["expected_positive"] else label["source_example_id"]
        prediction = predictions.loc[predictions.example_id.eq(target_id)].iloc[0]
        evaluation_rows.append({"expected_positive": bool(label["expected_positive"]),
                                "predicted_positive": bool(prediction.predicted_positive),
                                "scenario": str(label["scenario"]),
                                "expected_codes": json.loads(label["expected_codes"]),
                                "predicted_codes": [v for v in str(prediction.observed_deviation_codes).split(";") if v]})
    development_rows = []
    for label in labels[labels.partition.eq("train")].to_dict("records"):
        target_id = label["intervention_example_id"] if label["expected_positive"] else label["source_example_id"]
        prediction = predictions.loc[predictions.example_id.eq(target_id)].iloc[0]
        development_rows.append({"expected_positive": bool(label["expected_positive"]),
                                 "predicted_positive": bool(prediction.predicted_positive),
                                 "scenario": str(label["scenario"]),
                                 "expected_codes": json.loads(label["expected_codes"]),
                                 "predicted_codes": [v for v in str(prediction.observed_deviation_codes).split(";") if v]})
    (output / "examples.json").write_text(json.dumps(examples, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return {"test": classification_metrics(evaluation_rows),
            "test_type_metrics": _type_metrics(evaluation_rows),
            "development": classification_metrics(development_rows),
            "development_type_metrics": _type_metrics(development_rows),
            "records": len(evaluation_rows), "label_scope": "Predefined controlled edits only; not actual anomalies/fraud"}, examples


def _source_audit(root: Path, output: Path, cases: pd.DataFrame, events: pd.DataFrame) -> dict:
    case_lookup = cases.set_index(cases.case_id.astype(str), drop=False)
    event_count = events.groupby(events.case_id.astype(str), sort=False).size().to_dict()
    queue_rows, code_counts, status_counts = [], {code: 0 for code in RULE_CODES}, {"observed_deviation": 0, "review_signal": 0}
    records_with_both = 0
    category_stats: dict[str, dict] = {}
    examples_path = output / "source_findings_examples.jsonl"
    example_counts = {"observed_deviation": 0, "review_signal": 0}
    # Whole publisher cases are known traces, but external ERP history completeness is unknown.
    with examples_path.open("w", encoding="utf-8") as example_file:
        for case_id, group in events.groupby("case_id", sort=False):
            key = str(case_id)
            row = case_lookup.loc[key]
            case = _payload(row, trace_complete=False)
            records = _event_records(group)
            findings = evaluate_case(case, records)
            category = case["item_category"]
            stat = category_stats.setdefault(category, {"cases": 0, "with_findings": 0,
                "observed_deviation": 0, "review_signal": 0})
            stat["cases"] += 1
            if findings:
                if len(queue_rows) >= 251734:
                    raise RuntimeError("Unexpected BPI source population exceeds the frozen bound")
                codes = sorted({finding["code"] for finding in findings})
                statuses = sorted({finding["evidence_status"] for finding in findings})
                has_observed = "observed_deviation" in statuses
                has_review = "review_signal" in statuses
                records_with_both += int(has_observed and has_review)
                stat["with_findings"] += 1
                stat["observed_deviation"] += int(has_observed)
                stat["review_signal"] += int("review_signal" in statuses)
                status = "observed_deviation" if has_observed else "review_signal"
                status_counts[status] += 1
                for finding in findings:
                    code_counts[finding["code"]] = code_counts.get(finding["code"], 0) + 1
                queue_rows.append({"case_id": key, "purchase_document": case["purchase_document"],
                    "item_category": category, "codes": ";".join(codes), "status": status,
                    "event_count": int(event_count.get(key, len(records))),
                    "findings_json": json.dumps(findings, ensure_ascii=False, separators=(",", ":"))})
                sample_status = "observed_deviation" if has_observed else "review_signal"
                if example_counts[sample_status] < 25:
                    example_file.write(json.dumps({"case_id": key, "purchase_document": case["purchase_document"],
                        "item_category": category, "event_count": len(records), "findings": findings,
                        "events": records}, ensure_ascii=False, allow_nan=False) + "\n")
                    example_counts[sample_status] += 1
    pd.DataFrame(queue_rows, columns=["case_id", "purchase_document", "item_category", "codes", "status",
                                     "event_count", "findings_json"]).to_parquet(output / "source_findings.parquet", index=False)
    # Include categories with zero findings and distinguish case counts from finding counts.
    observed_records = sum(v["observed_deviation"] for v in category_stats.values())
    review_records = sum(v["review_signal"] for v in category_stats.values())
    return {"population": "All publisher-normalized BPI 2019 cases; trace completeness set false for source absence rules.",
        "records": int(len(cases)), "records_with_findings": int(len(queue_rows)),
        "records_with_observed_deviation": int(observed_records),
        "records_with_review_signal": int(review_records), "records_with_both": int(records_with_both),
        "finding_counts": code_counts, "record_status_counts": status_counts,
        "by_item_category": category_stats,
        "queue_path": "source_findings.parquet", "queue_records": len(queue_rows),
        "source_example_path": "source_findings_examples.jsonl",
        "source_examples": sum(example_counts.values()), "source_examples_by_status": example_counts,
        "absence_policy": "Missing GR/invoice in source XES is review_signal; never promoted to observed_deviation in population audit."}


def _rules_catalog() -> list[dict]:
    return [
        {"code": "invoice_before_required_receipt", "meaning": "AFTER-GR akışında fatura girişi mal kabulden önce"},
        {"code": "clear_before_required_receipt", "meaning": "Gerekli mal kabulden önce fatura kapatma"},
        {"code": "clear_before_invoice_receipt", "meaning": "Fatura girişi görülmeden fatura kapatma"},
        {"code": "clear_without_required_receipt", "meaning": "Tam olarak işaretlenmiş izde gerekli mal kabul yok"},
        {"code": "clear_without_invoice_receipt", "meaning": "Tam olarak işaretlenmiş izde fatura girişi yok"},
        {"code": "consignment_invoice_activity", "meaning": "Konsinye kaleminde PO düzeyinde fatura olayı; inceleme sinyali"},
        {"code": "simultaneous_timing", "meaning": "Eşzamanlı olaylardan sıra çıkarılamıyor; inceleme sinyali"},
        {"code": "missing_purchase_order_start", "meaning": "Olay izinde PO başlangıcı görünmüyor; geçmiş eksik olabilir"},
    ]


def prepare_frozen_plan(root: Path, output: Path | None = None) -> tuple[Path, dict]:
    """Validate source and materialize the protocol plan without computing findings."""
    root = Path(root).resolve()
    output = Path(output or root / DEFAULT_OUTPUT).resolve()
    review = RealDataReview(root)
    if not review.integrity.get("verified"):
        raise RuntimeError("Publisher provenance / source artifacts were not verified")
    review.assert_unchanged()
    source_paths, code_paths = _paths(root)
    cases_raw = pd.read_parquet(source_paths["cases_parquet"])
    events_raw = pd.read_parquet(source_paths["events_parquet"])
    features, ordered_events = extract(cases_raw, events_raw)
    splits, split_summary = split_documents(features)
    plan = _build_plan(splits, split_summary)
    plan["publisher_provenance"] = {key: str(value) for key, value in review.integrity.items() if not key.startswith("_")}
    plan["source_sha256"] = {_rel(root, path): sha256(path) for path in source_paths.values()}
    plan["code_sha256"] = {_rel(root, path): sha256(path) for path in code_paths}
    return output, {"plan": plan, "cases": cases_raw, "events": ordered_events,
                    "features": features, "integrity": review.integrity}


def verify_benchmark(root: Path, output: Path | None = None) -> dict:
    root = Path(root).resolve()
    return verify_bundle(root, Path(output or root / DEFAULT_OUTPUT))


def run_benchmark(root: Path, output: Path | None = None, *, allow_evaluation: bool = False) -> dict:
    root = Path(root).resolve()
    output, prepared = prepare_frozen_plan(root, output)
    plan = prepared["plan"]
    if (output / "manifest.json").exists():
        return verify_bundle(root, output)
    expected_outputs = ["predictions.csv", "controlled_labels.csv", "examples.json", "source_findings.parquet",
                        "source_findings_examples.jsonl"]
    if (output / "freeze.json").exists():
        frozen_plan = json.loads((output / "freeze.json").read_text(encoding="utf-8"))
        if frozen_plan != plan:
            raise ValueError("Existing v3 frozen plan differs from current source/code; use a new output version")
        if any((output / name).exists() for name in expected_outputs):
            raise ValueError("Incomplete v3 evaluation outputs exist; preserve them and use a new version")
    else:
        existing = begin_bundle(root, output, plan)
        if existing is not None:
            return existing
        return {"status": "frozen_plan_ready", "freeze_path": str(output / "freeze.json"),
                "version": VERSION, "protocol_review_required_before_evaluation": True}
    if not allow_evaluation:
        return {"status": "frozen_plan_ready", "freeze_path": str(output / "freeze.json"),
                "version": VERSION, "protocol_review_required_before_evaluation": True}
    # Freeze exists before controlled findings, their labels, or source-audit results are produced.
    controlled, _ = _run_controlled(root, output, plan, prepared["features"], prepared["events"])
    source_audit = _source_audit(root, output, prepared["cases"], prepared["events"])
    controlled_test = controlled.pop("test")
    controlled_test_type = controlled.pop("test_type_metrics")
    controlled_dev = controlled.pop("development")
    controlled_dev_type = controlled.pop("development_type_metrics")
    report = {
        "version": VERSION,
        "evaluation_kind": "controlled_record_interventions",
        "real_precision": None,
        "real_recall": None,
        "rule_catalog": _rules_catalog(),
        "source_audit": source_audit,
        "controlled_metrics": controlled_test,
        "controlled_type_metrics": controlled_test_type,
        "controlled_development_metrics": controlled_dev,
        "controlled_development_type_metrics": controlled_dev_type,
        "controlled_counts": controlled,
        "limitations": [
            "BPI 2019 has no adjudicated anomaly, fraud, legal-violation, or normal-case labels; real precision/recall are null.",
            "Controlled results score specified edits against predefined labels, not discoveries in natural source cases.",
            "The reference-consistent controls are not expert-confirmed normal transactions.",
            "V3 is an extension after prior BPI results were inspected; it is not a fresh blind test.",
            "The source audit covers all normalized publisher cases. Missing source events remain review signals because external ERP history may be incomplete.",
            "Multiple/repeated events, timestamp ties, reversals, and changed items require source-document matching unavailable in this log.",
            "No rule or finding establishes fraud, illegality, monetary exposure, or a Turkish-law violation.",
        ],
    }
    return finish_bundle(root, output, report, ["predictions.csv", "controlled_labels.csv", "examples.json",
        "source_findings.parquet", "source_findings_examples.jsonl"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    parser.add_argument("--evaluate", action="store_true", help="Run only after reviewing the generated frozen plan")
    args = parser.parse_args(argv)
    print(json.dumps(run_benchmark(args.root, args.output, allow_evaluation=args.evaluate), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
