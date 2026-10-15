import numpy as np
import pandas as pd
import pytest
from ieee_benchmark import models


@pytest.fixture
def data():
    rng = np.random.default_rng(42)
    x = pd.DataFrame({'amount': rng.normal(size=120), 'card': ['a', 'b', '__MISSING__'] * 40})
    y = pd.Series((x.amount > .7).astype(int), index=x.index)
    return x, y


@pytest.mark.parametrize('name', ['catboost_sqrt_gpu', 'lightgbm_weight10'])
def test_native_learners_unseen_categories_saved_scores_and_shap(monkeypatch, tmp_path, data, name):
    x, y = data
    params = ({'iterations': 12, 'depth': 3, 'verbose': False, 'allow_writing_files': False, 'thread_count': 2}
              if models.PARAMETERS[name]['engine'] == 'catboost' else
              {'n_estimators': 12, 'num_leaves': 7, 'min_child_samples': 5, 'verbosity': -1, 'n_jobs': 2})
    monkeypatch.setitem(models.PARAMETERS, name, {'engine': models.PARAMETERS[name]['engine'], 'params': params})
    model = models.IeeeLearner(name, ['card']).fit(x, y)
    test = pd.DataFrame({'amount': [.3, np.nan], 'card': ['never_seen', '__MISSING__']}, index=[1000, 1001])
    scores = model.scores(test)
    model.save(tmp_path / 'model.joblib')
    np.testing.assert_array_equal(models.joblib.load(tmp_path / 'model.joblib').scores(test), scores)
    evidence = model.explain(test.iloc[:1], float(scores[0]))
    assert abs(evidence['additivity_error']) < 1e-5
    assert sum(item['contribution'] for item in evidence['contributions']) + evidence['other_contribution'] + evidence['base_value'] == pytest.approx(evidence['raw_margin'])
    with pytest.raises(ValueError):
        model.scores(test[['card', 'amount']])
    with pytest.raises(ValueError):
        model.explain(test.iloc[:1], .12345)


def test_fit_rejects_label_misalignment_and_forbidden_fields(data):
    x, y = data
    learner = models.IeeeLearner('catboost_sqrt_gpu', ['card'])
    with pytest.raises(ValueError):
        learner.fit(x, y.iloc[::-1])
    with pytest.raises(ValueError):
        learner.fit(x.assign(isFraud=y), y)


def test_ensemble_preserves_fixed_components_without_score_normalization():
    frame = pd.DataFrame({name: [i / 10, (i + 1) / 10] for i, name in enumerate(models.CANDIDATES)})
    scored = models.ensemble_scores(frame)
    np.testing.assert_array_equal(scored.mean_all, frame.mean(axis=1))
    np.testing.assert_array_equal(scored.max_all, frame.max(axis=1))
    with pytest.raises(ValueError):
        models.ensemble_scores(frame.iloc[:, ::-1])
