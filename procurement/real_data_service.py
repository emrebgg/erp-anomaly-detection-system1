"""Read-only query service for the cached, unlabelled BPI 2019 procurement log."""
from __future__ import annotations

import json
import hashlib
from pathlib import Path

import joblib
import pandas as pd

from .analysis import AFTER, BEFORE, CONSIGNMENT, RULES, TWO, packet_for
from . import ingest


class ReviewCaseNotFound(LookupError):
    """Raised when an evidence request does not name a current review candidate."""


class RealDataReview:
    """Query existing local BPI artifacts without changing review decisions or data."""

    def __init__(self, root: Path | str, code_root: Path | str | None = None):
        self.root = Path(root)
        self.code_root = Path(code_root) if code_root is not None else self.root
        self.data_dir = self.root / "data" / "bpi2019"
        self.normalized_dir = self.data_dir / "normalized"
        self.output_dir = self.root / "outputs" / "bpi2019"
        analysis_manifest_path = self.output_dir / "analysis_manifest.json"
        manifest_stat = self._stat_fingerprint(analysis_manifest_path)
        self.manifest = json.loads((self.normalized_dir / "manifest.json").read_text(encoding="utf-8"))
        self.analysis_manifest = json.loads(analysis_manifest_path.read_text(encoding="utf-8"))
        if self._stat_fingerprint(analysis_manifest_path) != manifest_stat:
            raise ValueError("Frozen analysis manifest changed while the service was starting")
        self.integrity = self._verify_frozen_analysis()
        self._file_fingerprints = self.integrity.pop("_file_fingerprints")
        self._file_fingerprints[str(analysis_manifest_path.resolve())] = manifest_stat
        self.analysis = json.loads((self.output_dir / "summary.json").read_text(encoding="utf-8"))
        if self.analysis.get("analysis_id") != self.analysis_manifest.get("analysis_id"):
            raise ValueError("summary.json analysis_id does not match the frozen analysis manifest")
        self.audit = pd.read_parquet(self.output_dir / "audit.parquet")
        self.audit["case_id"] = self.audit.case_id.astype(str)
        if self.audit.case_id.duplicated().any():
            raise ValueError("Frozen audit table contains duplicate case IDs")
        self._audit_by_case = self.audit.set_index("case_id", drop=False)
        self.models = joblib.load(self.output_dir / "models.joblib")
        self.thresholds = self.models["thresholds"]
        if {key: float(value) for key, value in self.thresholds.items()} != self.analysis_manifest["model_thresholds"]:
            raise ValueError("Model thresholds do not match the frozen analysis manifest")
        if self.analysis_manifest["process_controls"] != RULES:
            raise ValueError("Process control definitions do not match the frozen analysis manifest")
        self.review_sample = pd.read_csv(self.output_dir / "expert_review_sample.csv", keep_default_na=False)
        self._sample_case_ids = set(self.review_sample.case_id.astype(str))
        self._candidate_mask = self.audit.review_flag.astype(bool)
        candidates = self.audit.loc[self._candidate_mask].sort_values(
            ["priority", "case_id"], ascending=[False, True], kind="stable"
        ).reset_index(drop=True)
        search_fields = ["case_id", "purchase_document", "vendor", "spend_area", "item_category", "control_codes"]
        search_columns = [candidates[field].fillna("").astype(str).str.casefold().to_numpy() for field in search_fields]
        candidates["_search_blob"] = ["\0".join(values) for values in zip(*search_columns)]
        self._candidate_rows = candidates
        self._candidate_positions = {
            "all": pd.RangeIndex(len(candidates)).to_numpy(),
            "process": pd.RangeIndex(len(candidates))[candidates.control_flag.to_numpy(dtype=bool)].to_numpy(),
            "statistical": pd.RangeIndex(len(candidates))[candidates.isolation_forest_flag.to_numpy(dtype=bool)].to_numpy(),
        }

    @staticmethod
    def _stat_fingerprint(path: Path) -> dict:
        stat = path.stat()
        return {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns}

    def assert_unchanged(self) -> None:
        """Fail closed if any frozen input changed after constructor-time hashing."""
        for path_text, expected in self._file_fingerprints.items():
            path = Path(path_text)
            try:
                current = self._stat_fingerprint(path)
            except FileNotFoundError as exc:
                raise ValueError(f"Frozen analysis artifact disappeared after startup: {path.name}; restart with a verified analysis") from exc
            if current != expected:
                raise ValueError(f"Frozen analysis artifact changed after startup: {path.name}; restart with a verified analysis")

    @staticmethod
    def _manifest_id(manifest: dict) -> str:
        identity = {key: value for key, value in manifest.items() if key not in {"analysis_id", "summary_sha256"}}
        return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":"),
                                      ensure_ascii=False).encode("utf-8")).hexdigest()

    def _verify_frozen_analysis(self) -> dict:
        """Verify the publisher release and every processed input used by this analysis."""
        frozen = self.analysis_manifest
        if self._manifest_id(frozen) != frozen.get("analysis_id"):
            raise ValueError("Frozen analysis manifest analysis_id is invalid")
        source = self.data_dir / "raw" / "BPI_Challenge_2019.xes"
        if not source.is_file():
            raise FileNotFoundError(f"BPI 2019 source log is missing: {source}")
        metadata_path = self.data_dir / "raw" / "metadata.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        spec = next((item for item in metadata.get("files", []) if item.get("name") == ingest.PUBLISHER_FILE_NAME), None)
        if spec is None or int(spec.get("size", -1)) != ingest.PUBLISHER_FILE_SIZE or spec.get("computed_md5", "").lower() != ingest.PUBLISHER_FILE_MD5:
            raise ValueError("Cached publisher metadata does not match the pinned BPI DOI release")
        actual_size = source.stat().st_size
        fingerprints = {}

        def verify_file(key: str, path: Path, expected: str) -> None:
            before = self._stat_fingerprint(path)
            if ingest.digest(path, "sha256") != expected:
                raise ValueError(f"Frozen analysis artifact hash mismatch: {key}")
            after = self._stat_fingerprint(path)
            if before != after:
                raise ValueError(f"Frozen analysis artifact changed while verifying: {key}")
            fingerprints[str(path.resolve())] = after

        raw_before = self._stat_fingerprint(source)
        raw_digests = ingest.digests(source, "md5", "sha256")
        raw_after = self._stat_fingerprint(source)
        if raw_before != raw_after:
            raise ValueError("Raw BPI source changed while verifying; restart from a stable source file")
        actual_md5, actual_sha256 = raw_digests["md5"], raw_digests["sha256"]
        if actual_size != ingest.PUBLISHER_FILE_SIZE or actual_md5.lower() != ingest.PUBLISHER_FILE_MD5:
            raise ValueError("Local XES does not match the pinned publisher DOI file size/MD5")
        if actual_sha256.lower() != frozen["publisher"]["raw_sha256"]:
            raise ValueError("Local XES SHA256 does not match the frozen analysis manifest")
        if actual_sha256.lower() != self.manifest["sha256"].lower() or actual_md5.lower() != self.manifest["md5"].lower():
            raise ValueError("Local XES checksum does not match the normalized source manifest")
        if frozen["publisher"]["doi"] != ingest.DOI or frozen["publisher"]["file"] != {
                "name": ingest.PUBLISHER_FILE_NAME,
                "size": ingest.PUBLISHER_FILE_SIZE,
                "computed_md5": ingest.PUBLISHER_FILE_MD5,
                "download_url": ingest.PUBLISHER_FILE_DOWNLOAD_URL}:
            raise ValueError("Frozen publisher identity differs from the pinned DOI release")
        expected_files = {
            "raw_metadata_sha256": metadata_path,
            "normalized_manifest_sha256": self.normalized_dir / "manifest.json",
            "events_parquet_sha256": self.normalized_dir / "events.parquet",
            "audit_parquet_sha256": self.output_dir / "audit.parquet",
            "models_joblib_sha256": self.output_dir / "models.joblib",
            "summary_sha256": self.output_dir / "summary.json",
            "expert_review_sample_sha256": self.output_dir / "expert_review_sample.csv",
            "expert_review_protocol_sha256": self.output_dir / "expert_review_protocol.json",
        }
        checksums = dict(frozen["processed_files"])
        checksums["summary_sha256"] = frozen["summary_sha256"]
        checksums["raw_xes_sha256"] = actual_sha256
        for key, path in expected_files.items():
            if not path.is_file():
                raise FileNotFoundError(f"Frozen analysis artifact is missing: {path}")
            verify_file(key, path, checksums[key])
        fingerprints[str(source.resolve())] = raw_after
        for name, expected in frozen["analysis_code_sha256"].items():
            path = self.code_root / name
            if not path.is_file():
                raise ValueError(f"Frozen analysis code is missing: {name}")
            before = self._stat_fingerprint(path)
            if ingest.digest(path, "sha256") != expected:
                raise ValueError(f"Frozen analysis code hash mismatch: {name}")
            after = self._stat_fingerprint(path)
            if before != after:
                raise ValueError(f"Frozen analysis code changed while verifying: {name}")
            fingerprints[str(path.resolve())] = after
        if frozen["publisher"]["file"]["size"] != actual_size:
            raise ValueError("Frozen publisher byte length does not match local source")
        return {"verified": True, "bytes": actual_size, "md5": actual_md5,
                "sha256": actual_sha256, "analysis_id": frozen["analysis_id"],
                "_file_fingerprints": fingerprints}

    @staticmethod
    def _as_card(row: pd.Series) -> dict:
        codes = [code for code in RULES if bool(row[code])]
        statistical = bool(row.isolation_forest_flag)
        types = []
        if codes:
            types.append("process_deviation_candidate")
        if statistical:
            types.append("statistical_outlier_candidate")
        return {
            "case_id": str(row.case_id),
            "purchase_document": str(row.purchase_document),
            "vendor": str(row.vendor),
            "spend_area": str(row.spend_area),
            "process_category": str(row.item_category),
            "finding_types": types,
            "control_codes": codes,
            "control_count": int(row.control_count),
            "statistical_candidate": statistical,
            "priority": float(row.priority),
            "isolation_forest_score": float(row.isolation_forest_score),
            "isolation_forest_percentile": float(row.if_percentile),
            "fraud_confirmed": False,
            "legal_violation_confirmed": False,
            "review_status": "unreviewed_candidate",
        }

    def summary(self) -> dict:
        """Return provenance and real-log candidate counts without inferred truth metrics."""
        self.assert_unchanged()
        return {
            "schema_version": "1.0",
            "analysis_id": self.analysis_manifest["analysis_id"],
            "dataset": {key: self.manifest[key] for key in (
                "dataset", "citation", "doi", "source_page", "license", "sha256",
                "cases", "events", "purchase_documents", "activities", "labels_available"
            )},
            "source_integrity": self.integrity,
            "candidate_count": int(len(self._candidate_rows)),
            "process_deviation_candidate_count": int(self.analysis["control_flagged_cases"]),
            "statistical_outlier_candidate_count": int(self.analysis["statistical_flagged_cases"]),
            "real_precision": None,
            "real_recall": None,
            "confirmed_fraud_count": None,
            "interpretation": "Review candidates only. The publisher log has no case-level expert fraud or anomaly labels.",
        }

    def candidates(self, q: str = "", channel: str = "all", page: int = 1, page_size: int = 25) -> dict:
        """Return a stable, paginated candidate list; channel is all/process/statistical."""
        self.assert_unchanged()
        if channel not in {"all", "process", "statistical"}:
            raise ValueError("channel must be one of: all, process, statistical")
        if page < 1:
            raise ValueError("page must be at least 1")
        if page_size < 1 or page_size > 100:
            raise ValueError("page_size must be between 1 and 100")
        positions = self._candidate_positions[channel]
        search = q.strip().casefold()
        if search:
            if "\0" in search:
                positions = positions[:0]
            else:
                matched = self._candidate_rows._search_blob.str.contains(search, regex=False, na=False).to_numpy()
                positions = positions[matched[positions]]
        total = len(positions)
        start = (page - 1) * page_size
        selected = self._candidate_rows.iloc[positions[start:start + page_size]]
        cards = [self._as_card(row) for _, row in selected.iterrows()]
        return {
            "schema_version": "1.0",
            "analysis_id": self.analysis_manifest["analysis_id"],
            "channel": channel,
            "query": q,
            "page": page,
            "page_size": page_size,
            "total": int(total),
            "pages": (total + page_size - 1) // page_size,
            "candidates": cards,
        }

    @staticmethod
    def _flow_guard(category: str) -> str:
        if category == AFTER:
            return "3-way after-GR flow: invoice receipt before goods receipt is a process-deviation candidate when timestamps are strictly ordered; it is not a fraud finding."
        if category == BEFORE:
            return "3-way before-GR flow: invoice receipt may precede goods receipt. That sequence alone is allowed; inspect clearance only under the flow controls."
        if category == TWO:
            return "2-way flow: a goods receipt is not required, so missing-GR controls do not apply."
        if category == CONSIGNMENT:
            return "Consignment flow: invoices are not expected at purchase-order item level; any invoice signal needs context from the separate consignment process."
        return "Unknown process category: do not infer required steps without checking the source process definition."

    def evidence(self, case_id: str) -> dict:
        """Return one candidate's event-level evidence packet; unflagged cases return 404 upstream."""
        self.assert_unchanged()
        row = self._audit_by_case.loc[str(case_id)] if str(case_id) in self._audit_by_case.index else None
        if row is None or not bool(row.review_flag):
            raise ReviewCaseNotFound(f"No review candidate: {case_id}")
        events = pd.read_parquet(
            self.normalized_dir / "events.parquet", filters=[("case_id", "=", str(case_id))]
        )
        if events.empty:
            raise ValueError(f"Review candidate has no event trace in normalized data: {case_id}")
        events = events.sort_values(["timestamp", "source_order"], kind="stable").copy()
        events["timestamp"] = pd.to_datetime(events.timestamp, utc=True)
        timestamp_counts = events.groupby("timestamp").size()
        event_records = []
        for record in events.to_dict("records"):
            record["timestamp"] = record["timestamp"].isoformat()
            record["source_order"] = int(record["source_order"])
            record["timestamp_tied"] = bool(timestamp_counts.loc[pd.Timestamp(record["timestamp"])] > 1)
            event_records.append(record)
        score_names = ["isolation_forest", "xgboost", "lightgbm"]
        model_scores = {
            name: {
                "score": float(row[f"{name}_score"]),
                "threshold": float(self.thresholds[name]),
                "flag": bool(row[f"{name}_flag"]),
                "in_training_scope": True if name == "isolation_forest" else bool(row.supervised_scope),
            }
            for name in score_names
        }
        packet = packet_for(row, events, model_scores)
        tied = events[events.timestamp.duplicated(keep=False)]
        packet.update({
            "schema_version": "1.0",
            "analysis_id": self.analysis_manifest["analysis_id"],
            "dataset": {
                "name": self.manifest["dataset"],
                "doi": self.manifest["doi"],
                "license": self.manifest["license"],
                "sha256": self.manifest["sha256"],
                "source_integrity_verified": self.integrity["verified"],
            },
            "case_context": {
                "process_category": str(row.item_category),
                "item_type": str(row.item_type),
                "vendor": str(row.vendor),
                "spend_area": str(row.spend_area),
                "control_eligible": bool(row.control_eligible),
                "control_status": str(row.rule_status),
                "finding_types": self._as_card(row)["finding_types"],
            },
            "flow_guard": self._flow_guard(str(row.item_category)),
            "event_trace": event_records,
            "timestamp_tie_groups": [
                {"timestamp": pd.Timestamp(timestamp).isoformat(), "event_ids": [str(event_id) for event_id in group.event_id]}
                for timestamp, group in tied.groupby("timestamp", sort=True)
            ],
            "temporal_order_note": "Events are displayed by timestamp then original source order. Equal timestamps do not establish order within the tie; source_order is for display only.",
            "review_status": "unreviewed_candidate",
            "fraud_confirmed": False,
            "legal_violation_confirmed": False,
            "labels_available": False,
        })
        # packet_for includes event objects for backward compatibility. The API uses event_trace as its explicit ordered field.
        return packet

    def sample_evidence(self, case_id: str) -> dict:
        """Return blinded source evidence only for cases in the frozen random-review sample."""
        self.assert_unchanged()
        case_id = str(case_id)
        if case_id not in self._sample_case_ids:
            raise ReviewCaseNotFound(f"No expert review sample case: {case_id}")
        row = self._audit_by_case.loc[case_id] if case_id in self._audit_by_case.index else None
        if row is None:
            raise ValueError(f"Sample case is missing from the frozen audit data: {case_id}")
        events = pd.read_parquet(
            self.normalized_dir / "events.parquet", filters=[("case_id", "=", case_id)]
        )
        if events.empty:
            raise ValueError(f"Sample case has no event trace in normalized data: {case_id}")
        events = events.sort_values(["timestamp", "source_order"], kind="stable").copy()
        events["timestamp"] = pd.to_datetime(events.timestamp, utc=True)
        timestamp_counts = events.groupby("timestamp").size()
        trace = []
        for record in events.to_dict("records"):
            record["timestamp"] = record["timestamp"].isoformat()
            record["source_order"] = int(record["source_order"])
            record["timestamp_tied"] = bool(timestamp_counts.loc[pd.Timestamp(record["timestamp"])] > 1)
            trace.append(record)
        tied = events[events.timestamp.duplicated(keep=False)]
        return {
            "schema_version": "1.0",
            "analysis_id": self.analysis_manifest["analysis_id"],
            "data_origin": "BPI_Challenge_2019_original",
            "dataset": {
                "name": self.manifest["dataset"],
                "doi": self.manifest["doi"],
                "license": self.manifest["license"],
                "sha256": self.manifest["sha256"],
                "source_integrity_verified": self.integrity["verified"],
            },
            "case_id": case_id,
            "purchase_document": str(row.purchase_document),
            "process_context": {
                "item_category": str(row.item_category),
                "item_type": str(row.item_type),
                "goods_receipt_required": bool(row.goods_receipt_required),
                "gr_based_invoice": bool(row.gr_based_invoice),
                "vendor": str(row.vendor),
                "spend_area": str(row.spend_area),
            },
            "flow_context": self._flow_guard(str(row.item_category)),
            "event_trace": trace,
            "timestamp_tie_groups": [
                {"timestamp": pd.Timestamp(timestamp).isoformat(), "event_ids": [str(event_id) for event_id in group.event_id]}
                for timestamp, group in tied.groupby("timestamp", sort=True)
            ],
            "temporal_order_note": "Events are displayed by timestamp then original source order. Equal timestamps do not establish order within the tie; source_order is for display only.",
            "blinded_review": True,
            "labels_available": False,
            "limitations": [
                "The publisher did not provide expert case-level fraud or anomaly labels.",
                "The review sample's selection group and inclusion probability are withheld from this case evidence view.",
                "Use source documents and the separate sampling protocol before recording an expert judgment.",
                "Cumulative net worth is anonymized event-state data, not actual exposure.",
            ],
        }
