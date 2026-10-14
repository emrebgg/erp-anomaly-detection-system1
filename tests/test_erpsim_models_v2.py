import joblib
import numpy as np
import pandas as pd
import pytest

from erpsim_context import models_v2


def _frame(n=24):
    rows = np.arange(n)
    return pd.DataFrame({
        "posting key": np.where(rows % 2, "50", "40"),
        "amount": rows.astype(float),
        "transaction": np.where(rows % 3, "BSX", "WRX"),
        "quantity": np.where(rows % 5, rows / 2, np.nan),
    })


def _target(n=24):
    return np.array([0, 1] * (n // 2), dtype=np.int8)


class _CaptureEstimator:
    def __init__(self, **kwargs):
        self.params = kwargs
        self.classes_ = np.array([0, 1])

    def fit(self, x, y, **kwargs):
        self.fit_x = x.copy() if hasattr(x, "copy") else x
        self.fit_y = np.asarray(y).copy()
        self.fit_kwargs = kwargs
        return self

    def predict_proba(self, x):
        return np.tile([0.7, 0.3], (len(x), 1))


def test_schema_and_binary_target_are_validated():
    x = _frame()
    learner = models_v2.Learner("catboost_sqrt", ["posting key", "transaction"])
    with pytest.raises(ValueError, match="Both target classes"):
        learner.fit(x, np.zeros(len(x)))
    with pytest.raises(ValueError, match="Feature schema changed"):
        fitted = learner.fit(x, _target())
        fitted.scores(x[list(reversed(x.columns))])
    with pytest.raises(ValueError, match="Categorical features absent"):
        models_v2.Learner("lightgbm_native", ["missing"]).fit(x, _target())


def test_numeric_nan_is_allowed_but_infinity_and_malformed_values_are_rejected():
    x = _frame()
    learner = models_v2.Learner("catboost_sqrt", ["posting key", "transaction"])
    learner.fit(x, _target())
    assert np.isnan(learner._prepare(x)["quantity"].iloc[5])
    invalid = x.copy()
    invalid.loc[0, "amount"] = np.inf
    with pytest.raises(ValueError, match="infinity"):
        learner.scores(invalid)
    malformed = x.copy()
    malformed["amount"] = malformed["amount"].astype(object)
    malformed.loc[0, "amount"] = "not-a-number"
    with pytest.raises(ValueError, match="nonnumeric"):
        learner.scores(malformed)


def test_catboost_uses_native_string_categories_and_requested_configuration(monkeypatch):
    captured = {}

    class FakeCatBoost(_CaptureEstimator):
        def fit(self, x, y, *, cat_features):
            super().fit(x, y)
            captured["cat_features"] = list(cat_features)
            captured["categorical_values"] = x[cat_features].iloc[0].tolist()
            return self

    monkeypatch.setattr(models_v2, "CatBoostClassifier", FakeCatBoost)
    learner = models_v2.Learner("catboost_sqrt", ["posting key", "transaction"]).fit(_frame(), _target())
    assert learner.model.params == {
        "iterations": 350, "depth": 5, "learning_rate": 0.06,
        "l2_leaf_reg": 8, "auto_class_weights": "SqrtBalanced",
        "random_seed": 42, "thread_count": 2, "verbose": False,
        "allow_writing_files": False,
    }
    assert captured["cat_features"] == ["posting key", "transaction"]
    assert captured["categorical_values"] == ["40", "WRX"]


def test_catboost_encodes_missing_category_with_stable_sentinel(monkeypatch):
    captured = {}

    class FakeCatBoost(_CaptureEstimator):
        def fit(self, x, y, *, cat_features):
            captured["missing"] = x["posting key"].iloc[0]
            return super().fit(x, y)

    monkeypatch.setattr(models_v2, "CatBoostClassifier", FakeCatBoost)
    x = _frame()
    x["posting key"] = x["posting key"].astype(object)
    x.loc[0, "posting key"] = None
    models_v2.Learner("catboost_sqrt", ["posting key", "transaction"]).fit(x, _target())
    assert captured["missing"] == "__MISSING__"


def test_lightgbm_receives_integer_native_categories_unknowns_and_numeric_nans(monkeypatch):
    captured = {}

    class FakeLightGBM(_CaptureEstimator):
        def fit(self, x, y, *, categorical_feature):
            result = super().fit(x, y)
            captured["categorical_feature"] = list(categorical_feature)
            captured["dtypes"] = x.dtypes.astype(str).to_dict()
            captured["fit_categories"] = x["posting key"].unique().tolist()
            return result

    monkeypatch.setattr(models_v2, "LGBMClassifier", FakeLightGBM)
    x = _frame()
    learner = models_v2.Learner("lightgbm_native", ["posting key", "transaction"]).fit(x, _target())
    params = learner.model.params
    assert params["n_estimators"] == 350
    assert params["max_depth"] == 4 and params["num_leaves"] == 15
    assert params["min_child_samples"] == 5 and params["learning_rate"] == 0.04
    assert params["reg_lambda"] == 8 and params["class_weight"] == "balanced"
    assert params["random_state"] == 42 and params["n_jobs"] == 2
    assert params["min_data_per_group"] == 5 and params["cat_smooth"] == 10
    assert captured["categorical_feature"] == [0, 2]
    assert captured["dtypes"]["posting key"] == "int32"
    assert captured["dtypes"]["transaction"] == "int32"
    assert captured["dtypes"]["amount"] == "float64"
    assert 0 in captured["fit_categories"] and 1 in captured["fit_categories"]
    assert np.isnan(learner.model.fit_x["quantity"].iloc[5])
    unseen = x.iloc[[0]].copy()
    unseen["posting key"] = "new nominal code"
    transformed = learner._features_for_score(unseen)
    assert transformed["posting key"].iloc[0] == -1


def test_xgboost_uses_train_only_onehot_and_requested_configuration(monkeypatch):
    captured = {}

    class FakeXGBoost(_CaptureEstimator):
        def fit(self, x, y):
            result = super().fit(x, y)
            captured["fit_matrix"] = x.toarray() if hasattr(x, "toarray") else np.asarray(x)
            return result

    monkeypatch.setattr(models_v2, "XGBClassifier", FakeXGBoost)
    x = _frame()
    labels = _target()
    learner = models_v2.Learner("xgboost_sqrt", ["posting key", "transaction"]).fit(x, labels)
    params = learner.model.params
    assert params["n_estimators"] == 400 and params["max_depth"] == 4
    assert params["learning_rate"] == 0.04 and params["subsample"] == 0.85
    assert params["colsample_bytree"] == 0.8
    assert params["reg_lambda"] == 8 and params["reg_alpha"] == 0.1
    assert params["scale_pos_weight"] == pytest.approx(np.sqrt((labels == 0).sum() / (labels == 1).sum()))
    assert params["random_state"] == 42 and params["n_jobs"] == 2 and params["tree_method"] == "hist"
    # One-hot columns precede the passthrough numeric columns. An unseen category
    # is all-zero in its trained category block; missing numeric values stay NaN.
    unseen = x.iloc[[0]].copy()
    unseen["posting key"] = "unseen"
    matrix = learner._features_for_score(unseen).toarray()
    assert np.all(matrix[0, :2] == 0)
    assert matrix[0, 2:4].sum() == 1
    assert np.isnan(matrix[0, -1]) and np.isnan(unseen["quantity"].iloc[0])
    assert len(captured["fit_matrix"]) == len(x)
    # Sparse absence means missing to XGBoost: numeric zero must be stored.
    zero = unseen.copy()
    zero["quantity"] = 0.0
    sparse_zero = learner._features_for_score(zero)
    assert sparse_zero[0, -1] == 0.0
    assert sparse_zero.shape[1] - 1 in sparse_zero.indices


@pytest.mark.parametrize("name", models_v2.LEARNERS)
def test_small_real_model_save_load_preserves_scores(tmp_path, name):
    x = _frame()
    y = _target()
    learner = models_v2.Learner(name, ["posting key", "transaction"]).fit(x, y)
    before = learner.scores(x.iloc[:5])
    unseen = x.iloc[[0]].copy()
    unseen["posting key"] = "unseen nominal code"
    assert np.isfinite(learner.scores(unseen)).all()
    path = tmp_path / f"{name}.joblib"
    learner.save(path)
    loaded = joblib.load(path)
    np.testing.assert_allclose(loaded.scores(x.iloc[:5]), before, rtol=0, atol=1e-12)
    assert loaded.training_rows == len(x)
    assert loaded.training_positives == int(y.sum())
    assert np.isfinite(before).all()
    assert learner.scores(x.iloc[:0]).size == 0
