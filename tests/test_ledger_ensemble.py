import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from scipy.special import expit, logit

from ledger_benchmark.advanced import LogitMeanModel, raw_contributions
from ledger_benchmark.artifacts import active_output
from ledger_release import release

ROOT = Path(__file__).resolve().parents[1]


class _Fixed:
    def __init__(self, scores):
        self.scores = np.asarray(scores, dtype=float)

    def predict_proba(self, features):
        return np.column_stack([1 - self.scores, self.scores])


def test_logit_mean_averages_member_log_odds_not_probabilities():
    model = LogitMeanModel({'a': _Fixed([.9, .5]), 'b': _Fixed([.1, .99])})
    scores = model.predict_proba(pd.DataFrame({'x': [0, 0]}))[:, 1]
    np.testing.assert_allclose(scores, expit([0, (logit(.5) + logit(.99)) / 2]), atol=1e-12)
    assert scores[1] != pytest.approx((.5 + .99) / 2)


def test_ensemble_contributions_reconstruct_the_averaged_score():
    from catboost import CatBoostClassifier
    from lightgbm import LGBMClassifier
    rng = np.random.default_rng(3)
    x = pd.DataFrame(rng.normal(size=(300, 4)), columns=list('abcd'))
    y = (x.a + .5 * x.b + rng.normal(scale=.5, size=300) > 0).astype(int)
    members = {'cat': CatBoostClassifier(iterations=30, depth=3, verbose=False, random_seed=1,
                                         allow_writing_files=False).fit(x, y),
               'lgbm': LGBMClassifier(n_estimators=30, num_leaves=7, verbosity=-1, random_state=1).fit(x, y)}
    model = LogitMeanModel(members)
    contributions = raw_contributions(model, x.head(5))
    assert contributions.shape == (5, 5)
    np.testing.assert_allclose(expit(contributions.sum(axis=1)), model.predict_proba(x.head(5))[:, 1], atol=1e-7)
    np.testing.assert_allclose(contributions, (raw_contributions(members['cat'], x.head(5))
                                               + raw_contributions(members['lgbm'], x.head(5))) / 2)


def _candidate(root, folder, f1, counts):
    output = root / 'outputs' / folder
    output.mkdir(parents=True)
    tp, fp, fn = counts
    plan = {'test_labels_used_for_selection': False, 'selected_model': 'model',
            'validation_metrics': {'model': {'precision': .95, 'recall': .95, 'f1': f1, 'average_precision': f1,
                                             'true_positive': tp, 'false_positive': fp, 'false_negative': fn}}}
    (output / 'development.json').write_text(json.dumps(plan))
    (output / 'benchmark.json').write_text('{}')
    (output / 'models.joblib').write_bytes(b'frozen')
    (output / 'operating_points.json').write_text('{}')


def test_release_preference_applies_only_to_an_exact_h1_tie_and_is_recorded(tmp_path):
    _candidate(tmp_path, 'ledger2026_counterparts_controls', .9644, (203, 2, 13))
    _candidate(tmp_path, 'ledger2026_ensemble_controls', .9643, (203, 2, 13))
    _candidate(tmp_path, 'ledger2026_controls', .9598, (203, 4, 13))
    assert release(tmp_path)['output_folder'] == 'ledger2026_counterparts_controls'
    tied = release(tmp_path, 'ledger2026_ensemble_controls')
    assert tied['output_folder'] == 'ledger2026_ensemble_controls'
    assert tied['tie_break']['rule_choice'] == 'ledger2026_counterparts_controls'
    assert active_output(tmp_path) == tmp_path / 'outputs/ledger2026_ensemble_controls'
    # A worse H1 result can never be activated by stating a preference.
    worse = release(tmp_path, 'ledger2026_controls')
    assert worse['output_folder'] == 'ledger2026_counterparts_controls'
    assert 'tie_break' not in worse


def test_released_ensemble_explanation_reconstructs_its_saved_component_score():
    output = active_output(ROOT)
    if not all((output / name).exists() for name in ('predictions.parquet', 'models.joblib')):
        pytest.skip('Released ledger artifacts are not available')
    bundle = joblib.load(output / 'models.joblib')
    names = [name for name, model in bundle['model'].models.items() if isinstance(model, LogitMeanModel)]
    if not names:
        pytest.skip('Released model has no averaged component')
    predictions = pd.read_parquet(output / 'predictions.parquet')
    rows = predictions.loc[predictions.detector.eq(names[0])].head(3)
    features = rows[bundle['model'].feature_columns[names[0]]]
    contributions = raw_contributions(bundle['model'].models[names[0]], features)
    np.testing.assert_allclose(expit(contributions.sum(axis=1)), rows[f'component__{names[0]}'], atol=1e-6)
    from ledger_benchmark.ui import explain_component
    explanation = explain_component(rows.iloc[0], bundle)
    assert set(explanation.columns) == {'alan', 'özellik', 'değer', 'model_katkısı'}
