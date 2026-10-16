"""Fixed supervised candidates; no identifiers or labels in fitted inputs."""
from __future__ import annotations

import numpy as np
from catboost import CatBoostClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .features import CATEGORICAL_COLUMNS, FEATURE_COLUMNS

PARAMETERS = {
    'row_catboost': {'iterations': 400, 'depth': 4, 'learning_rate': .05},
    'history_catboost_d4': {'iterations': 400, 'depth': 4, 'learning_rate': .05},
    'history_catboost_d6': {'iterations': 400, 'depth': 6, 'learning_rate': .05},
    'history_catboost_balanced': {'iterations': 400, 'depth': 6, 'learning_rate': .05, 'auto_class_weights': 'Balanced'},
    'history_extra_trees': {'n_estimators': 300, 'max_depth': 14, 'min_samples_leaf': 2,
                            'class_weight': 'balanced', 'max_features': 1.0},
}
ROW_FEATURES = ['log_amount', 'payment_terms_days', 'supplier_category', 'buyer_country']


class InvoiceClassifier:
    def __init__(self, name, task_type='GPU'):
        if name not in PARAMETERS:
            raise ValueError('Unknown fixed invoice classifier')
        self.name, self.task_type = name, task_type
        self.columns = list(ROW_FEATURES if name == 'row_catboost' else FEATURE_COLUMNS)
        self.model = None

    def fit(self, features, labels):
        x = features.loc[:, self.columns]
        if self.name == 'history_extra_trees':
            numeric = [name for name in self.columns if name not in CATEGORICAL_COLUMNS]
            transform = ColumnTransformer([
                ('numeric', 'passthrough', numeric),
                ('category', OneHotEncoder(handle_unknown='ignore', sparse_output=False), list(CATEGORICAL_COLUMNS))])
            self.model = Pipeline([('features', transform), ('model', ExtraTreesClassifier(
                **PARAMETERS[self.name], n_jobs=2, random_state=42))])
        else:
            self.model = CatBoostClassifier(**PARAMETERS[self.name], loss_function='Logloss',
                cat_features=list(CATEGORICAL_COLUMNS), task_type=self.task_type, random_seed=42,
                thread_count=2, verbose=False, allow_writing_files=False)
        self.model.fit(x, labels)
        return self

    def scores(self, features):
        if self.model is None:
            raise RuntimeError('Classifier has not been fitted')
        result = np.asarray(self.model.predict_proba(features.loc[:, self.columns]))[:, 1]
        if not np.isfinite(result).all():
            raise ValueError('Nonfinite invoice classifier scores')
        return result
