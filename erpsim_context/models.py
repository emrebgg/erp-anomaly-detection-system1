"""Prespecified learners; optional TabICL runs entirely on the local machine."""
from __future__ import annotations

import gc
from pathlib import Path
import joblib
import numpy as np
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OrdinalEncoder
from .documents import schema

CANDIDATES = ["catboost_sqrt", "lightgbm_sqrt", "extra_trees", "tabicl_2"]
TABICL_CONTEXT_LIMIT = 2048


def context_positions(y, limit=TABICL_CONTEXT_LIMIT, seed=42):
    y = np.asarray(y, dtype=int)
    positive = np.flatnonzero(y == 1)
    negative = np.flatnonzero(y == 0)
    if len(positive) >= limit:
        raise ValueError("TabICL context limit would discard positive training documents")
    selected = np.random.default_rng(seed).choice(negative, min(len(negative), limit - len(positive)), replace=False)
    return np.sort(np.r_[positive, selected])


class DocumentModel:
    def __init__(self, name, checkpoint=None):
        if name not in CANDIDATES:
            raise ValueError("Unknown ERPsim candidate")
        self.name, self.checkpoint = name, str(checkpoint) if checkpoint else None

    def fit(self, x, y):
        y = np.asarray(y, dtype=int)
        if len(x) != len(y) or set(y) != {0, 1}:
            raise ValueError("Both document classes are required")
        self.columns = list(x.columns)
        self.training_documents, self.training_positive_documents = len(x), int(y.sum())
        weight = float(np.sqrt((y == 0).sum() / y.sum()))
        if self.name == "catboost_sqrt":
            self.model = CatBoostClassifier(iterations=350, depth=5, learning_rate=.05,
                l2_leaf_reg=5, class_weights=[1., weight], random_seed=42,
                thread_count=2, verbose=False, allow_writing_files=False)
            self.model.fit(x, y, cat_features=schema()["categorical"])
        else:
            positions = context_positions(y) if self.name == "tabicl_2" else np.arange(len(y))
            self.context_positions = positions
            self.encoder = ColumnTransformer([
                ("category", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), schema()["categorical"]),
                ("number", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True), schema()["numeric"]),
            ])
            matrix = self.encoder.fit_transform(x.iloc[positions]).astype(np.float32)
            if self.name == "lightgbm_sqrt":
                self.model = LGBMClassifier(n_estimators=350, num_leaves=15, min_child_samples=10,
                    learning_rate=.05, reg_lambda=5, class_weight={0: 1., 1: weight}, random_state=42,
                    n_jobs=2, verbosity=-1)
            elif self.name == "extra_trees":
                self.model = ExtraTreesClassifier(n_estimators=300, max_depth=15, min_samples_leaf=3,
                    class_weight="balanced", n_jobs=2, random_state=42)
            else:
                from tabicl import TabICLClassifier
                self.model = TabICLClassifier(n_estimators=2, model_path=str(Path(self.checkpoint).resolve()),
                    allow_auto_download=False, device="cuda", kv_cache=True, use_fa3=False,
                    n_jobs=2, batch_size=2, random_state=42, verbose=False)
            self.model.fit(matrix, y[positions])
        return self

    def scores(self, x, batch_size=1024):
        if list(x.columns) != self.columns:
            raise ValueError("Document feature schema changed")
        result = []
        for start in range(0, len(x), batch_size):
            part = x.iloc[start:start + batch_size]
            data = part if self.name == "catboost_sqrt" else self.encoder.transform(part).astype(np.float32)
            p = self.model.predict_proba(data)
            index = list(self.model.classes_).index(1)
            result.append(p[:, index])
        scores = np.concatenate(result).astype(float) if result else np.empty(0)
        if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
            raise ValueError("Invalid document anomaly scores")
        return scores

    def save(self, path):
        cache = None
        if self.name == "tabicl_2":
            # Persist training context, not GPU caches/weights. The checkpoint is
            # independently source-bound; reload computes the cache when needed.
            self.model._save_kv_cache = False
            self.model._save_model_weights = False
            cache = self.model.model_kv_cache_
            self.model.model_kv_cache_ = None
        try:
            joblib.dump(self, path, compress=3)
        finally:
            if self.name == "tabicl_2":
                self.model.model_kv_cache_ = cache
                for key in ("_save_kv_cache", "_save_model_weights"):
                    if hasattr(self.model, key):
                        delattr(self.model, key)


def release(model):
    if model is not None and model.name == "tabicl_2":
        model.model = None
        gc.collect()
        import torch
        torch.cuda.empty_cache()
