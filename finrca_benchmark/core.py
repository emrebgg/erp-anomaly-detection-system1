"""Protocol constants and metrics, independent of publisher executable code."""
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import classification_report, f1_score, accuracy_score

VERSION = 'finrca_comparison_v1'
COMMIT = '76c93ec32536e29826e2ab9e68b58e0351410bc7'
SOURCE = 'https://github.com/PratikGhawate/FinRCA-AI-Bench'
SPLITS = ['train', 'validation', 'test', 'challenge_test']
SEEDS = [11, 22, 33]
NORMAL = 'NO_FAILURE'
METHODS = ['publisher_ml', 'catboost']
CAT_GRID = [{'iterations': iterations, 'depth': depth} for depth in [4, 6] for iterations in [400, 800]]
CODE = ['research_sources/finrca_download.py', 'finrca_benchmark/__init__.py',
        'finrca_benchmark/core.py', 'finrca_benchmark/source.py', 'finrca_benchmark/pipeline.py']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def write_once(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError('Preserve frozen artifact: ' + str(path))
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n', encoding='utf8', newline='\n')


def metrics(actual, predicted, classes):
    actual, predicted = np.asarray(actual, str), np.asarray(predicted, str)
    if actual.ndim != 1 or actual.shape != predicted.shape or len(actual) == 0:
        raise ValueError('Nonempty aligned one-dimensional predictions required')
    if len(set(classes)) != len(classes) or NORMAL not in classes or not set(actual).union(predicted).issubset(classes):
        raise ValueError('Unknown or duplicate benchmark classes')
    y, p = actual != NORMAL, predicted != NORMAL
    tp, fp, fn, tn = [int(mask.sum()) for mask in [y & p, ~y & p, y & ~p, ~y & ~p]]
    precision, recall = tp / max(1, tp + fp), tp / max(1, tp + fn)
    return {'rows': len(actual), 'positives': int(y.sum()), 'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
            'binary_precision': precision, 'binary_recall': recall,
            'binary_f1': 2 * tp / max(1, 2 * tp + fp + fn),
            'false_positive_rate': fp / max(1, fp + tn),
            'macro_f1': float(f1_score(actual, predicted, labels=classes, average='macro', zero_division=0)),
            'weighted_f1': float(f1_score(actual, predicted, labels=classes, average='weighted', zero_division=0)),
            'exact_accuracy': float(accuracy_score(actual, predicted)),
            'per_class': classification_report(actual, predicted, labels=classes, output_dict=True, zero_division=0)}


def rank(item):
    m = item['metrics']
    return (-m['macro_f1'], -m['weighted_f1'], m['false_positive_rate'], item['candidate'])


def align_labels(frame, identities):
    if list(frame.columns) != ['case_id', 'failure_type'] or frame.case_id.duplicated().any():
        raise ValueError('Invalid label manifest')
    if len(set(identities)) != len(identities) or set(frame.case_id) != set(identities):
        raise ValueError('Label and feature identities differ')
    return frame.set_index('case_id').loc[identities, 'failure_type'].astype(str).to_numpy()
