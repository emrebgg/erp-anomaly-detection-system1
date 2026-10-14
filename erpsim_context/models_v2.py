"""Versioned native-category learners for ERPsim context features.

These estimators consume an explicit feature schema. Categoricals remain native
to CatBoost and LightGBM; XGBoost uses a train-only one-hot encoder. Labels are
used only as training targets and never as model inputs.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder
from scipy import sparse
from xgboost import XGBClassifier


LEARNERS = ("catboost_sqrt", "lightgbm_native", "xgboost_sqrt")
MISSING_CATEGORY = "__MISSING__"


class Learner:
    """Schema-bound binary classifier with predictable score and save APIs."""

    def __init__(self, name: str, categorical: Sequence[str]):
        if name not in LEARNERS:
            raise ValueError(f"Unknown ERPsim v2 learner: {name}")
        if isinstance(categorical, (str, bytes)):
            raise TypeError("categorical must be a sequence of feature names")
        self.name = name
        self.categorical = list(categorical)
        if len(set(self.categorical)) != len(self.categorical):
            raise ValueError("Categorical feature names must be unique")
        if any(not isinstance(column, str) for column in self.categorical):
            raise TypeError("Feature names must be strings")

    def _check_schema(self, x: pd.DataFrame, *, fitting: bool) -> None:
        if not isinstance(x, pd.DataFrame):
            raise TypeError("x must be a pandas DataFrame")
        if x.columns.has_duplicates:
            raise ValueError("Feature columns must be unique")
        if any(not isinstance(column, str) for column in x.columns):
            raise TypeError("Feature names must be strings")
        columns = list(x.columns)
        if not columns:
            raise ValueError("At least one feature is required")
        if fitting:
            missing = [column for column in self.categorical if column not in columns]
            if missing:
                raise ValueError(f"Categorical features absent from training schema: {missing}")
            self.columns = columns
            self.numeric = [column for column in columns if column not in self.categorical]
            self.categorical_indices = [columns.index(column) for column in self.categorical]
        elif columns != self.columns:
            raise ValueError("Feature schema changed after fit")

    def _prepare(self, x: pd.DataFrame) -> pd.DataFrame:
        result = {}
        for column in self.columns:
            values = x[column]
            if column in self.categorical:
                strings = values.astype("string").str.strip().replace("", pd.NA)
                result[column] = strings.fillna(MISSING_CATEGORY).astype(object)
            else:
                converted = pd.to_numeric(values, errors="coerce")
                invalid = values.notna() & converted.isna()
                if invalid.any():
                    raise ValueError(f"Numeric feature contains nonnumeric values: {column}")
                numeric = converted.to_numpy(dtype=np.float64, na_value=np.nan)
                if np.isinf(numeric).any():
                    raise ValueError(f"Numeric feature contains infinity: {column}")
                result[column] = numeric
        return pd.DataFrame(result, index=x.index)

    @staticmethod
    def _labels(y, n_rows: int) -> np.ndarray:
        labels = np.asarray(y)
        if labels.ndim != 1 or len(labels) != n_rows:
            raise ValueError("y must be a one-dimensional target matching x")
        try:
            numeric = labels.astype(float)
        except (TypeError, ValueError) as exc:
            raise ValueError("y must contain only binary labels 0 and 1") from exc
        if not np.isfinite(numeric).all() or not np.isin(numeric, [0, 1]).all():
            raise ValueError("y must contain only binary labels 0 and 1")
        labels = numeric.astype(np.int8)
        if set(np.unique(labels).tolist()) != {0, 1}:
            raise ValueError("Both target classes are required")
        return labels

    def fit(self, x: pd.DataFrame, y) -> "Learner":
        self._check_schema(x, fitting=True)
        labels = self._labels(y, len(x))
        if len(x) < 2:
            raise ValueError("At least two training rows are required")
        prepared = self._prepare(x)
        self.training_rows = int(len(x))
        self.training_positives = int(labels.sum())

        if self.name == "catboost_sqrt":
            self.model = CatBoostClassifier(
                iterations=350, depth=5, learning_rate=0.06, l2_leaf_reg=8,
                auto_class_weights="SqrtBalanced", random_seed=42, thread_count=2,
                verbose=False, allow_writing_files=False,
            )
            self.model.fit(prepared, labels, cat_features=self.categorical)
        elif self.name == "lightgbm_native":
            if self.categorical:
                self.encoder = OrdinalEncoder(
                    handle_unknown="use_encoded_value", unknown_value=-1,
                    dtype=np.int32,
                )
                encoded = self.encoder.fit_transform(prepared[self.categorical])
            else:
                self.encoder = None
                encoded = np.empty((len(prepared), 0), dtype=np.int32)
            matrix = self._lightgbm_frame(prepared, encoded)
            self.model = LGBMClassifier(
                n_estimators=350, max_depth=4, num_leaves=15,
                min_child_samples=5, learning_rate=0.04, reg_lambda=8,
                class_weight="balanced", random_state=42, n_jobs=2,
                verbosity=-1, min_data_per_group=5, cat_smooth=10,
            )
            self.model.fit(matrix, labels, categorical_feature=self.categorical_indices)
        else:
            if self.categorical:
                self.encoder = ColumnTransformer(
                    [("categorical", OneHotEncoder(
                        handle_unknown="ignore", sparse_output=True, dtype=np.float32,
                    ), self.categorical)],
                    remainder="drop", sparse_threshold=1.0,
                    verbose_feature_names_out=False,
                )
            else:
                self.encoder = None
            if self.encoder is not None:
                self.encoder.fit(prepared)
            matrix = self._xgboost_matrix(prepared)
            positive_weight = float(np.sqrt((labels == 0).sum() / (labels == 1).sum()))
            self.model = XGBClassifier(
                n_estimators=400, max_depth=4, learning_rate=0.04,
                subsample=0.85, colsample_bytree=0.8, reg_lambda=8,
                reg_alpha=0.1, scale_pos_weight=positive_weight,
                random_state=42, n_jobs=2, tree_method="hist",
            )
            self.model.fit(matrix, labels)
        return self

    def _lightgbm_frame(self, prepared: pd.DataFrame, encoded: np.ndarray) -> pd.DataFrame:
        categorical_positions = {column: index for index, column in enumerate(self.categorical)}
        matrix = {}
        for column in self.columns:
            if column in categorical_positions:
                matrix[column] = encoded[:, categorical_positions[column]].astype(np.int32)
            else:
                matrix[column] = prepared[column].astype(np.float64)
        return pd.DataFrame(matrix, index=prepared.index)

    def _xgboost_matrix(self, prepared):
        # XGBoost interprets absent sparse entries as missing. Preserve every
        # numeric zero explicitly; zero stock/quantity differs from unknown.
        values = prepared[self.numeric].to_numpy(dtype=np.float32)
        width = values.shape[1]
        numbers = sparse.csr_matrix((values.ravel(), np.tile(np.arange(width), len(values)),
            np.arange(len(values) + 1) * width), shape=values.shape)
        if self.encoder is None:
            return numbers
        categories = self.encoder.transform(prepared)
        return sparse.hstack([categories, numbers], format="csr", dtype=np.float32)

    def _features_for_score(self, x: pd.DataFrame):
        self._check_schema(x, fitting=False)
        prepared = self._prepare(x)
        if self.name == "catboost_sqrt":
            return prepared
        if self.name == "lightgbm_native":
            encoded = (self.encoder.transform(prepared[self.categorical])
                       if self.encoder is not None else np.empty((len(prepared), 0), dtype=np.int32))
            return self._lightgbm_frame(prepared, encoded)
        return self._xgboost_matrix(prepared)

    def scores(self, x: pd.DataFrame) -> np.ndarray:
        if not hasattr(self, "model"):
            raise RuntimeError("Learner must be fitted before scoring")
        if len(x) == 0:
            self._check_schema(x, fitting=False)
            return np.empty(0, dtype=float)
        matrix = self._features_for_score(x)
        probabilities = np.asarray(self.model.predict_proba(matrix), dtype=float)
        classes = np.asarray(self.model.classes_)
        positive = np.flatnonzero(classes == 1)
        if probabilities.ndim != 2 or len(positive) != 1 or probabilities.shape[1] != len(classes):
            raise ValueError("Learner returned an invalid binary probability matrix")
        result = probabilities[:, int(positive[0])]
        if len(result) != len(x) or not np.isfinite(result).all() or ((result < 0) | (result > 1)).any():
            raise ValueError("Learner returned invalid anomaly probabilities")
        return result

    def save(self, path: str | Path) -> None:
        if not hasattr(self, "model"):
            raise RuntimeError("Learner must be fitted before saving")
        joblib.dump(self, path, compress=3)

