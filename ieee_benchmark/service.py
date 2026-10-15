"""Verified browsing and native component evidence for the IEEE-CIS holdout."""
from __future__ import annotations

from copy import deepcopy
from numbers import Integral, Real
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from labeled_erp.service import clean
from payment_benchmark.recall_policy_v2 import MODES, evaluate_policy
from .integrity import verify as verify_bundle
from .models import CANDIDATES, ENSEMBLES, PARAMETERS, IeeeLearner, ensemble_scores

VERSION = "ieee_real_recall_v1"
DEFAULT_OUTPUT = "outputs/ieee_real_recall_v1"
OUTCOMES = {"all", "tp", "fp", "fn", "tn"}
SCOPE_NOTE = (
    "Bağımsız gerçek Vesta e-ticaret ödemesi testi; ERP muhasebe başarısı veya "
    "Türk mevzuatı doğrulaması değildir. Skorlar kalibre edilmiş olasılık değildir."
)
ENSEMBLE_NOTE = (
    "Birleşik skor sabit bileşenlerin ortalaması veya maksimumudur. Her bileşenin "
    "TreeSHAP katkıları kendi raw log-odds marjını açıklar; bu marjlar birleşik skor "
    "için tek bir toplamsal SHAP açıklaması oluşturmaz. Katkılar nedensel veya hukuki kanıt değildir."
)


class IeeeRowNotFound(LookupError):
    """The requested source row is outside the verified final holdout."""


def _metric_equal(actual, expected, context):
    if not isinstance(actual, dict) or set(actual) != set(expected):
        raise ValueError("IEEE metric fields differ: " + context)
    for key, wanted in expected.items():
        observed = actual[key]
        if isinstance(wanted, (bool, int)) or wanted is None:
            equal = observed == wanted
        elif isinstance(wanted, float):
            equal = (isinstance(observed, Real) and not isinstance(observed, bool)
                     and np.isfinite(observed) and np.isclose(observed, wanted, rtol=0, atol=1e-12))
        elif isinstance(wanted, (list, tuple)):
            equal = (isinstance(observed, (list, tuple)) and len(observed) == len(wanted)
                     and np.allclose(observed, wanted, rtol=0, atol=1e-12))
        else:
            raise ValueError("Unsupported IEEE metric value: " + context + "/" + key)
        if not equal:
            raise ValueError("IEEE metric differs: " + context + "/" + key)


def _cutoff(selection, expected_model=None):
    if not isinstance(selection, dict):
        raise ValueError("IEEE policy selection is missing")
    name, threshold = selection.get("model"), selection.get("threshold")
    if name not in [*CANDIDATES, *ENSEMBLES] or expected_model is not None and name != expected_model:
        raise ValueError("IEEE policy model differs")
    if (isinstance(threshold, (bool, np.bool_)) or not isinstance(threshold, Real)
            or not np.isfinite(threshold) or not 0 <= threshold <= 1):
        raise ValueError("IEEE policy threshold is invalid")
    return name, float(threshold)


class IeeeReview:
    """Read frozen examples; every public request verifies current source bytes."""

    def __init__(self, root, output=None):
        self.root = Path(root).resolve()
        self.output = Path(output).resolve() if output is not None else self.root / DEFAULT_OUTPUT
        self._loaded = False
        self._model_cache = {}

    def _verify_and_load(self):
        report = verify_bundle(self.root, self.output)
        if (report.get("version") != VERSION
                or report.get("evaluation_kind") != "independent_real_ieee_forward_time_holdout"
                or report.get("erp_performance") is not None or report.get("legal_compliance") is not None
                or report.get("system2_used") is not False):
            raise ValueError("IEEE experiment identity or scope differs")
        if self._loaded:
            if self.report != report:
                raise ValueError("Cached IEEE report differs from verified bundle")
            return
        self._load_artifacts(report)

    def _load_artifacts(self, report):
        names = [*CANDIDATES, *ENSEMBLES]
        if report.get("candidates") != names or report.get("primary_policy") != "balanced80":
            raise ValueError("IEEE candidate set or primary policy differs")
        selections, candidate_selections = report.get("selections"), report.get("candidate_validation_selections")
        if (not isinstance(selections, dict) or set(selections) != set(MODES)
                or not isinstance(candidate_selections, dict) or set(candidate_selections) != set(names)):
            raise ValueError("IEEE policy selections are incomplete")
        for mode in MODES:
            _cutoff(selections[mode])
        for name in names:
            if not isinstance(candidate_selections[name], dict) or set(candidate_selections[name]) != set(MODES):
                raise ValueError("IEEE candidate policies are incomplete")
            for mode in MODES:
                _cutoff(candidate_selections[name][mode], name)

        truth = pd.read_parquet(self.output / "test_truth.parquet")
        features = pd.read_parquet(self.output / "test_features.parquet")
        scores = pd.read_parquet(self.output / "test_scores.parquet")
        if (truth.empty or truth.index.name != "row_id" or isinstance(truth.index, pd.MultiIndex)
                or truth.index.has_duplicates or truth.index.hasnans
                or not pd.api.types.is_integer_dtype(truth.index.dtype)
                or (truth.index < 0).any() or list(truth.columns) != ["TransactionDT", "isFraud"]):
            raise ValueError("IEEE test truth schema or source row IDs differ")
        if (not pd.api.types.is_numeric_dtype(truth.isFraud.dtype)
                or pd.api.types.is_bool_dtype(truth.isFraud.dtype)
                or not np.isin(truth.isFraud.to_numpy(), [0, 1]).all()):
            raise ValueError("IEEE test labels must be numeric binary values")
        times = truth.TransactionDT.to_numpy(dtype=float)
        if not np.isfinite(times).all() or (times < 0).any():
            raise ValueError("IEEE test timing is invalid")
        schema = report.get("feature_schema", {})
        columns, categorical = schema.get("columns"), schema.get("categorical")
        if (not isinstance(columns, list) or not columns or len(columns) != len(set(columns))
                or set(columns) & {"isFraud", "TransactionID", "TransactionDT"}
                or not isinstance(categorical, list) or len(categorical) != len(set(categorical))
                or not set(categorical).issubset(columns)
                or list(features.columns) != columns or not features.index.equals(truth.index)):
            raise ValueError("IEEE test feature schema or row alignment differs")
        for name in columns:
            if name in categorical:
                if features[name].isna().any() or not features[name].map(lambda value: isinstance(value, str)).all():
                    raise ValueError("IEEE categorical model input differs: " + name)
            elif (not pd.api.types.is_numeric_dtype(features[name].dtype)
                    or np.isinf(features[name].to_numpy(dtype=float)).any()):
                raise ValueError("IEEE numeric model input differs: " + name)
        if not scores.index.equals(truth.index) or list(scores.columns) != names:
            raise ValueError("IEEE test score schema or row alignment differs")
        values = scores.to_numpy(dtype=float)
        if not np.isfinite(values).all() or ((values < 0) | (values > 1)).any():
            raise ValueError("IEEE test score values are invalid")
        recombined = ensemble_scores(scores.loc[:, CANDIDATES])
        if not np.allclose(values, recombined.to_numpy(dtype=float), rtol=0, atol=1e-12):
            raise ValueError("IEEE saved ensemble scores do not reproduce fixed components")
        selected_metrics, candidate_metrics = report.get("test_metrics"), report.get("candidate_test_metrics")
        if (not isinstance(selected_metrics, dict) or set(selected_metrics) != set(MODES)
                or not isinstance(candidate_metrics, dict) or set(candidate_metrics) != set(names)):
            raise ValueError("IEEE final test metrics are incomplete")
        for mode in MODES:
            name, threshold = _cutoff(selections[mode])
            _metric_equal(selected_metrics[mode], evaluate_policy(truth.isFraud, scores[name], threshold), mode)
        for name in names:
            if not isinstance(candidate_metrics[name], dict) or set(candidate_metrics[name]) != set(MODES):
                raise ValueError("IEEE candidate test metrics are incomplete")
            for mode in MODES:
                _, threshold = _cutoff(candidate_selections[name][mode], name)
                _metric_equal(candidate_metrics[name][mode], evaluate_policy(truth.isFraud, scores[name], threshold), name + "/" + mode)
        summary = report.get("split_summary", {})
        if (summary.get("rows", {}).get("test") != len(truth)
                or summary.get("positives", {}).get("test") != int(truth.isFraud.sum())):
            raise ValueError("IEEE final test population differs from frozen split")
        self.report, self.truth, self.features, self.scores = deepcopy(report), truth, features, scores
        self._loaded = True

    def _resolve(self, mode, model):
        if mode not in MODES:
            raise ValueError("Unknown IEEE policy mode")
        if model == "selected":
            return _cutoff(self.report["selections"][mode])
        if not isinstance(model, str) or model not in self.report["candidates"]:
            raise ValueError("Unknown IEEE model")
        return _cutoff(self.report["candidate_validation_selections"][model][mode], model)

    def report_payload(self):
        self._verify_and_load()
        return clean({**deepcopy(self.report), "scope_note": SCOPE_NOTE, "ensemble_note": ENSEMBLE_NOTE})

    def examples(self, outcome="all", page=1, page_size=20, mode="balanced80", model="selected"):
        self._verify_and_load()
        name, threshold = self._resolve(mode, model)
        if (outcome not in OUTCOMES or isinstance(page, bool) or not isinstance(page, Integral) or page < 1):
            raise ValueError("Invalid IEEE outcome or page")
        if isinstance(page_size, bool) or not isinstance(page_size, Integral) or not 1 <= page_size <= 50:
            raise ValueError("Invalid IEEE page size")
        values, labels = self.scores[name].to_numpy(dtype=float), self.truth.isFraud.to_numpy(dtype=bool)
        flags = values >= threshold
        outcomes = np.where(labels, np.where(flags, "tp", "fn"), np.where(flags, "fp", "tn"))
        positions = np.flatnonzero(outcomes == outcome) if outcome != "all" else np.arange(len(values))
        positions = positions[np.lexsort((self.truth.index.to_numpy()[positions], -values[positions]))]
        total = len(positions)
        items = []
        for pos in positions[(page - 1) * page_size:page * page_size]:
            item = {"row_id": self.truth.index[pos], "TransactionDT": float(self.truth.TransactionDT.iloc[pos]),
                    "truth": bool(labels[pos]), "score": float(values[pos]), "threshold": threshold,
                    "flag": bool(flags[pos]), "outcome": str(outcomes[pos])}
            if "TransactionAmt" in self.features:
                item["TransactionAmt"] = self.features.TransactionAmt.iloc[pos]
            items.append(item)
        return clean({"analysis_id": self.report["analysis_id"], "mode": mode, "model": name,
                      "outcome": outcome, "total": total, "page": page, "page_size": page_size,
                      "pages": max(1, (total + page_size - 1) // page_size), "threshold": threshold, "items": items})

    def _model_for(self, name):
        if name in self._model_cache:
            return self._model_cache[name]
        model = joblib.load(self.output / (name + ".joblib"))
        schema = self.report["feature_schema"]
        summary = self.report["split_summary"]
        if (not isinstance(model, IeeeLearner) or model.name != name or model.columns != schema["columns"]
                or model.categorical != schema["categorical"]
                or model.training_rows != summary["rows"]["train"]
                or model.training_positives != summary["positives"]["train"]):
            raise ValueError("IEEE fitted model identity, population or schema differs")
        params = model.model.get_params()
        if any(params.get(key) != value for key, value in PARAMETERS[name]["params"].items()):
            raise ValueError("IEEE fitted estimator parameters differ")
        self._model_cache[name] = model
        return model

    def evidence(self, row_id, mode="balanced80", model="selected"):
        self._verify_and_load()
        name, threshold = self._resolve(mode, model)
        if isinstance(row_id, bool) or not isinstance(row_id, Integral):
            raise ValueError("IEEE source row ID must be an integer")
        if row_id not in self.truth.index:
            raise IeeeRowNotFound(row_id)
        row = self.features.loc[[row_id]]
        components = list(ENSEMBLES[name]) if name in ENSEMBLES else [name]
        attributions, component_scores = [], []
        for component in components:
            fitted = self._model_for(component)
            actual = np.asarray(fitted.scores(row), dtype=float)
            saved = float(self.scores.loc[row_id, component])
            if (actual.shape != (1,) or not np.isfinite(actual).all() or not 0 <= actual[0] <= 1
                    or not np.isclose(actual[0], saved, rtol=0, atol=1e-12)):
                raise ValueError("IEEE fitted component score does not reproduce saved prediction")
            attribution = fitted.explain(row, saved)
            component_scores.append(float(actual[0]))
            attributions.append({"model": component, "score": float(actual[0]), "attribution": attribution})
        score = float(np.mean(component_scores)) if name == "mean_all" else float(np.max(component_scores))
        if not np.isclose(score, float(self.scores.loc[row_id, name]), rtol=0, atol=1e-12):
            raise ValueError("IEEE reconstructed score does not reproduce saved prediction")
        flag, truth = bool(score >= threshold), bool(self.truth.loc[row_id, "isFraud"])
        outcome = "tp" if truth and flag else "fn" if truth else "fp" if flag else "tn"
        return clean({"analysis_id": self.report["analysis_id"], "row_id": row_id, "mode": mode, "model": name,
                      "TransactionDT": self.truth.loc[row_id, "TransactionDT"], "score": score,
                      "threshold": threshold, "flag": flag, "truth": truth, "outcome": outcome,
                      "feature_values": row.iloc[0].to_dict(), "model_attributions": attributions,
                      "ensemble_rule": "fixed_equal_mean" if name == "mean_all" else "fixed_maximum" if name == "max_all" else None,
                      "ensemble_note": ENSEMBLE_NOTE if name in ENSEMBLES else None,
                      "scope_note": SCOPE_NOTE, "limitations": list(self.report.get("limitations", []))})
