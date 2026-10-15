import joblib
import numpy as np
import pandas as pd
from ieee_benchmark import models_v2
from ieee_benchmark.models import PARAMETERS as FROZEN_BASE_PARAMETERS


def test_stronger_context_model_preserves_native_explanation_and_v1_parameters(monkeypatch, tmp_path):
    before = FROZEN_BASE_PARAMETERS['catboost_sqrt_gpu']['params'].copy()
    monkeypatch.setitem(models_v2.PARAMETERS, 'catboost_sqrt_gpu', {'engine': 'catboost', 'params': {
        'iterations': 12, 'depth': 3, 'thread_count': 2, 'verbose': False, 'allow_writing_files': False}})
    frame = pd.DataFrame({'amount': np.arange(60), 'context': ['x', 'y'] * 30})
    labels = pd.Series([int(i > 40) for i in range(60)])
    model = models_v2.ContextLearner('catboost_sqrt_gpu', ['context']).fit(frame, labels)
    row = pd.DataFrame({'amount': [42.], 'context': ['unseen']}, index=[100])
    score = float(model.scores(row)[0])
    assert abs(model.explain(row, score)['additivity_error']) < 1e-5
    model.save(tmp_path / 'model.joblib')
    np.testing.assert_array_equal(joblib.load(tmp_path / 'model.joblib').scores(row), [score])
    assert FROZEN_BASE_PARAMETERS['catboost_sqrt_gpu']['params'] == before
