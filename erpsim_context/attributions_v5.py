"""Native tree-SHAP evidence for frozen ERPsim v5 document learners."""
from __future__ import annotations

import numpy as np
import pandas as pd
from catboost import Pool
from scipy.special import expit
from xgboost import DMatrix

from .models_v5 import PARAMETERS, DocumentLearner


METHOD = "native_tree_shap"
NOTES = [
    "Katkılar bu modelin skorunu açıklar; nedensellik veya hukuki ihlal kanıtı değildir.",
    "Skor kalibre edilmiş hile olasılığı değildir.",
    "XGBoost kategorilerinin one-hot katkıları özgün özellik altında toplanır; bunlar yeniden hesaplanmış grup Shapley değerleri değildir.",
]


def _python_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value


def _one_row(values, n_features, engine):
    array = np.asarray(values, dtype=float)
    if array.ndim == 1:
        array = array.reshape(1, -1)
    if array.shape != (1, n_features) or not np.isfinite(array).all():
        raise ValueError(f"Invalid {engine} TreeSHAP output shape or values")
    return array[0]


def _native_values(model: DocumentLearner, document: pd.DataFrame, prepared: pd.DataFrame):
    name = model.name
    engine = PARAMETERS.get(name, {}).get("engine")
    if engine == "catboost":
        pool = Pool(prepared, cat_features=model.categorical)
        raw_values = model.model.get_feature_importance(pool, type="ShapValues", thread_count=2)
        values = _one_row(raw_values, len(model.columns) + 1, engine)
        raw_margin = np.asarray(model.model.predict(prepared, prediction_type="RawFormulaVal"), dtype=float).reshape(-1)
        contributions = values[:-1]
        base_value = float(values[-1])
    elif engine == "lightgbm":
        transformed = model._features_for_score(document)
        raw_values = model.model.booster_.predict(transformed, pred_contrib=True, raw_score=True)
        values = _one_row(raw_values, len(model.columns) + 1, engine)
        contributions = values[:-1]
        base_value = float(values[-1])
        raw_margin = np.asarray(model.model.booster_.predict(transformed, raw_score=True), dtype=float).reshape(-1)
    elif engine == "xgboost":
        transformed = model._features_for_score(document)
        booster = model.model.get_booster()
        dmatrix = DMatrix(transformed, nthread=2)
        # XGBoost returns raw-margin SHAP contributions when pred_contribs is
        # enabled; output_margin is a mutually exclusive prediction mode.
        raw_values = booster.predict(dmatrix, pred_contribs=True)
        expanded = np.asarray(raw_values, dtype=float)
        if expanded.ndim == 1:
            expanded = expanded.reshape(1, -1)
        if expanded.ndim != 2 or expanded.shape[0] != 1 or not np.isfinite(expanded).all():
            raise ValueError("Invalid xgboost TreeSHAP output shape or values")
        categories = model.encoder.named_transformers_["categorical"].categories_ if model.encoder is not None else []
        onehot_width = sum(len(values) for values in categories)
        expected_width = onehot_width + len(model.numeric)
        if expanded.shape[1] != expected_width + 1:
            raise ValueError("XGBoost TreeSHAP feature width differs from the frozen encoder")
        raw_margin = np.asarray(booster.predict(dmatrix, output_margin=True), dtype=float).reshape(-1)
        onehot_values = expanded[0, :onehot_width]
        numeric_values = expanded[0, onehot_width:-1]
        grouped = {}
        offset = 0
        for column, values in zip(model.categorical, categories):
            end = offset + len(values)
            grouped[column] = float(onehot_values[offset:end].sum())
            offset = end
        grouped.update({column: float(value) for column, value in zip(model.numeric, numeric_values)})
        contributions = np.asarray([grouped[column] for column in model.columns], dtype=float)
        base_value = float(expanded[0, -1])
    else:
        raise ValueError("Unsupported v5 learner for native TreeSHAP")

    raw_margin = _one_row(raw_margin, 1, engine)[0]
    if len(contributions) != len(model.columns) or not np.isfinite(contributions).all():
        raise ValueError("TreeSHAP contributions differ from the original feature schema")
    return float(raw_margin), base_value, np.asarray(contributions, dtype=float)


def explain(model: DocumentLearner, document: pd.DataFrame, expected_score: float, top_k: int = 12):
    """Explain one document with native tree contributions and verify additivity.

    No feature fitting, labels, reference computation, or model mutation occurs.
    """
    if not isinstance(model, DocumentLearner) or model.name not in PARAMETERS:
        raise TypeError("A fitted v5 DocumentLearner is required")
    if not isinstance(document, pd.DataFrame) or len(document) != 1 or not document.index.is_unique:
        raise ValueError("Exactly one document with a unique identity is required")
    if isinstance(top_k, bool) or not isinstance(top_k, (int, np.integer)) or top_k < 1:
        raise ValueError("top_k must be a positive integer")
    try:
        wanted_score = float(expected_score)
    except (TypeError, ValueError) as exc:
        raise ValueError("Expected score must be a finite probability") from exc
    if not np.isfinite(wanted_score) or not 0 <= wanted_score <= 1:
        raise ValueError("Expected score must be a finite probability")

    model._check_schema(document, fitting=False)
    prepared = model._prepare(document)
    raw_margin, base_value, values = _native_values(model, document, prepared)
    if not np.isfinite([raw_margin, base_value]).all():
        raise ValueError("TreeSHAP base value or raw margin is not finite")
    additivity_error = float(raw_margin - (base_value + float(values.sum())))
    if abs(additivity_error) > 1e-5:
        raise ValueError("Native TreeSHAP contributions do not add to the raw margin")

    scores = np.asarray(model.scores(document), dtype=float)
    if scores.shape != (1,) or not np.isfinite(scores).all() or not 0 <= scores[0] <= 1:
        raise ValueError("V5 model returned an invalid document score")
    if abs(float(scores[0]) - wanted_score) > 1e-6:
        raise ValueError("Expected score differs from the fitted v5 model")
    if abs(float(expit(raw_margin)) - float(scores[0])) > 1e-6:
        raise ValueError("TreeSHAP raw margin does not reproduce the positive-class score")

    order = sorted(range(len(model.columns)), key=lambda index: (-abs(values[index]), index))
    selected = order[:min(int(top_k), len(order))]
    selected_set = set(selected)
    contributions = [{
        "feature": model.columns[index],
        "value": _python_value(prepared.iloc[0][model.columns[index]]),
        "contribution": float(values[index]),
    } for index in selected]
    other = float(sum(values[index] for index in range(len(values)) if index not in selected_set))
    return {
        "method": METHOD,
        "unit": "raw_log_odds",
        "document_id": _python_value(document.index[0]),
        "base_value": base_value,
        "raw_margin": raw_margin,
        "score": float(scores[0]),
        "additivity_error": additivity_error,
        "other_contribution": other,
        "contributions": contributions,
        "notes": list(NOTES if PARAMETERS[model.name]["engine"] == "xgboost" else NOTES[:2]),
    }
