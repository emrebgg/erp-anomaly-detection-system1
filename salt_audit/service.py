"""Read-only, integrity-checked query service for the frozen SALT audit run."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sqlite3
from copy import deepcopy
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import pyarrow.dataset as ds
import pyarrow.types as pat

from .model import KEYS, NAMES


class SalesDocumentNotFound(LookupError):
    """The requested document is not in the frozen candidate queue."""


_CHANNEL_FLAGS = {
    "isolation_forest": "isolation_forest",
    "cohort": "cohort",
    "relationships": "relationships",
    "data_quality": "data_quality",
}
_DOCUMENT_ID = re.compile(r"^[0-9]{1,32}$")
_MAX_PAGE_SIZE = 100
_MAX_EVIDENCE_ITEMS = 200
_CSV_FIELDS = ("document_id", "created", "customer_id", "item_count", "score", "channels", "partition")


def _json_value(value: Any) -> Any:
    if value is None or value is pd.NA:
        return None
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(value).isoformat()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if pd.isna(value) if not isinstance(value, (str, bytes, bool, dict, list, tuple)) else False:
        return None
    return value


def _row_dict(row: pd.Series | dict) -> dict[str, Any]:
    return {str(key): _json_value(value) for key, value in dict(row).items()}


def _safe_query(query: str) -> str:
    return str(query or "").strip()[:200]


class SalesAuditService:
    """Serve a verified candidate queue and source-backed evidence packets.

    `root` is the project root containing `outputs/salt_audit` and the frozen
    `outputs/salt_audit/v2` run. The full artifact and code hashes are verified
    by :func:`salt_audit.integrity.verify_run` before anything is loaded.
    """

    def __init__(self, root: Path | str, code_root: Path | str | None = None):
        self.root = Path(root).resolve()
        self.code_root = Path(code_root).resolve() if code_root is not None else self.root
        self.source_manifest_path = self.root / "outputs" / "salt_audit" / "source_manifest.json"
        self.output_dir = self.root / "outputs" / "salt_audit" / "v2"

        # Import lazily so the ingest tools remain usable before the analysis is
        # published. Production never skips this publisher-artifact verification.
        from .integrity import verify_run

        manifest_before = self._fingerprint(self.source_manifest_path)
        run, report = verify_run(self.root, self.output_dir)
        manifest_after = self._fingerprint(self.source_manifest_path)
        if manifest_before != manifest_after:
            raise ValueError("SALT source manifest changed while verifying the frozen run")
        if not isinstance(run, dict) or not isinstance(report, dict):
            raise ValueError("Frozen SALT verifier returned an invalid run/report pair")
        if not run.get("analysis_id") or report.get("analysis_id") != run.get("analysis_id"):
            raise ValueError("Frozen SALT report does not match its run analysis_id")
        self.run = run
        self.report = report
        self.analysis_id = str(run["analysis_id"])
        self._file_fingerprints = self._verified_input_paths(run)
        self._file_fingerprints[str(self.source_manifest_path)] = manifest_after

        # Load exactly the files covered by run_manifest.json. The verifier has
        # already checked byte hashes; stat fingerprints below detect changes
        # during the server lifetime without rehashing multi-megabyte files on
        # every API request.
        self.models = joblib.load(self.output_dir / "models.joblib")
        self._orders_path = self.output_dir / "orders.parquet"
        self._scores_path = self.output_dir / "scores.parquet"
        self._db_path = self.output_dir / "candidates.sqlite"
        self._source_tables = self._source_table_paths()
        self._source_files = {
            name: ds.dataset(path, format="parquet") for name, path in self._source_tables.items()
        }
        self._validate_artifact_fingerprints()
        self._sample_path = self.output_dir / "expert_review_sample.csv"
        self._review_sample_frame = pd.read_csv(
            self._sample_path, usecols=["document_id", "partition"], dtype={"document_id": "string", "partition": "string"},
            keep_default_na=False,
        )
        if self._review_sample_frame["document_id"].duplicated().any():
            raise ValueError("Frozen blinded SALT expert sample contains duplicate document IDs")
        self._sample_ids = set(self._review_sample_frame["document_id"].astype(str))
        if any(not _DOCUMENT_ID.fullmatch(document_id) for document_id in self._sample_ids):
            raise ValueError("Frozen blinded SALT expert sample contains an invalid document ID")
        self.assert_unchanged()

    @staticmethod
    def _fingerprint(path: Path) -> tuple[int, int]:
        stat = path.stat()
        return stat.st_size, stat.st_mtime_ns

    def _verified_input_paths(self, run: dict) -> dict[str, tuple[int, int]]:
        paths: dict[str, tuple[int, int]] = {}
        for name in run.get("files", {}):
            path = self.output_dir / Path(name)
            self._assert_inside(path, self.output_dir)
            paths[str(path.resolve())] = self._fingerprint(path)
        for name in run.get("code_sha256", {}):
            path = self.code_root / Path(name)
            self._assert_inside(path, self.code_root)
            paths[str(path.resolve())] = self._fingerprint(path)
        return paths

    @staticmethod
    def _assert_inside(path: Path, base: Path) -> None:
        try:
            path.resolve().relative_to(base.resolve())
        except ValueError as exc:
            raise ValueError(f"Frozen manifest path escapes its trusted directory: {path}") from exc

    def _source_table_paths(self) -> dict[str, Path]:
        manifest = json.loads(self.source_manifest_path.read_text(encoding="utf-8"))
        if manifest.get("analysis_id") != self.run.get("source_analysis_id", manifest.get("analysis_id")):
            raise ValueError("SALT source manifest identity differs from the frozen run")
        tables = manifest.get("tables")
        required = {"salesdocument.parquet", "salesdocumentitem.parquet", "customer.parquet", "address.parquet"}
        if not isinstance(tables, dict) or not required.issubset(tables):
            raise ValueError("SALT source manifest is missing one or more required tables")
        paths: dict[str, Path] = {}
        for name in required:
            relative = Path(str(tables[name].get("path", "")))
            path = (self.root / relative).resolve()
            self._assert_inside(path, self.root)
            paths[name] = path
        return paths

    def _validate_artifact_fingerprints(self) -> None:
        # Include the four original tables and manifest in the live-integrity
        # guard; no generated denormalized table substitutes for source rows.
        for path in self._source_tables.values():
            self._file_fingerprints[str(path.resolve())] = self._fingerprint(path)
        for path in (self.source_manifest_path, self.output_dir / "run_manifest.json"):
            self._file_fingerprints[str(path.resolve())] = self._fingerprint(path)
        # Include every declared output and code input even if verifier used a
        # path spelling different from the canonical one.
        for path_text in list(self._file_fingerprints):
            self._file_fingerprints[str(Path(path_text).resolve())] = self._fingerprint(Path(path_text))

    def assert_unchanged(self) -> None:
        """Fail closed if any verified input changes after startup."""
        for path_text, expected in self._file_fingerprints.items():
            path = Path(path_text)
            try:
                current = self._fingerprint(path)
            except FileNotFoundError as exc:
                raise ValueError(f"Verified SALT artifact disappeared: {path.name}; restart the service") from exc
            if current != expected:
                raise ValueError(f"Verified SALT artifact changed: {path.name}; restart the service")

    def meta(self) -> dict[str, Any]:
        self.assert_unchanged()
        return deepcopy(self.report)

    def _connect(self) -> sqlite3.Connection:
        self.assert_unchanged()
        uri = self._db_path.resolve().as_uri() + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        return connection

    @staticmethod
    def _where(channel: str, query: str) -> tuple[str, list[Any]]:
        if channel != "all" and channel not in _CHANNEL_FLAGS:
            raise ValueError("Unknown SALT candidate channel")
        clauses, values = [], []
        if channel != "all":
            clauses.append(f"{_CHANNEL_FLAGS[channel]} = 1")
        query = _safe_query(query)
        if query:
            escaped = query.casefold().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            clauses.append("(lower(document_id) LIKE ? ESCAPE '\\' OR lower(customer_id) LIKE ? ESCAPE '\\')")
            values.extend([f"%{escaped}%", f"%{escaped}%"])
        return (" WHERE " + " AND ".join(clauses) if clauses else ""), values

    def candidates(self, channel: str = "all", q: str = "", page: int = 1, page_size: int = 25) -> dict[str, Any]:
        if isinstance(page, bool) or int(page) < 1:
            raise ValueError("page must be a positive integer")
        if isinstance(page_size, bool) or not 1 <= int(page_size) <= _MAX_PAGE_SIZE:
            raise ValueError(f"page_size must be between 1 and {_MAX_PAGE_SIZE}")
        where, values = self._where(channel, q)
        with self._connect() as connection:
            total = int(connection.execute(f"SELECT COUNT(*) FROM candidates{where}", values).fetchone()[0])
            rows = connection.execute(
                f"SELECT document_id, created, customer_id, item_count, score, channels, partition "
                f"FROM candidates{where} ORDER BY score DESC, document_id ASC LIMIT ? OFFSET ?",
                [*values, int(page_size), (int(page) - 1) * int(page_size)],
            ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            item["document_id"] = str(item["document_id"])
            item["customer_id"] = str(item["customer_id"])
            item["item_count"] = int(item["item_count"])
            item["score"] = float(item["score"])
            item["channels"] = json.loads(item["channels"])
            items.append(item)
        self.assert_unchanged()
        return {"items": items, "total": total, "page": int(page), "page_size": int(page_size)}

    @staticmethod
    def _filtered_frame(path: Path, document_id: str) -> pd.DataFrame:
        dataset = ds.dataset(path, format="parquet")
        field_type = dataset.schema.field("document_id").type
        value = int(document_id) if pat.is_integer(field_type) else document_id
        table = dataset.to_table(filter=ds.field("document_id") == value)
        return table.to_pandas()

    def _source_rows(self, table: str, field: str, value: Any) -> list[dict[str, Any]]:
        dataset = self._source_files[table]
        arrow_value = int(value) if field in {"SALESDOCUMENT", "CUSTOMER", "ADDRESSID"} else value
        table_data = dataset.to_table(filter=ds.field(field) == arrow_value)
        return [_row_dict(row) for row in table_data.to_pylist()]

    def _source_item_preview(self, document_id: int) -> tuple[int, list[dict[str, Any]]]:
        dataset = self._source_files["salesdocumentitem.parquet"]
        scanner = dataset.scanner(filter=ds.field("SALESDOCUMENT") == document_id)
        total = int(scanner.count_rows())
        preview = scanner.head(_MAX_EVIDENCE_ITEMS)
        rows = [_row_dict(row) for row in preview.to_pylist()]
        rows.sort(key=lambda item: (str(item.get("SALESDOCUMENTITEM", "")), str(item.get("ID", ""))))
        return total, rows

    def _source_order_sold_to_values(self, document_id: int) -> set[int]:
        """Resolve party uniqueness across every line without loading line rows."""
        dataset = self._source_files["salesdocumentitem.parquet"]
        scanner = dataset.scanner(
            columns=["SOLDTOPARTY"],
            filter=ds.field("SALESDOCUMENT") == document_id,
        )
        parties: set[int] = set()
        for batch in scanner.to_batches():
            parties.update(int(value) for value in batch.column("SOLDTOPARTY").unique().to_pylist() if value is not None)
            if len(parties) > 1:
                break
        return parties

    def _source_evidence(self, document_id: str) -> dict[str, Any]:
        """Resolve only original source rows; safe for queue and blinded samples."""
        if not _DOCUMENT_ID.fullmatch(document_id):
            raise SalesDocumentNotFound("Unknown SALT order")
        numeric_id = int(document_id)
        headers = self._source_rows("salesdocument.parquet", "SALESDOCUMENT", numeric_id)
        if len(headers) != 1:
            raise SalesDocumentNotFound(document_id)
        item_total, raw_items = self._source_item_preview(numeric_id)
        sold_to = self._source_order_sold_to_values(numeric_id)
        customer = address = None
        if len(sold_to) == 1:
            raw_customer = self._source_rows("customer.parquet", "CUSTOMER", next(iter(sold_to)))
            if len(raw_customer) == 1:
                customer = raw_customer[0]
                address_id = customer.get("ADDRESSID")
                if address_id is not None and int(address_id) >= 0:
                    addresses = self._source_rows("address.parquet", "ADDRESSID", int(address_id))
                    if len(addresses) == 1:
                        address = addresses[0]
        self.assert_unchanged()
        return {"header": headers[0], "items": raw_items, "item_total": item_total,
                "item_limit": _MAX_EVIDENCE_ITEMS, "customer": customer, "address": address}

    def review_sample(self) -> dict[str, Any]:
        """List blinded source-evidence IDs without exposing queue status or strata."""
        self.assert_unchanged()
        items = [
            {"document_id": str(row.document_id), "partition": str(row.partition)}
            for row in self._review_sample_frame.itertuples(index=False)
        ]
        return {"analysis_id": self.analysis_id, "total": len(items), "items": items}

    def sample_evidence(self, document_id: str) -> dict[str, Any]:
        """Return source-only evidence for a frozen blinded-review sample member."""
        document_id = str(document_id)
        self.assert_unchanged()
        if not _DOCUMENT_ID.fullmatch(document_id) or document_id not in self._sample_ids:
            raise SalesDocumentNotFound("Unknown blinded SALT sample order")
        source = self._source_evidence(document_id)
        return {"analysis_id": self.analysis_id, "document_id": document_id,
                **source, "blinded_review": True,
                "limitations": [
                    "This is source-record evidence for an independent blinded review.",
                    "The package intentionally excludes model scores, queue status, and review stratum.",
                    "No fraud or legal-violation labels are provided by this dataset.",
                ]}

    def evidence(self, document_id: str) -> dict[str, Any]:
        document_id = str(document_id)
        if not _DOCUMENT_ID.fullmatch(document_id):
            raise SalesDocumentNotFound("Unknown SALT review candidate")
        with self._connect() as connection:
            candidate_row = connection.execute("SELECT * FROM candidates WHERE document_id = ?", (document_id,)).fetchone()
        if candidate_row is None:
            raise SalesDocumentNotFound(document_id)

        # Queue evidence is source-backed and uses the same bounded resolver as
        # the blinded sample endpoint.
        source = self._source_evidence(document_id)
        header, raw_items = source["header"], source["items"]
        item_total, customer, address = source["item_total"], source["customer"], source["address"]

        aggregate = self._filtered_frame(self._orders_path, document_id)
        scores = self._filtered_frame(self._scores_path, document_id)
        if len(aggregate) != 1 or len(scores) != 1:
            raise ValueError("Frozen candidate is missing a unique aggregate or score row")
        aggregate_row = aggregate.iloc[0]
        score_row = scores.iloc[0]
        profile = self.models["profiles"]
        thresholds = self.report["detectors"]
        threshold_by_key = {
            str(item["key"]): (None if item.get("threshold") is None else float(item["threshold"]))
            for item in thresholds
        }

        # Build the cohort explanation with writable arrays. The profile's
        # transform path has its own row-level score; details must handle an
        # unseen cohort without mutating pandas-backed read-only views.
        from .model import COHORT, NUMERIC, MIN_SUPPORT, categories
        cohort_key = pd.MultiIndex.from_frame(categories(aggregate, COHORT))
        cohort_support = profile.cohort_count.reindex(cohort_key).fillna(0).to_numpy(dtype=np.int64)
        cohort_center = profile.cohort_center.reindex(cohort_key).to_numpy(dtype=np.float64, copy=True)
        cohort_scale = profile.cohort_scale.reindex(cohort_key).to_numpy(dtype=np.float64, copy=True)
        unsupported = cohort_support < MIN_SUPPORT
        cohort_center[unsupported] = profile.center
        cohort_scale[unsupported] = profile.scale
        cohort = {"support": cohort_support,
                  "center": cohort_center,
                  "scale": cohort_scale,
                  "standardized_distance": np.abs(aggregate[NUMERIC].to_numpy(dtype=np.float64) - cohort_center) / cohort_scale}
        relationship_details = profile.relationship_details(aggregate)
        components = []
        for key in KEYS:
            score = float(score_row[key])
            threshold = threshold_by_key[key]
            flagged = bool(score_row.get(f"{key}_flag", score > threshold))
            if key == "cohort":
                distances = cohort["standardized_distance"][0]
                details = {
                    "train_support": int(cohort["support"][0]),
                    "features": [
                        {"feature": feature, "value": float(aggregate_row[feature]),
                         "train_center": float(cohort["center"][0, i]),
                         "train_scale": float(cohort["scale"][0, i]),
                         "standardized_distance": float(distances[i])}
                        for i, feature in enumerate(NUMERIC)
                    ],
                }
            elif key == "relationships":
                details = {"comparisons": []}
                for item in relationship_details:
                    details["comparisons"].append({
                        "context": item["context"], "target": item["target"],
                        "context_value": _json_value(item["context_value"][0]),
                        "target_value": _json_value(item["target_value"][0]),
                        "context_train_support": int(item["context_train_support"][0]),
                        "joint_train_support": int(item["joint_train_support"][0]),
                        "global_backoff": bool(item["global_backoff"][0]),
                        "surprisal": float(item["surprisal"][0]),
                    })
            elif key == "isolation_forest":
                details = {"model": "Isolation Forest", "features": []}
                predictor, cohort_score, relationship_score = profile.transform(aggregate)
                details["features"] = [
                    {"feature": feature, "value": float(aggregate_row[feature]),
                     "model_input": float(predictor[0, i])}
                    for i, feature in enumerate(NUMERIC)
                ] + [
                    {"feature": "cohort_score", "model_input": float(cohort_score[0])},
                    {"feature": "relationship_score", "model_input": float(relationship_score[0])},
                ]
            else:  # pragma: no cover - KEYS is frozen to these three detectors
                details = {}
            components.append({"detector": key, "score": score, "threshold": threshold,
                               "flagged": flagged, "details": details})

        quality = bool(candidate_row["data_quality"])
        # This channel is a deterministic source-integrity condition, not a
        # calibrated detector. The report correctly keeps its threshold null;
        # expose the condition explicitly rather than coercing null to float.
        components.append({"detector": "data_quality", "score": float(quality),
                           "threshold": None, "flagged": quality,
                           "details": {field: bool(aggregate_row[field]) for field in
                                       ("unresolved_customer_ref", "unresolved_address_ref", "no_items_in_release")
                                       if field in aggregate_row}})
        findings = []
        for component in components:
            if component["flagged"]:
                key = component["detector"]
                findings.append({"code": key, "title": NAMES.get(key, key),
                                 "meaning": "Bu bileşenin sabit doğrulama eşiğini aşan bir inceleme sinyali."})
        self.assert_unchanged()
        return {
            "analysis_id": self.analysis_id,
            "document_id": document_id,
            "header": header,
            "items": raw_items,
            "item_total": item_total,
            "item_limit": _MAX_EVIDENCE_ITEMS,
            "customer": customer,
            "address": address,
            "components": components,
            "findings": findings,
            "limitations": list(self.report.get("limitations", [])),
            "fraud_confirmed": False,
            "legal_violation_confirmed": False,
        }

    def export_csv(self, channel: str = "all", q: str = "") -> str:
        """Export the current filtered candidate set in a stable, bounded query loop."""
        where, values = self._where(channel, q)
        self.assert_unchanged()
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=_CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        with self._connect() as connection:
            cursor = connection.execute(
                f"SELECT document_id, created, customer_id, item_count, score, channels, partition "
                f"FROM candidates{where} ORDER BY score DESC, document_id ASC", values
            )
            while rows := cursor.fetchmany(500):
                for row in rows:
                    record = dict(row)
                    record["channels"] = ",".join(json.loads(record["channels"]))
                    writer.writerow(record)
        self.assert_unchanged()
        return output.getvalue()
