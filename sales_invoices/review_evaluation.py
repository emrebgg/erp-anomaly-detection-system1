"""Offline evaluator for independently reviewed, stratified sales invoices.

Expert labels describe source-record review outcomes. They are not verified
fraud or legal-violation labels.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd


ALLOWED_LABELS = {"anomaly", "normal", "uncertain", "unassessable"}
STRATA = {"candidate", "outside_queue"}
REVIEW_COLUMNS = {"analysis_id", "invoice_id", "label", "reviewer_id", "note"}


def _require_columns(frame: pd.DataFrame, required: set[str], name: str) -> None:
    if not isinstance(frame, pd.DataFrame):
        raise TypeError(f"{name} must be a pandas DataFrame")
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"{name} missing columns: {', '.join(sorted(missing))}")


def _text_column(frame: pd.DataFrame, column: str) -> pd.Series:
    return frame[column].fillna("").astype(str).str.strip()


def _validated_reviews(frame: pd.DataFrame, analysis_id: str, sample_ids: set[str], name: str):
    _require_columns(frame, REVIEW_COLUMNS, name)
    work = frame.copy()
    for column in ("analysis_id", "invoice_id", "label", "reviewer_id"):
        work[column] = _text_column(work, column)
    if work.analysis_id.ne(str(analysis_id)).any():
        raise ValueError(f"{name} analysis_id must match the frozen sample")
    if work.invoice_id.eq("").any() or work.invoice_id.duplicated().any():
        raise ValueError(f"{name} must have one nonempty row per invoice")
    unknown = set(work.invoice_id) - sample_ids
    missing = sample_ids - set(work.invoice_id)
    if unknown or missing:
        raise ValueError(f"{name} invoice IDs must exactly match the frozen sample")
    if not work.label.isin(ALLOWED_LABELS).all():
        raise ValueError(f"{name} labels must be anomaly, normal, uncertain, or unassessable")
    reviewer_ids = set(work.reviewer_id)
    if "" in reviewer_ids or len(reviewer_ids) != 1:
        raise ValueError(f"{name} must contain one nonempty reviewer_id")
    return work.set_index("invoice_id", drop=False), next(iter(reviewer_ids))


def _validate_sample(sample: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, tuple[int, int]]]:
    _require_columns(sample, {"invoice_id", "stratum", "population_in_stratum", "sample_in_stratum"}, "sample")
    work = sample.copy()
    work["invoice_id"] = _text_column(work, "invoice_id")
    work["stratum"] = _text_column(work, "stratum")
    if work.invoice_id.eq("").any() or work.invoice_id.duplicated().any():
        raise ValueError("sample invoice IDs must be nonempty and unique")
    if not work.stratum.isin(STRATA).all() or set(work.stratum) != STRATA:
        raise ValueError("sample must contain candidate and outside_queue strata")
    for column in ("population_in_stratum", "sample_in_stratum"):
        values = pd.to_numeric(work[column], errors="coerce")
        numeric = values.to_numpy(dtype=float)
        if values.isna().any() or not np.isfinite(numeric).all() or not np.equal(numeric, np.floor(numeric)).all():
            raise ValueError(f"sample {column} must contain integers")
        work[column] = values.astype("int64")
    weights: dict[str, tuple[int, int]] = {}
    for stratum, group in work.groupby("stratum", sort=True):
        populations = group.population_in_stratum.unique()
        declared_samples = group.sample_in_stratum.unique()
        population = int(populations[0]) if len(populations) == 1 else -1
        sample_count = int(declared_samples[0]) if len(declared_samples) == 1 else -1
        if len(populations) != 1 or len(declared_samples) != 1:
            raise ValueError(f"sample stratum {stratum} must use constant population and sample counts")
        if population < sample_count or sample_count != len(group) or sample_count <= 0:
            raise ValueError(f"sample stratum {stratum} population/sample counts are inconsistent")
        weights[stratum] = (population, sample_count)
    return work, weights


def _metrics(matrix: dict[str, float]) -> dict[str, float | None]:
    tp, fp, fn = matrix["TP_candidate_anomaly"], matrix["FP_candidate_normal"], matrix["FN_outside_anomaly"]
    precision = tp / (tp + fp) if tp + fp > 0 else None
    recall = tp / (tp + fn) if tp + fn > 0 else None
    return {"precision": precision, "recall": recall}


def evaluate_reviews(sample: pd.DataFrame, analysis_id: str, reviewer_a: pd.DataFrame,
                     reviewer_b: pd.DataFrame, adjudications: pd.DataFrame | None = None) -> dict:
    """Validate two complete review files and estimate stratified metrics.

    Labels are combined by consensus; every disagreement must have exactly one
    adjudication from a third reviewer. The finite-population weights are
    population_in_stratum / sample_in_stratum.
    """
    if not isinstance(analysis_id, str) or not analysis_id.strip():
        raise ValueError("analysis_id must be nonempty")
    frame, stratum_weights = _validate_sample(sample)
    ids = set(frame.invoice_id)
    a, reviewer_a_id = _validated_reviews(reviewer_a, analysis_id, ids, "reviewer_a")
    b, reviewer_b_id = _validated_reviews(reviewer_b, analysis_id, ids, "reviewer_b")
    if reviewer_a_id == reviewer_b_id:
        raise ValueError("reviewer files must identify different reviewers")
    disagreements = a.label.ne(b.label)
    disagreement_ids = set(a.index[disagreements])

    if adjudications is None:
        if disagreement_ids:
            raise ValueError("every reviewer disagreement requires adjudication")
        adjudicated = pd.DataFrame(columns=["label"], index=pd.Index([], name="invoice_id"))
        adjudicator_count = 0
    else:
        if disagreement_ids:
            adjudicated, adjudicator_id = _validated_reviews(
                adjudications, analysis_id, disagreement_ids, "adjudications")
            if adjudicator_id in {reviewer_a_id, reviewer_b_id}:
                raise ValueError("adjudicator must differ from both reviewers")
            adjudicator_count = 1
        else:
            _require_columns(adjudications, REVIEW_COLUMNS, "adjudications")
            if len(adjudications):
                raise ValueError("adjudications may contain rows only for disagreements")
            adjudicated = pd.DataFrame(columns=["label"], index=pd.Index([], name="invoice_id"))
            adjudicator_count = 0

    final_label = a.label.copy()
    if disagreement_ids:
        final_label.loc[list(disagreement_ids)] = adjudicated.loc[list(disagreement_ids), "label"]
    scored = frame.set_index("invoice_id", drop=False).copy()
    scored["label"] = final_label.reindex(scored.index)
    scored["weight"] = [stratum_weights[stratum][0] / stratum_weights[stratum][1]
                        for stratum in scored.stratum]
    assessable = scored.label.isin(["anomaly", "normal"])

    def confusion(mask: pd.Series) -> dict[str, float]:
        labels = scored.loc[mask]
        weight = labels.weight
        candidate = labels.stratum.eq("candidate")
        anomaly = labels.label.eq("anomaly")
        return {
            "TP_candidate_anomaly": float(weight[candidate & anomaly].sum()),
            "FP_candidate_normal": float(weight[candidate & ~anomaly].sum()),
            "FN_outside_anomaly": float(weight[~candidate & anomaly].sum()),
            "TN_outside_normal": float(weight[~candidate & ~anomaly].sum()),
        }

    subset_matrix = confusion(assessable)
    unresolved_count = int((~assessable).sum())
    full_matrix = confusion(pd.Series(True, index=scored.index)) if unresolved_count == 0 else None
    population_total = sum(population for population, _ in stratum_weights.values())
    weighted_assessable = float(scored.loc[assessable, "weight"].sum())
    point_metrics = _metrics(full_matrix) if unresolved_count == 0 else {"precision": None, "recall": None}
    agreement = float((~disagreements).mean()) if len(frame) else None
    return {
        "schema_version": 1,
        "analysis_id": analysis_id,
        "label_source": "independent_expert_review_of_source_records",
        "source_period_previously_seen": True,
        "blinded_review_claim": "Workflow requires independent score-blinded reviewers; independence and blinding are not programmatically verified.",
        "reviewers": 2,
        "adjudicators": adjudicator_count,
        "sample_count": int(len(frame)),
        "strata": [{"stratum": stratum, "population": counts[0], "sample": counts[1]}
                   for stratum, counts in sorted(stratum_weights.items())],
        "agreement_rate": agreement,
        "disagreement_count": int(disagreements.sum()),
        "unresolved_count": unresolved_count,
        "weighted_assessable_coverage": weighted_assessable / population_total if population_total else None,
        "weighted_assessable_population_estimate": weighted_assessable,
        "weighted_confusion": subset_matrix,
        "full_population_weighted_confusion": full_matrix,
        "assessable_subset_metrics": _metrics(subset_matrix),
        "population_point_metrics": point_metrics,
        "population_point_metrics_available": unresolved_count == 0,
        "interpretation": "Metrics describe expert judgments about source-record anomalies, not confirmed fraud or legal violations. Stratified weights estimate the frozen population from the supplied sample.",
        "limitations": [
            "Real fraud and legal-outcome precision/recall are not established by source-record review.",
            "Point estimates have sampling uncertainty; confidence intervals are not included.",
            "If any sampled record remains uncertain or unassessable, full-population point precision and recall are withheld; assessable-subset metrics are conditional on assessability.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--version", choices=("v1", "v2", "v3"), default="v2")
    parser.add_argument("--reviewer-a", required=True, type=Path)
    parser.add_argument("--reviewer-b", required=True, type=Path)
    parser.add_argument("--adjudications", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)

    from .service import SalesInvoiceService

    service = SalesInvoiceService(args.root, version=args.version)
    sample_path = service.output / "review_sample.csv"
    sample_bytes = sample_path.read_bytes()
    sample_hash = hashlib.sha256(sample_bytes).hexdigest()
    if sample_hash != service.manifest.get("artifacts", {}).get("review_sample.csv"):
        raise ValueError("Frozen review sample bytes do not match the verified manifest")
    reviewer_a_bytes = args.reviewer_a.read_bytes()
    reviewer_b_bytes = args.reviewer_b.read_bytes()
    adjudication_bytes = args.adjudications.read_bytes() if args.adjudications else None
    sample = pd.read_csv(io.BytesIO(sample_bytes), dtype=str, keep_default_na=False)
    reviewer_a = pd.read_csv(io.BytesIO(reviewer_a_bytes), dtype=str, keep_default_na=False)
    reviewer_b = pd.read_csv(io.BytesIO(reviewer_b_bytes), dtype=str, keep_default_na=False)
    adjudications = (pd.read_csv(io.BytesIO(adjudication_bytes), dtype=str, keep_default_na=False)
                     if adjudication_bytes is not None else None)
    result = evaluate_reviews(sample, service.manifest["analysis_id"], reviewer_a, reviewer_b, adjudications)
    result["version"] = args.version
    result["evaluator_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result["sample_sha256"] = sample_hash
    result["reviewer_a_sha256"] = hashlib.sha256(reviewer_a_bytes).hexdigest()
    result["reviewer_b_sha256"] = hashlib.sha256(reviewer_b_bytes).hexdigest()
    result["adjudications_sha256"] = hashlib.sha256(adjudication_bytes).hexdigest() if adjudication_bytes is not None else None
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    service.assert_unchanged()
    with output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
