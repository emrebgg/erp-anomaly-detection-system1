"""Train/validation-only local process signals and frozen, wider stress checks.

No source fraud labels exist. Empirical ranks prioritize review; relative edits
measure sensitivity, not whether a transaction actually violates a business rule.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from anomaly_recognition.integrity import (begin_bundle, bind_files, finish_bundle,
                                          sha256, verify_bundle, write_json)
from .benchmark import reference_candidates, split_documents
from .local_patterns import LocalPatterns
from .recognition_v4 import inspect_case

CHANNELS = ("max_nll", "tail_nll", "gap_score")
VERSION = "bpi_local_patterns_v1"


def canonicalize(events: pd.DataFrame):
    """Vectorize timestamp boundaries; retain multisets without inventing tie order."""
    if not {"case_id", "activity", "timestamp"}.issubset(events):
        raise ValueError("events require case_id, activity, timestamp")
    if events.case_id.isna().any() or events.activity.isna().any():
        raise ValueError("case/activity values must be present")
    if events.activity.astype(str).str.strip().eq("").any():
        raise ValueError("activities cannot be blank")
    ordered = events[["case_id", "activity", "timestamp"]].copy()
    ordered["case_id"] = ordered.case_id.astype(str)
    ordered["timestamp"] = pd.to_datetime(ordered.timestamp, utc=True, errors="raise")
    if ordered.timestamp.isna().any():
        raise ValueError("timestamps must be present")
    ordered = ordered.sort_values(["case_id", "timestamp", "activity"], kind="stable")
    ids = ordered.case_id.to_numpy()
    activities = ordered.activity.astype(str).to_numpy()
    stamps = ordered.timestamp.astype("datetime64[ns, UTC]").astype("int64").to_numpy()
    if not len(ids):
        return {}, {}
    starts = np.r_[0, np.flatnonzero((ids[1:] != ids[:-1]) | (stamps[1:] != stamps[:-1])) + 1]
    ends = np.r_[starts[1:], len(ids)]
    group_ids = ids[starts]
    case_starts = np.r_[0, np.flatnonzero(group_ids[1:] != group_ids[:-1]) + 1]
    case_ends = np.r_[case_starts[1:], len(starts)]
    groups = [tuple(activities[left:right]) for left, right in zip(starts, ends)]
    sequences = {str(group_ids[left]): tuple(groups[left:right]) for left, right in zip(case_starts, case_ends)}
    times = {str(group_ids[left]): tuple(int(stamps[starts[i]]) for i in range(left, right))
             for left, right in zip(case_starts, case_ends)}
    return sequences, times


def length_bin(count: int) -> str:
    return "1-4" if count <= 4 else "5-8" if count <= 8 else "9-16" if count <= 16 else "17+"


class ReviewCalibration:
    """Fixed strict upper-tail budget; category/length support and global backoff.

    Ties at the boundary are excluded, so they cannot inflate the stated budget.
    Percentiles are ranks in unchanged VALIDATION, never accuracy probabilities.
    """
    def __init__(self, fraction=.005, min_support=200):
        if not 0 < fraction < 1 or min_support < 2:
            raise ValueError("invalid review calibration settings")
        self.fraction, self.min_support = float(fraction), int(min_support)

    def fit(self, scores: pd.DataFrame):
        self.references = {}
        for channel in CHANNELS:
            for level, keys in (("global", []), ("category", ["item_category"]),
                                ("category_length", ["item_category", "length_bin"])):
                parts = [((), scores)] if not keys else scores.groupby(keys, dropna=False, sort=True)
                for key, part in parts:
                    key = key if isinstance(key, tuple) else (key,)
                    finite = np.sort(part[channel].to_numpy(dtype=float)[np.isfinite(part[channel])])
                    if not len(finite) or (level != "global" and len(finite) < self.min_support):
                        continue
                    normalized = tuple(None if pd.isna(value) else str(value) for value in key)
                    allowed = int(np.floor(len(finite) * self.fraction))
                    threshold = float(finite[-allowed - 1]) if allowed else float(finite[-1])
                    self.references[(channel, level, normalized)] = finite, threshold
        if any((channel, "global", ()) not in self.references for channel in CHANNELS):
            raise ValueError("validation lacks finite calibration scores")
        return self

    def reference(self, channel, category, bin_name):
        category = None if pd.isna(category) else str(category)
        for level, key in (("category_length", (category, str(bin_name))),
                           ("category", (category,)), ("global", ())):
            value = self.references.get((channel, level, key))
            if value is not None:
                return value, level
        raise RuntimeError("unfitted calibration")

    def apply(self, scores: pd.DataFrame) -> pd.DataFrame:
        result = scores.copy()
        for channel in CHANNELS:
            flags, ranks, thresholds, levels = [], [], [], []
            for score, category, bin_name in result[[channel, "item_category", "length_bin"]].itertuples(index=False, name=None):
                (reference, threshold), level = self.reference(channel, category, bin_name)
                flags.append(bool(np.isfinite(score) and score > threshold))
                ranks.append(float(np.searchsorted(reference, score, side="right") / len(reference) * 100)
                             if np.isfinite(score) else np.nan)
                thresholds.append(threshold)
                levels.append(level)
            result[channel + "_candidate"] = flags
            result[channel + "_percentile"] = ranks
            result[channel + "_threshold"] = thresholds
            result[channel + "_calibration"] = levels
        result["sequence_candidate"] = result.max_nll_candidate | result.tail_nll_candidate
        result["timing_candidate"] = result.gap_score_candidate
        result["ood_candidate"] = result.unknown_group_count.gt(0)
        # Max and tail pool the SAME transition signal: never count them twice.
        result["signal_families"] = (result.sequence_candidate.astype(int) +
                                     result.timing_candidate.astype(int) + result.ood_candidate.astype(int))
        result["review_candidate"] = result.signal_families.gt(0)
        result["review_tier"] = np.where(result.signal_families.ge(2), "multiple_signals",
                                          np.where(result.review_candidate, "single_signal", "no_signal"))
        result["priority_percentile"] = result[[channel + "_percentile" for channel in CHANNELS]].max(axis=1)
        return result

    def describe(self):
        return [{"channel": channel, "level": level, "key": list(key), "validation_count": len(values),
                 "strict_threshold": threshold, "validation_candidates": int((values > threshold).sum())}
                for (channel, level, key), (values, threshold) in sorted(self.references.items(), key=lambda item: str(item[0]))]


def scored_rows(model, cases, sequences, times):
    chunks = []
    for start in range(0, len(cases), 10000):
        batch = cases.iloc[start:start + 10000]
        scored = model.score(batch, sequences, times)
        scored["item_category"] = batch.item_category.to_numpy()
        scored["length_bin"] = [length_bin(len(sequences[str(cid)])) for cid in batch.case_id]
        chunks.append(scored)
    return pd.concat(chunks, ignore_index=True)


def score_packet(bundle, case: dict, events: list[dict]) -> dict:
    typed = inspect_case(case, events, history_complete=False)
    result = {"typed": typed, "local": None, "review_candidate": bool(typed["findings"]),
              "observed_ordering": any(f.get("evidence_status") == "observed_deviation" for f in typed["findings"])}
    # Timezone/data failures are not silently normalized into a definitive score.
    issues = typed["coverage"]["issues"]
    if any(issue.get("code", "") in {"timezone_unspecified", "invalid_timestamp", "missing_timestamp", "invalid_activity", "invalid_event_mapping"}
           if isinstance(issue, dict) else any(word in str(issue) for word in ("timezone", "timestamp", "activity"))
           for issue in issues):
        result["local_unavailable"] = "Input chronology/activity requires repair"
        return result
    try:
        seq, times = canonicalize(pd.DataFrame(events, columns=["case_id", "activity", "timestamp"]))
        cid = str(case.get("case_id", ""))
        seq.setdefault(cid, ())
        times.setdefault(cid, ())
        row = pd.DataFrame([{"case_id": cid, "item_category": case.get("item_category")}])
        scores = scored_rows(bundle["model"], row, seq, times)
        calibrated = bundle["calibration"].apply(scores).iloc[0].to_dict()
        evidence = bundle["model"].inspect(cid, case.get("item_category"), seq[cid], times[cid])
        # JSON-safe scalars only; the evidence details are bounded to three items.
        local = {key: bool(value) if isinstance(value, (np.bool_, bool)) else
                 int(value) if isinstance(value, np.integer) else
                 None if isinstance(value, (float, np.floating)) and not np.isfinite(value) else value
                 for key, value in calibrated.items()}
        result["local"] = {**local, "worst_transitions": evidence["worst_transitions"], "worst_gaps": evidence["worst_gaps"]}
        result["review_candidate"] |= bool(calibrated["review_candidate"])
    except (ValueError, KeyError, TypeError) as exc:
        result["local_unavailable"] = str(exc)
    return result


def verify_run(root: Path, output: Path) -> dict:
    report = verify_bundle(root, output)
    freeze = json.loads((output / "freeze.json").read_text(encoding="utf-8"))
    if sha256(output / "models.joblib") != freeze.get("model_sha256"):
        raise ValueError("Local model differs from pre-outcome freeze")
    return report


def coverage_match(typed: dict, expectation: dict) -> bool | None:
    expected = expectation.get("expected_coverage")
    if expected is None:
        return None
    code_by_expected = {"unknown_category": "unsupported_or_missing_category",
                        "invalid_boolean": "unknown_goods_receipt_required", "empty_log": "empty_trace",
                        "naive_timestamps": "timezone_unspecified"}
    return any(issue.get("code") == code_by_expected[expected] for issue in typed["coverage"]["issues"])


def expert_sample(scores: pd.DataFrame, seed=7331, cap=30):
    """Freeze a source-only sample for this combined detector, including misses."""
    rows, strata = [], []
    for (category, candidate), part in scores.groupby(["item_category", "combined_candidate"], sort=True):
        n, N = min(cap, len(part)), len(part)
        stratum = ("candidate" if candidate else "outside") + " | " + str(category)
        ordered = sorted(part.case_id.astype(str), key=lambda cid: hashlib.sha256(f"{seed}|{stratum}|{cid}".encode()).hexdigest())
        strata.append({"stratum": stratum, "population_size": N, "sample_size": n,
                       "inclusion_probability": n/N, "design_weight": N/n})
        rows += [{"case_id": cid, "sample_stratum": stratum, "review_flag": bool(candidate),
                  "stratum_population_size": N, "stratum_sample_size": n, "inclusion_probability": n/N,
                  "design_weight": N/n, "expert_label": "", "expert_note": ""} for cid in ordered[:n]]
    return pd.DataFrame(rows), {"schema_version": "bpi-local-expert-1", "seed": seed, "sample_per_stratum_cap": cap,
                                "method": "SHA256-ranked stratified simple random sample without replacement",
                                "prediction_target": "combined_candidate: baseline + earlier sequence/cohort + typed + local",
                                "total_population": len(scores), "total_sample": len(rows), "strata": strata,
                                "label_scope": "process_or_record_anomaly", "labels": "Not supplied; independent human review required",
                                "limits": "Reviewer identities are self-declared; independent reviewer assignment is external to this app"}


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
    print("Canonical timestamp groups: full publisher log", flush=True)
    sequences, times = canonicalize(events)
    for cid in cases.case_id.astype(str):
        sequences.setdefault(cid, ())
        times.setdefault(cid, ())
    print(f"Fit local model: {len(splits['train']):,} unchanged TRAIN cases", flush=True)
    model = LocalPatterns().fit(splits["train"], sequences, times)
    validation = scored_rows(model, splits["validation"], sequences, times)
    calibration = ReviewCalibration().fit(validation)
    bundle = {"model": model, "calibration": calibration, "version": VERSION}
    staging = root / "outputs" / "bpi_local_model_preflight.joblib"
    joblib.dump(bundle, staging)
    plan = {"schema_version": 1, "version": VERSION,
            "dataset": "BPI Challenge 2019; no independent anomaly/fraud labels",
            "evaluation_kind": "controlled_record_interventions", "seed": 731, "per_family": 40,
            "expert_sample_policy": {"seed": 7331, "per_stratum_cap": 30, "strata": "combined candidate status x item_category"},
            "fit_scope": "Unchanged TRAIN only; contamination possible",
            "calibration_scope": "Unchanged VALIDATION only, strict 0.5% upper tail per supported category/length/channel",
            "split": split_summary, "thresholds": calibration.describe(), "model_sha256": sha256(staging),
            "real_precision": None, "real_recall": None,
            "code_sha256": bind_files(root, ["procurement/local_patterns.py", "procurement/recognition_v4.py",
                                            "procurement/recognition_v3.py", "procurement/broad_pipeline.py",
                                            "procurement/broad_benchmark.py", "procurement/benchmark.py",
                                            "procurement/analysis.py", "anomaly_recognition/integrity.py"]),
            "source_sha256": bind_files(root, ["data/bpi2019/normalized/cases.parquet", "data/bpi2019/normalized/events.parquet",
                                              "outputs/bpi2019/audit.parquet", "outputs/bpi2019/analysis_manifest.json",
                                              "outputs/bpi2019_sequence_v2/models.joblib", "outputs/bpi2019_sequence_v2/freeze.json",
                                              "outputs/bpi2019_sequence_v2/case_scores.parquet",
                                              "outputs/bpi_recognition_v3/source_findings.parquet"])}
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
    reference = reference_candidates(splits["test"])
    packets = build_cases(reference, events[events.case_id.isin(reference.case_id)], seed=731, per_family=40)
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
    report = run(args.root, args.output or args.root / "outputs/bpi_broad_v1")
    print(json.dumps({key: report[key] for key in ("analysis_id", "local_candidates", "combined_candidates", "per_family")}, indent=2))


if __name__ == "__main__":
    main()
