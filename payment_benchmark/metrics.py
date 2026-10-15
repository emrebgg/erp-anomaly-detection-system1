"""Fixed validation operating point and full-population fraud metrics."""
import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve


def interval(success, total):
    if not total:
        return None
    z = 1.959963984540054
    p = success / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    half = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return [float(max(0, center - half)), float(min(1, center + half))]


def evaluate(labels, scores, threshold):
    y, scores = np.asarray(labels), np.asarray(scores, dtype=float)
    if (y.ndim != 1 or y.shape != scores.shape or not len(y) or not np.isin(y, [0, 1]).all()
            or not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any()
            or not np.isfinite(threshold) or not 0 <= threshold <= 1):
        raise ValueError("Aligned binary labels, probability scores and finite threshold required")
    y, flag = y.astype(bool), scores >= threshold
    tp, fp, fn, tn = (int((y & flag).sum()), int((~y & flag).sum()),
                      int((y & ~flag).sum()), int((~y & ~flag).sum()))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {"records": len(y), "positive_records": int(y.sum()), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "alarms": tp + fp, "precision": precision, "recall": recall,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        "average_precision": float(average_precision_score(y, scores)) if y.any() else None,
        "false_alarms_per_10000_negatives": 10000 * fp / (fp + tn) if fp + tn else None,
        "precision_interval95": interval(tp, tp + fp), "recall_interval95": interval(tp, tp + fn),
        "both_90_targets_met": bool(tp >= 10 and precision is not None and precision >= .9 and recall >= .9)}


def operating_point(labels, scores):
    y, scores = np.asarray(labels), np.asarray(scores, dtype=float)
    evaluate(y, scores, .5)
    if set(y) != {0, 1}:
        raise ValueError("Validation requires both classes")
    y = y.astype(int)
    p, r, thresholds = precision_recall_curve(y, scores)
    p, r = p[:-1], r[:-1]
    f1 = 2 * p * r / np.maximum(p + r, 1e-12)
    eligible = (p >= .9) & (r >= .9) & (r * y.sum() >= 10 - 1e-8)
    candidates = np.flatnonzero(eligible) if eligible.any() else np.arange(len(thresholds))
    chosen = candidates[np.lexsort((thresholds[candidates], p[candidates], f1[candidates]))[-1]]
    threshold = float(thresholds[chosen])
    return threshold, evaluate(y, scores, threshold)
