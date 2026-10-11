"""Build a compact, API-ready review bundle from the real BPI 2019 run."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd

from . import ingest
from .analysis import RULES, packet_for

ANALYSIS_VERSION = "bpi2019-procurement-controls-2026-10-11-v1"
REVIEW_SAMPLE_SEED = 20191011
REVIEW_SAMPLE_PER_STRATUM = 30
EXPECTED_CASES = 251734


def _canonical_hash(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _analysis_id(manifest: dict) -> str:
    identity = {key: value for key, value in manifest.items() if key not in {"analysis_id", "summary_sha256"}}
    return _canonical_hash(identity)


def _publisher_spec(root: Path) -> dict:
    metadata_path = root / "data" / "bpi2019" / "raw" / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    spec = next((f for f in metadata["files"] if f.get("name") == ingest.PUBLISHER_FILE_NAME), None)
    expected = {
        "name": ingest.PUBLISHER_FILE_NAME,
        "size": ingest.PUBLISHER_FILE_SIZE,
        "computed_md5": ingest.PUBLISHER_FILE_MD5,
    }
    if spec is None or any(str(spec.get(key)).lower() != str(value).lower() for key, value in expected.items()):
        raise ValueError("Cached publisher metadata does not match the pinned BPI DOI release")
    return {**expected, "download_url": ingest.PUBLISHER_FILE_DOWNLOAD_URL}


def _write_review_sample(root: Path) -> dict:
    """Create a seeded SRS sample within alarm × process-category strata."""
    out = root / "outputs" / "bpi2019"
    audit = pd.read_parquet(out / "audit.parquet")
    if len(audit) != EXPECTED_CASES:
        raise ValueError(f"Unexpected BPI case population: {len(audit)}")
    frame = audit[["case_id", "purchase_document", "vendor", "spend_area", "item_category", "review_flag"]].copy()
    frame["population_group"] = frame.review_flag.map({True: "system_candidate_queue", False: "outside_candidate_queue"})
    frame["sample_stratum"] = frame["population_group"] + " | " + frame.item_category.astype(str)
    sampled = []
    stratum_specs = []
    for stratum, group in frame.groupby("sample_stratum", sort=True):
        population = len(group)
        sample_size = min(REVIEW_SAMPLE_PER_STRATUM, population)
        ranked = group.assign(_rank=group.case_id.astype(str).map(
            lambda case_id: hashlib.sha256(f"{REVIEW_SAMPLE_SEED}|{stratum}|{case_id}".encode("utf-8")).hexdigest()
        )).sort_values(["_rank", "case_id"], kind="stable")
        selected = ranked.head(sample_size).drop(columns="_rank").copy()
        probability = sample_size / population
        selected["stratum_population_size"] = population
        selected["stratum_sample_size"] = sample_size
        selected["inclusion_probability"] = probability
        selected["design_weight"] = population / sample_size
        selected["sampling_seed"] = REVIEW_SAMPLE_SEED
        for column in ["expert_anomaly_label", "fraud_label", "reviewer_verdict", "reviewer_id", "reviewer_notes"]:
            selected[column] = ""
        sampled.append(selected)
        stratum_specs.append({"stratum": stratum, "population_size": population,
                              "sample_size": sample_size, "inclusion_probability": probability,
                              "design_weight": population / sample_size})
    sample = pd.concat(sampled, ignore_index=True).sort_values("sample_stratum", kind="stable")
    sample_path = out / "expert_review_sample.csv"
    sample.to_csv(sample_path, index=False, encoding="utf-8-sig")
    protocol = {
        "schema_version": "1.0",
        "dataset": "BPI Challenge 2019",
        "purpose": "Obtain independent human labels from both the current review queue and cases outside it; this file contains no labels.",
        "method": "Stratified simple random sample without replacement, using a deterministic SHA256 rank within each candidate-status × process-category stratum.",
        "seed": REVIEW_SAMPLE_SEED,
        "sample_per_stratum_cap": REVIEW_SAMPLE_PER_STRATUM,
        "total_population": int(len(frame)),
        "total_sample": int(len(sample)),
        "strata": stratum_specs,
        "review_instructions": [
            "Reviewers must use source documents and an agreed written protocol; the event log alone does not establish fraud.",
            "Record labels only after independent review; leave all label fields blank until then.",
            "Report process anomaly, error, fraud, and legal conclusion as separate outcomes.",
            "Use each row's inclusion_probability/design_weight for population estimates; do not report unweighted queue precision or recall as population rates.",
            "The sample drawn from outside_candidate_queue is required to estimate missed cases; do not treat queue membership as a ground-truth label.",
        ],
        "label_fields_blank": True,
    }
    protocol_path = out / "expert_review_protocol.json"
    protocol_path.write_text(json.dumps(protocol, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return {"csv": sample_path, "protocol": protocol_path, "protocol_data": protocol}


def freeze_analysis(root: Path, code_root: Path | None = None) -> dict:
    """Pin publisher and processed artifacts, then bind the analysis ID into summary."""
    data, out = root / "data" / "bpi2019", root / "outputs" / "bpi2019"
    spec = _publisher_spec(root)
    raw = data / "raw" / spec["name"]
    raw_digests = ingest.digests(raw, "md5", "sha256")
    if raw.stat().st_size != spec["size"] or raw_digests["md5"].lower() != spec["computed_md5"].lower():
        raise ValueError("Local XES does not match the pinned publisher size/MD5")
    sample = _write_review_sample(root)
    model_bundle = joblib.load(out / "models.joblib")
    source_manifest = json.loads((data / "normalized" / "manifest.json").read_text(encoding="utf-8"))
    summary_path = out / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    files = {
        "raw_xes_sha256": raw_digests["sha256"],
        "raw_metadata_sha256": ingest.digest(data / "raw" / "metadata.json", "sha256"),
        "normalized_manifest_sha256": ingest.digest(data / "normalized" / "manifest.json", "sha256"),
        "events_parquet_sha256": ingest.digest(data / "normalized" / "events.parquet", "sha256"),
        "audit_parquet_sha256": ingest.digest(out / "audit.parquet", "sha256"),
        "models_joblib_sha256": ingest.digest(out / "models.joblib", "sha256"),
        "expert_review_sample_sha256": ingest.digest(sample["csv"], "sha256"),
        "expert_review_protocol_sha256": ingest.digest(sample["protocol"], "sha256"),
    }
    code_files = ["procurement/ingest.py", "procurement/analysis.py", "procurement/benchmark.py",
                  "procurement/pipeline.py", "procurement/real_data_export.py",
                  "procurement/real_data_service.py"]
    code_root = code_root or root
    code_hashes = {name: ingest.digest(code_root / name, "sha256") for name in code_files}
    manifest = {
        "schema_version": "1.0",
        "analysis_version": ANALYSIS_VERSION,
        "publisher": {
            "dataset": "BPI Challenge 2019",
            "doi": ingest.DOI,
            "source_page": ingest.SOURCE_PAGE,
            "metadata_url": ingest.METADATA_URL,
            "license": source_manifest["license"],
            "file": spec,
            "published_md5_verified": True,
            "raw_bytes": raw.stat().st_size,
            "raw_sha256": files["raw_xes_sha256"],
        },
        "processed_files": files,
        "analysis_code_sha256": code_hashes,
        "model_thresholds": {key: float(value) for key, value in model_bundle["thresholds"].items()},
        "experiment_thresholds": {key: float(value) for key, value in model_bundle["experiment_thresholds"].items()},
        "process_controls": RULES,
        "review_sampling": {
            "seed": REVIEW_SAMPLE_SEED,
            "sample_per_stratum_cap": REVIEW_SAMPLE_PER_STRATUM,
            "total_sample": sample["protocol_data"]["total_sample"],
            "strata": sample["protocol_data"]["strata"],
        },
    }
    manifest["analysis_id"] = _analysis_id(manifest)
    summary["analysis_id"] = manifest["analysis_id"]
    summary["analysis_version"] = ANALYSIS_VERSION
    summary["real_precision"] = None
    summary["real_recall"] = None
    summary["confirmed_fraud_count"] = None
    summary["review_sample"] = {
        "csv": "expert_review_sample.csv", "protocol": "expert_review_protocol.json",
        "sample_size": sample["protocol_data"]["total_sample"],
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    manifest["summary_sha256"] = ingest.digest(summary_path, "sha256")
    (out / "analysis_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return manifest


def build_review_bundle(output_dir: Path, normalized_dir: Path, detail_limit: int = 50) -> dict:
    """Return unlabelled candidate cards plus event-level evidence for top-ranked cases."""
    if detail_limit < 1:
        raise ValueError("detail_limit must be positive")

    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    model_bundle = joblib.load(output_dir / "models.joblib")
    audit = pd.read_parquet(output_dir / "audit.parquet")
    events = pd.read_parquet(normalized_dir / "events.parquet")
    candidates = audit[audit.review_flag].sort_values(
        ["priority", "case_id"], ascending=[False, True], kind="stable"
    )

    cards = []
    for row in candidates.itertuples(index=False):
        values = row._asdict()
        control_codes = [code for code in RULES if bool(values[code])]
        statistical = bool(values.get("isolation_forest_flag", False))
        finding_types = []
        if control_codes:
            finding_types.append("process_deviation_candidate")
        if statistical:
            finding_types.append("statistical_outlier_candidate")
        cards.append({
            "case_id": str(values["case_id"]),
            "purchase_document": str(values["purchase_document"]),
            "vendor": str(values["vendor"]),
            "spend_area": str(values["spend_area"]),
            "process_category": str(values["item_category"]),
            "finding_types": finding_types,
            "control_codes": control_codes,
            "control_count": int(values["control_count"]),
            "statistical_candidate": statistical,
            "priority": float(values["priority"]),
            "isolation_forest_score": float(values["isolation_forest_score"]),
            "isolation_forest_percentile": float(values["if_percentile"]),
            "fraud_confirmed": False,
            "legal_violation_confirmed": False,
            "review_status": "unreviewed_candidate",
        })

    packets = []
    for _, row in candidates.head(detail_limit).iterrows():
        scores = {
            name: {
                "score": float(row[f"{name}_score"]),
                "threshold": float(model_bundle["thresholds"][name]),
                "flag": bool(row.get(f"{name}_flag", False)),
                "in_training_scope": True if name == "isolation_forest" else bool(row.get("supervised_scope", False)),
            }
            for name in ["isolation_forest", "xgboost", "lightgbm"]
            if f"{name}_score" in row.index
        }
        case_events = events[events.case_id.eq(row.case_id)]
        packet = packet_for(row, case_events, scores)
        packet["review_status"] = "unreviewed_candidate"
        packet["fraud_confirmed"] = False
        packet["legal_violation_confirmed"] = False
        packets.append(packet)

    manifest = summary["manifest"]
    bundle = {
        "schema_version": "1.0",
        "analysis_id": summary.get("analysis_id"),
        "dataset": {
            "name": manifest["dataset"],
            "citation": manifest["citation"],
            "doi": manifest["doi"],
            "source_page": manifest["source_page"],
            "license": manifest["license"],
            "sha256": manifest["sha256"],
            "cases": manifest["cases"],
            "events": manifest["events"],
            "publisher_labels_available": manifest["labels_available"],
        },
        "evaluation": {
            "real_precision": summary["real_precision"],
            "real_recall": summary["real_recall"],
            "candidate_count": len(cards),
            "process_deviation_candidate_count": summary["control_flagged_cases"],
            "statistical_outlier_candidate_count": summary["statistical_flagged_cases"],
            "detail_count": len(packets),
            "detail_limit": detail_limit,
            "interpretation": "Candidates for human review; not confirmed fraud, legal violations, or ground-truth anomalies.",
        },
        "process_controls": RULES,
        "candidate_cards": cards,
        "detailed_evidence": packets,
    }
    return bundle


def main():
    parser = argparse.ArgumentParser(description="Build API-ready real BPI procurement review JSON")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--detail-limit", type=int, default=50)
    args = parser.parse_args()
    freeze_analysis(args.root)
    out = args.root / "outputs" / "bpi2019"
    norm = args.root / "data" / "bpi2019" / "normalized"
    bundle = build_review_bundle(out, norm, args.detail_limit)
    target = out / "real_data_review.json"
    target.write_text(json.dumps(bundle, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Wrote {target} ({bundle['evaluation']['candidate_count']} cards, {bundle['evaluation']['detail_count']} detailed traces)")


if __name__ == "__main__":
    main()
