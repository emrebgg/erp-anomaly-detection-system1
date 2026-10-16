"""Fixed pair-context candidates; class topology may be a target, never an input."""
import numpy as np
from catboost import CatBoostClassifier

from .features import CATEGORICAL_COLUMNS, FEATURE_COLUMNS
from .pair_features_v2 import PAIR_COLUMNS

PARAMETERS = {
    'pair_catboost_d6': {'iterations': 700, 'depth': 6, 'learning_rate': .04},
    'pair_catboost_d8': {'iterations': 700, 'depth': 8, 'learning_rate': .04},
    'pair_catboost_balanced': {'iterations': 700, 'depth': 6, 'learning_rate': .04, 'auto_class_weights': 'Balanced'},
    'pair_multiclass_d6': {'iterations': 700, 'depth': 6, 'learning_rate': .04},
}
COLUMNS = [*FEATURE_COLUMNS, *PAIR_COLUMNS]


class PairClassifier:
    def __init__(self, name, task_type='GPU'):
        if name not in PARAMETERS:
            raise ValueError('Unknown pair-context model')
        self.name, self.task_type = name, task_type
        self.model = None

    def fit(self, features, targets):
        multiclass = self.name == 'pair_multiclass_d6'
        self.model = CatBoostClassifier(**PARAMETERS[self.name], loss_function='MultiClass' if multiclass else 'Logloss',
                                       task_type=self.task_type, random_seed=42, thread_count=2,
                                       cat_features=list(CATEGORICAL_COLUMNS), verbose=False, allow_writing_files=False)
        self.model.fit(features.loc[:, COLUMNS], targets)
        return self

    def scores(self, features):
        if self.model is None:
            raise RuntimeError('Pair model is not fitted')
        probabilities = np.asarray(self.model.predict_proba(features.loc[:, COLUMNS]))
        normal = np.flatnonzero(self.model.classes_ == 0)
        if len(normal) != 1:
            raise ValueError('Normal class missing in pair classifier')
        result = 1. - probabilities[:, normal[0]]
        if not np.isfinite(result).all() or ((result < 0) | (result > 1)).any():
            raise ValueError('Invalid pair-classifier scores')
        return result
