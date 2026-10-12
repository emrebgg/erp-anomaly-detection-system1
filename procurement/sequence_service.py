"""Read-only evidence queries for the frozen BPI sequence/cohort review queue."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from .sequence import sha256_file, verify_experiment


class SequenceCandidateNotFound(LookupError):
    """Raised uniformly for unknown IDs and IDs outside the review queue."""


class SequenceReviewService:
    """Serve paginated candidates and source event evidence from a verified run."""

    MAX_PAGE_SIZE = 100
    MAX_QUERY_LENGTH = 200

    def __init__(self, root: Path | str, output: Path | str | None = None):
        self.root = Path(root).resolve()
        self.output = Path(output) if output is not None else self.root / "outputs" / "bpi2019_sequence_v2"
        if not self.output.is_absolute():
            self.output = (self.root / self.output).resolve()
        self.data_dir = self.root / "data" / "bpi2019" / "normalized"
        self.output = self.output.resolve()
        self.freeze, self._report = verify_experiment(self.root, self.output)
        self.analysis_id = sha256_file(self.output / "freeze.json")

        # The legacy audit is read only to attach the same whole-document temporal
        # split to score rows; the caller separately verifies its publisher bundle.
        analysis_manifest_path = self.root / "outputs" / "bpi2019" / "analysis_manifest.json"
        audit_path = self.root / "outputs" / "bpi2019" / "audit.parquet"
        manifest = json.loads(analysis_manifest_path.read_text(encoding="utf-8"))
        expected_audit_hash = manifest.get("processed_files", {}).get("audit_parquet_sha256")
        if not expected_audit_hash or sha256_file(audit_path) != expected_audit_hash:
            raise RuntimeError("BPI source audit artifact does not match its frozen manifest")
        audit = pd.read_parquet(audit_path, columns=["case_id", "purchase_document", "start", "end"])
        audit["case_id"] = audit.case_id.astype(str)
        if audit.case_id.duplicated().any():
            raise RuntimeError("BPI source audit contains duplicate case IDs")
        bounds = audit.groupby("purchase_document", sort=False).agg(start=("start", "min"), end=("end", "max"))
        a, b, end = (pd.Timestamp("2018-08-01", tz="UTC"), pd.Timestamp("2018-11-01", tz="UTC"),
                     pd.Timestamp("2019-02-01", tz="UTC"))
        bounds["partition"] = "outside_window"
        bounds.loc[bounds.start.ge(pd.Timestamp("2017-01-01", tz="UTC")) & bounds.end.lt(a), "partition"] = "train"
        bounds.loc[bounds.start.ge(a) & bounds.end.lt(b), "partition"] = "validation"
        bounds.loc[bounds.start.ge(b) & bounds.end.lt(end), "partition"] = "test"

        scores = pd.read_parquet(self.output / "case_scores.parquet")
        required = {"case_id", "purchase_document", "item_category", "sequence_surprisal",
                    "cohort_residual", "sequence_candidate", "cohort_candidate"}
        if required - set(scores.columns):
            raise RuntimeError("Frozen sequence score table has an unexpected schema")
        scores["case_id"] = scores.case_id.astype(str)
        if scores.case_id.duplicated().any():
            raise RuntimeError("Frozen sequence scores contain duplicate case IDs")
        scores["partition"] = scores.purchase_document.map(bounds.partition).fillna("outside_window")
        scores["_rank"] = (scores.sequence_surprisal.rank(method="average", pct=True)
                            + scores.cohort_residual.rank(method="average", pct=True)) / 2
        scores["_channels"] = [
            tuple(channel for channel, flag in (("sequence", seq), ("cohort", cohort)) if bool(flag))
            for seq, cohort in zip(scores.sequence_candidate, scores.cohort_candidate)
        ]
        self._scores = scores
        self._by_case = scores.set_index("case_id", drop=False)
        self._candidate_rows = scores.loc[scores.sequence_candidate.astype(bool) | scores.cohort_candidate.astype(bool)]
        self._candidate_rows = self._candidate_rows.sort_values(
            ["_rank", "case_id"], ascending=[False, True], kind="stable"
        ).reset_index(drop=True)
        self._candidate_ids = set(self._candidate_rows.case_id)
        self._source_events = self.data_dir / "events.parquet"
        self._fingerprints = self._capture_fingerprints([
            self.data_dir / "cases.parquet", self._source_events,
            Path(__file__).with_name("sequence.py"),
            self.output / "freeze.json", self.output / "models.joblib",
            self.output / "case_scores.parquet", self.output / "review_candidates_top250.csv",
            self.output / "report.json", analysis_manifest_path, audit_path,
            Path(__file__).with_name("sequence_service.py"),
        ])

    @staticmethod
    def _stat(path: Path):
        stat = path.stat()
        return stat.st_size, stat.st_mtime_ns

    def _capture_fingerprints(self, paths):
        return {str(path.resolve()): self._stat(path) for path in paths}

    def assert_unchanged(self):
        for path_text, expected in self._fingerprints.items():
            path = Path(path_text)
            try:
                current = self._stat(path)
            except FileNotFoundError as exc:
                raise RuntimeError(f"verified BPI sequence artifact disappeared: {path.name}") from exc
            if current != expected:
                raise RuntimeError(f"verified BPI sequence artifact changed after startup: {path.name}")

    def report(self):
        self.assert_unchanged()
        return json.loads(json.dumps(self._report))

    @staticmethod
    def _candidate_item(row):
        return {
            "case_id": str(row.case_id),
            "purchase_document": str(row.purchase_document),
            "sequence_score": float(row.sequence_surprisal),
            "cohort_score": float(row.cohort_residual),
            "channels": list(row["_channels"]),
            "partition": str(row.partition),
        }

    def candidates(self, q: str | None = None, page: int = 1, page_size: int = 25):
        self.assert_unchanged()
        if not isinstance(page, int) or isinstance(page, bool) or page < 1:
            raise ValueError("page must be a positive integer")
        if not isinstance(page_size, int) or isinstance(page_size, bool) or not 1 <= page_size <= self.MAX_PAGE_SIZE:
            raise ValueError(f"page_size must be between 1 and {self.MAX_PAGE_SIZE}")
        if q is not None and (not isinstance(q, str) or len(q) > self.MAX_QUERY_LENGTH):
            raise ValueError(f"query must be a string of at most {self.MAX_QUERY_LENGTH} characters")
        rows = self._candidate_rows
        if q:
            needle = q.casefold()
            mask = (rows.case_id.astype(str).str.casefold().str.contains(needle, regex=False)
                    | rows.purchase_document.astype(str).str.casefold().str.contains(needle, regex=False)
                    | rows.item_category.astype(str).str.casefold().str.contains(needle, regex=False))
            rows = rows.loc[mask]
        total = len(rows)
        start = (page - 1) * page_size
        items = [self._candidate_item(row) for _, row in rows.iloc[start:start + page_size].iterrows()]
        return {"items": items, "total": int(total), "page": page, "page_size": page_size}

    def evidence(self, case_id: str):
        self.assert_unchanged()
        case_id = str(case_id)
        if case_id not in self._candidate_ids:
            raise SequenceCandidateNotFound(case_id)
        row = self._by_case.loc[case_id]
        table = pq.read_table(
            self._source_events,
            columns=["event_id", "case_id", "activity", "timestamp", "resource", "cumulative_net", "source_order"],
            filters=[("case_id", "=", case_id)],
        )
        events = table.to_pandas().sort_values(["timestamp", "source_order"], kind="stable")
        trace = []
        for event in events.to_dict("records"):
            event["timestamp"] = pd.Timestamp(event["timestamp"]).isoformat()
            event["cumulative_net"] = float(event["cumulative_net"])
            event["source_order"] = int(event["source_order"])
            trace.append(event)
        if not trace:
            raise RuntimeError("candidate has no source event trace")
        return {
            "case_id": case_id,
            "purchase_document": str(row.purchase_document),
            "process_category": str(row.item_category),
            "partition": str(row.partition),
            "event_trace": trace,
            "sequence_score": float(row.sequence_surprisal),
            "cohort_score": float(row.cohort_residual),
            "channels": list(row["_channels"]),
            "analysis_id": self.analysis_id,
            "fraud_confirmed": False,
            "legal_violation_confirmed": False,
            "notes": [
                "The case is a model-generated review candidate; BPI 2019 supplies no verified fraud/anomaly outcomes.",
                "Events with identical timestamps are simultaneous for sequence scoring; source_order is displayed for provenance, not treated as a causal order.",
                "The cohort score uses anonymized cumulative net worth and is not a monetary exposure estimate.",
                "event_id is a local trace-and-order identifier, not an invoice or source-document number.",
            ],
            "limitations": [
                "Whole purchase-item traces are scored retrospectively; this is not online early warning.",
                "Scores are anomaly-ranking signals, not probabilities, fraud findings, or legal conclusions.",
            ],
        }
