"""Bounded learners; the specialist's scenario is a training target only."""
import numpy as np
from catboost import CatBoostClassifier

from .features import CATEGORICAL_COLUMNS
from .pair_models_v2 import COLUMNS

PARAMETERS = {
    'aug_catboost_d6': {'iterations': 1000, 'depth': 6, 'learning_rate': .04},
    'aug_catboost_d8': {'iterations': 1000, 'depth': 8, 'learning_rate': .04},
    'aug_multiclass_d6': {'iterations': 1000, 'depth': 6, 'learning_rate': .04},
    't2_specialist': {'iterations': 1000, 'depth': 6, 'learning_rate': .04},
}
CANDIDATES = ('v2_frozen', 'aug_catboost_d6', 'aug_catboost_d8', 'aug_multiclass_d6', 'aug_t2_max')


class AugmentedClassifier:
    def __init__(self, name, task_type='GPU'):
        if name not in PARAMETERS:
            raise ValueError('Unknown augmented learner')
        self.name, self.task_type, self.model = name, task_type, None

    def fit(self, features, targets):
        self.model = CatBoostClassifier(**PARAMETERS[self.name], random_seed=42, thread_count=2,
            loss_function='MultiClass' if self.name == 'aug_multiclass_d6' else 'Logloss',
            task_type=self.task_type, cat_features=list(CATEGORICAL_COLUMNS), verbose=False, allow_writing_files=False)
        self.model.fit(features.loc[:, COLUMNS], targets)
        return self

    def scores(self, features):
        if self.model is None:
            raise ValueError('Augmented learner is not fitted')
        probabilities = np.asarray(self.model.predict_proba(features.loc[:, COLUMNS]))
        normal = np.flatnonzero(self.model.classes_ == 0)
        if len(normal) != 1:
            raise ValueError('Augmented learner normal class missing')
        values = 1. - probabilities[:, normal[0]]
        if not np.isfinite(values).all() or ((values < 0) | (values > 1)).any():
            raise ValueError('Invalid augmented scores')
        return values


def candidate_scores(models, features):
    scores = {name: models[name].scores(features) for name in CANDIDATES if name != 'aug_t2_max'}
    scores['aug_t2_max'] = np.maximum(scores['aug_catboost_d6'], models['t2_specialist'].scores(features))
    return {name: scores[name] for name in CANDIDATES}
