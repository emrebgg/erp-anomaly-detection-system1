"""Only representation differs; no test-time model or threshold selection."""
import numpy as np
from catboost import CatBoostClassifier

from invoice_benchmark.pair_models_v2 import COLUMNS
from repeat_benchmark.features import EXTRA

VERSION = 'matched_repeat_v1'
SEEDS = [11, 22, 33]
FRESH_SEEDS = [2026101841, 2026101842, 2026101843]
METHODS = ['control74', 'repeat90']
PRIMARY = 'repeat90'
ALL_COLUMNS = [*COLUMNS, *EXTRA]
FEATURES = {'control74': COLUMNS, 'repeat90': ALL_COLUMNS}
PARAMETERS = {'iterations': 1000, 'depth': 6, 'learning_rate': .04,
    'task_type': 'GPU', 'thread_count': 2, 'loss_function': 'Logloss',
    'cat_features': ['supplier_category', 'buyer_country'], 'verbose': False,
    'allow_writing_files': False}


def validate_roles(train_seeds, calibration_seeds):
    roles = [set(train_seeds), set(calibration_seeds), set(FRESH_SEEDS)]
    if any(roles[i] & roles[j] for i in range(len(roles)) for j in range(i)):
        raise ValueError('Matched study network roles overlap')


def text(series):
    return series.fillna('').to_numpy(dtype=object).astype(str)


def fit(x, y, method, seed):
    if len(x) != 360000 or len(y) != len(x) or set(np.unique(y)) != {0, 1}:
        raise ValueError('Matched fitting requires aligned 360000-row training data')
    return CatBoostClassifier(**PARAMETERS, random_seed=seed).fit(x[FEATURES[method]], y)


def predict(model, x, method):
    if model.feature_names_ != FEATURES[method] or list(model.classes_) != [0, 1]:
        raise ValueError('Matched model feature/target identity differs')
    scores = model.predict_proba(x[FEATURES[method]], thread_count=4)[:, 1]
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError('Invalid matched scores')
    return scores
