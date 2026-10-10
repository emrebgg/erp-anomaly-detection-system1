import numpy as np
import pandas as pd
import json
from pathlib import Path
from scipy.special import expit
import joblib
import pytest

from ledger_benchmark.advanced import FrozenScoreModel, operating_point


class _ColumnProbabilityModel:
    def __init__(self, column):
        self.column = column
        self.seen_columns = None

    def predict_proba(self, features):
        self.seen_columns = list(features.columns)
        score = features[self.column].to_numpy(dtype=float)
        return np.column_stack([1.0 - score, score])


def test_frozen_score_model_uses_each_models_declared_columns_and_exact_max():
    frame = pd.DataFrame({
        "a": [0.1, 0.8, 0.3],
        "b": [0.4, 0.2, 0.9],
        "irrelevant": [99.0, -10.0, 5.0],
    }, index=["entry-1", "entry-2", "entry-3"])
    first = _ColumnProbabilityModel("a")
    second = _ColumnProbabilityModel("b")
    model = FrozenScoreModel(
        "max",
        {"first": first, "second": second},
        {"first": ["a"], "second": ["b"]},
    )

    probabilities = model.predict_proba(frame)

    np.testing.assert_allclose(probabilities[:, 1], [0.4, 0.8, 0.9])
    np.testing.assert_allclose(probabilities[:, 0] + probabilities[:, 1], 1.0)
    assert first.seen_columns == ["a"]
    assert second.seen_columns == ["b"]
    changed_irrelevant = frame.assign(irrelevant=[-1e9, 1e9, 0.0])
    np.testing.assert_allclose(model.predict_proba(changed_irrelevant), probabilities)


def test_operating_point_prefers_feasible_both_90_threshold():
    y = np.array([0] * 10 + [1] * 10)
    scores = np.array([0.1] * 9 + [0.6] + [0.5] + [0.8] * 9)

    threshold, metrics = operating_point(y, scores)

    assert metrics["precision"] >= 0.90
    assert metrics["recall"] >= 0.90
    assert metrics["meets_precision_recall_90"] is True
    assert threshold == 0.5


def test_operating_point_falls_back_to_best_f1_when_both_90_is_impossible():
    y = np.array([1, 1, 0, 0, 0])
    scores = np.array([0.9, 0.1, 0.8, 0.7, 0.6])

    threshold, metrics = operating_point(y, scores)

    assert metrics["meets_precision_recall_90"] is False
    assert threshold == 0.9
    assert metrics["f1"] == 2 / 3


def test_saved_catboost_component_shap_values_reconstruct_selected_score_when_available():
    output = Path(__file__).resolve().parents[1] / "outputs" / "ledger2026_advanced"
    report_path = output / "benchmark.json"
    predictions_path = output / "predictions.parquet"
    model_path = output / "models.joblib"
    if not all(path.exists() for path in (report_path, predictions_path, model_path)):
        pytest.skip("Context-ledger frozen artifacts are not available")

    report = json.loads(report_path.read_text(encoding="utf-8"))
    selected = report["selected_model"]
    if "catboost" not in selected:
        pytest.skip("The frozen candidate does not use CatBoost")
    predictions = pd.read_parquet(predictions_path)
    bundle = joblib.load(model_path)
    model = bundle["model"].models[selected]
    row = predictions.loc[predictions.detector.eq(selected)].iloc[0]
    columns = bundle["model"].feature_columns[selected]
    features = row[columns].to_frame().T

    from catboost import Pool

    pool = Pool(features)
    contributions = np.asarray(model.get_feature_importance(pool, type="ShapValues"))[0]
    raw_logit = float(np.asarray(model.predict(pool, prediction_type="RawFormulaVal")).reshape(-1)[0])
    saved_component = float(row[f"component__{selected}"])

    assert np.isfinite(contributions).all()
    assert len(contributions) == len(columns) + 1
    assert float(contributions.sum()) == pytest.approx(raw_logit, abs=1e-6)
    assert expit(float(contributions.sum())) == pytest.approx(saved_component, abs=1e-6)
