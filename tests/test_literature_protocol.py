import json

import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from literature_benchmark.metrics import WeightedAP, evaluate, paired_group_bootstrap
from literature_benchmark.models import BASELINES, PRIMARY, crossfit_folds, estimator
from literature_benchmark.pipeline import parameter_record
from literature_benchmark.source import split


@pytest.mark.parametrize('seed', range(8))
def test_fast_weighted_ap_matches_sklearn_with_ties_and_zero_weights(seed):
    rng = np.random.RandomState(seed)
    y = rng.randint(0, 2, 120)
    score = rng.randint(0, 8, 120).astype(float)
    weights = rng.randint(0, 4, 120)
    assert WeightedAP(y, score)(weights) == pytest.approx(average_precision_score(y, score, sample_weight=weights), abs=1e-12)


def test_group_crossfit_is_disjoint_and_covers_each_training_row_once():
    rng = np.random.RandomState(32)
    x = np.repeat(rng.normal(size=(100, 4)), 3, axis=0)
    y = np.repeat(np.arange(100) % 2, 3)
    groups = np.repeat(np.arange(100), 3)
    folds = crossfit_folds(x, y, groups, 1)
    assert sorted(np.concatenate([valid for _, valid in folds])) == list(range(300))
    assert all(not set(groups[train]) & set(groups[valid]) for train, valid in folds)


def test_training_labels_match_source_ids_without_entering_predictors():
    rng = np.random.RandomState(3)
    x, y = rng.normal(size=(200, 4)), np.arange(200) % 3 == 0
    result = split(x, y, 1, 'adbench_style')
    np.testing.assert_array_equal(result['train_y'], y[result['train_ids']])
    assert result['train_x'].shape[1] == 4
    assert not set(result['train_ids']) & set(result['test_ids'])


def test_proposed_model_and_base_parameters_fixed_without_label_search():
    model = estimator(PRIMARY, 1, [(np.array([0]), np.array([1]))])
    assert len(model.estimators) == 4 and model.passthrough is False
    assert model.final_estimator.C == 1
    assert model.stack_method == 'predict_proba'
    with pytest.raises(ValueError):
        estimator(PRIMARY, 1)


def test_default_parameter_record_is_portable_strict_json():
    parameters = parameter_record({name: estimator(name, 1).get_params() for name in BASELINES})
    json.dumps(parameters, allow_nan=False)
    assert parameters['XGB']['missing'] == 'nan'


def test_evaluation_uses_fixed_half_threshold_not_an_oracle_cutoff():
    metric = evaluate(np.array([0, 0, 1, 1]), np.array([.1, .7, .6, .4]))
    assert metric['threshold'] == .5
    assert (metric['tp'], metric['fp'], metric['fn'], metric['tn']) == (1, 1, 1, 1)
    with pytest.raises(ValueError):
        evaluate(np.array([0, 1]), np.array([.1, 2]))


def test_bootstrap_preserves_shared_groups_and_reselects_strongest_baseline():
    runs = []
    for offset in [0, 5, 10]:
        groups = np.arange(40) + offset
        y = groups % 3 == 0
        row = {'groups': groups, 'y': y.astype(int), PRIMARY: y.astype(float)}
        for name in BASELINES:
            row[name] = np.ones(40) * .5
        runs.append(row)
    first = paired_group_bootstrap(runs, repeats=40, seed=7)
    assert first == paired_group_bootstrap(runs, repeats=40, seed=7)
    assert first['lower_pp'] > 0 and first['valid_repeats'] == 40
