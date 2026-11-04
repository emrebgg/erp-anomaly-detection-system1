"""Unchanged .92 validation gate plus operational false-alarm rates."""
import numpy as np
from payables_model_v2.metrics import threshold, interval
from payables_model_v2 import metrics as previous


def summary(y, p, kind, cut, identities=None):
    result = previous.summary(y, p, kind, cut, identities)
    result['normal_alarms_per_1000'] = 1000 * result['normal_false_alarms'] / max(1, result['normal_cases'])
    return result


def mean(values):
    result = previous.mean_metrics(values)
    result['normal_alarms_per_1000'] = float(np.mean([v['normal_alarms_per_1000'] for v in values]))
    return result
