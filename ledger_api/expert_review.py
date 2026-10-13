"""Append-only, provenance-bound human annotations for frozen probability samples.

This store is deliberately separate from queue decisions and frozen analysis
artifacts. It records reviewer input; it does not train models or establish
fraud/legal outcomes.
"""
from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from contextlib import contextmanager

LABELS = {"anomaly", "normal", "uncertain", "unassessable"}
IDENTIFIED = {"anomaly", "normal"}
MAX_ID = 240
MAX_NOTE = 4000


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _text(value: Any, name: str, limit: int = MAX_ID) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError(f"{name} must be a nonempty string of at most {limit} characters")
    return value.strip()


def _binding(value: dict) -> dict:
    if not isinstance(value, dict):
        raise ValueError("expectedbinding must be an object")
    return {key: _text(value.get(key), key) for key in
            ("source_analysis_id", "detector_analysis_id", "protocol_version", "sample_sha256")}


class ExpertReviewStore:
    """Store immutable sample bindings and append-only reviewer decisions."""

    def __init__(self, path: Path | str):
        self.path = Path(path)

    @contextmanager
    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS samples (
            domain TEXT NOT NULL, sample_id TEXT NOT NULL, source_analysis_id TEXT NOT NULL,
            detector_analysis_id TEXT NOT NULL, protocol_version TEXT NOT NULL, sample_sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL, PRIMARY KEY(domain,sample_id))""")
        db.execute("""CREATE TABLE IF NOT EXISTS members (
            domain TEXT NOT NULL, sample_id TEXT NOT NULL, entity_id TEXT NOT NULL, stratum TEXT NOT NULL,
            population_count INTEGER NOT NULL, sample_count INTEGER NOT NULL, predicted_positive INTEGER NOT NULL,
            PRIMARY KEY(domain,sample_id,entity_id),
            FOREIGN KEY(domain,sample_id) REFERENCES samples(domain,sample_id))""")
        db.execute("CREATE INDEX IF NOT EXISTS member_stratum ON members(domain,sample_id,stratum)")
        db.execute("""CREATE TABLE IF NOT EXISTS annotation_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT NOT NULL, sample_id TEXT NOT NULL,
            entity_id TEXT NOT NULL, reviewer_id TEXT NOT NULL, label TEXT NOT NULL, note TEXT NOT NULL,
            binding_json TEXT NOT NULL, created_at TEXT NOT NULL,
            FOREIGN KEY(domain,sample_id,entity_id) REFERENCES members(domain,sample_id,entity_id))""")
        db.execute("CREATE INDEX IF NOT EXISTS annotation_lookup ON annotation_events(domain,sample_id,entity_id,event_id)")
        db.execute("""CREATE TABLE IF NOT EXISTS adjudication_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT NOT NULL, sample_id TEXT NOT NULL,
            entity_id TEXT NOT NULL, adjudicator_id TEXT NOT NULL, label TEXT NOT NULL,
            protocol_note TEXT NOT NULL, linked_event_ids TEXT NOT NULL, binding_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(domain,sample_id,entity_id) REFERENCES members(domain,sample_id,entity_id))""")
        db.execute("CREATE INDEX IF NOT EXISTS adjudication_lookup ON adjudication_events(domain,sample_id,entity_id,event_id)")
        db.commit()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _validate_members(members: list[dict]) -> list[dict]:
        if not isinstance(members, list) or not members:
            raise ValueError("members must be a nonempty list")
        normalized, seen, strata = [], set(), {}
        for member in members:
            if not isinstance(member, dict):
                raise ValueError("each member must be an object")
            entity = _text(member.get("entity_id"), "entity_id")
            stratum = _text(member.get("stratum"), "stratum")
            if entity in seen:
                raise ValueError("member entity IDs must be unique")
            seen.add(entity)
            population, sample = member.get("population_count"), member.get("sample_count")
            if (isinstance(population, bool) or not isinstance(population, int) or population < 1
                    or isinstance(sample, bool) or not isinstance(sample, int) or sample < 1
                    or sample > population):
                raise ValueError("stratum population_count/sample_count must be valid positive integers")
            prediction = member.get("predicted_positive")
            if type(prediction) is not bool:
                raise ValueError("predicted_positive must be a boolean")
            spec = strata.setdefault(stratum, (population, sample, 0))
            if spec[:2] != (population, sample):
                raise ValueError("stratum population/sample counts must be consistent")
            strata[stratum] = (population, sample, spec[2] + 1)
            normalized.append({"entity_id": entity, "stratum": stratum,
                               "population_count": population, "sample_count": sample,
                               "predicted_positive": prediction})
        if any(count != sample for _, sample, count in strata.values()):
            raise ValueError("member count must equal the declared sample_count in every stratum")
        return normalized

    def configure_sample(self, domain: str, sample_id: str, source_analysis_id: str,
                         detector_analysis_id: str, protocol_version: str, members: list[dict],
                         sample_sha256: str) -> dict:
        """Register an immutable source/detector/sample binding and its full roster."""
        domain, sample_id = _text(domain, "domain"), _text(sample_id, "sample_id")
        binding = _binding({"source_analysis_id": source_analysis_id,
                            "detector_analysis_id": detector_analysis_id,
                            "protocol_version": protocol_version, "sample_sha256": sample_sha256})
        if len(binding["sample_sha256"]) != 64 or any(c not in "0123456789abcdefABCDEF" for c in binding["sample_sha256"]):
            raise ValueError("sample_sha256 must be a SHA256 hex digest")
        rows = self._validate_members(members)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT * FROM samples WHERE domain=? AND sample_id=?", (domain, sample_id)).fetchone()
            if existing:
                current = {key: existing[key] for key in binding}
                if current != binding:
                    raise ValueError("sample binding is immutable and already registered")
                current_members = [dict(row) for row in db.execute(
                    "SELECT entity_id,stratum,population_count,sample_count,predicted_positive FROM members "
                    "WHERE domain=? AND sample_id=? ORDER BY entity_id", (domain, sample_id))]
                if current_members != sorted(rows, key=lambda row: row["entity_id"]):
                    raise ValueError("registered sample roster is immutable")
                return {"domain": domain, "sample_id": sample_id, **binding,
                        "member_count": len(rows), "already_registered": True}
            db.execute("INSERT INTO samples VALUES (?,?,?,?,?,?,?)",
                       (domain, sample_id, binding["source_analysis_id"], binding["detector_analysis_id"],
                        binding["protocol_version"], binding["sample_sha256"], _now()))
            db.executemany("INSERT INTO members VALUES (?,?,?,?,?,?,?)", [
                (domain, sample_id, row["entity_id"], row["stratum"], row["population_count"],
                 row["sample_count"], int(row["predicted_positive"])) for row in rows])
        return {"domain": domain, "sample_id": sample_id, **binding,
                "member_count": len(rows), "already_registered": False}

    def _check(self, db, domain: str, sample_id: str, entity_id: str, expectedbinding: dict):
        binding = _binding(expectedbinding)
        if "sample_id" in expectedbinding and expectedbinding["sample_id"] != sample_id:
            raise ValueError("stale or mismatched review binding")
        row = db.execute("SELECT * FROM samples WHERE domain=? AND sample_id=?", (domain, sample_id)).fetchone()
        if row is None:
            raise ValueError("unknown expert-review sample")
        actual = {key: row[key] for key in binding}
        if actual != binding:
            raise ValueError("stale or mismatched review binding")
        member = db.execute("SELECT * FROM members WHERE domain=? AND sample_id=? AND entity_id=?",
                            (domain, sample_id, entity_id)).fetchone()
        if member is None:
            raise ValueError("entity is not a member of this frozen sample")
        return binding, member

    def annotate(self, domain: str, sample_id: str, entity_id: str, reviewer_id: str,
                 label: str, note: str, expectedbinding: dict) -> dict:
        domain, sample_id, entity_id = (_text(domain, "domain"), _text(sample_id, "sample_id"),
                                        _text(entity_id, "entity_id"))
        reviewer_id = _text(reviewer_id, "reviewer_id")
        if label not in LABELS:
            raise ValueError("label must be anomaly, normal, uncertain, or unassessable")
        if not isinstance(note, str) or len(note) > MAX_NOTE:
            raise ValueError(f"note must be at most {MAX_NOTE} characters")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            binding, _ = self._check(db, domain, sample_id, entity_id, expectedbinding)
            cursor = db.execute("INSERT INTO annotation_events "
                                "(domain,sample_id,entity_id,reviewer_id,label,note,binding_json,created_at) "
                                "VALUES (?,?,?,?,?,?,?,?)",
                                (domain, sample_id, entity_id, reviewer_id, label, note.strip(),
                                 json.dumps(binding, sort_keys=True), _now()))
            event_id = cursor.lastrowid
        return {"event_id": event_id, "domain": domain, "sample_id": sample_id,
                "entity_id": entity_id, "reviewer_id": reviewer_id, "label": label,
                "note": note.strip(), "binding": binding}

    def history(self, domain: str, sample_id: str, entity_id: str, expectedbinding: dict) -> dict:
        domain, sample_id, entity_id = (_text(domain, "domain"), _text(sample_id, "sample_id"),
                                        _text(entity_id, "entity_id"))
        with self._connect() as db:
            binding, _ = self._check(db, domain, sample_id, entity_id, expectedbinding)
            annotations = [dict(row) for row in db.execute(
                "SELECT event_id,reviewer_id,label,note,created_at FROM annotation_events "
                "WHERE domain=? AND sample_id=? AND entity_id=? ORDER BY event_id",
                (domain, sample_id, entity_id))]
            adjudications = [dict(row) for row in db.execute(
                "SELECT event_id,adjudicator_id,label,protocol_note,linked_event_ids,created_at "
                "FROM adjudication_events WHERE domain=? AND sample_id=? AND entity_id=? ORDER BY event_id",
                (domain, sample_id, entity_id))]
        latest = {}
        for event in annotations:
            latest[event["reviewer_id"]] = event["event_id"]
        current_ids = sorted(latest.values())
        for item in adjudications:
            item["linked_event_ids"] = json.loads(item["linked_event_ids"])
            item["valid"] = sorted(item["linked_event_ids"]) == current_ids and len(latest) >= 2
        return {"binding": binding, "annotations": annotations, "adjudications": adjudications}

    def adjudicate(self, domain: str, sample_id: str, entity_id: str, adjudicator_id: str,
                   label: str, protocol_note: str, expectedbinding: dict) -> dict:
        domain, sample_id, entity_id = (_text(domain, "domain"), _text(sample_id, "sample_id"),
                                        _text(entity_id, "entity_id"))
        adjudicator_id = _text(adjudicator_id, "adjudicator_id")
        if label not in LABELS:
            raise ValueError("label must be anomaly, normal, uncertain, or unassessable")
        if not isinstance(protocol_note, str) or not protocol_note.strip() or len(protocol_note) > MAX_NOTE:
            raise ValueError("protocol_note is required and must be at most 4000 characters")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            binding, _ = self._check(db, domain, sample_id, entity_id, expectedbinding)
            rows = db.execute("SELECT event_id,reviewer_id FROM annotation_events "
                              "WHERE domain=? AND sample_id=? AND entity_id=? ORDER BY event_id",
                              (domain, sample_id, entity_id)).fetchall()
            latest = {}
            for row in rows:
                latest[row["reviewer_id"]] = row["event_id"]
            if len(latest) < 2:
                raise ValueError("adjudication requires latest annotations from two distinct reviewers")
            linked = sorted(latest.values())
            cursor = db.execute("INSERT INTO adjudication_events "
                                "(domain,sample_id,entity_id,adjudicator_id,label,protocol_note,linked_event_ids,binding_json,created_at) "
                                "VALUES (?,?,?,?,?,?,?,?,?)",
                                (domain, sample_id, entity_id, adjudicator_id, label, protocol_note.strip(),
                                 json.dumps(linked), json.dumps(binding, sort_keys=True), _now()))
            event_id = cursor.lastrowid
        return {"event_id": event_id, "domain": domain, "sample_id": sample_id,
                "entity_id": entity_id, "adjudicator_id": adjudicator_id, "label": label,
                "protocol_note": protocol_note.strip(), "linked_event_ids": linked,
                "binding": binding, "valid": True}

    def metrics(self, domain: str, sample_id: str, expectedbinding: dict,
                outcome: str = "process_or_record_anomaly", bootstrap_replicates: int = 500) -> dict:
        """Compute design-weighted descriptive metrics for adjudicated sample labels.

        Outcomes are limited to process/record anomaly. Fraud is not an outcome
        supported by the current source samples or this evaluator.
        """
        if outcome != "process_or_record_anomaly":
            raise ValueError("only process_or_record_anomaly is supported; fraud is not established")
        domain, sample_id = _text(domain, "domain"), _text(sample_id, "sample_id")
        if isinstance(bootstrap_replicates, bool) or not isinstance(bootstrap_replicates, int) or not 1 <= bootstrap_replicates <= 5000:
            raise ValueError("bootstrap_replicates must be from 1 to 5000")
        binding = _binding(expectedbinding)
        with self._connect() as db:
            sample = db.execute("SELECT * FROM samples WHERE domain=? AND sample_id=?", (domain, sample_id)).fetchone()
            if sample is None:
                raise ValueError("unknown expert-review sample")
            if "sample_id" in expectedbinding and expectedbinding["sample_id"] != sample_id:
                raise ValueError("stale or mismatched review binding")
            if {key: sample[key] for key in binding} != binding:
                raise ValueError("stale or mismatched review binding")
            members = [dict(row) for row in db.execute("SELECT * FROM members WHERE domain=? AND sample_id=? ORDER BY entity_id",
                                                       (domain, sample_id))]
            # Load all event rows from this one SQLite snapshot. Opening a
            # history connection for each member is slower and can mix concurrent
            # revisions between entities.
            latest_by_entity: dict[str, dict[str, int]] = {}
            for event in db.execute(
                    "SELECT event_id,entity_id,reviewer_id FROM annotation_events "
                    "WHERE domain=? AND sample_id=? ORDER BY event_id", (domain, sample_id)):
                latest_by_entity.setdefault(event["entity_id"], {})[event["reviewer_id"]] = event["event_id"]
            adjudications: dict[str, list[sqlite3.Row]] = {}
            for event in db.execute(
                    "SELECT entity_id,label,linked_event_ids FROM adjudication_events "
                    "WHERE domain=? AND sample_id=? ORDER BY event_id", (domain, sample_id)):
                adjudications.setdefault(event["entity_id"], []).append(event)
            labels = {}
            for entity_id, events in adjudications.items():
                current_ids = sorted(latest_by_entity.get(entity_id, {}).values())
                valid = [event for event in events
                         if sorted(json.loads(event["linked_event_ids"])) == current_ids and len(current_ids) >= 2]
                if valid:
                    labels[entity_id] = valid[-1]["label"]

        # Each row's inverse inclusion probability is fixed by its frozen SRS stratum.
        rows, raw = [], {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
        weighted = {key: 0.0 for key in raw}
        unresolved_weight = unresolved_flagged = unresolved_unflagged = 0.0
        total_weight = known_weight = 0.0
        by_stratum: dict[str, list[dict]] = {}
        for member in members:
            stratum = member["stratum"]
            weight = member["population_count"] / member["sample_count"]
            prediction = bool(member["predicted_positive"])
            label = labels.get(member["entity_id"], "unassessable")
            total_weight += weight
            if label in IDENTIFIED:
                known_weight += weight
                key = ("tp" if prediction else "fn") if label == "anomaly" else ("fp" if prediction else "tn")
                raw[key] += 1
                weighted[key] += weight
            else:
                unresolved_weight += weight
                if prediction:
                    unresolved_flagged += weight
                else:
                    unresolved_unflagged += weight
            row = {"stratum": stratum, "weight": weight, "prediction": prediction,
                   "label": label, "identified": label in IDENTIFIED}
            rows.append(row)
            by_stratum.setdefault(stratum, []).append(row)

        tp, fp, fn = weighted["tp"], weighted["fp"], weighted["fn"]
        known_precision = tp / (tp + fp) if tp + fp else None
        known_recall = tp / (tp + fn) if tp + fn else None
        p_lo = tp / (tp + fp + unresolved_flagged) if tp + fp + unresolved_flagged else None
        p_hi = (tp + unresolved_flagged) / (tp + fp + unresolved_flagged) if tp + fp + unresolved_flagged else None
        r_lo_den = tp + fn + unresolved_unflagged
        r_hi_den = tp + fn + unresolved_flagged
        r_lo = tp / r_lo_den if r_lo_den else None
        r_hi = (tp + unresolved_flagged) / r_hi_den if r_hi_den else None
        coverage = known_weight / total_weight if total_weight else 0.0
        result = {
            "domain": domain, "sample_id": sample_id, "binding": binding,
            "outcome": outcome,
            "scope": "Design-weighted estimates for this frozen source population and detector; conditional on adjudicated labels.",
            "fraud_metrics_supported": False,
            "sample_entities": len(members), "adjudicated_entities": sum(label in IDENTIFIED for label in labels.values()),
            "raw_confusion": raw, "weighted_confusion": weighted,
            "label_coverage": {"raw": sum(label in IDENTIFIED for label in labels.values()) / len(members),
                               "weighted": coverage, "unresolved_raw": len(members) - sum(label in IDENTIFIED for label in labels.values()),
                               "unresolved_weighted": unresolved_weight},
            "identified_label_precision": known_precision, "identified_label_recall": known_recall,
            "identified_label_scope": "Complete-case only; excludes uncertain/unassessable and invalidated adjudications.",
            "unresolved_bounds": {"precision": [p_lo, p_hi], "recall": [r_lo, r_hi]},
            "interval_95": None, "interval_method": None,
        }
        # Intervals are emitted only when every sampled row is adjudicated and each
        # stratum has at least two sampled members; otherwise expose the reason.
        if coverage == 1.0 and all(len(group) >= 2 for group in by_stratum.values()):
            import numpy as np
            rng = np.random.default_rng(1234)
            ps, rs = [], []
            for _ in range(bootstrap_replicates):
                counts = {key: 0.0 for key in raw}
                for group in by_stratum.values():
                    selected = rng.integers(0, len(group), len(group))
                    weight = group[0]["weight"]
                    for idx in selected:
                        item = group[int(idx)]
                        key = (("tp" if item["prediction"] else "fn") if item["label"] == "anomaly"
                               else ("fp" if item["prediction"] else "tn"))
                        counts[key] += weight
                ps.append(counts["tp"] / (counts["tp"] + counts["fp"]) if counts["tp"] + counts["fp"] else math.nan)
                rs.append(counts["tp"] / (counts["tp"] + counts["fn"]) if counts["tp"] + counts["fn"] else math.nan)
            finite_p, finite_r = np.asarray(ps)[np.isfinite(ps)], np.asarray(rs)[np.isfinite(rs)]
            result["interval_95"] = {
                "precision": [float(x) for x in np.quantile(finite_p, [.025, .975])] if len(finite_p) else None,
                "recall": [float(x) for x in np.quantile(finite_r, [.025, .975])] if len(finite_r) else None,
            }
            result["interval_method"] = ("Approximate stratified nonparametric bootstrap, fixed sample weights, percentile 2.5/97.5; "
                                          "conditional on frozen detector and adjudicated full sample; finite population correction omitted")
        else:
            result["interval_reason"] = "Intervals withheld until every sampled entity has an identified adjudicated label and each stratum has at least two members."
        return result

