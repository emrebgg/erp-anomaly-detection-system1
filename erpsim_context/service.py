"""Read-only evidence from verified, complete ERPsim evaluation artifacts."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd

from erp_benchmark.pipeline import load_run
from labeled_erp.service import clean
from .verification import verify


class DocumentNotFound(LookupError):
    pass


class ErpsimReview:
    """Read a frozen ERPsim artifact version without changing its selection."""

    def __init__(self, root, version="v1"):
        if version not in {"v1", "v2", "v3", "v4", "v5"}:
            raise ValueError("Unknown ERPsim experiment version")
        self.root = Path(root)
        self.version = version
        output_name = {
            "v1": "erpsim_context_v1_utf8",
            "v2": "erpsim_account_v2",
            "v3": "erpsim_source_v3_complete",
            "v4": "erpsim_fusion_v4",
            "v5": "erpsim_learners_v5",
        }[version]
        self.output = self.root / "outputs" / output_name
        self.report = verify(self.root, self.output)
        if version == "v1":
            self._load_v1()
        elif version == "v4":
            from .fusion_service_v4 import load_review
            load_review(self)
        elif version == "v5":
            from .learners_service_v5 import load_review
            load_review(self)
        else:
            self._load_v2()

    def _load_v1(self):
        self.truth = pd.read_parquet(self.output / "fraud_3_truth.parquet")
        self.truth["positive_scenarios"] = self.truth.positive_scenarios.map(list)
        self.predictions = pd.read_parquet(self.output / "fraud_3_predictions.parquet")
        self.features = pd.read_parquet(self.output / "fraud_3_features.parquet")
        self.source = load_run(self.root / "data/erpsim/raw", "fraud_3")[0]
        indices = [self.truth.index, self.predictions.index, self.features.index]
        if any(index.duplicated().any() or not index.equals(indices[0]) for index in indices):
            raise ValueError("ERPsim evidence document alignment differs")
        if self.source.record_id.duplicated().any() or set(self.source.document_id) != set(self.truth.index):
            raise ValueError("ERPsim evidence source document coverage differs")
        self.selected = self.report["selected_model"]
        self._validate_evaluation()
        self.joined = self.truth.copy()
        self.joined["score"] = self.predictions[self.selected + "_score"]
        self.joined["flag"] = self.predictions[self.selected + "_flag"].astype(bool)
        self._set_outcomes(self.joined)

    def _load_v2(self):
        self.truth = pd.read_parquet(self.output / "fraud_3_truth.parquet")
        self.truth["positive_scenarios"] = self.truth.positive_scenarios.map(list)
        self.predictions = pd.read_parquet(self.output / "fraud_3_predictions.parquet")
        self.row_predictions = pd.read_parquet(self.output / "fraud_3_row_predictions.parquet")
        self.source = load_run(self.root / "data/erpsim/raw", "fraud_3")[0]
        self.features = {
            name: pd.read_parquet(self.output / f"fraud_3_{name}_features.parquet")
            for name in ("document_context", "document_account", "row_context", "row_account")
        }
        document_index = self.truth.index
        if document_index.duplicated().any() or not self.predictions.index.equals(document_index):
            raise ValueError("ERPsim v2 evidence document alignment differs")
        for name in ("document_context", "document_account"):
            if not self.features[name].index.equals(document_index):
                raise ValueError(f"ERPsim v2 {name} feature index differs")

        source_ids = pd.Index(self.source.record_id, name="record_id")
        if source_ids.duplicated().any() or self.source.document_id.isna().any():
            raise ValueError("ERPsim v2 source record IDs are invalid")
        if not self.row_predictions.index.equals(source_ids):
            raise ValueError("ERPsim v2 row prediction coverage differs from source")
        for name in ("row_context", "row_account"):
            if not self.features[name].index.equals(source_ids):
                raise ValueError(f"ERPsim v2 {name} feature index differs from source")
        if self.source.document_id.nunique() != len(document_index) or set(self.source.document_id) != set(document_index):
            raise ValueError("ERPsim v2 source documents differ from truth index")
        if self.source.record_id.duplicated().any():
            raise ValueError("ERPsim v2 source record IDs are not unique")

        self.selected = self.report["selected_model"]
        candidates = self.report.get("candidates", [])
        thresholds = self.report.get("thresholds", {})
        learner_specs = self.report.get("learner_specs", {})
        if not candidates or self.selected not in candidates:
            raise ValueError("ERPsim v2 frozen candidate selection is invalid")
        for candidate in candidates:
            score_column, flag_column = candidate + "_score", candidate + "_flag"
            if score_column not in self.predictions or flag_column not in self.predictions:
                raise ValueError(f"ERPsim v2 prediction columns are missing: {candidate}")
            score = self.predictions[score_column].to_numpy(dtype=float)
            if not np.isfinite(score).all() or ((score < 0) | (score > 1)).any():
                raise ValueError(f"ERPsim v2 probabilities are invalid: {candidate}")
            if candidate not in thresholds or not np.array_equal(
                self.predictions[flag_column].astype(bool).to_numpy(),
                score >= float(thresholds[candidate]),
            ):
                raise ValueError(f"ERPsim v2 frozen flags differ: {candidate}")

            base, pooling = self._candidate_parts(candidate, learner_specs)
            spec = learner_specs[base]
            unit, use_account = spec[0], bool(spec[1])
            feature_key = ("document" if unit == "document" else "row") + ("_account" if use_account else "_context")
            if feature_key not in self.features:
                raise ValueError(f"ERPsim v2 model input matrix is missing: {feature_key}")
            if unit == "row":
                raw_score_column = base + "_score"
                if raw_score_column not in self.row_predictions:
                    raise ValueError(f"ERPsim v2 row scores are missing: {base}")
                row_scores = self.row_predictions[raw_score_column].to_numpy(dtype=float)
                if not np.isfinite(row_scores).all() or ((row_scores < 0) | (row_scores > 1)).any():
                    raise ValueError(f"ERPsim v2 row probabilities are invalid: {base}")
                reproduced = self._pool(self.source, row_scores, pooling)
                aligned = reproduced.reindex(document_index)
                if aligned.isna().any() or not np.allclose(aligned.to_numpy(), score, rtol=0, atol=1e-12):
                    raise ValueError(f"ERPsim v2 pooled probabilities differ: {candidate}")

        self._validate_evaluation()
        self.joined = self.truth.copy()
        self.joined["score"] = self.predictions[self.selected + "_score"]
        self.joined["flag"] = self.predictions[self.selected + "_flag"].astype(bool)
        self._set_outcomes(self.joined)

    @staticmethod
    def _set_outcomes(data):
        y, flag = data.is_fraud, data.flag
        data["outcome"] = np.where(y, np.where(flag, "tp", "fn"), np.where(flag, "fp", "tn"))

    def _validate_evaluation(self):
        """Do not serve counts or publisher outcomes that differ from evidence."""
        if {"is_fraud", "Label"}.issubset(self.source.columns):
            from .documents import document_truth
            expected = document_truth(self.source)
            if not expected.index.equals(self.truth.index):
                raise ValueError("ERPsim source/truth document alignment differs")
            for field in ("is_fraud", "source_rows", "positive_source_rows", "positive_scenarios"):
                if not expected[field].equals(self.truth[field]):
                    raise ValueError("ERPsim publisher truth differs from source: " + field)
        test = self.report.get("test", {})
        if "model_metrics" not in test:
            return
        from .pipeline import metrics
        counts = {"rows": len(self.source), "documents": len(self.truth),
                  "positive_documents": int(self.truth.is_fraud.sum()),
                  "positive_rows": int(self.truth.positive_source_rows.sum())}
        for name, value in counts.items():
            if test.get(name) != value:
                raise ValueError("ERPsim reported population differs: " + name)
        for name in self.report["candidates"]:
            actual = metrics(self.truth.is_fraud, self.predictions[name + "_score"].to_numpy(),
                             self.report["thresholds"][name])
            reported = test["model_metrics"].get(name, {})
            for field in ("records", "tp", "fp", "fn", "tn", "alarms"):
                if reported.get(field) != actual[field]:
                    raise ValueError("ERPsim reported confusion counts differ: " + name)
            for field in ("precision", "recall", "f1", "average_precision"):
                wanted, observed = actual[field], reported.get(field)
                if ((wanted is None) != (observed is None) or
                        (wanted is not None and not np.isclose(wanted, observed, rtol=0, atol=1e-12))):
                    raise ValueError("ERPsim reported metric differs: " + name + "/" + field)
            for field in ("precision_interval95", "recall_interval95"):
                wanted, observed = actual[field], reported.get(field)
                if ((wanted is None) != (observed is None) or
                        (wanted is not None and (not isinstance(observed, (list, tuple)) or
                         len(observed) != 2 or not np.allclose(wanted, observed, rtol=0, atol=1e-12)))):
                    raise ValueError("ERPsim reported interval differs: " + name + "/" + field)
        if "scenario_recall" in test:
            expected_scenarios = []
            for label, part in self.source.loc[self.source.is_fraud].groupby("Label", sort=True):
                ids = part.document_id.unique()
                detected = int(self.predictions.loc[ids, self.report["selected_model"] + "_flag"].sum())
                expected_scenarios.append({"scenario": label, "positive_documents": len(ids),
                    "detected_documents": detected, "recall": detected / len(ids), "positive_source_rows": len(part)})
            if test["scenario_recall"] != expected_scenarios:
                raise ValueError("ERPsim reported scenario recall differs from source")

    @staticmethod
    def _candidate_parts(candidate, learner_specs):
        for suffix, pooling in (("_max", "max"), ("_top2", "top2_mean")):
            if candidate.endswith(suffix):
                base = candidate[:-len(suffix)]
                if base not in learner_specs or learner_specs[base][0] != "row":
                    raise ValueError(f"ERPsim v2 row candidate is not in learner specs: {candidate}")
                return base, pooling
        if candidate not in learner_specs or learner_specs[candidate][0] != "document":
            raise ValueError(f"ERPsim v2 document candidate is not in learner specs: {candidate}")
        return candidate, "document"

    @staticmethod
    def _pool(source, scores, pooling):
        work = pd.DataFrame({"document_id": source.document_id.to_numpy(), "score": np.asarray(scores, dtype=float)})
        if pooling == "max":
            return work.groupby("document_id", sort=True).score.max()
        if pooling == "top2_mean":
            work = work.assign(_source_order=np.arange(len(work))).sort_values(
                ["score", "_source_order"], ascending=[False, True], kind="stable")
            top = work.groupby("document_id", sort=False).head(2)
            return top.groupby("document_id", sort=True).score.mean()
        raise ValueError("Unknown ERPsim v2 pooling rule")

    def assert_unchanged(self):
        current = verify(self.root, self.output)
        if current["analysis_id"] != self.report["analysis_id"]:
            raise ValueError("Cached ERPsim identity differs")

    def report_payload(self):
        self.assert_unchanged()
        return deepcopy(self.report)

    def inspect_model(self, model):
        name = self.selected if model == "selected" else model
        if name not in self.report["candidates"]:
            raise ValueError("Unknown frozen ERPsim model")
        return name

    def examples(self, outcome="fn", page=1, page_size=20, model="selected"):
        if outcome not in {"tp", "fp", "fn", "tn"} or page < 1 or not 1 <= page_size <= 100:
            raise ValueError("Invalid ERPsim pagination/outcome")
        self.assert_unchanged()
        name = self.inspect_model(model)
        data = self.truth.copy()
        data["score"] = self.predictions[name + "_score"]
        data["flag"] = self.predictions[name + "_flag"].astype(bool)
        self._set_outcomes(data)
        data = data.loc[data.outcome.eq(outcome)].reset_index(names="document_id")
        data = data.sort_values(["score", "document_id"], ascending=[False, True], kind="stable")
        return clean({"analysis_id": self.report["analysis_id"], "model": name, "total": len(data), "page": page,
            "pages": max(1, (len(data) + page_size - 1) // page_size), "page_size": page_size,
            "items": data.iloc[(page - 1) * page_size:page * page_size].drop(columns="outcome").to_dict("records")})

    def evidence(self, document_id, model="selected"):
        self.assert_unchanged()
        if document_id not in self.joined.index:
            raise DocumentNotFound(document_id)
        name = self.inspect_model(model)
        if getattr(self, "version", "v1") == "v1":
            return self._evidence_v1(document_id, name)
        if self.version == "v4":
            from .fusion_service_v4 import evidence
            return evidence(self, document_id, name)
        if self.version == "v5":
            from .learners_service_v5 import evidence
            return evidence(self, document_id, name)
        return self._evidence_v2(document_id, name)

    def _evidence_v1(self, document_id, name):
        row = self.joined.loc[document_id]
        source = self.source.loc[self.source.document_id.eq(document_id)].sort_values("source_row", kind="stable")
        scores = {candidate: {"score": self.predictions.loc[document_id, candidate + "_score"],
                              "threshold": self.report["thresholds"][candidate],
                              "flag": self.predictions.loc[document_id, candidate + "_flag"]}
                  for candidate in self.report["candidates"]}
        return clean({"analysis_id": self.report["analysis_id"], "document_id": document_id,
            "selected_model": name, "experiment_selected_model": self.selected,
            "score": self.predictions.loc[document_id, name + "_score"],
            "flag": self.predictions.loc[document_id, name + "_flag"],
            "threshold": self.report["thresholds"][name], "is_fraud": row.is_fraud,
            "positive_scenarios": list(row.positive_scenarios), "model_scores": scores,
            "feature_values": self.features.loc[document_id].to_dict(),
            "source_rows_total": len(source), "source_rows": source.head(100).to_dict("records"),
            "scope_note": self.report["scope_note"], "limitations": self.report["limitations"]})

    def _evidence_v2(self, document_id, name):
        row = self.joined.loc[document_id]
        learner_specs = self.report["learner_specs"]
        base, pooling = self._candidate_parts(name, learner_specs)
        unit, use_account = learner_specs[base][0], bool(learner_specs[base][1])
        feature_key = ("document" if unit == "document" else "row") + ("_account" if use_account else "_context")
        model_scores = {candidate: {"score": self.predictions.loc[document_id, candidate + "_score"],
                                    "threshold": self.report["thresholds"][candidate],
                                    "flag": self.predictions.loc[document_id, candidate + "_flag"]}
                        for candidate in self.report["candidates"]}
        source = self.source.loc[self.source.document_id.eq(document_id)].copy()
        focus_record_id, contributing_record_ids = None, []
        if unit == "row":
            raw_scores = self.row_predictions[base + "_score"]
            source["inspection_score"] = source.record_id.map(raw_scores)
            source = source.sort_values(["inspection_score", "source_row"],
                                        ascending=[False, True], kind="stable", na_position="last")
            contributors = source.head(1 if pooling == "max" else 2)
            contributing_record_ids = contributors.record_id.tolist()
            focus_record_id = contributing_record_ids[0] if contributing_record_ids else None
            feature_values = (self.features[feature_key].loc[focus_record_id].to_dict()
                              if focus_record_id is not None else {})
            input_unit = "source_row"
            pooling_name = "max" if pooling == "max" else "top_two_mean"
        else:
            source["inspection_score"] = None
            source = source.sort_values("source_row", kind="stable")
            feature_values = self.features[feature_key].loc[document_id].to_dict()
            input_unit, pooling_name = "document", "document"
        return clean({"analysis_id": self.report["analysis_id"], "document_id": document_id,
            "selected_model": name, "experiment_selected_model": self.selected,
            "score": self.predictions.loc[document_id, name + "_score"],
            "flag": self.predictions.loc[document_id, name + "_flag"],
            "threshold": self.report["thresholds"][name], "is_fraud": row.is_fraud,
            "positive_scenarios": list(row.positive_scenarios), "model_scores": model_scores,
            "model_input_unit": input_unit, "pooling_rule": pooling_name,
            "focus_record_id": focus_record_id, "contributing_record_ids": contributing_record_ids,
            "feature_values": feature_values,
            "source_rows_total": len(source), "source_rows": source.head(100).to_dict("records"),
            "scope_note": self.report["scope_note"], "limitations": self.report["limitations"]})
