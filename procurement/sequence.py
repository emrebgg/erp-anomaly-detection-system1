"""Label-free, retrospective sequence/cohort baseline for BPI 2019.

This module is intentionally separate from the controlled-mutation benchmark.
It does not claim anomaly accuracy: the publisher log has no verified labels.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

import joblib
import numpy as np
import pandas as pd

from .analysis import extract
from .benchmark import split_documents

START = ("__START__",)
END = ("__END__",)
UNK = ("__UNK__",)
COHORT_FEATURES = (
    "log_net", "log_duration", "event_count", "human_resource_count",
    "missing_resource_fraction", "goods_count", "invoice_count", "clear_count",
    "rework_count", "payment_block_count",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_sequences(events: pd.DataFrame) -> dict[str, tuple[tuple[str, ...], ...]]:
    """Represent simultaneous events as sorted multisets, never arbitrary edges."""
    required = {"case_id", "timestamp", "activity"}
    if not required.issubset(events.columns):
        raise ValueError(f"events missing columns: {sorted(required - set(events.columns))}")
    if events["timestamp"].isna().any() or events["activity"].isna().any():
        raise ValueError("sequence events require non-null timestamps and activities")
    output: dict[str, tuple[tuple[str, ...], ...]] = {}
    for case_id, trace in events.groupby("case_id", sort=False):
        groups = trace.groupby("timestamp", sort=True)["activity"].agg(
            lambda values: tuple(sorted(str(v) for v in values))
        )
        output[str(case_id)] = tuple(groups.tolist())
    return output


class TransitionSurprisal:
    """Category-conditioned, additively smoothed first-order group transitions."""

    def __init__(self, alpha: float = 0.5, min_category_cases: int = 50):
        if alpha <= 0 or min_category_cases < 1:
            raise ValueError("alpha and min_category_cases must be positive")
        self.alpha = float(alpha)
        self.min_category_cases = int(min_category_cases)

    @staticmethod
    def _pairs(sequence: Iterable[tuple[str, ...]]):
        groups = list(sequence)
        tokens = [START, *groups, END]
        return zip(tokens[:-1], tokens[1:])

    def fit(self, rows: pd.DataFrame, sequences: dict[str, tuple[tuple[str, ...], ...]]):
        required = {"case_id", "item_category"}
        if not required.issubset(rows.columns):
            raise ValueError("training rows need case_id and item_category")
        if rows.case_id.duplicated().any():
            raise ValueError("training rows contain duplicate case_id")
        if not set(rows.case_id.astype(str)).issubset(sequences):
            raise ValueError("missing training sequences")
        self.vocabulary = set()
        self.global_counts: dict[tuple[tuple[str, ...], tuple[str, ...]], int] = Counter()
        category_counts: dict[str, Counter] = defaultdict(Counter)
        category_cases = Counter()
        for row in rows[["case_id", "item_category"]].itertuples(index=False):
            category = str(row.item_category)
            sequence = sequences[str(row.case_id)]
            category_cases[category] += 1
            self.vocabulary.update(sequence)
            for pair in self._pairs(sequence):
                self.global_counts[pair] += 1
                category_counts[category][pair] += 1
        self.vocabulary.update((START, END))
        self.category_counts = {k: dict(v) for k, v in category_counts.items()}
        self.global_state_totals = Counter()
        for (source, _), count in self.global_counts.items():
            self.global_state_totals[source] += count
        self.category_state_totals = {}
        for category, counts in self.category_counts.items():
            totals = Counter()
            for (source, _), count in counts.items():
                totals[source] += count
            self.category_state_totals[category] = dict(totals)
        self.category_cases = dict(category_cases)
        self.known_categories = {
            category for category, count in category_cases.items()
            if count >= self.min_category_cases
        }
        return self

    def score(self, rows: pd.DataFrame, sequences: dict[str, tuple[tuple[str, ...], ...]]) -> np.ndarray:
        if not hasattr(self, "global_counts"):
            raise RuntimeError("transition model is not fitted")
        vocabulary_size = len(self.vocabulary) + 1  # one reserved unseen-token bucket
        result = np.empty(len(rows), dtype=float)
        for index, row in enumerate(rows[["case_id", "item_category"]].itertuples(index=False)):
            case_id = str(row.case_id)
            if case_id not in sequences:
                raise ValueError(f"missing sequence for {case_id}")
            category = str(row.item_category)
            use_category = category in self.known_categories
            counts = self.category_counts.get(category, {}) if use_category else self.global_counts
            totals = self.category_state_totals.get(category, {}) if use_category else self.global_state_totals
            pairs = list(self._pairs(sequences[case_id]))
            surprisals = []
            for source, target in pairs:
                target_key = target if target in self.vocabulary else UNK
                observed = counts.get((source, target_key), 0)
                denominator = totals.get(source, 0)
                probability = (observed + self.alpha) / (denominator + self.alpha * vocabulary_size)
                surprisals.append(-np.log(max(probability, np.finfo(float).tiny)))
            result[index] = float(np.mean(surprisals)) if surprisals else 0.0
        return result


def _robust_stats(values: pd.Series) -> tuple[float, float]:
    numeric = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float)
    numeric = numeric[np.isfinite(numeric)]
    if not len(numeric):
        return 0.0, 1.0
    median = float(np.median(numeric))
    mad = float(np.median(np.abs(numeric - median))) * 1.4826
    return median, max(mad, 0.1)


class CohortResidual:
    """Median/MAD deviations with train-only category/spend/global fallback."""

    def __init__(self, min_spend_cases: int = 100, min_category_cases: int = 1000):
        self.min_spend_cases = int(min_spend_cases)
        self.min_category_cases = int(min_category_cases)

    def fit(self, frame: pd.DataFrame):
        required = {"item_category", "spend_area", *COHORT_FEATURES}
        if not required.issubset(frame.columns):
            raise ValueError(f"cohort frame missing: {sorted(required - set(frame.columns))}")
        if frame.empty:
            raise ValueError("cohort model requires training rows")
        self.global_stats = {feature: _robust_stats(frame[feature]) for feature in COHORT_FEATURES}
        self.category_counts = frame.groupby("item_category", dropna=False).size().to_dict()
        self.category_stats = {}
        self.spend_counts = frame.groupby(["item_category", "spend_area"], dropna=False).size().to_dict()
        self.spend_stats = {}
        for category, rows in frame.groupby("item_category", dropna=False, sort=False):
            self.category_stats[category] = {
                feature: _robust_stats(rows[feature]) for feature in COHORT_FEATURES
            }
        for key, rows in frame.groupby(["item_category", "spend_area"], dropna=False, sort=False):
            self.spend_stats[key] = {
                feature: _robust_stats(rows[feature]) for feature in COHORT_FEATURES
            }
        return self

    def score(self, frame: pd.DataFrame) -> np.ndarray:
        result = np.zeros(len(frame), dtype=float)
        for index, row in enumerate(frame.itertuples(index=False)):
            category = row.item_category
            spend = row.spend_area
            if self.spend_counts.get((category, spend), 0) >= self.min_spend_cases:
                stats = self.spend_stats[(category, spend)]
            elif self.category_counts.get(category, 0) >= self.min_category_cases:
                stats = self.category_stats[category]
            else:
                stats = self.global_stats
            deviations = []
            for feature in COHORT_FEATURES:
                value = float(getattr(row, feature))
                if np.isfinite(value):
                    median, scale = stats[feature]
                    deviations.append(abs(value - median) / scale)
            result[index] = float(np.mean(deviations)) if deviations else 0.0
        return result


def _top_fraction_threshold(scores: np.ndarray, ids: Iterable[str], fraction: float):
    if not 0 < fraction < 1:
        raise ValueError("validation budget fraction must be between 0 and 1")
    values = np.asarray(scores, dtype=float)
    keys = np.asarray([str(value) for value in ids], dtype=str)
    if len(values) != len(keys) or not len(values) or not np.isfinite(values).all():
        raise ValueError("threshold calibration requires aligned, finite, nonempty scores")
    count = max(1, int(np.ceil(len(values) * fraction)))
    order = np.lexsort((keys, -values))
    boundary = int(order[count - 1])
    return {"fraction": float(fraction), "target_count": count,
            "threshold": float(values[boundary]), "tie_case_id": str(keys[boundary]),
            "validation_count": int(len(values)),
            "validation_selected_ids_sha256": hashlib.sha256(
                "\n".join(keys[order[:count]]).encode("utf-8")).hexdigest()}


def _apply_frozen_threshold(scores: np.ndarray, ids: Iterable[str], threshold: dict) -> np.ndarray:
    values = np.asarray(scores, dtype=float)
    keys = np.asarray([str(value) for value in ids], dtype=str)
    cutoff = float(threshold["threshold"])
    tie_id = str(threshold["tie_case_id"])
    return (values > cutoff) | ((values == cutoff) & (keys <= tie_id))


def _source_paths(root: Path):
    return root / "data" / "bpi2019" / "normalized" / "cases.parquet", root / "data" / "bpi2019" / "normalized" / "events.parquet"


def verify_experiment(root: Path, output: Path):
    """Verify a completed frozen run without fitting or changing any artifact.

    Returns ``(freeze, report)`` only when the current code, original source
    tables, model, score table, candidate queue, and report agree with the
    hashes and policy recorded before scoring.
    """
    root, output = Path(root), Path(output)
    required = {
        "freeze": output / "freeze.json",
        "model": output / "models.joblib",
        "scores": output / "case_scores.parquet",
        "candidates": output / "review_candidates_top250.csv",
        "report": output / "report.json",
    }
    missing = [name for name, path in required.items() if not path.is_file()]
    if missing:
        raise RuntimeError(f"incomplete frozen BPI sequence experiment; missing: {', '.join(missing)}")
    freeze_path, model_path = required["freeze"], required["model"]
    scores_path, candidate_path, report_path = required["scores"], required["candidates"], required["report"]
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    case_path, event_path = _source_paths(root)
    for name, path in (("cases", case_path), ("events", event_path)):
        if not path.is_file() or sha256_file(path) != freeze.get("source", {}).get(f"{name}_sha256"):
            raise RuntimeError(f"frozen BPI sequence source mismatch: {name}")
    expected_hashes = {
        "code": (Path(__file__), freeze.get("code_sha256")),
        "model": (model_path, freeze.get("model_sha256")),
        "scores": (scores_path, report.get("scores_sha256")),
        "candidates": (candidate_path, report.get("candidate_csv_sha256")),
    }
    for name, (path, expected) in expected_hashes.items():
        if not expected or not path.is_file() or sha256_file(path) != expected:
            raise RuntimeError(f"frozen BPI sequence artifact mismatch: {name}")
    freeze_hash = sha256_file(freeze_path)
    if report.get("freeze_sha256") != freeze_hash:
        raise RuntimeError("frozen BPI sequence plan hash mismatch")
    if report.get("thresholds") != freeze.get("thresholds"):
        raise RuntimeError("frozen BPI sequence thresholds differ from report")
    if report.get("model_sha256_after_scoring") != freeze.get("model_sha256"):
        raise RuntimeError("frozen BPI sequence model changed after scoring")
    if not report.get("model_unchanged_after_freeze"):
        raise RuntimeError("frozen BPI sequence model immutability check failed")
    if report.get("total_cases", 0) < 1 or report.get("real_precision") is not None or report.get("real_recall") is not None:
        raise RuntimeError("BPI sequence report has invalid unlabeled-evaluation fields")
    return freeze, report


def run_experiment(root: Path, output: Path | None = None, budget_fraction: float = 0.005,
                   batch_size: int = 20_000):
    """Fit on TRAIN, freeze validation review thresholds, then score all cases."""
    root = Path(root)
    output = Path(output or root / "outputs" / "bpi2019_sequence")
    output.mkdir(parents=True, exist_ok=True)
    artifacts = [output / name for name in ("freeze.json", "models.joblib", "case_scores.parquet",
                                             "review_candidates_top250.csv", "report.json")]
    present = [path for path in artifacts if path.exists()]
    if present:
        freeze_path = output / "freeze.json"
        if freeze_path.is_file():
            _, existing_report = verify_experiment(root, output)
            return existing_report
        raise RuntimeError("incomplete BPI sequence output exists; refusing to fit or overwrite")
    case_path, event_path = _source_paths(root)
    if not case_path.exists() or not event_path.exists():
        raise FileNotFoundError("normalized BPI 2019 cases/events parquet are required")

    cases = pd.read_parquet(case_path)
    events = pd.read_parquet(event_path)
    features, ordered_events = extract(cases, events)
    splits, split_report = split_documents(features)
    sequences = canonical_sequences(ordered_events)
    train = splits["train"]
    validation = splits["validation"]

    sequence_model = TransitionSurprisal().fit(train, sequences)
    cohort_model = CohortResidual().fit(train)
    validation_scores = {
        "sequence_surprisal": sequence_model.score(validation, sequences),
        "cohort_residual": cohort_model.score(validation),
    }
    thresholds = {
        name: _top_fraction_threshold(values, validation.case_id.astype(str), budget_fraction)
        for name, values in validation_scores.items()
    }

    # The model and policy are frozen before test/full-log score generation.
    model_path = output / "models.joblib"
    joblib.dump({"sequence": sequence_model, "cohort": cohort_model,
                 "features": list(COHORT_FEATURES), "batch_size": int(batch_size)}, model_path)
    code_path = Path(__file__)
    freeze = {
        "schema_version": 1,
        "experiment": "bpi2019_unsupervised_sequence_cohort_retrospective",
        "evaluation_kind": "unlabeled_temporal_workload_and_drift_only",
        "dataset": "BPI Challenge 2019; publisher license CC BY 4.0; no verified labels",
        "source": {"cases_sha256": sha256_file(case_path), "events_sha256": sha256_file(event_path)},
        "code_sha256": sha256_file(code_path),
        "model_sha256": sha256_file(model_path),
        "split": split_report,
        "fit_scope": "train split only",
        "calibration_scope": "validation split only; top 0.5% rank budget per detector",
        "budget_fraction": float(budget_fraction),
        "thresholds": thresholds,
        "sequence_protocol": {
            "token": "same-timestamp activity multiset sorted canonically",
            "transitions": "first-order transitions over atomic timestamp groups with START/END",
            "probability": "category-conditioned where train category has >=50 cases; otherwise global; Laplace alpha=0.5",
            "score": "mean negative log transition probability",
        },
        "cohort_protocol": {
            "features": list(COHORT_FEATURES),
            "statistics": "median and 1.4826*MAD, scale floor 0.1",
            "hierarchy": "category+spend area >=100 train cases; category >=1000; else global",
            "score": "mean absolute robust z deviation",
        },
        "test_access": "not used for fitting or threshold selection; only scored after freeze",
    }
    freeze_path = output / "freeze.json"
    freeze_path.write_text(json.dumps(freeze, ensure_ascii=False, indent=2), encoding="utf-8")
    frozen_hash = sha256_file(freeze_path)
    frozen_model_hash = sha256_file(model_path)

    # Score in bounded batches after freeze. Features are retrospective whole-case summaries.
    pieces = []
    for start in range(0, len(features), batch_size):
        batch = features.iloc[start:start + batch_size].copy()
        batch_ids = batch.case_id.astype(str)
        seq_scores = sequence_model.score(batch, sequences)
        cohort_scores = cohort_model.score(batch)
        pieces.append(pd.DataFrame({
            "case_id": batch_ids.to_numpy(),
            "purchase_document": batch.purchase_document.astype(str).to_numpy(),
            "item_category": batch.item_category.astype(str).to_numpy(),
            "sequence_surprisal": seq_scores,
            "cohort_residual": cohort_scores,
            "sequence_candidate": _apply_frozen_threshold(seq_scores, batch_ids, thresholds["sequence_surprisal"]),
            "cohort_candidate": _apply_frozen_threshold(cohort_scores, batch_ids, thresholds["cohort_residual"]),
        }))
    scores_frame = pd.concat(pieces, ignore_index=True)
    score_path = output / "case_scores.parquet"
    scores_frame.to_parquet(score_path, index=False, compression="zstd")
    score_hash = sha256_file(score_path)

    # Provide a compact review queue; no synthetic or inferred outcome labels are included.
    candidate_rows = scores_frame[
        scores_frame.sequence_candidate | scores_frame.cohort_candidate
    ].copy()
    candidate_rows["combined_rank_score"] = candidate_rows[["sequence_surprisal", "cohort_residual"]].rank(
        method="average", pct=True
    ).mean(axis=1)
    candidate_rows = candidate_rows.sort_values(
        ["combined_rank_score", "case_id"], ascending=[False, True], kind="stable"
    ).head(250)
    candidate_path = output / "review_candidates_top250.csv"
    candidate_rows.to_csv(candidate_path, index=False, encoding="utf-8-sig")

    score_splits = scores_frame.merge(features[["case_id", "start", "end"]], on="case_id", validate="one_to_one")
    assigned_rows = pd.concat([v[["case_id"]].assign(split=name) for name, v in splits.items()], ignore_index=True)
    score_splits = score_splits.merge(assigned_rows, on="case_id", how="left", validate="one_to_one")
    score_splits["split"] = score_splits["split"].fillna("purged")
    workload = {}
    for name in ["train", "validation", "test", "purged"]:
        rows = score_splits[score_splits.split.eq(name)]
        workload[name] = {
            "cases": int(len(rows)),
            "sequence_candidates": int(rows.sequence_candidate.sum()),
            "cohort_candidates": int(rows.cohort_candidate.sum()),
            "either_candidates": int((rows.sequence_candidate | rows.cohort_candidate).sum()),
            "sequence_score_median": float(rows.sequence_surprisal.median()) if len(rows) else None,
            "sequence_score_p95": float(rows.sequence_surprisal.quantile(.95)) if len(rows) else None,
            "cohort_score_median": float(rows.cohort_residual.median()) if len(rows) else None,
            "cohort_score_p95": float(rows.cohort_residual.quantile(.95)) if len(rows) else None,
        }
    report = {
        "evaluation_kind": freeze["evaluation_kind"],
        "real_precision": None,
        "real_recall": None,
        "freeze_sha256": frozen_hash,
        "model_sha256_after_scoring": sha256_file(model_path),
        "model_unchanged_after_freeze": frozen_model_hash == sha256_file(model_path),
        "scores_sha256": score_hash,
        "candidate_csv_sha256": sha256_file(candidate_path),
        "total_cases": int(len(scores_frame)),
        "baseline_queue_comparison": None,
        "thresholds": thresholds,
        "workload_by_split": workload,
        "limitations": [
            "BPI 2019 has no verified anomaly/fraud labels; these scores have no real precision or recall.",
            "Validation thresholds enforce a 0.5% validation review budget; test candidate rate may drift.",
            "Controlled mutation metrics from benchmark.json are separate and do not validate these detectors.",
            "Whole purchase-item traces are used retrospectively; this is not online early warning.",
            "Anonymized cumulative net worth is not actual monetary exposure or an invoice amount.",
        ],
    }
    baseline_audit = root / "outputs" / "bpi2019" / "audit.parquet"
    if baseline_audit.is_file():
        baseline = pd.read_parquet(baseline_audit, columns=["case_id", "review_flag"])
        base_ids = set(baseline.loc[baseline.review_flag.astype(bool), "case_id"].astype(str))
        new_ids = set(scores_frame.loc[
            scores_frame.sequence_candidate | scores_frame.cohort_candidate, "case_id"
        ].astype(str))
        report["baseline_queue_comparison"] = {
            "baseline_review_queue_cases": len(base_ids),
            "new_sequence_cohort_union_cases": len(new_ids),
            "overlap_cases": len(base_ids & new_ids),
            "new_candidates_not_in_baseline_queue": len(new_ids - base_ids),
            "baseline_candidates_not_in_new_union": len(base_ids - new_ids),
            "comparison_scope": "ID-set counts only; no outcome labels or precision/recall",
        }
    report_path = output / "report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if sha256_file(freeze_path) != frozen_hash or sha256_file(model_path) != frozen_model_hash:
        raise RuntimeError("frozen model or plan changed during scoring")
    verify_experiment(root, output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    parser.add_argument("--budget-fraction", type=float, default=0.005)
    parser.add_argument("--batch-size", type=int, default=20_000)
    args = parser.parse_args()
    result = run_experiment(args.root, args.output, args.budget_fraction, args.batch_size)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
