"""Development iteration: conditional timing tails with fresh controlled documents.

Earlier completed and incomplete experiments are preserved. This model changes
only the timing norm after v1 stress results, retains train/validation separation,
and explicitly treats the new results as development validation.
"""
from __future__ import annotations
import argparse
import json
import shutil
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from anomaly_recognition.integrity import begin_bundle, bind_files, finish_bundle, sha256, write_json
from .benchmark import reference_candidates, split_documents
from .broad_pipeline import (ReviewCalibration, canonicalize, scored_rows, score_packet,
                             coverage_match, expert_sample, verify_run)
from .broad_runner import legacy_entrypoint_classes
from .local_patterns_v2 import LocalPatternsV2
VERSION = "bpi_local_patterns_v2"


def fresh_test_references(audit, test, previous_expectations):
    seen_cases = {row["source_case_id"] for row in previous_expectations}
    known_cases = set(audit.case_id.astype(str))
    if not seen_cases.issubset(known_cases):
        raise ValueError("Prior controlled source IDs do not belong to this source")
    seen_documents = set(audit.loc[audit.case_id.astype(str).isin(seen_cases), "purchase_document"])
    reference = reference_candidates(test)
    return reference[~reference.purchase_document.isin(seen_documents)], seen_documents


def run(root: Path, output: Path):
    if (output / "manifest.json").exists():
        return verify_run(root, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Preserve incomplete run; use a new version/output")
    from .real_data_service import RealDataReview
    from .sequence import verify_experiment
    from .broad_benchmark import build_cases
    source = RealDataReview(root)
    old_freeze, _ = verify_experiment(root, root / "outputs/bpi2019_sequence_v2")
    from .recognition_benchmark_v3 import verify_benchmark
    verify_benchmark(root, root / "outputs/bpi_recognition_v3")
    cases = pd.read_parquet(source.normalized_dir / "cases.parquet")
    events = pd.read_parquet(source.normalized_dir / "events.parquet")
    audit = source.audit
    splits, split_summary = split_documents(audit)
    previous_output = root / "outputs/bpi_broad_v2"
    previous = verify_run(root, previous_output)
    previous_expectations = json.loads((previous_output / "controlled_expectations.json").read_text(encoding="utf-8"))
    fresh_reference, seen_documents = fresh_test_references(audit, splits["test"], previous_expectations)
    # Preflight family availability before fitting/freezing or reading scores.
    build_cases(fresh_reference, events[events.case_id.isin(fresh_reference.case_id)], seed=941, per_family=40)
    print("Canonical timestamp groups: full publisher log", flush=True)
    sequences, times = canonicalize(events)
    for cid in cases.case_id.astype(str):
        sequences.setdefault(cid, ())
        times.setdefault(cid, ())
    print(f"Fit local model: {len(splits['train']):,} unchanged TRAIN cases", flush=True)
    model = LocalPatternsV2().fit(splits["train"], sequences, times)
    validation = scored_rows(model, splits["validation"], sequences, times)
    calibration = ReviewCalibration().fit(validation)
    bundle = {"model": model, "calibration": calibration, "version": VERSION}
    staging = root / "outputs" / "bpi_local_model_preflight.joblib"
    joblib.dump(bundle, staging)
    plan = {"schema_version": 1, "version": VERSION,
            "dataset": "BPI Challenge 2019; no independent anomaly/fraud labels",
            "evaluation_kind": "controlled_record_interventions", "seed": 941, "per_family": 40,
            "development_context": "Timing method revised after observing v1 stress failures; no independent real accuracy claim",
            "previous_analysis_id": previous["analysis_id"],
            "exclude_prior_controlled_documents": len(seen_documents),
            "expert_sample_policy": {"seed": 7331, "per_stratum_cap": 30, "strata": "combined candidate status x item_category"},
            "fit_scope": "Unchanged TRAIN only; contamination possible",
            "calibration_scope": "Unchanged VALIDATION only, strict 0.5% upper tail per supported category/length/channel",
            "split": split_summary, "thresholds": calibration.describe(), "model_sha256": sha256(staging),
            "real_precision": None, "real_recall": None,
            "code_sha256": bind_files(root, ["procurement/local_patterns.py", "procurement/local_patterns_v2.py", "procurement/recognition_v4.py",
                                            "procurement/recognition_v3.py", "procurement/broad_pipeline.py", "procurement/broad_pipeline_v3.py", "procurement/broad_runner.py",
                                            "procurement/broad_benchmark.py", "procurement/benchmark.py",
                                            "procurement/analysis.py", "anomaly_recognition/integrity.py"]),
            "source_sha256": bind_files(root, ["data/bpi2019/normalized/cases.parquet", "data/bpi2019/normalized/events.parquet",
                                              "outputs/bpi2019/audit.parquet", "outputs/bpi2019/analysis_manifest.json",
                                              "outputs/bpi2019_sequence_v2/models.joblib", "outputs/bpi2019_sequence_v2/freeze.json",
                                              "outputs/bpi2019_sequence_v2/case_scores.parquet",
                                              "outputs/bpi_recognition_v3/source_findings.parquet", "outputs/bpi_broad_v2/report.json", "outputs/bpi_broad_v2/controlled_expectations.json"])}
    begin_bundle(root, output, plan)
    shutil.copyfile(staging, output / "models.joblib")
    print("Frozen model/thresholds; score all source cases", flush=True)
    all_scores = calibration.apply(scored_rows(model, cases, sequences, times))
    all_scores["purchase_document"] = cases.purchase_document.to_numpy()
    split_lookup = {str(cid): name for name, frame in splits.items() for cid in frame.case_id}
    all_scores["partition"] = [split_lookup.get(str(cid), "outside_windows") for cid in cases.case_id]
    old = pd.read_parquet(root / "outputs/bpi2019_sequence_v2/case_scores.parquet")
    old_flags = old.sequence_candidate | old.cohort_candidate
    legacy_queue = set(audit.loc[audit.review_flag, "case_id"].astype(str)) | set(old.loc[old_flags, "case_id"].astype(str))
    typed_source = pd.read_parquet(root / "outputs/bpi_recognition_v3/source_findings.parquet")
    typed_ids = set(typed_source.case_id.astype(str))
    all_scores["legacy_candidate"] = all_scores.case_id.isin(legacy_queue)
    all_scores["typed_signal"] = all_scores.case_id.isin(typed_ids)
    all_scores["combined_candidate"] = all_scores.review_candidate | all_scores.legacy_candidate | all_scores.typed_signal
    all_scores.to_parquet(output / "source_scores.parquet", index=False)
    sample, protocol = expert_sample(all_scores)
    sample.to_csv(output / "expert_review_sample.csv", index=False)
    write_json(output / "expert_review_protocol.json", protocol)
    print("Run predefined TEST-only controlled families", flush=True)
    reference = fresh_reference
    packets = build_cases(reference, events[events.case_id.isin(reference.case_id)], seed=941, per_family=40)
    # Detector input and expectation files remain separate. Scores are materialized first.
    predictions, inputs = [], []
    old_model = joblib.load(root / "outputs/bpi2019_sequence_v2/models.joblib")["sequence"]
    for packet in packets:
        case, trace = packet["case"], packet["events"]
        inputs.append({"case": case, "events": trace})
        pred = score_packet(bundle, case, trace)
        old_candidate = None
        if pred["local"] is not None and pred["local"]["transition_count"]:
            sequence, _ = canonicalize(pd.DataFrame(trace))
            row = pd.DataFrame([{"case_id": str(case["case_id"]), "item_category": case.get("item_category")}])
            old_score = old_model.score(row, sequence)
            # Synthetic IDs have no relationship to the original tie-cutoff ID.
            old_candidate = bool(old_score[0] > old_freeze["thresholds"]["sequence_surprisal"]["threshold"])
        predictions.append({"case_id": str(case["case_id"]), **pred, "old_mean_candidate": old_candidate})
    write_json(output / "controlled_inputs.json", inputs)
    write_json(output / "controlled_predictions.json", predictions)
    expectations = [packet["expectation"] for packet in packets]
    write_json(output / "controlled_expectations.json", expectations)
    results = []
    for pred, exp in zip(predictions, expectations):
        findings = pred["typed"]["findings"]
        code = exp.get("expected_code")
        code_match = None if not code else any(f.get("code") == code for f in findings)
        results.append({"case_id": pred["case_id"], "family": exp["family"], "kind": exp["kind"],
                        "source_case_id": exp["source_case_id"], "candidate": pred["review_candidate"],
                        "observed_ordering": pred["observed_ordering"], "code_match": code_match,
                        "coverage": pred["typed"]["coverage"]["status"],
                        "coverage_recognized": coverage_match(pred["typed"], exp),
                        "old_mean_candidate": pred["old_mean_candidate"],
                        "local_sequence_candidate": bool(pred["local"] and pred["local"]["sequence_candidate"]),
                        "local_timing_candidate": bool(pred["local"] and pred["local"]["timing_candidate"])})
    by_family = []
    for family in sorted({r["family"] for r in results}):
        rows = [r for r in results if r["family"] == family]
        by_family.append({"family": family, "kind": rows[0]["kind"], "records": len(rows),
                          **{key: sum(r[key] is True for r in rows) for key in
                             ("candidate", "observed_ordering", "code_match", "coverage_recognized", "old_mean_candidate",
                              "local_sequence_candidate", "local_timing_candidate")}})
    write_json(output / "controlled_results.json", results)
    workload = []
    for name, part in all_scores.groupby("partition", sort=True):
        workload.append({"partition": name, "cases": len(part), **{key: int(part[key].sum()) for key in
                         ("sequence_candidate", "timing_candidate", "ood_candidate", "review_candidate", "combined_candidate")}})
    report = {"version": VERSION, "evaluation_kind": "controlled_record_interventions", "real_precision": None, "real_recall": None,
              "source_analysis_id": source.analysis_manifest["analysis_id"], "source_cases": len(cases), "source_events": len(events),
              "source_workload": workload, "local_candidates": int(all_scores.review_candidate.sum()),
              "combined_candidates": int(all_scores.combined_candidate.sum()),
              "extra_outside_legacy_queue": int((all_scores.review_candidate & ~all_scores.legacy_candidate).sum()),
              "coverage_status_counts": {str(k): int(v) for k,v in all_scores.coverage_status.value_counts().items()},
              "timing_coverage_counts": {str(k): int(v) for k,v in all_scores.timing_coverage_status.value_counts().items()},
              "controlled_records": len(results), "controlled_unique_source_cases": len({r['source_case_id'] for r in results}),
              "development_context": "Timing method revised after v1 stress outcomes; new stress sources exclude all previous controlled documents",
              "previous_analysis_id": previous["analysis_id"], "excluded_prior_controlled_documents": len(seen_documents),
              "expert_sample_records": len(sample), "expert_sample_prediction_target": protocol["prediction_target"],
              "old_mean_comparator_ties": "Strict score > frozen validation cutoff; synthetic IDs do not reuse source tie-ID order",
              "per_family": by_family, "split": split_summary, "thresholds": calibration.describe(),
              "limitations": ["No detector can guarantee detection of all anomalies.",
                              "Source annotations are absent: real precision and recall remain null.",
                              "Unchanged source controls are reference-consistent, not expert-confirmed normal.",
                              "Relative timing/sequence edits measure sensitivity, not confirmed process or legal violations.",
                              "Channels can be correlated; multiple signals are a triage tier, not independent corroboration.",
                              "Purchase item flattening and incomplete source observation can produce apparent deviations.",
                              "Retrospective source timestamps and outcome snapshots do not establish online early detection.",
                              "Thresholds use only unchanged validation; controlled results are not used for retuning."]}
    source.assert_unchanged()
    finish_bundle(root, output, report, ["models.joblib", "source_scores.parquet", "controlled_inputs.json",
                                       "controlled_predictions.json", "controlled_expectations.json", "controlled_results.json",
                                       "expert_review_sample.csv", "expert_review_protocol.json"])
    return verify_run(root, output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with legacy_entrypoint_classes():
        report = run(args.root, args.output or args.root / "outputs/bpi_broad_v3")
    print(json.dumps({key: report[key] for key in ("analysis_id", "local_candidates", "combined_candidates", "per_family")}, indent=2))

if __name__ == "__main__":
    main()
