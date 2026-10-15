"""Four fixed, stronger native-category learners; no validation early stopping."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier, Pool
from lightgbm import LGBMClassifier
from scipy.special import expit
from sklearn.preprocessing import OrdinalEncoder

CB = dict(iterations=800, depth=6, learning_rate=.05, l2_leaf_reg=8, random_seed=42,
          thread_count=4, verbose=False, allow_writing_files=False, task_type='GPU', devices='0',
          gpu_ram_part=.75, border_count=64, max_ctr_complexity=1, one_hot_max_size=4)
LGB = dict(n_estimators=700, learning_rate=.05, max_depth=-1, min_child_samples=50,
           reg_lambda=8, random_state=42, n_jobs=4, verbosity=-1, max_bin=127,
           min_data_per_group=30, cat_smooth=20)
PARAMETERS = {
    'catboost_baseline_gpu': {'engine': 'catboost', 'params': {**CB, 'iterations': 350, 'depth': 5,
        'learning_rate': .06, 'auto_class_weights': 'SqrtBalanced'}},
    'catboost_sqrt_gpu': {'engine': 'catboost', 'params': {**CB, 'auto_class_weights': 'SqrtBalanced'}},
    'catboost_balanced_gpu': {'engine': 'catboost', 'params': {**CB, 'auto_class_weights': 'Balanced'}},
    'lightgbm_weight10': {'engine': 'lightgbm', 'params': {**LGB, 'num_leaves': 31, 'class_weight': {0: 1, 1: 10}}},
    'lightgbm_balanced': {'engine': 'lightgbm', 'params': {**LGB, 'num_leaves': 63, 'class_weight': 'balanced'}},
}
CANDIDATES = list(PARAMETERS)
ENSEMBLES = {'mean_all': CANDIDATES, 'max_all': CANDIDATES}


class IeeeLearner:
    def __init__(self, name, categorical):
        if name not in PARAMETERS:
            raise ValueError('Unknown IEEE learner')
        self.name, self.categorical = name, list(categorical)

    def _check(self, x, fitting=False):
        if (not isinstance(x, pd.DataFrame) or isinstance(x.index, pd.MultiIndex)
                or x.columns.has_duplicates or x.index.has_duplicates or x.index.hasnans):
            raise ValueError('Unique aligned IEEE feature table required')
        if set(x.columns) & {'isFraud', 'TransactionDT', 'TransactionID'}:
            raise ValueError('Forbidden identity/time/target predictor')
        if fitting:
            self.columns = list(x.columns)
        if list(x.columns) != self.columns or not set(self.categorical).issubset(x.columns):
            raise ValueError('IEEE feature schema changed')

    def matrix(self, x):
        self._check(x)
        if PARAMETERS[self.name]['engine'] == 'catboost':
            return x
        result = x.copy()
        encoded = self.encoder.transform(x[self.categorical])
        for index, column in enumerate(self.categorical):
            result[column] = pd.Categorical.from_codes(encoded[:, index], categories=np.arange(len(self.encoder.categories_[index])))
        return result

    def fit(self, x, y):
        self._check(x, True)
        labels = np.asarray(y)
        if (pd.api.types.is_bool_dtype(labels.dtype) or labels.shape != (len(x),)
                or not np.isin(labels, [0, 1]).all() or set(labels) != {0, 1}
                or isinstance(y, pd.Series) and not x.index.equals(y.index)):
            raise ValueError('Aligned binary training labels required')
        self.training_rows, self.training_positives = len(x), int(labels.sum())
        spec = PARAMETERS[self.name]
        if spec['engine'] == 'catboost':
            self.encoder = None
            self.model = CatBoostClassifier(**spec['params']).fit(x, labels, cat_features=self.categorical)
        else:
            self.encoder = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1, dtype=np.int32)
            self.encoder.fit(x[self.categorical])
            self.model = LGBMClassifier(**spec['params']).fit(self.matrix(x), labels, categorical_feature=self.categorical)
        return self

    def scores(self, x):
        scores = np.asarray(self.model.predict_proba(self.matrix(x))[:, 1], dtype=float)
        if scores.shape != (len(x),) or not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
            raise ValueError('Invalid IEEE prediction scores')
        return scores

    def save(self, path):
        joblib.dump(self, Path(path))

    def explain(self, x, expected_score, top_k=12):
        if len(x) != 1:
            raise ValueError('One transaction required')
        matrix = self.matrix(x)
        if PARAMETERS[self.name]['engine'] == 'catboost':
            values = np.asarray(self.model.get_feature_importance(Pool(matrix, cat_features=self.categorical),
                                type='ShapValues', thread_count=4), dtype=float)[0]
            margin = float(np.asarray(self.model.predict(matrix, prediction_type='RawFormulaVal')).reshape(-1)[0])
        else:
            values = np.asarray(self.model.booster_.predict(matrix, pred_contrib=True), dtype=float)[0]
            margin = float(np.asarray(self.model.booster_.predict(matrix, raw_score=True)).reshape(-1)[0])
        if len(values) != len(self.columns) + 1 or not np.isfinite(values).all():
            raise ValueError('Native attribution schema differs')
        score = float(self.scores(x)[0])
        error = margin - float(values.sum())
        if abs(error) > 1e-5 or abs(score - expected_score) > 1e-6 or abs(float(expit(margin)) - score) > 1e-6:
            raise ValueError('Native attribution does not reproduce saved score')
        order = np.argsort(-np.abs(values[:-1]), kind='stable')[:top_k]
        return {'method': 'native_tree_shap', 'unit': 'raw_log_odds', 'base_value': float(values[-1]),
                'raw_margin': margin, 'score': score, 'additivity_error': error,
                'other_contribution': float(values[:-1].sum() - values[order].sum()),
                'contributions': [{'feature': self.columns[i], 'value': None if pd.isna(x.iloc[0, i]) else x.iloc[0, i],
                                   'contribution': float(values[i])} for i in order]}


def ensemble_scores(scores):
    if list(scores.columns) != CANDIDATES:
        raise ValueError('Fixed ensemble component order required')
    result = scores.copy()
    result['mean_all'] = scores.to_numpy().mean(axis=1)
    result['max_all'] = scores.to_numpy().max(axis=1)
    return result
