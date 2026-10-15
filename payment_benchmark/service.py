"""Verified report browsing and reproducible row-level evidence for card payments."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from erpsim_context.attributions_v5 import explain
from erpsim_context.models_v5 import CANDIDATES, PARAMETERS, DocumentLearner
from labeled_erp.service import clean

from .integrity import verify as verify_bundle
from .metrics import evaluate
from .pipeline import LIMITATIONS, VERSION
from .splits import FEATURE_COLUMNS


OUTCOME_VALUES = {"all", "tp", "fp", "fn", "tn"}
DEFAULT_OUTPUT = "outputs/card_payments_v1"
SCOPE_NOTE = (
    "Ayrı kredi kartı sahteciliği benchmark'ı. Sonuçlar ERP muhasebe başarısı veya mevzuat doğrulaması değildir."
)


class CardRowNotFound(LookupError):
    """Requested source row is not in the verified final test partition."""


def _assert_metric(actual: dict, expected: dict, context: str) -> None:
    if not isinstance(actual, dict) or set(actual) != set(expected):
        raise ValueError(f"Frozen payment metric fields differ: {context}")
    for key, wanted in expected.items():
        observed = actual[key]
        if isinstance(wanted, (int, bool)) or wanted is None:
            if observed != wanted:
                raise ValueError(f"Frozen payment metric differs: {context}/{key}")
        elif isinstance(wanted, (float, np.floating)):
            if observed is None or not np.isclose(float(observed), float(wanted), rtol=0, atol=1e-12):
                raise ValueError(f"Frozen payment metric differs: {context}/{key}")
        elif isinstance(wanted, (list, tuple)):
            if observed is None or len(observed) != len(wanted):
                raise ValueError(f"Frozen payment metric differs: {context}/{key}")
            if not np.allclose(observed, wanted, rtol=0, atol=1e-12):
                raise ValueError(f"Frozen payment metric differs: {context}/{key}")
        else:
            raise ValueError(f"Unsupported frozen payment metric value: {context}/{key}")


class PaymentReview:
    """Serve final-test examples and explanations from the verified payment bundle."""

    def __init__(self, root, output=None):
        self.root = Path(root).resolve()
        self.output = Path(output).resolve() if output is not None else self.root / DEFAULT_OUTPUT
        self._loaded = False
        self._model_cache = {}

    def _verify_and_load(self):
        report = verify_bundle(self.root, self.output)
        if (report.get("version") != VERSION
                or report.get("evaluation_kind") != "external_publisher_labels_real_card_transactions"):
            raise ValueError("Payment bundle identity or label provenance differs")
        if self._loaded:
            if self.report != report:
                raise ValueError("Cached payment report differs from verified bundle")
            return
        self._load_artifacts(report)

    def _load_artifacts(self, report):
        if report.get("candidates") != CANDIDATES:
            raise ValueError("Payment candidate set differs")
        if report.get("selected_model") not in CANDIDATES:
            raise ValueError("Payment selected model is invalid")
        thresholds = report.get("thresholds")
        if not isinstance(thresholds, dict) or set(thresholds) != set(CANDIDATES):
            raise ValueError("Payment thresholds are incomplete")
        for name, value in thresholds.items():
            if isinstance(value, bool) or not np.isfinite(value) or not 0 <= float(value) <= 1:
                raise ValueError(f"Payment threshold is invalid: {name}")

        truth = pd.read_parquet(self.output / "test_truth.parquet")
        features = pd.read_parquet(self.output / "test_features.parquet")
        predictions = pd.read_parquet(self.output / "test_predictions.parquet")
        expected_prediction_columns = [
            column for name in CANDIDATES for column in (name + "_score", name + "_flag")
        ]
        if (truth.index.name != "row_id" or truth.index.has_duplicates or truth.index.hasnans
                or list(truth.columns) != ["Time", "Class"] or truth.empty):
            raise ValueError("Payment test truth schema or row IDs are invalid")
        if (not features.index.equals(truth.index) or list(features.columns) != list(FEATURE_COLUMNS)
                or features.columns.has_duplicates):
            raise ValueError("Payment test feature schema or row alignment differs")
        if (not predictions.index.equals(truth.index)
                or list(predictions.columns) != expected_prediction_columns):
            raise ValueError("Payment prediction schema or row alignment differs")
        truth_values = truth["Class"].to_numpy()
        time_values = truth["Time"].to_numpy(dtype=float)
        if (not np.isin(truth_values, (0, 1)).all() or not np.isfinite(time_values).all()
                or (time_values < 0).any()):
            raise ValueError("Payment test truth values are invalid")
        feature_values = features.to_numpy(dtype=float)
        if not np.isfinite(feature_values).all():
            raise ValueError("Payment test features contain non-finite values")

        metrics = report.get("test_metrics")
        if not isinstance(metrics, dict) or set(metrics) != set(CANDIDATES):
            raise ValueError("Payment test metrics are incomplete")
        flags_by_candidate = {}
        for name in CANDIDATES:
            scores = predictions[name + "_score"].to_numpy(dtype=float)
            flags = predictions[name + "_flag"].to_numpy()
            if (not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any()
                    or not np.isin(flags, (False, True, 0, 1)).all()):
                raise ValueError(f"Payment saved predictions are invalid: {name}")
            flags = flags.astype(bool)
            threshold = float(thresholds[name])
            if not np.array_equal(flags, scores >= threshold):
                raise ValueError(f"Payment saved decisions do not reproduce: {name}")
            expected = evaluate(truth_values, scores, threshold)
            _assert_metric(metrics[name], expected, name)
            flags_by_candidate[name] = flags

        if report.get("erp_performance") is not None or report.get("legal_compliance") is not None:
            raise ValueError("Card results cannot be presented as ERP or legal validation")
        self.report = report
        self.truth = truth
        self.features = features
        self.predictions = predictions
        self.flags = flags_by_candidate
        self._loaded = True

    def _resolve(self, model):
        if model == "selected":
            return self.report["selected_model"]
        if not isinstance(model, str) or model not in CANDIDATES:
            raise ValueError("Unknown payment candidate")
        return model

    def report_payload(self):
        self._verify_and_load()
        payload = deepcopy(self.report)
        payload["scope_note"] = SCOPE_NOTE
        payload["candidates"] = list(CANDIDATES)
        return clean(payload)

    def examples(self, outcome, page, page_size, model="selected"):
        self._verify_and_load()
        if (outcome not in OUTCOME_VALUES or isinstance(page, bool)
                or not isinstance(page, int) or page < 1):
            raise ValueError("Invalid payment outcome or page")
        if (isinstance(page_size, bool) or not isinstance(page_size, int)
                or not 1 <= page_size <= 50):
            raise ValueError("Invalid payment page size")
        candidate = self._resolve(model)
        scores = self.predictions[candidate + "_score"].to_numpy(dtype=float)
        flags = self.flags[candidate]
        labels = self.truth["Class"].to_numpy(dtype=bool)
        outcomes = np.where(labels, np.where(flags, "tp", "fn"), np.where(flags, "fp", "tn"))
        positions = np.arange(len(self.truth))
        if outcome != "all":
            positions = positions[outcomes == outcome]
        # Deterministic ordering makes page boundaries stable across requests.
        order = np.lexsort((self.truth.index.to_numpy()[positions], -scores[positions]))
        positions = positions[order]
        total = len(positions)
        selected_positions = positions[(page - 1) * page_size:page * page_size]
        items = []
        for pos in selected_positions:
            row_id = self.truth.index[pos]
            items.append({
                "row_id": row_id,
                "Time": float(self.truth.iloc[pos]["Time"]),
                "Amount": float(self.features.iloc[pos]["Amount"]),
                "truth": bool(labels[pos]),
                "score": float(scores[pos]),
                "flag": bool(flags[pos]),
                "outcome": str(outcomes[pos]),
                "model": candidate,
            })
        return clean({
            "analysis_id": self.report["analysis_id"], "model": candidate,
            "experiment_selected_model": self.report["selected_model"],
            "outcome": outcome, "total": total, "page": page,
            "pages": max(1, (total + page_size - 1) // page_size),
            "page_size": page_size, "items": items,
        })

    def _model_for(self, candidate):
        if candidate in self._model_cache:
            return self._model_cache[candidate]
        model = joblib.load(self.output / f"final_{candidate}.joblib")
        train_features = pd.read_parquet(self.output / "train_features.parquet")
        train_truth = pd.read_parquet(self.output / "train_truth.parquet")
        if (train_features.index.name != "row_id" or train_features.index.has_duplicates
                or list(train_features.columns) != list(FEATURE_COLUMNS)
                or train_truth.index.name != "row_id" or not train_truth.index.equals(train_features.index)
                or list(train_truth.columns) != ["Class"]
                or not np.isin(train_truth["Class"].to_numpy(), (0, 1)).all()):
            raise ValueError("Payment training population schema or alignment differs")
        if (not isinstance(model, DocumentLearner) or model.name != candidate
                or model.columns != list(FEATURE_COLUMNS) or model.categorical
                or model.training_rows != len(train_features)
                or model.training_positives != int(train_truth["Class"].sum())
                or model.feature_schema.get("columns") != list(FEATURE_COLUMNS)
                or model.feature_schema.get("categorical") != []):
            raise ValueError("Payment model identity, training population or schema differs")
        fitted = model.model.get_params()
        expected_params = PARAMETERS[candidate]["params"]
        if any(fitted.get(key) != value for key, value in expected_params.items()):
            raise ValueError("Payment estimator parameters differ")
        self._model_cache[candidate] = model
        return model

    def evidence(self, row_id, model="selected"):
        self._verify_and_load()
        candidate = self._resolve(model)
        if row_id not in self.truth.index:
            raise CardRowNotFound(row_id)
        saved_score = float(self.predictions.loc[row_id, candidate + "_score"])
        threshold = float(self.report["thresholds"][candidate])
        saved_flag = bool(self.flags[candidate][self.truth.index.get_loc(row_id)])
        model_object = self._model_for(candidate)
        row = self.features.loc[[row_id]]
        score = np.asarray(model_object.scores(row), dtype=float)
        if (score.shape != (1,) or not np.isfinite(score).all() or not 0 <= score[0] <= 1
                or not np.isclose(score[0], saved_score, rtol=0, atol=1e-12)):
            raise ValueError("Payment model score does not reproduce the frozen test prediction")
        flag = bool(score[0] >= threshold)
        if flag != saved_flag:
            raise ValueError("Payment row decision differs from the frozen threshold")
        attribution = explain(model_object, row, float(score[0]))
        truth = bool(self.truth.loc[row_id, "Class"])
        outcome = "tp" if truth and flag else "fn" if truth else "fp" if flag else "tn"
        return clean({
            "analysis_id": self.report["analysis_id"], "row_id": row_id,
            "model": candidate, "selected_model": candidate,
            "experiment_selected_model": self.report["selected_model"],
            "score": float(score[0]), "threshold": threshold, "flag": flag,
            "truth": truth, "outcome": outcome,
            "feature_values": row.iloc[0].to_dict(),
            "model_attribution": attribution,
            "scope_note": SCOPE_NOTE,
            "limitations": list(self.report.get("limitations", LIMITATIONS)),
        })
