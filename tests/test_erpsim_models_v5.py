import joblib
import numpy as np
import pandas as pd
import pytest

from erpsim_context import models_v5


def _frame(n=32):
    rows = np.arange(n)
    return pd.DataFrame({
        "src_posting_key": np.where(rows % 2, "50", "40"),
        "src_vendor": np.where(rows % 3, "V1", "V2"),
        "src_amount": np.where(rows % 7, rows.astype(float), np.nan),
        "src_quantity": np.where(rows % 4, rows.astype(float) / 2, 0.0),
    })


def _target(n=32):
    return np.array([0, 0, 0, 1] * (n // 4), dtype=np.int8)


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
        return np.tile([0.8, 0.2], (len(x), 1))


def test_fixed_five_candidate_configurations():
    assert models_v5.CANDIDATES == list(models_v5.PARAMETERS)
    assert len(models_v5.CANDIDATES) == 5
    assert [models_v5.PARAMETERS[name]["engine"] for name in models_v5.CANDIDATES] == [
        "catboost", "catboost", "catboost", "lightgbm", "xgboost",
    ]
    assert models_v5.PARAMETERS["doc_source_cb_nan_sqrt"]["params"]["auto_class_weights"] == "SqrtBalanced"
    assert models_v5.PARAMETERS["doc_source_cb_nan_balanced"]["params"]["auto_class_weights"] == "Balanced"
    assert models_v5.PARAMETERS["doc_source_cb_nan_none"]["params"]["auto_class_weights"] is None
    assert models_v5.PARAMETERS["doc_source_lgb_native_balanced"]["params"]["class_weight"] == "balanced"
    assert models_v5.PARAMETERS["doc_source_xgb_onehot_none"]["params"]["scale_pos_weight"] == 1


def test_schema_target_alignment_and_numeric_nan_contract():
    x, y = _frame(), _target()
    learner = models_v5.DocumentLearner(models_v5.CANDIDATES[0], ["src_posting_key", "src_vendor"])
    with pytest.raises(ValueError, match="Both target classes"):
        learner.fit(x, np.zeros(len(x)))
    learner.fit(x, y)
    prepared = learner._prepare(x)
    assert np.isnan(prepared.loc[0, "src_amount"])
    assert prepared.loc[3, "src_amount"] == 3.0
    assert learner.feature_schema["columns"] == list(x.columns)
    assert learner.feature_schema["categorical_indices"] == [0, 1]
    with pytest.raises(ValueError, match="Feature schema changed"):
        learner.scores(x[list(reversed(x.columns))])
    with pytest.raises(ValueError, match="Unknown ERPsim v5 learner"):
        models_v5.DocumentLearner("v2_name", ["src_vendor"])


def test_document_identity_and_series_target_alignment():
    x, y = _frame(), _target()
    learner = models_v5.DocumentLearner(models_v5.CANDIDATES[0], ["src_posting_key", "src_vendor"])
    with pytest.raises(ValueError, match="target index differs"):
        learner.fit(x, pd.Series(y, index=x.index[::-1]))
    with pytest.raises(ValueError, match="unique nonmissing IDs"):
        learner.fit(x.set_axis([0] * len(x)), y)
    with pytest.raises(ValueError, match="unique nonmissing IDs"):
        learner.fit(x.set_axis([np.nan] + list(range(1, len(x)))), y)


def test_native_categorical_encoders_keep_unknowns_nominal_and_nan(monkeypatch):
    captured = {}

    class FakeLightGBM(_CaptureEstimator):
        def fit(self, x, y, *, categorical_feature):
            captured["lgb_cat_features"] = list(categorical_feature)
            captured["lgb_matrix"] = x.copy()
            return super().fit(x, y)

    monkeypatch.setattr(models_v5, "LGBMClassifier", FakeLightGBM)
    x, y = _frame(), _target()
    learner = models_v5.DocumentLearner("doc_source_lgb_native_balanced", ["src_posting_key", "src_vendor"]).fit(x, y)
    matrix = learner._features_for_score(x.iloc[[0]].assign(src_vendor="new vendor"))
    assert captured["lgb_cat_features"] == [0, 1]
    assert matrix["src_vendor"].iloc[0] == -1
    assert matrix["src_posting_key"].dtype == np.dtype("int32")
    assert np.isnan(matrix["src_amount"].iloc[0])


def test_xgboost_onehot_is_train_only_and_keeps_numeric_zero_explicit(monkeypatch):
    class FakeXGBoost(_CaptureEstimator):
        pass

    monkeypatch.setattr(models_v5, "XGBClassifier", FakeXGBoost)
    x, y = _frame(), _target()
    learner = models_v5.DocumentLearner("doc_source_xgb_onehot_none", ["src_posting_key", "src_vendor"]).fit(x, y)
    unseen = x.iloc[[0]].copy()
    unseen["src_vendor"] = "unseen"
    transformed = learner._features_for_score(unseen)
    assert sparse_matrix(transformed)
    dense = transformed.toarray()
    assert dense[0, :2].sum() == 1
    zeroed = unseen.copy()
    zeroed["src_quantity"] = 0.0
    sparse_zero = learner._features_for_score(zeroed)
    numeric_col = sparse_zero.shape[1] - 1
    assert sparse_zero[0, numeric_col] == 0.0
    assert numeric_col in sparse_zero.indices
    missing = unseen.copy()
    missing["src_quantity"] = np.nan
    assert np.isnan(learner._features_for_score(missing).toarray()[0, numeric_col])


def sparse_matrix(value):
    from scipy import sparse
    return sparse.issparse(value)


@pytest.mark.parametrize("name", models_v5.CANDIDATES)
def test_small_fit_score_and_joblib_roundtrip(tmp_path, name):
    x, y = _frame(), _target()
    learner = models_v5.DocumentLearner(name, ["src_posting_key", "src_vendor"]).fit(x, y)
    scores = learner.scores(x.iloc[:6])
    assert scores.shape == (6,)
    assert np.isfinite(scores).all() and ((scores >= 0) & (scores <= 1)).all()
    assert learner.training_rows == len(x)
    assert learner.training_positives == int(y.sum())
    assert learner.scores(x.iloc[:0]).size == 0
    path = tmp_path / f"{name}.joblib"
    learner.save(path)
    restored = joblib.load(path)
    np.testing.assert_allclose(restored.scores(x.iloc[:6]), scores, rtol=0, atol=1e-12)
