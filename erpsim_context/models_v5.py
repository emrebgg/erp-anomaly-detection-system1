"""Fixed document-level learner family for ERPsim source features (v5)."""
from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from scipy import sparse
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder
from xgboost import XGBClassifier

from .models_v2 import Learner


PARAMETERS = {
    "doc_source_cb_nan_sqrt": {
        "engine": "catboost",
        "params": {
            "iterations": 350, "depth": 5, "learning_rate": 0.06,
            "l2_leaf_reg": 8, "auto_class_weights": "SqrtBalanced",
            "random_seed": 42, "thread_count": 2, "verbose": False,
            "allow_writing_files": False,
        },
    },
    "doc_source_cb_nan_balanced": {
        "engine": "catboost",
        "params": {
            "iterations": 350, "depth": 5, "learning_rate": 0.06,
            "l2_leaf_reg": 8, "auto_class_weights": "Balanced",
            "random_seed": 42, "thread_count": 2, "verbose": False,
            "allow_writing_files": False,
        },
    },
    "doc_source_cb_nan_none": {
        "engine": "catboost",
        "params": {
            "iterations": 350, "depth": 5, "learning_rate": 0.06,
            "l2_leaf_reg": 8, "auto_class_weights": None,
            "random_seed": 42, "thread_count": 2, "verbose": False,
            "allow_writing_files": False,
        },
    },
    "doc_source_lgb_native_balanced": {
        "engine": "lightgbm",
        "params": {
            "n_estimators": 350, "max_depth": 4, "num_leaves": 15,
            "min_child_samples": 5, "learning_rate": 0.04, "reg_lambda": 8,
            "class_weight": "balanced", "random_state": 42, "n_jobs": 2,
            "verbosity": -1, "min_data_per_group": 5, "cat_smooth": 10,
        },
    },
    "doc_source_xgb_onehot_none": {
        "engine": "xgboost",
        "params": {
            "n_estimators": 400, "max_depth": 4, "learning_rate": 0.04,
            "subsample": 0.85, "colsample_bytree": 0.8, "reg_lambda": 8,
            "reg_alpha": 0.1, "scale_pos_weight": 1, "random_state": 42,
            "n_jobs": 2, "tree_method": "hist",
        },
    },
}
CANDIDATES = list(PARAMETERS)


class DocumentLearner(Learner):
    """Schema-bound v5 learner; numeric NaNs remain missing values."""

    def __init__(self, name: str, categorical: Sequence[str]):
        if name not in PARAMETERS:
            raise ValueError(f"Unknown ERPsim v5 learner: {name}")
        # Reuse the parent's validation and schema/score/save contract. The v2
        # fit methods are never called; v5 has its own fixed estimator family.
        super().__init__("catboost_sqrt", categorical)
        self.name = name

    def fit(self, x: pd.DataFrame, y) -> "DocumentLearner":
        self._check_schema(x, fitting=True)
        if isinstance(y, pd.Series) and not y.index.equals(x.index):
            raise ValueError("Document training target index differs")
        labels = self._labels(y, len(x))
        if len(x) < 2:
            raise ValueError("At least two training rows are required")
        prepared = self._prepare(x)
        self.training_rows = int(len(x))
        self.training_positives = int(labels.sum())
        self.feature_schema = {
            "columns": list(self.columns),
            "categorical": list(self.categorical),
            "categorical_indices": list(self.categorical_indices),
            "categorical_dtype": "normalized_string_with_missing_sentinel",
            "numeric": list(self.numeric),
            "numeric_dtype": "float64_with_nan",
        }
        specification = PARAMETERS[self.name]
        params = dict(specification["params"])

        if specification["engine"] == "catboost":
            self.encoder = None
            self.model = CatBoostClassifier(**params)
            self.model.fit(prepared, labels, cat_features=self.categorical)
        elif specification["engine"] == "lightgbm":
            self.encoder = OrdinalEncoder(
                handle_unknown="use_encoded_value", unknown_value=-1,
                dtype=np.int32,
            ) if self.categorical else None
            encoded = (self.encoder.fit_transform(prepared[self.categorical])
                       if self.encoder is not None
                       else np.empty((len(prepared), 0), dtype=np.int32))
            matrix = self._lightgbm_frame(prepared, encoded)
            self.model = LGBMClassifier(**params)
            self.model.fit(matrix, labels, categorical_feature=self.categorical_indices)
        else:
            self.encoder = ColumnTransformer(
                [("categorical", OneHotEncoder(
                    handle_unknown="ignore", sparse_output=True, dtype=np.float32,
                ), self.categorical)],
                remainder="drop", sparse_threshold=1.0,
                verbose_feature_names_out=False,
            ) if self.categorical else None
            if self.encoder is not None:
                self.encoder.fit(prepared)
            matrix = self._xgboost_matrix(prepared)
            self.model = XGBClassifier(**params)
            self.model.fit(matrix, labels)
        return self

    def _check_schema(self, x, *, fitting):
        super()._check_schema(x, fitting=fitting)
        if isinstance(x.index, pd.MultiIndex) or x.index.has_duplicates or x.index.hasnans:
            raise ValueError("Document inputs require unique nonmissing IDs")

    def _features_for_score(self, x: pd.DataFrame):
        self._check_schema(x, fitting=False)
        prepared = self._prepare(x)
        engine = PARAMETERS[self.name]["engine"]
        if engine == "catboost":
            return prepared
        if engine == "lightgbm":
            encoded = (self.encoder.transform(prepared[self.categorical])
                       if self.encoder is not None
                       else np.empty((len(prepared), 0), dtype=np.int32))
            return self._lightgbm_frame(prepared, encoded)
        return self._xgboost_matrix(prepared)
