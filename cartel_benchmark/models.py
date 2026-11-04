"""Learner construction, positive-class scores, and calibration thresholds.

Both learners receive the same already fitted numeric matrices.  Thresholds are
chosen on the calibration partition only; the test partition is never consulted.
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np

from . import core


def build(learner, seed):
    """Construct one of the two declared learners with fixed parameters."""
    if learner not in core.LEARNERS:
        raise ValueError('Unknown learner: ' + str(learner))
    if learner == 'catboost':
        from catboost import CatBoostClassifier
        return CatBoostClassifier(**core.CATBOOST_PARAMETERS, random_seed=int(seed))
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(**core.HGB_PARAMETERS, random_state=int(seed))


def positive_scores(model, matrix):
    """Return finite probability of the positive class in row order."""
    probabilities = np.asarray(model.predict_proba(matrix), dtype=float)
    classes = np.asarray(model.classes_)
    matches = np.flatnonzero(classes.astype(int) == 1)
    if len(matches) != 1:
        raise ValueError('Model does not expose exactly one positive class')
    if probabilities.ndim != 2 or probabilities.shape[0] != len(matrix):
        raise ValueError('Model probabilities do not align with rows')
    scores = probabilities[:, int(matches[0])]
    if not np.isfinite(scores).all():
        raise ValueError('Model produced a non-finite score')
    return scores


def select_threshold(labels, scores, min_precision=core.THRESHOLD_PRECISION):
    """Calibration-only threshold rule.

    Among observed score thresholds meeting the precision floor, take maximum
    recall (higher threshold on ties).  If no threshold meets the floor, fall
    back to maximum F1.  The returned audit is stored in the freeze.
    """
    raw_labels = np.asarray(labels)
    if not np.isin(raw_labels, [0, 1]).all():
        raise ValueError('Calibration labels must be binary')
    if not np.isfinite(min_precision) or not 0 <= min_precision <= 1:
        raise ValueError('Precision floor must be in [0,1]')
    y = raw_labels.astype(bool)
    values = np.asarray(scores, dtype=float)
    if y.ndim != 1 or values.ndim != 1 or y.shape != values.shape or not len(y):
        raise ValueError('Aligned nonempty calibration labels and scores required')
    if not np.isfinite(values).all():
        raise ValueError('Calibration scores must be finite')
    positives = int(y.sum())
    if positives == 0 or positives == len(y):
        raise ValueError('Calibration partition requires both classes')

    rows = []
    for threshold in np.unique(values):
        flagged = values >= threshold
        tp = int((flagged & y).sum())
        fp = int((flagged & ~y).sum())
        fn = int((~flagged & y).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / positives
        f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0
        rows.append({'threshold': float(threshold), 'tp': tp, 'fp': fp, 'fn': fn,
                     'alarms': tp + fp, 'precision': float(precision),
                     'recall': float(recall), 'f1': float(f1)})

    feasible = [row for row in rows if row['precision'] >= float(min_precision)]
    if feasible:
        best = max(feasible, key=lambda row: (row['recall'], row['precision'],
                                             row['threshold']))
        rule = 'precision_floor_max_recall'
    else:
        best = max(rows, key=lambda row: (row['f1'], row['recall'],
                                          row['precision'], row['threshold']))
        rule = 'fallback_max_f1'

    audit = {
        'rule': rule,
        'requested_min_precision': float(min_precision),
        'fallback_used': not feasible,
        'candidates': len(rows),
        'feasible_candidates': len(feasible),
        'calibration_rows': len(y),
        'calibration_positives': positives,
        'threshold': best['threshold'],
        'tp': best['tp'],
        'fp': best['fp'],
        'fn': best['fn'],
        'alarms': best['alarms'],
        'precision': best['precision'],
        'recall': best['recall'],
        'f1': best['f1'],
        'selected_on': 'calibration',
    }
    return best['threshold'], audit


def save(model, path, learner):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError('Preserve frozen model: ' + str(path))
    if learner == 'catboost':
        model.save_model(str(path))
    elif learner == 'hgb':
        joblib.dump(model, path)
    else:
        raise ValueError('Unknown learner: ' + str(learner))
    return path


def load(path, learner):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError('Frozen model is missing: ' + str(path))
    if learner == 'catboost':
        from catboost import CatBoostClassifier
        model = CatBoostClassifier()
        model.load_model(str(path))
        return model
    if learner == 'hgb':
        return joblib.load(path)
    raise ValueError('Unknown learner: ' + str(learner))
