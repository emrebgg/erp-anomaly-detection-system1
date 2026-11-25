"""Read-only, verified serving of local process scores and full source traces."""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
import shutil
from tempfile import TemporaryDirectory
from typing import Callable

import joblib
import numpy as np
import pandas as pd
import pyarrow.dataset as ds

from anomaly_recognition.integrity import inside, sha256

from .broad_pipeline import score_packet, verify_run


def json_safe(value):
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_safe(item) for item in value]
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if np.isfinite(value) else None
    return value


class BroadCaseNotFound(LookupError):
    pass


def verify_workspace_run(root: Path, output: Path) -> dict:
    """Verify a frozen run with the repository's outputs folder on another volume."""
    root = root.resolve()
    outputs = (root / "outputs").resolve()
    if outputs.is_relative_to(root):
        return verify_run(root, output)

    output = output.resolve()
    if not output.is_relative_to(outputs):
        raise ValueError("Recognition run is outside the configured outputs directory")
    manifest_path = inside(output, "manifest.json")
    if inside(output, "manifest.sha256").read_text(encoding="utf-8").strip() != sha256(manifest_path):
        raise ValueError("Recognition manifest hash differs")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    freeze_path = inside(output, "freeze.json")
    if manifest.get("freeze_sha256") != sha256(freeze_path):
        raise ValueError("Recognition freeze differs")
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))

    # Reuse the frozen verifier against regular copies of its declared inputs.
    # The alternate location is trusted only for data under the outputs root.
    with TemporaryDirectory(prefix="cerno-recognition-") as temporary:
        verification_root = Path(temporary)
        for section in ("code_sha256", "source_sha256"):
            bindings = freeze.get(section)
            if not isinstance(bindings, dict) or not bindings:
                raise ValueError(f"Recognition freeze lacks {section}")
            for name in bindings:
                relative = PurePosixPath(name)
                if (not relative.parts or relative.is_absolute() or relative.as_posix() != name
                        or ".." in relative.parts or "\\" in name or ":" in name):
                    raise ValueError("Invalid recognition input path")
                if section == "source_sha256" and relative.parts[0] == "outputs":
                    source = inside(outputs, relative.relative_to("outputs").as_posix())
                else:
                    source = inside(root, name)
                target = verification_root.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        return verify_run(verification_root, output)


class BroadReview:
    def __init__(self, root: Path, source_provider: Callable):
        self.root = Path(root)
        v3 = self.root / "outputs/bpi_broad_v3"
        self.output = v3 if v3.exists() else self.root / "outputs/bpi_broad_v2"
        self.output_dir = self.output
        self.source_provider = source_provider
        source = source_provider()
        source.assert_unchanged()
        self.report = verify_workspace_run(self.root, self.output)
        self.analysis_manifest = {"analysis_id": self.report["analysis_id"]}
        self.normalized_dir = source.normalized_dir
        if self.report["source_analysis_id"] != source.analysis_manifest["analysis_id"]:
            raise ValueError("Local scores belong to a different source analysis")
        self.bundle = joblib.load(self.output / "models.joblib")
        self.scores = pd.read_parquet(self.output / "source_scores.parquet")
        if self.scores.case_id.duplicated().any() or len(self.scores) != self.report["source_cases"]:
            raise ValueError("Local score entities differ from frozen source count")
        self.scores["case_id"] = self.scores.case_id.astype(str)
        self.by_case = self.scores.set_index("case_id", drop=False)
        self.queue = self.scores[self.scores.review_candidate].sort_values(
            ["signal_families", "priority_percentile", "case_id"], ascending=[False, False, True], kind="stable")
        freeze = json.loads((self.output / "freeze.json").read_text(encoding="utf-8"))
        manifest = json.loads((self.output / "manifest.json").read_text(encoding="utf-8"))
        paths = [self.output / name for name in manifest["files"]]
        paths += [self.root / name for section in ("code_sha256", "source_sha256") for name in freeze[section]]
        paths += [self.output / "manifest.json", self.output / "manifest.sha256"]
        self.fingerprints = {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for path in paths}
        self.sample_ids = set(pd.read_csv(self.output / "expert_review_sample.csv", dtype={"case_id": str}).case_id)

    def assert_unchanged(self):
        self.source_provider().assert_unchanged()
        for text, expected in self.fingerprints.items():
            stat = Path(text).stat()
            if (stat.st_size, stat.st_mtime_ns) != expected:
                raise ValueError("Local process source/model/output changed: " + text)

    def candidates(self, q="", page=1, page_size=20, signal="all"):
        if signal not in {"all", "sequence", "timing", "ood", "multiple"}:
            raise ValueError("Unknown local signal filter")
        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("Invalid pagination")
        self.assert_unchanged()
        part = self.queue
        if signal == "multiple":
            part = part[part.signal_families.ge(2)]
        elif signal != "all":
            part = part[part[signal + "_candidate"]]
        if q.strip():
            mask = np.zeros(len(part), dtype=bool)
            for field in ("case_id", "purchase_document", "item_category"):
                mask |= part[field].fillna("").astype(str).str.contains(q.strip(), case=False, regex=False).to_numpy()
            part = part.loc[mask]
        total = len(part)
        rows = part.iloc[(page - 1)*page_size:page*page_size]
        self.assert_unchanged()
        return json_safe({"analysis_id": self.report["analysis_id"], "items": rows.to_dict("records"),
                          "total": total, "page": page, "page_size": page_size})

    def _source(self, case_id: str):
        self.assert_unchanged()
        if case_id not in self.by_case.index:
            raise BroadCaseNotFound(case_id)
        source = self.source_provider()
        case_rows = ds.dataset(source.normalized_dir / "cases.parquet").to_table(
            filter=ds.field("case_id") == case_id).to_pandas()
        if len(case_rows) != 1:
            raise ValueError("Frozen source case mapping differs")
        trace = ds.dataset(source.normalized_dir / "events.parquet").to_table(
            filter=ds.field("case_id") == case_id).to_pandas().sort_values(["timestamp", "source_order"], kind="stable")
        metadata = json_safe(case_rows.iloc[0].to_dict())
        records = json_safe(trace.to_dict("records"))
        return metadata, records

    def sample_evidence(self, case_id: str):
        if case_id not in self.sample_ids:
            raise BroadCaseNotFound(case_id)
        metadata, records = self._source(case_id)
        self.assert_unchanged()
        # No detector invocation, score, selection flag, split or learned reason.
        return {"case_id": case_id, "case_context": metadata, "event_trace": records[:2000],
                "source_event_count": len(records), "events_truncated": len(records) > 2000,
                "limitations": ["Publisher observation may not include all ERP history.",
                                "Repeated receipts/invoices do not provide occurrence matching."]}

    def case(self, case_id: str):
        metadata, records = self._source(case_id)
        # Evaluate the entire trace before applying the presentation-only limit.
        findings = score_packet(self.bundle, metadata, records)
        self.assert_unchanged()
        return json_safe({"analysis_id": self.report["analysis_id"], "source_analysis_id": self.report["source_analysis_id"],
                          "case": metadata, "events": records[:2000], "event_count": len(records),
                          "events_truncated": len(records) > 2000,
                          "evaluation_context": {"history_complete": False, "full_source_trace_used": True,
                                                 "external_erp_history": "unknown"}, **findings})

    def events_csv(self, case_id: str) -> bytes:
        _, records = self._source(case_id)
        payload = pd.DataFrame(records).to_csv(index=False).encode("utf-8-sig")
        self.assert_unchanged()
        return payload
