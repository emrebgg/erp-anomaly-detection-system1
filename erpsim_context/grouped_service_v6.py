"""Read-only examples and document evidence for the verified grouped v6 bundle."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from erp_benchmark.pipeline import load_run
from labeled_erp.service import clean
from .attributions_v5 import explain
from .documents import document_truth
from .models_v5 import PARAMETERS, DocumentLearner
from .pipeline import DEVELOPMENT
from .pipeline_grouped_v6 import CANDIDATES, SPECS, decision_metrics, inputs_for, verify as verify_bundle
from .relational_v6 import FEATURES as RELATIONAL_FEATURES


VERSION = "erpsim_grouped_nested_v6"
OUTCOME_VALUES = {"tp", "fp", "fn", "tn"}
FORBIDDEN_FEATURE_NAMES = {
    "label", "is_fraud", "fraud_expls", "document_id", "record_id", "source_row",
    "belegnummer", "position", "transaktionsart", "erfassungsuhrzeit",
}
SCOPE_NOTE = (
    "Önceden kullanılmış SAP ERPsim geliştirme verisinde grup ayrımlı iç içe belge değerlendirmesi. "
    "Yayıncı etiketleri oyun senaryosudur; gerçek şirket hilesi veya mevzuat doğrulaması değildir."
)


class GroupedDocumentNotFound(KeyError):
    """Requested document is not present in the verified development bundle."""


def _series_equal(left: pd.Series, right: pd.Series) -> bool:
    if not left.index.equals(right.index):
        return False
    if left.dtype == object or right.dtype == object:
        return left.tolist() == right.tolist()
    return bool(np.array_equal(left.to_numpy(), right.to_numpy()))


def _assert_metric(actual: dict, expected: dict, context: str) -> None:
    if set(actual) != set(expected):
        raise ValueError(f"Frozen metric fields differ: {context}")
    for key, wanted in expected.items():
        observed = actual[key]
        if isinstance(wanted, (int, bool)) or wanted is None:
            if observed != wanted:
                raise ValueError(f"Frozen metric differs: {context}/{key}")
        elif isinstance(wanted, (float, np.floating)):
            if observed is None or not np.isclose(float(observed), float(wanted), rtol=0, atol=1e-12):
                raise ValueError(f"Frozen metric differs: {context}/{key}")
        elif isinstance(wanted, (list, tuple)):
            if observed is None or len(observed) != len(wanted) or not np.allclose(observed, wanted, rtol=0, atol=1e-12):
                raise ValueError(f"Frozen metric differs: {context}/{key}")
        else:
            raise ValueError(f"Unsupported frozen metric value: {context}/{key}")


class GroupedReview:
    """Serve verified DEV-only nested predictions and model-reproducible evidence."""

    def __init__(self, root, output=None):
        self.root = Path(root).resolve()
        self.output = Path(output).resolve() if output is not None else self.root / "outputs" / "erpsim_grouped_v6_complete"
        self._loaded = False
        self._model_cache = {}

    def _verify_and_load(self):
        # Verify on every public request. A partial or changed bundle never
        # falls back to a previous version or to cached, unverified files.
        report = verify_bundle(self.root, self.output)
        if report.get("version") != VERSION or report.get("evaluation_kind") != "external_publisher_labels_erpsim_simulation":
            raise ValueError("Grouped v6 bundle identity or label provenance differs")
        if hasattr(self, "report") and self.report.get("analysis_id") != report.get("analysis_id"):
            raise ValueError("Cached grouped v6 analysis identity differs")
        if not self._loaded:
            self._load_artifacts(report)
        elif self.report != report:
            raise ValueError("Cached grouped v6 report differs from verified bundle")

    def _load_artifacts(self, report):
        if report.get("candidates") != CANDIDATES or report.get("learner_specs") != SPECS:
            raise ValueError("Grouped v6 candidate set or learner specifications differ")
        if report.get("protocol", {}).get("outer_folds") != 3:
            raise ValueError("Grouped v6 outer fold protocol differs")
        selected = report.get("selected_model")
        thresholds = report.get("thresholds")
        if selected not in CANDIDATES or not isinstance(thresholds, dict) or set(thresholds) != set(CANDIDATES):
            raise ValueError("Grouped v6 deployment selection is invalid")
        for value in thresholds.values():
            if not np.isfinite(value) or not 0 <= float(value) <= 1:
                raise ValueError("Grouped v6 deployment threshold is invalid")

        truth = pd.read_parquet(self.output / "development_truth.parquet")
        groups_frame = pd.read_parquet(self.output / "groups.parquet")
        relation = pd.read_parquet(self.output / "development_relational_features.parquet")
        nested = pd.read_parquet(self.output / "nested_predictions.parquet")
        candidate_scores = pd.read_parquet(self.output / "outer_candidate_oof.parquet")
        candidate_decisions = pd.read_parquet(self.output / "candidate_nested_decisions.parquet")
        if truth.index.name != "document_id" or truth.index.has_duplicates or truth.empty:
            raise ValueError("Grouped v6 truth document index is invalid")
        required_truth = {"is_fraud", "source_rows", "positive_source_rows", "positive_scenarios"}
        if not required_truth.issubset(truth.columns) or truth.is_fraud.isna().any():
            raise ValueError("Grouped v6 truth schema is incomplete")
        truth = truth.sort_index()
        truth["positive_scenarios"] = truth.positive_scenarios.map(lambda value: list(value) if value is not None else [])
        truth["is_fraud"] = truth.is_fraud.astype(bool)
        if (truth.source_rows.isna().any() or truth.positive_source_rows.isna().any()
                or (truth.source_rows < 1).any() or (truth.positive_source_rows < 0).any()
                or (truth.positive_source_rows > truth.source_rows).any()):
            raise ValueError("Grouped v6 truth counts are invalid")

        if groups_frame.index.name not in {None, "document_id"} or not groups_frame.index.equals(truth.index):
            raise ValueError("Grouped v6 group/document alignment differs")
        groups_frame.index.name = "document_id"
        if list(groups_frame.columns) != ["group", "fold"] or groups_frame.group.isna().any() or groups_frame.fold.isna().any():
            raise ValueError("Grouped v6 group/fold schema is invalid")
        if set(groups_frame.fold.astype(int).unique()) != {0, 1, 2}:
            raise ValueError("Grouped v6 fold assignments are incomplete")
        if groups_frame.fold.astype(int).groupby(groups_frame.group).nunique().gt(1).any():
            raise ValueError("A raw document group spans outer folds")
        grouping = report.get("grouping", {})
        if grouping.get("groups_spanning_folds") != 0 or grouping.get("documents") != len(truth):
            raise ValueError("Frozen grouped split summary differs")

        expected_relation = report.get("relational_schema")
        if (not isinstance(expected_relation, list) or list(relation.columns) != expected_relation
                or list(relation.columns) != RELATIONAL_FEATURES or not relation.index.equals(truth.index)
                or relation.columns.has_duplicates or not all(pd.api.types.is_numeric_dtype(relation[c]) for c in relation)):
            raise ValueError("Grouped v6 relational feature schema/alignment differs")
        if {str(c).casefold() for c in relation.columns} & FORBIDDEN_FEATURE_NAMES:
            raise ValueError("Grouped v6 relational features contain labels or identity")

        if (not nested.index.equals(truth.index)
                or list(nested.columns) != ["score", "threshold", "flag", "fold", "model"]
                or not candidate_scores.index.equals(truth.index)
                or list(candidate_scores.columns) != CANDIDATES
                or not candidate_decisions.index.equals(truth.index)
                or list(candidate_decisions.columns) != [name + suffix for name in CANDIDATES for suffix in ("_flag", "_threshold")]):
            raise ValueError("Grouped v6 prediction schemas or document identities differ")
        for name in CANDIDATES:
            score = candidate_scores[name].to_numpy(dtype=float)
            threshold = candidate_decisions[name + "_threshold"].to_numpy(dtype=float)
            flags = candidate_decisions[name + "_flag"].to_numpy(dtype=bool)
            if (not np.isfinite(score).all() or ((score < 0) | (score > 1)).any()
                    or not np.isfinite(threshold).all() or ((threshold < 0) | (threshold > 1)).any()
                    or not np.array_equal(flags, score >= threshold)):
                raise ValueError(f"Grouped v6 candidate decisions do not reproduce: {name}")
        score = nested.score.to_numpy(dtype=float)
        threshold = nested.threshold.to_numpy(dtype=float)
        flag = nested.flag.to_numpy(dtype=bool)
        if (not np.isfinite(score).all() or ((score < 0) | (score > 1)).any()
                or not np.isfinite(threshold).all() or ((threshold < 0) | (threshold > 1)).any()
                or not np.array_equal(flag, score >= threshold)
                or not np.array_equal(nested.fold.to_numpy(dtype=int), groups_frame.fold.to_numpy(dtype=int))):
            raise ValueError("Grouped v6 primary nested predictions are invalid")

        choices = report.get("nested", {}).get("folds")
        if not isinstance(choices, list) or len(choices) != 3:
            raise ValueError("Grouped v6 outer selection records are incomplete")
        choices_by_fold = {int(choice.get("fold", -1)): choice for choice in choices}
        if set(choices_by_fold) != {0, 1, 2}:
            raise ValueError("Grouped v6 outer selection fold IDs differ")
        fold_ids = groups_frame.fold.astype(int)
        for fold in range(3):
            choice = choices_by_fold[fold]
            chosen = choice.get("selected_model")
            fold_rows = fold_ids.eq(fold)
            expected_thresholds = choice.get("thresholds", {})
            if chosen not in CANDIDATES or set(expected_thresholds) != set(CANDIDATES):
                raise ValueError("Grouped v6 fold selection is invalid")
            if not nested.loc[fold_rows, "model"].eq(chosen).all():
                raise ValueError("Nested model differs from its outer-fold selection")
            if not np.allclose(nested.loc[fold_rows, "threshold"].to_numpy(dtype=float),
                               float(expected_thresholds[chosen]), rtol=0, atol=1e-12):
                raise ValueError("Nested threshold differs from its outer-fold selection")
            for candidate in CANDIDATES:
                expected = float(expected_thresholds[candidate])
                got = candidate_decisions.loc[fold_rows, candidate + "_threshold"].to_numpy(dtype=float)
                if not np.allclose(got, expected, rtol=0, atol=1e-12):
                    raise ValueError(f"Candidate fold threshold differs: {candidate}/{fold}")
            chosen_score = candidate_scores.loc[fold_rows, chosen].to_numpy(dtype=float)
            if not np.allclose(nested.loc[fold_rows, "score"].to_numpy(dtype=float), chosen_score, rtol=0, atol=1e-12):
                raise ValueError("Nested score differs from selected outer candidate")

        groups = groups_frame.group
        expected_nested = decision_metrics(truth.is_fraud, nested.flag, groups)
        _assert_metric(report.get("nested", {}).get("metrics", {}), expected_nested, "nested")
        candidate_metrics = report.get("candidate_nested_metrics", {})
        if set(candidate_metrics) != set(CANDIDATES):
            raise ValueError("Grouped v6 candidate metrics are incomplete")
        for name in CANDIDATES:
            actual = decision_metrics(truth.is_fraud, candidate_decisions[name + "_flag"], groups)
            _assert_metric(candidate_metrics[name], actual, name)

        # Rebuild development labels from the authorized development runs only.
        source = pd.concat([load_run(self.root / "data/erpsim/raw", name)[0] for name in DEVELOPMENT], ignore_index=True)
        expected_truth = document_truth(source).sort_index()
        expected_truth["positive_scenarios"] = expected_truth.positive_scenarios.map(list)
        if not expected_truth.index.equals(truth.index):
            raise ValueError("Grouped v6 development source/truth document coverage differs")
        for field in ("is_fraud", "source_rows", "positive_source_rows", "positive_scenarios"):
            if not _series_equal(expected_truth[field], truth[field]):
                raise ValueError(f"Grouped v6 development truth differs from source: {field}")

        self.report = report
        self.truth = truth
        self.groups_frame = groups_frame.assign(fold=groups_frame.fold.astype(int))
        self.groups = groups
        self.relation = relation
        self.nested = nested.assign(flag=flag, fold=fold_ids.to_numpy(), model=nested.model.astype(str))
        self.candidate_scores = candidate_scores
        self.candidate_decisions = candidate_decisions.assign(**{
            name + "_flag": candidate_decisions[name + "_flag"].astype(bool) for name in CANDIDATES
        })
        self.source = source
        self._loaded = True

    def _resolve(self, model):
        if model == "selected":
            return model
        if not isinstance(model, str) or model not in CANDIDATES:
            raise ValueError("Unknown grouped v6 candidate")
        return model

    def _prediction_frame(self, model):
        if model == "selected":
            data = self.nested[["score", "threshold", "flag", "fold", "model"]].copy()
            return data
        data = pd.DataFrame(index=self.truth.index)
        data["score"] = self.candidate_scores[model]
        data["threshold"] = self.candidate_decisions[model + "_threshold"]
        data["flag"] = self.candidate_decisions[model + "_flag"].astype(bool)
        data["fold"] = self.groups_frame.fold
        data["model"] = model
        return data

    def report_payload(self):
        self._verify_and_load()
        payload = deepcopy(self.report)
        payload["scope_note"] = SCOPE_NOTE
        payload["candidates"] = list(CANDIDATES)
        return clean(payload)

    def examples(self, outcome, page, page_size, model="selected"):
        self._verify_and_load()
        if outcome not in OUTCOME_VALUES or isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise ValueError("Invalid grouped v6 outcome or page")
        if isinstance(page_size, bool) or not isinstance(page_size, int) or not 1 <= page_size <= 100:
            raise ValueError("Invalid grouped v6 page size")
        model = self._resolve(model)
        predictions = self._prediction_frame(model)
        labels = self.truth.is_fraud
        outcomes = np.where(labels, np.where(predictions.flag, "tp", "fn"), np.where(predictions.flag, "fp", "tn"))
        data = self.truth.copy()
        data["score"] = predictions.score
        data["threshold"] = predictions.threshold
        data["flag"] = predictions.flag.astype(bool)
        data["outcome"] = outcomes
        data["fold"] = predictions.fold.astype(int)
        data["model"] = predictions.model.astype(str)
        data = data.loc[data.outcome.eq(outcome)].reset_index(names="document_id")
        data = data.sort_values(["score", "document_id"], ascending=[False, True], kind="stable")
        items = data.iloc[(page - 1) * page_size:page * page_size][[
            "document_id", "score", "threshold", "flag", "outcome", "is_fraud",
            "positive_scenarios", "source_rows", "positive_source_rows", "model", "fold",
        ]]
        return clean({"analysis_id": self.report["analysis_id"], "model": model,
            "experiment_selected_model": self.report["selected_model"], "outcome": outcome,
            "total": len(data), "page": page, "pages": max(1, (len(data) + page_size - 1) // page_size),
            "page_size": page_size, "items": items.to_dict("records")})

    def _model_for(self, fold, candidate, inputs):
        key = (int(fold), candidate)
        if key in self._model_cache:
            return self._model_cache[key]
        path = self.output / f"outer_{fold}_{candidate}.joblib"
        model = joblib.load(path)
        spec = SPECS[candidate]
        choices = {int(choice["fold"]): choice for choice in self.report["nested"]["folds"]}
        train_ids = self.truth.index[self.groups_frame.fold.ne(fold)]
        train_positives = int(self.truth.loc[train_ids, "is_fraud"].sum())
        if (not isinstance(model, DocumentLearner) or model.name != spec["learner"]
                or model.columns != list(inputs.columns) or model.training_rows != len(train_ids)
                or model.training_positives != train_positives
                or model.feature_schema.get("columns") != model.columns
                or model.feature_schema.get("categorical") != model.categorical
                or not set(model.categorical).issubset(inputs.columns)):
            raise ValueError("Grouped v6 outer model identity, training population or schema differs")
        expected_params = PARAMETERS[model.name]["params"]
        fitted = model.model.get_params()
        if any(fitted.get(name) != value for name, value in expected_params.items()):
            raise ValueError("Grouped v6 outer estimator parameters differ")
        if int(choices[fold]["fold"]) != fold:
            raise ValueError("Grouped v6 outer model fold differs")
        self._model_cache[key] = model
        return model

    def evidence(self, document_id, model="selected"):
        self._verify_and_load()
        if document_id not in self.truth.index:
            raise GroupedDocumentNotFound(document_id)
        model = self._resolve(model)
        prediction = self._prediction_frame(model).loc[document_id]
        candidate = str(prediction.model)
        fold = int(prediction.fold)
        validation_path = self.output / f"outer_{fold}_validation_source.parquet"
        source_features = pd.read_parquet(validation_path)
        validation_ids = self.truth.index[self.groups_frame.fold.eq(fold)]
        if not source_features.index.equals(validation_ids):
            raise ValueError("Outer validation source-feature identities differ")
        source_features = source_features.loc[[document_id]]
        spec = SPECS[candidate]
        model_inputs = inputs_for(source_features, self.relation, spec)
        fitted = self._model_for(fold, candidate, model_inputs)
        actual_scores = np.asarray(fitted.scores(model_inputs), dtype=float)
        if (actual_scores.shape != (1,) or not np.isfinite(actual_scores).all()
                or not np.isclose(actual_scores[0], float(prediction.score), rtol=0, atol=1e-12)):
            raise ValueError("Grouped v6 outer model score does not reproduce")
        threshold = float(prediction.threshold)
        flag = bool(actual_scores[0] >= threshold)
        if flag != bool(prediction.flag):
            raise ValueError("Grouped v6 document flag differs from frozen fold threshold")

        attribution = explain(fitted, model_inputs, float(actual_scores[0]))
        forbidden = {str(column).removeprefix("src_").casefold() for column in model_inputs.columns} & FORBIDDEN_FEATURE_NAMES
        if forbidden:
            raise ValueError("Grouped v6 model input contains label or document identity")
        feature_values = model_inputs.iloc[0].to_dict()
        truth_row = self.truth.loc[document_id]
        rows = self.source.loc[self.source.document_id.eq(document_id)].sort_values("source_row", kind="stable").copy()
        if len(rows) != int(truth_row.source_rows):
            raise ValueError("Grouped v6 source-row coverage differs from document truth")
        aliases = {"general_ledger": "general ledger account", "account_type": "account type",
                   "total_stock": "total stock"}
        for alias, original in aliases.items():
            if original in rows.columns:
                rows[alias] = rows[original]
        source_rows = rows.head(100).to_dict("records")
        candidate_scores = {}
        for name in CANDIDATES:
            candidate_prediction = self._prediction_frame(name).loc[document_id]
            candidate_scores[name] = {
                "score": float(candidate_prediction.score),
                "threshold": float(candidate_prediction.threshold),
                "flag": bool(candidate_prediction.flag),
            }
        outcome = "tp" if truth_row.is_fraud and flag else "fn" if truth_row.is_fraud else "fp" if flag else "tn"
        return clean({
            "analysis_id": self.report["analysis_id"], "document_id": document_id,
            "model": candidate, "selected_model": candidate,
            "experiment_selected_model": self.report["selected_model"], "fold": fold,
            "score": float(actual_scores[0]), "threshold": threshold, "flag": flag,
            "is_fraud": bool(truth_row.is_fraud), "outcome": outcome,
            "positive_scenarios": list(truth_row.positive_scenarios), "model_scores": candidate_scores,
            "model_input_unit": "document", "pooling": "document", "pooling_rule": "document",
            "focus_record_id": None, "contributing_record_ids": [],
            "feature_values": feature_values, "model_attribution": attribution,
            "source_row_count": int(len(rows)), "source_rows_total": int(len(rows)),
            "source_rows": source_rows, "scope_note": SCOPE_NOTE,
            "limitations": list(self.report.get("limitations", [])),
        })
