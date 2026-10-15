import numpy as np
import pandas as pd
import pytest
from scipy.special import expit
from xgboost import DMatrix

from erpsim_context.attributions_v5 import explain
from erpsim_context.models_v5 import CANDIDATES, DocumentLearner


def _frame(n=48):
    rows = np.arange(n)
    amount = rows.astype(float)
    amount[::11] = np.nan
    return pd.DataFrame({
        "src_vendor": np.where(rows % 3, "V1", "V2"),
        "src_posting_key": np.where(rows % 2, "50", "40"),
        "src_amount": amount,
        "src_quantity": np.where(rows % 4, rows.astype(float) / 2, 0.0),
    })


def _target(n=48):
    return np.asarray([(i % 8) in {5, 6, 7} for i in range(n)], dtype=np.int8)


@pytest.fixture(scope="module")
def fitted_models():
    x, y = _frame(), _target()
    categorical = ["src_vendor", "src_posting_key"]
    return {
        name: DocumentLearner(name, categorical).fit(x, y)
        for name in CANDIDATES
    }


@pytest.mark.parametrize("name", CANDIDATES)
def test_native_treeshap_is_additive_and_reproduces_score(fitted_models, name):
    model = fitted_models[name]
    document = _frame().iloc[[6]].copy()
    document.index = pd.Index(["fraud_3:synthetic:6"], name="document_id")
    score = float(model.scores(document)[0])
    result = explain(model, document, score, top_k=2)

    assert result["method"] == "native_tree_shap"
    assert result["unit"] == "raw_log_odds"
    assert result["document_id"] == "fraud_3:synthetic:6"
    assert result["score"] == pytest.approx(score, abs=1e-12)
    assert expit(result["raw_margin"]) == pytest.approx(score, abs=1e-6)
    assert result["additivity_error"] == pytest.approx(0.0, abs=1e-5)
    reconstructed = result["base_value"] + sum(item["contribution"] for item in result["contributions"]) + result["other_contribution"]
    assert reconstructed == pytest.approx(result["raw_margin"], abs=1e-5)
    assert len(result["contributions"]) == 2
    magnitudes = [abs(item["contribution"]) for item in result["contributions"]]
    assert magnitudes == sorted(magnitudes, reverse=True)


def test_xgboost_onehot_shap_is_summed_to_original_source_features(fitted_models):
    model = fitted_models["doc_source_xgb_onehot_none"]
    document = _frame().iloc[[7]].copy()
    document.index = pd.Index(["doc-xgb"], name="document_id")
    result = explain(model, document, float(model.scores(document)[0]), top_k=20)
    assert {item["feature"] for item in result["contributions"]} == set(model.columns)
    assert not any("_" in item["feature"] and item["feature"].startswith("categorical__")
                   for item in result["contributions"])

    transformed = model._features_for_score(document)
    raw = model.model.get_booster().predict(DMatrix(transformed), pred_contribs=True)[0]
    encoder = model.encoder.named_transformers_["categorical"]
    expected_vendor = float(raw[:len(encoder.categories_[0])].sum())
    observed_vendor = next(item["contribution"] for item in result["contributions"]
                           if item["feature"] == "src_vendor")
    assert observed_vendor == pytest.approx(expected_vendor, abs=1e-7)


def test_missing_numeric_value_is_json_safe_and_expected_score_is_checked(fitted_models):
    model = fitted_models[CANDIDATES[0]]
    document = pd.DataFrame({
        "src_vendor": ["V1"], "src_posting_key": ["40"],
        "src_amount": [None], "src_quantity": [0.0],
    }, index=pd.Index(["missing-value"], name="document_id"))
    result = explain(model, document, float(model.scores(document)[0]), top_k=len(model.columns))
    missing = next(item for item in result["contributions"] if item["feature"] == "src_amount")
    assert missing["value"] is None
    with pytest.raises(ValueError, match="Expected score differs"):
        explain(model, document, 0.999999)


def test_explain_rejects_bad_document_identity_schema_and_top_k(fitted_models):
    model = fitted_models[CANDIDATES[0]]
    one = _frame().iloc[[3]].copy()
    score = float(model.scores(one)[0])
    with pytest.raises(ValueError, match="Exactly one document"):
        explain(model, pd.concat([one, one]), score)
    duplicate = pd.concat([one, one])
    duplicate.index = ["same", "same"]
    with pytest.raises(ValueError, match="Exactly one document"):
        explain(model, duplicate, score)
    with pytest.raises(ValueError, match="Feature schema changed"):
        explain(model, one.drop(columns="src_amount"), score)
    with pytest.raises(ValueError, match="top_k"):
        explain(model, one, score, top_k=0)


def test_single_positive_class_margin_is_log_odds_without_causal_claim(fitted_models):
    model = fitted_models["doc_source_cb_nan_sqrt"]
    positives = _frame().iloc[[7]].copy()
    positives.index = pd.Index(["positive-pattern"], name="document_id")
    score = float(model.scores(positives)[0])
    result = explain(model, positives, score)
    assert result["unit"] == "raw_log_odds"
    assert result["score"] > 0.5
    assert expit(result["raw_margin"]) > 0.5


def test_xgboost_interleaved_original_columns_keep_correct_attribution_identity():
    x = _frame()[["src_amount", "src_vendor", "src_quantity", "src_posting_key"]]
    model = DocumentLearner("doc_source_xgb_onehot_none", ["src_vendor", "src_posting_key"]).fit(x, _target())
    document = x.iloc[[7]]
    result = explain(model, document, float(model.scores(document)[0]), top_k=20)
    raw = model.model.get_booster().predict(DMatrix(model._features_for_score(document)), pred_contribs=True)[0]
    categories = model.encoder.named_transformers_["categorical"].categories_
    width = sum(len(values) for values in categories)
    observed = {item["feature"]: item["contribution"] for item in result["contributions"]}
    assert observed["src_vendor"] == pytest.approx(float(raw[:len(categories[0])].sum()), abs=1e-7)
    assert observed["src_amount"] == pytest.approx(float(raw[width + model.numeric.index("src_amount")]), abs=1e-7)


def test_xgboost_numeric_only_model_explanation_retains_all_original_fields():
    x = _frame()[["src_amount", "src_quantity"]]
    model = DocumentLearner("doc_source_xgb_onehot_none", []).fit(x, _target())
    document = x.iloc[[7]]
    result = explain(model, document, float(model.scores(document)[0]), top_k=20)
    assert {item["feature"] for item in result["contributions"]} == set(x.columns)
    assert result["base_value"] + sum(item["contribution"] for item in result["contributions"]) == pytest.approx(result["raw_margin"], abs=1e-5)
