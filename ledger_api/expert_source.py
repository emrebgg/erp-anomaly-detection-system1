"""Bridge verified frozen probability samples to the separate expert-label store."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable, Any

import pandas as pd

from .expert_review import ExpertReviewStore


class ExpertSampleUnavailable(RuntimeError):
    """A frozen source sample is missing, invalid, or no longer verified."""


_PRIVATE_KEYS = {
    "candidate", "candidate_status", "review_flag", "review_status", "priority", "rank",
    "score", "scores", "model_scores", "isolation_forest_score", "isolation_forest_percentile",
    "sample_stratum", "population_group", "stratum", "partition", "inclusion_probability",
    "design_weight", "sampling_seed", "findings", "control_codes", "finding_types",
}


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _scrub(item) for key, item in value.items() if str(key).casefold() not in _PRIVATE_KEYS}
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def _strict_bool(value: Any) -> bool:
    if type(value) is bool:
        return value
    text = str(value).strip().casefold()
    if text in {"true", "1"}:
        return True
    if text in {"false", "0"}:
        return False
    raise ValueError("frozen sample prediction flag must be a strict boolean")


class FrozenExpertSamples:
    """Verify each frozen sample on access and register its hidden design internally."""

    def __init__(self, root: Path | str, sales_provider: Callable[[], Any],
                 procurement_provider: Callable[[], Any], store: ExpertReviewStore):
        self.root = Path(root)
        self.providers = {"sales": sales_provider, "procurement": procurement_provider}
        self.store = store

    @staticmethod
    def _sha(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _read_protocol(path: Path) -> dict:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ExpertSampleUnavailable(f"Frozen expert review protocol is unavailable: {exc}") from exc
        if not isinstance(value, dict) or not isinstance(value.get("strata"), list) or not value["strata"]:
            raise ExpertSampleUnavailable("Frozen expert review protocol has no stratum design")
        return value

    def _provider(self, domain: str):
        if domain not in self.providers:
            raise ValueError("domain must be sales or procurement")
        try:
            provider = self.providers[domain]()
            provider.assert_unchanged()
            return provider
        except Exception as exc:
            if isinstance(exc, ExpertSampleUnavailable):
                raise
            raise ExpertSampleUnavailable(f"Verified {domain} source is unavailable: {exc}") from exc

    def _paths(self, domain: str, provider) -> tuple[Path, Path, Path]:
        output = Path(provider.output_dir)
        sample_path = output / "expert_review_sample.csv"
        protocol_path = output / "expert_review_protocol.json"
        if domain == "sales":
            source_manifest_path = Path(provider.source_manifest_path)
        else:
            source_manifest_path = Path(provider.normalized_dir) / "manifest.json"
        for path in (sample_path, protocol_path, source_manifest_path):
            if not path.is_file():
                raise ExpertSampleUnavailable(f"Frozen review input is missing: {path.name}")
        return sample_path, protocol_path, source_manifest_path

    @staticmethod
    def _design(protocol: dict, domain: str) -> dict[str, tuple[int, int]]:
        result = {}
        for row in protocol["strata"]:
            if not isinstance(row, dict) or not isinstance(row.get("stratum"), str):
                raise ExpertSampleUnavailable("Frozen review protocol contains an invalid stratum")
            population = row.get("population_size", row.get("population"))
            sample = row.get("sample_size", row.get("sample"))
            if (isinstance(population, bool) or not isinstance(population, int) or population < 1
                    or isinstance(sample, bool) or not isinstance(sample, int) or sample < 1 or sample > population):
                raise ExpertSampleUnavailable("Frozen review protocol contains invalid population/sample counts")
            key = row["stratum"]
            if key in result:
                raise ExpertSampleUnavailable("Frozen review protocol contains duplicate strata")
            result[key] = (population, sample)
        if protocol.get("total_sample", protocol.get("sample_size")) not in (None, sum(n for _, n in result.values())):
            raise ExpertSampleUnavailable("Frozen review protocol total differs from its strata")
        return result

    def _load(self, domain: str) -> tuple[Any, dict, list[dict], dict]:
        provider = self._provider(domain)
        sample_path, protocol_path, source_manifest_path = self._paths(domain, provider)
        sample_hash = self._sha(sample_path)
        protocol_hash = self._sha(protocol_path)
        try:
            sample = pd.read_csv(sample_path, dtype=str, keep_default_na=False)
        except Exception as exc:
            raise ExpertSampleUnavailable(f"Frozen expert review sample cannot be read: {exc}") from exc
        protocol = self._read_protocol(protocol_path)
        design = self._design(protocol, domain)
        id_col, stratum_col = (("document_id", "stratum") if domain == "sales"
                               else ("case_id", "sample_stratum"))
        pred_col = "candidate" if domain == "sales" else "review_flag"
        missing = {id_col, stratum_col, pred_col} - set(sample.columns)
        if missing:
            raise ExpertSampleUnavailable("Frozen review sample is missing required columns: " + ", ".join(sorted(missing)))
        if sample.empty or sample[id_col].str.strip().eq("").any() or sample[id_col].duplicated().any():
            raise ExpertSampleUnavailable("Frozen review sample has empty or duplicate entity IDs")
        if set(sample[stratum_col]) != set(design):
            raise ExpertSampleUnavailable("Frozen sample strata differ from the pinned protocol")
        members = []
        for row in sample.to_dict("records"):
            stratum = row[stratum_col]
            population, sample_count = design[stratum]
            # Cross-check frozen CSV design metadata when present. This detects
            # a sample file that disagrees internally with the pinned protocol.
            try:
                for field, expected in (("stratum_population_size", population), ("population_size", population),
                                        ("stratum_sample_size", sample_count), ("sample_size", sample_count)):
                    if field in row and row[field] != "" and int(row[field]) != expected:
                        raise ExpertSampleUnavailable("Frozen sample design metadata differs from its protocol")
                prediction = _strict_bool(row[pred_col])
            except ValueError as exc:
                raise ExpertSampleUnavailable(f"Frozen sample contains invalid design/prediction data: {exc}") from exc
            members.append({"entity_id": str(row[id_col]), "stratum": stratum,
                            "population_count": population, "sample_count": sample_count,
                            "predicted_positive": prediction})
        if len(members) != sum(sample_count for _, sample_count in design.values()):
            raise ExpertSampleUnavailable("Frozen sample row count differs from protocol stratum counts")

        try:
            source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ExpertSampleUnavailable(f"Frozen source manifest is unavailable: {exc}") from exc
        source_id = (source_manifest.get("sha256") if domain == "procurement"
                     else source_manifest.get("analysis_id"))
        if not source_id:
            source_id = self._sha(source_manifest_path)
        detector_id = (str(provider.analysis_manifest["analysis_id"]) if domain == "procurement"
                       else str(provider.run["analysis_id"]))
        protocol_name = str(protocol.get("schema_version") or "expert-review") + ":" + protocol_hash
        sample_id = hashlib.sha256("\0".join((domain, str(source_id), detector_id, sample_hash, protocol_name)).encode()).hexdigest()
        binding = {"source_analysis_id": str(source_id), "detector_analysis_id": detector_id,
                   "protocol_version": protocol_name, "sample_sha256": sample_hash}
        try:
            self.store.configure_sample(domain, sample_id, binding["source_analysis_id"], detector_id,
                                        protocol_name, members, sample_hash)
        except ValueError as exc:
            raise ExpertSampleUnavailable(f"Frozen sample could not be bound: {exc}") from exc
        public = {"domain": domain, "sample_id": sample_id, **binding,
                  "total": len(members), "strata": len(design),
                  "label_scope": "process_or_record_anomaly"}
        return provider, public, members, binding

    def sample(self, domain: str) -> dict:
        _, public, members, _ = self._load(domain)
        items = sorted(members, key=lambda member: hashlib.sha256(
            f"{public['sample_id']}|{member['entity_id']}".encode("utf-8")).hexdigest())
        return {**public, "items": [{"entity_id": member["entity_id"]} for member in items]}

    def evidence(self, domain: str, entity_id: str, expectedbinding: dict) -> dict:
        provider, public, members, binding = self._load(domain)
        full_binding = {**binding, "sample_id": public["sample_id"]}
        if expectedbinding != full_binding:
            raise ValueError("stale or mismatched review binding")
        if not any(member["entity_id"] == str(entity_id) for member in members):
            raise KeyError("entity is not in the frozen expert sample")
        try:
            packet = (provider.sample_evidence(str(entity_id)))
        except Exception as exc:
            raise ExpertSampleUnavailable(f"Source evidence could not be loaded: {exc}") from exc
        # Evidence remains source-only. Identifiers needed to verify the source
        # packet are retained, while selection, detector and sample design cues are removed.
        packet = _scrub(packet)
        packet["expert_review_binding"] = public
        packet["label_scope"] = "process_or_record_anomaly"
        packet["limitations"] = list(packet.get("limitations", [])) + [
            "Human labels are separate from model outputs and do not establish fraud or a legal conclusion.",
            "Reviewer names are self-declared; this application does not authenticate reviewer identity or role.",
        ]
        return packet

    def annotate(self, domain: str, entity_id: str, payload: dict) -> dict:
        _, public, _, binding = self._load(domain)
        full_binding = {**binding, "sample_id": public["sample_id"]}
        if payload.get("expectedbinding") != full_binding:
            raise ValueError("stale or mismatched review binding")
        return self.store.annotate(domain, public["sample_id"], entity_id, payload.get("reviewer_id"),
                                   payload.get("label"), payload.get("note", ""), full_binding)

    def adjudicate(self, domain: str, entity_id: str, payload: dict) -> dict:
        _, public, _, binding = self._load(domain)
        full_binding = {**binding, "sample_id": public["sample_id"]}
        if payload.get("expectedbinding") != full_binding:
            raise ValueError("stale or mismatched review binding")
        return self.store.adjudicate(domain, public["sample_id"], entity_id,
                                     payload.get("adjudicator_id"), payload.get("label"),
                                     payload.get("protocol_note"), full_binding)

    def history(self, domain: str, entity_id: str, expectedbinding: dict) -> dict:
        _, public, _, binding = self._load(domain)
        full_binding = {**binding, "sample_id": public["sample_id"]}
        if expectedbinding != full_binding:
            raise ValueError("stale or mismatched review binding")
        return self.store.history(domain, public["sample_id"], entity_id, full_binding)

    def metrics(self, domain: str, expectedbinding: dict) -> dict:
        _, public, _, binding = self._load(domain)
        full_binding = {**binding, "sample_id": public["sample_id"]}
        if expectedbinding != full_binding:
            raise ValueError("stale or mismatched review binding")
        return self.store.metrics(domain, public["sample_id"], full_binding)

