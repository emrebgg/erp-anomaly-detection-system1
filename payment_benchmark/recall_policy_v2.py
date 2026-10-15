"""Predeclared validation-only operating points for the payment benchmark.

Each cutoff uses the rule ``score >= threshold``. An infeasible policy reports
its best F2 fallback explicitly; its name never implies the target was reached.
This module accepts no test split and performs no model fitting.
"""
from numbers import Real

import numpy as np
from sklearn.metrics import precision_recall_curve

from payment_benchmark.metrics import evaluate


MODES = ("precision90", "balanced80", "recall90")
MIN_TRUE_POSITIVES = 10


def _numeric_vector(values, name):
    try:
        original = np.asarray(values, dtype=object)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a numeric vector") from exc
    if original.ndim != 1 or not len(original):
        raise ValueError(f"{name} must be a nonempty numeric vector")
    if any(isinstance(value, (bool, np.bool_)) or not isinstance(value, Real)
           for value in original):
        raise ValueError(f"{name} must contain numeric values, excluding booleans")
    converted = original.astype(float)
    if not np.isfinite(converted).all():
        raise ValueError(f"{name} must be finite")
    return converted


def _inputs(labels, scores):
    # A Series carries row identity. Never silently discard a differing order,
    # a duplicate index, or partial alignment when both inputs provide identity.
    label_index, score_index = getattr(labels, "index", None), getattr(scores, "index", None)
    if callable(label_index):
        label_index = None
    if callable(score_index):
        score_index = None
    for index in (label_index, score_index):
        if index is not None and (not index.is_unique or index.hasnans):
            raise ValueError("Row indexes must be unique and nonmissing")
    if label_index is not None and score_index is not None and not label_index.equals(score_index):
        raise ValueError("Label and score indexes must align exactly")
    y, prediction = _numeric_vector(labels, "Labels"), _numeric_vector(scores, "Scores")
    if y.shape != prediction.shape:
        raise ValueError("Labels and scores must align exactly")
    if not np.isin(y, [0, 1]).all() or set(y) != {0, 1}:
        raise ValueError("Labels must be binary and contain both classes")
    if ((prediction < 0) | (prediction > 1)).any():
        raise ValueError("Scores must lie in [0, 1]")
    return y.astype(np.int8), prediction


def _mode(mode):
    if mode not in MODES:
        raise ValueError(f"Unknown policy mode: {mode!r}")


def evaluate_policy(labels, scores, threshold):
    """Full-population metrics at an already chosen cutoff, including F2."""
    y, prediction = _inputs(labels, scores)
    if (isinstance(threshold, (bool, np.bool_)) or not isinstance(threshold, Real)
            or not np.isfinite(threshold) or not 0 <= threshold <= 1):
        raise ValueError("Threshold must be a finite number in [0, 1]")
    metrics = evaluate(y, prediction, float(threshold))
    denominator = 5 * metrics["tp"] + 4 * metrics["fn"] + metrics["fp"]
    metrics["f2"] = 5 * metrics["tp"] / denominator if denominator else None
    return metrics


def select_operating_point(labels, scores, mode):
    """Select one cutoff using validation labels only.

    precision90/balanced80 maximize recall under their precision floor.
    recall90 maximizes precision with recall >= .90. Every feasible policy
    requires at least ten true positives. Ties prefer F2, precision, then the
    higher cutoff; an infeasible policy falls back to maximum F2.
    """
    _mode(mode)
    y, prediction = _inputs(labels, scores)
    precision, recall, thresholds = precision_recall_curve(y, prediction)
    precision, recall = precision[:-1], recall[:-1]
    tp = np.rint(recall * y.sum()).astype(np.int64)
    # Recover the exact predicted-positive count without dividing by precision:
    # a threshold can legitimately contain only false positives (precision 0).
    alarms = len(prediction) - np.searchsorted(np.sort(prediction), thresholds, side="left")
    fp = alarms - tp
    fn = int(y.sum()) - tp
    f2 = 5 * tp / np.maximum(5 * tp + 4 * fn + fp, 1)
    if mode == "recall90":
        eligible = (recall >= .90) & (tp >= MIN_TRUE_POSITIVES)
        objective = precision
    else:
        floor = .90 if mode == "precision90" else .80
        eligible = (precision >= floor) & (tp >= MIN_TRUE_POSITIVES)
        objective = recall
    feasible = bool(eligible.any())
    candidates = np.flatnonzero(eligible) if feasible else np.arange(len(thresholds))
    if feasible:
        order = np.lexsort((thresholds[candidates], recall[candidates], precision[candidates],
                            f2[candidates], objective[candidates]))
    else:
        order = np.lexsort((thresholds[candidates], precision[candidates], f2[candidates]))
    threshold = float(thresholds[candidates[order[-1]]])
    metrics = evaluate_policy(labels, scores, threshold)
    return {"threshold": threshold, "feasible": feasible, "metrics": metrics}


def select_model(labels, model_scores, mode):
    """Select a model/cutoff pair; deterministic ties prefer the smaller name."""
    _mode(mode)
    if not isinstance(model_scores, dict) or not model_scores:
        raise ValueError("At least one named validation score vector is required")
    if any(not isinstance(name, str) or not name for name in model_scores):
        raise ValueError("Model names must be nonempty strings")
    candidates = []
    for name in sorted(model_scores):
        result = select_operating_point(labels, model_scores[name], mode)
        candidates.append({"model": name, **result})

    def rank(result):
        metrics = result["metrics"]
        objective = metrics["precision"] if mode == "recall90" else metrics["recall"]
        # An infeasible fallback follows its advertised F2 objective, rather
        # than rewarding an unrestricted recall/precision target violation.
        return (result["feasible"], objective if result["feasible"] else metrics["f2"],
                metrics["f2"], metrics["average_precision"], metrics["precision"], metrics["recall"])

    return max(candidates, key=rank)


def select_models(labels, model_scores):
    """Return all three fixed policies, selected independently on validation."""
    return {mode: select_model(labels, model_scores, mode) for mode in MODES}
