"""Serving adapters for separate, verified typed-recognition experiments.

These experiments are additive to the existing unlabeled candidate queues. The
adapter reads one source entity on demand and never changes queue membership or
review state.
"""
from __future__ import annotations

import importlib
import json
import threading
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import pyarrow.dataset as ds
import pyarrow.types as pat


class RecognitionEntityNotFound(LookupError):
    """A source order/case does not exist in the verified publisher snapshot."""


class RecognitionUnavailable(RuntimeError):
    """The separate recognition benchmark is missing or failed verification."""


_DOMAIN_CONFIG = {
    "sales": {
        "module": "salt_audit.recognition",
        "benchmark": "salt_audit.recognition_benchmark",
        "output": "salt_recognition_v1",
    },
    "procurement": {
        "module": "procurement.recognition_v3",
        "benchmark": "procurement.recognition_benchmark_v3",
        "output": "bpi_recognition_v3",
    },
}


def _json_value(value: Any) -> Any:
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if value is pd.NA or value is pd.NaT:
        return None
    return value


def _record(row: dict[str, Any]) -> dict[str, Any]:
    return {str(key): _json_value(value) for key, value in row.items()}


class TypedRecognition:
    """One domain's report, controlled examples, and on-demand source evaluator."""

    def __init__(self, root: Path | str, domain: str, source_provider: Callable[[], Any]):
        if domain not in _DOMAIN_CONFIG:
            raise ValueError(f"Unknown recognition domain: {domain}")
        self.root = Path(root).resolve()
        self.domain = domain
        self.source_provider = source_provider
        config = _DOMAIN_CONFIG[domain]
        self.output = self.root / "outputs" / config["output"]
        try:
            self.evaluator_module = importlib.import_module(config["module"])
            benchmark_module = importlib.import_module(config["benchmark"])
            self._evaluate = (self.evaluator_module.evaluate_order if domain == "sales"
                              else self.evaluator_module.evaluate_case)
            self.report = benchmark_module.verify_benchmark(self.root, self.output)
        except (ImportError, FileNotFoundError, OSError, ValueError, KeyError, RuntimeError) as exc:
            raise RecognitionUnavailable(f"Verified {domain} recognition experiment is unavailable: {exc}") from exc
        if not isinstance(self.report, dict):
            raise RecognitionUnavailable("Recognition verifier must return the frozen report dictionary")
        if (self.report.get("evaluation_kind") != "controlled_record_interventions"
                or self.report.get("real_precision") is not None
                or self.report.get("real_recall") is not None
                or not self.report.get("analysis_id")):
            raise RecognitionUnavailable("Recognition report has inconsistent controlled/unlabeled scope")
        self.analysis_id = str(self.report["analysis_id"])
        self._source_findings_frame = None
        self._source_findings_lock = threading.Lock()
        examples_path = self.output / "examples.json"
        try:
            examples_payload = json.loads(examples_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RecognitionUnavailable(f"Recognition controlled examples are unavailable: {exc}") from exc
        if isinstance(examples_payload, dict):
            examples = examples_payload.get("examples")
        else:
            examples = examples_payload
        if not isinstance(examples, list):
            raise RecognitionUnavailable("Recognition examples have an unexpected schema")
        self._examples = examples
        self._examples_by_id: dict[str, dict[str, Any]] = {}
        for item in examples:
            if not isinstance(item, dict) or not item.get("example_id"):
                raise RecognitionUnavailable("Recognition example is missing its stable ID")
            example_id = str(item["example_id"])
            if example_id in self._examples_by_id:
                raise RecognitionUnavailable("Recognition examples contain duplicate IDs")
            if item.get("domain") != domain:
                raise RecognitionUnavailable("Recognition example domain differs from its benchmark")
            self._examples_by_id[example_id] = item

        # The benchmark verifier performs content hashing at construction. Keep
        # stat guards on all experiment files and implementation code during the
        # server lifetime; source guards are provided by the source service.
        tracked = list(self.output.rglob("*"))
        tracked.extend([Path(self.evaluator_module.__file__), Path(benchmark_module.__file__)])
        freeze = json.loads((self.output / "freeze.json").read_text(encoding="utf-8"))
        for section in ("code_sha256", "source_sha256"):
            entries = freeze.get(section)
            if not isinstance(entries, dict) or not entries:
                raise RecognitionUnavailable(f"Recognition freeze lacks {section}")
            for relative_path in entries:
                path = (self.root / relative_path).resolve()
                try:
                    path.relative_to(self.root)
                except ValueError as exc:
                    raise RecognitionUnavailable("Recognition freeze path escapes the project root") from exc
                tracked.append(path)
        self._fingerprints = {str(path.resolve()): self._stat(path) for path in tracked if path.is_file()}
        self.assert_unchanged()

    @staticmethod
    def _stat(path: Path) -> tuple[int, int]:
        info = path.stat()
        return info.st_size, info.st_mtime_ns

    def assert_unchanged(self) -> Any:
        source = self.source_provider()
        source.assert_unchanged()
        for path_text, expected in self._fingerprints.items():
            path = Path(path_text)
            try:
                actual = self._stat(path)
            except FileNotFoundError as exc:
                raise RecognitionUnavailable(f"Verified recognition artifact disappeared: {path.name}") from exc
            if actual != expected:
                raise RecognitionUnavailable(f"Verified recognition artifact changed: {path.name}")
        return source

    def report_payload(self) -> dict[str, Any]:
        self.assert_unchanged()
        return deepcopy(self.report)

    def examples(self) -> dict[str, Any]:
        self.assert_unchanged()
        items = [{key: str(example.get(key, "")) for key in ("example_id", "domain", "scenario", "label_kind")}
                 for example in self._examples]
        return {"analysis_id": self.analysis_id, "total": len(items), "items": items}

    def example(self, example_id: str) -> dict[str, Any]:
        self.assert_unchanged()
        item = self._examples_by_id.get(str(example_id))
        if item is None:
            raise RecognitionEntityNotFound(str(example_id))
        return {"analysis_id": self.analysis_id, **deepcopy(item)}

    @staticmethod
    def _validate_findings(findings: Any) -> list[dict[str, Any]]:
        if not isinstance(findings, list):
            raise RecognitionUnavailable("Recognition evaluator returned findings with an unexpected schema")
        required = {"code", "title", "severity", "evidence_status", "explanation",
                    "source_event_ids", "observed", "expected", "limitations"}
        normalized = []
        for finding in findings:
            if not isinstance(finding, dict) or required - set(finding):
                raise RecognitionUnavailable("A typed finding is missing required evidence fields")
            if finding["evidence_status"] not in {"observed_deviation", "review_signal"}:
                raise RecognitionUnavailable("Finding has an unsupported evidence-status category")
            normalized.append(_record(finding))
        return normalized

    def source_findings(self, q: str = "", page: int = 1, page_size: int = 25,
                        status: str = "observed_deviation") -> dict[str, Any]:
        """Search the frozen full BPI typed-finding queue separately from rankings."""
        self.assert_unchanged()
        if self.domain != "procurement":
            raise RecognitionUnavailable("Source-finding queue is available for procurement only")
        if page < 1 or page_size < 1 or page_size > 100:
            raise ValueError("Invalid source-finding page request")
        if status not in {"all", "observed_deviation", "review_signal"}:
            raise ValueError("Invalid source-finding status")
        path = self.output / "source_findings.parquet"
        if not path.is_file():
            raise RecognitionUnavailable("Verified source-finding queue is not part of this benchmark")
        with self._source_findings_lock:
            if self._source_findings_frame is None:
                self._source_findings_frame = pd.read_parquet(
                    path, columns=["case_id", "purchase_document", "item_category", "codes", "status",
                                   "event_count", "findings_json"])
        frame = self._source_findings_frame
        if status != "all":
            frame = frame.loc[frame.status.eq(status)]
        query = str(q or "").strip()[:200]
        if query:
            mask = pd.Series(False, index=frame.index)
            for column in ("case_id", "purchase_document", "item_category", "codes"):
                mask |= frame[column].astype("string").str.contains(query, case=False, regex=False, na=False)
            frame = frame.loc[mask]
        frame = frame.sort_values(["purchase_document", "case_id"], kind="stable")
        total = len(frame)
        start = (page - 1) * page_size
        items = []
        for row in frame.iloc[start:start + page_size].to_dict("records"):
            try:
                findings = json.loads(row["findings_json"])
            except (TypeError, json.JSONDecodeError) as exc:
                raise RecognitionUnavailable("Source-finding queue has invalid frozen evidence JSON") from exc
            items.append({"case_id": str(row["case_id"]), "purchase_document": str(row["purchase_document"]),
                          "item_category": str(row["item_category"]),
                          "codes": [code for code in str(row["codes"]).split(";") if code],
                          "status": str(row["status"]), "event_count": int(row["event_count"]),
                          "findings": self._validate_findings(findings)})
        self.assert_unchanged()
        return {"analysis_id": self.analysis_id, "items": items, "total": total,
                "page": page, "page_size": page_size, "query": query, "status": status}

    def evaluate_sales_order(self, document_id: str) -> dict[str, Any]:
        source = self.assert_unchanged()
        document_id = str(document_id)
        if not document_id.isdigit() or len(document_id) > 32:
            raise RecognitionEntityNotFound(document_id)
        numeric_id = int(document_id)
        header_dataset = source._source_files["salesdocument.parquet"]
        header_key_type = header_dataset.schema.field("SALESDOCUMENT").type
        if pat.is_integer(header_key_type):
            max_key = (1 << (header_key_type.bit_width - (1 if pat.is_signed_integer(header_key_type) else 0))) - 1
            if numeric_id > max_key:
                raise RecognitionEntityNotFound(document_id)
        try:
            headers = source._source_rows("salesdocument.parquet", "SALESDOCUMENT", numeric_id)
            if len(headers) != 1:
                raise RecognitionEntityNotFound(document_id)
            item_dataset = source._source_files["salesdocumentitem.parquet"]
            table = item_dataset.to_table(filter=ds.field("SALESDOCUMENT") == numeric_id)
            items = [_record(row) for row in table.to_pylist()]
            items.sort(key=lambda item: (str(item.get("SALESDOCUMENTITEM", "")), str(item.get("ID", ""))))

            party_fields = ("SOLDTOPARTY", "SHIPTOPARTY", "BILLTOPARTY", "PAYERPARTY")
            customer_ids = {int(row[field]) for row in items for field in party_fields
                            if row.get(field) is not None and int(row[field]) >= 0}
            customer_dataset = source._source_files["customer.parquet"]
            customers = []
            if customer_ids:
                customer_table = customer_dataset.to_table(filter=ds.field("CUSTOMER").isin(sorted(customer_ids)))
                customers = [_record(row) for row in customer_table.to_pylist()]
            address_ids = {int(row["ADDRESSID"]) for row in customers
                           if row.get("ADDRESSID") is not None and int(row["ADDRESSID"]) >= 0}
            addresses = []
            if address_ids:
                address_dataset = source._source_files["address.parquet"]
                address_table = address_dataset.to_table(filter=ds.field("ADDRESSID").isin(sorted(address_ids)))
                addresses = [_record(row) for row in address_table.to_pylist()]
            source.assert_unchanged()
            findings = self._validate_findings(self._evaluate(
                _record(headers[0]), items, customers, addresses, master_data_complete=True))
            source.assert_unchanged()
        except RecognitionEntityNotFound:
            raise
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            raise RecognitionUnavailable(f"Could not evaluate verified SALT source order: {exc}") from exc
        address_by_id = {str(row.get("ADDRESSID")): row for row in addresses}
        customer_by_id = {str(row.get("CUSTOMER")): row for row in customers}
        item_preview = items[:200]
        customer_preview = [customer_by_id[key] for key in sorted(customer_by_id)[:200]]
        address_preview = [address_by_id[key] for key in sorted(address_by_id)[:200]]
        source_analysis_id = getattr(source, "analysis_id", None)
        if source_analysis_id is None:
            source_analysis_id = getattr(getattr(source, "analysis_manifest", {}), "get", lambda *_: None)("analysis_id")
        return {"analysis_id": self.analysis_id, "source_analysis_id": source_analysis_id,
                "document_id": document_id, "findings": findings,
                "header": _record(headers[0]), "item_total": len(items), "items": item_preview,
                "items_truncated": len(items) > len(item_preview),
                "customer_total": len(customers), "customers": customer_preview,
                "customers_truncated": len(customers) > len(customer_preview),
                "address_total": len(addresses), "addresses": address_preview,
                "addresses_truncated": len(addresses) > len(address_preview),
                "master_context_complete": True,
                "checks_scope": "source_record_integrity", "verified_all_items": True,
                "no_findings_does_not_prove_normality": True,
                "limitations": list(self.report.get("limitations", [])) + [
                    "No typed finding is not proof that the order is normal or free of business error.",
                    "This recognition experiment does not provide confirmed fraud or legal-violation labels.",
                ]}

    def evaluate_procurement_case(self, case_id: str) -> dict[str, Any]:
        source = self.assert_unchanged()
        case_id = str(case_id)
        if not case_id or len(case_id) > 200 or "\x00" in case_id:
            raise RecognitionEntityNotFound(case_id)
        try:
            # Recognition evaluates the verified normalized publisher snapshot.
            # Use the source service's normalized directory so this endpoint does
            # not require the separately trained sequence-ranking bundle.
            source_dir = getattr(source, "normalized_dir", None) or getattr(source, "data_dir")
            cases_path = source_dir / "cases.parquet"
            events_path = source_dir / "events.parquet"
            case_dataset = ds.dataset(cases_path, format="parquet")
            case_type = case_dataset.schema.field("case_id").type
            if pat.is_string(case_type) or pat.is_large_string(case_type):
                key: Any = case_id
            else:
                try:
                    key = int(case_id)
                except ValueError:
                    raise RecognitionEntityNotFound(case_id) from None
            case_table = case_dataset.to_table(filter=ds.field("case_id") == key)
            if case_table.num_rows != 1:
                raise RecognitionEntityNotFound(case_id)
            event_table = ds.dataset(events_path, format="parquet").to_table(
                filter=ds.field("case_id") == key)
            if event_table.num_rows == 0:
                raise RecognitionEntityNotFound(case_id)
            case = _record(case_table.to_pylist()[0])
            events = [_record(row) for row in event_table.to_pylist()]
            events.sort(key=lambda event: (str(event.get("timestamp", "")), int(event.get("source_order", 0))))
            source.assert_unchanged()
            # Reading every released event does not establish completeness of
            # external ERP history; absence rules must remain review-only.
            findings = self._validate_findings(self._evaluate({**case, "trace_complete": False}, events))
            source.assert_unchanged()
        except RecognitionEntityNotFound:
            raise
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            raise RecognitionUnavailable(f"Could not evaluate verified BPI source case: {exc}") from exc
        source_analysis_id = getattr(source, "analysis_id", None)
        if source_analysis_id is None:
            source_analysis_id = getattr(getattr(source, "analysis_manifest", {}), "get", lambda *_: None)("analysis_id")
        return {"analysis_id": self.analysis_id, "source_analysis_id": source_analysis_id,
                "case_id": case_id, "findings": findings,
                "evaluation_context": {"trace_complete": False, "external_erp_history_completeness": "unknown"},
                "case": case, "source_event_count": len(events), "events": events[:2000],
                "events_truncated": len(events) > 2000,
                "checks_scope": "recorded_process_sequence",
                "no_findings_does_not_prove_normality": True,
                "limitations": list(self.report.get("limitations", [])) + [
                    "No typed finding is not proof that the case is normal or free of business error.",
                    "This recognition experiment does not provide confirmed fraud or legal-violation labels.",
                ]}
