"""Exercise calibration constraints, network separation and prediction allowlists."""
import numpy as np
import pandas as pd
import pytest

from invoice_benchmark.augmentation_metrics_v3 import grouped_metrics, grouped_operating_point, select_candidate
from invoice_benchmark.augmentation_models_v3 import AugmentedClassifier, CANDIDATES, candidate_scores
from invoice_benchmark.augmentation_protocol_v3 import ROLES, require_seed, validate_roles
from invoice_benchmark.metrics import evaluate
from invoice_benchmark.pair_models_v2 import COLUMNS


def test_threshold_matches_exhaustive_group_constrained_search_with_ties():
    rng = np.random.default_rng(816)
    for _ in range(12):
        y = np.tile(np.r_[np.ones(22, dtype=int), np.zeros(90, dtype=int)], 2)
        groups = np.repeat(['first', 'second'], 112)
        scores = np.round(np.where(y, rng.uniform(.7, 1, len(y)), rng.uniform(0, .85, len(y))), 2)
        threshold, result = grouped_operating_point(y, scores, groups)
        points = [(float(t), grouped_metrics(y, scores, groups, t)) for t in np.unique(scores)]
        eligible = [item for item in points if item[1]['network_precision_gate']]
        if eligible:
            expected = max(eligible, key=lambda item: (item[1]['recall'], item[1]['f1'], item[1]['precision'], item[0]))
        else:
            expected = max(points, key=lambda item: (item[1]['f1'], item[1]['precision'], item[0]))
        assert threshold == expected[0]
        assert result == expected[1]
        assert result['records'] == len(y)


def test_per_network_precision_gate_cannot_hide_a_bad_network_with_pooling():
    y = np.r_[np.ones(100), np.zeros(10), np.ones(10), np.zeros(100)].astype(int)
    groups = np.r_[np.repeat('large', 110), np.repeat('small', 110)]
    scores = np.r_[np.repeat(.9, 100), np.repeat(.1, 10), np.repeat(.9, 10), np.repeat(.8, 10), np.repeat(.1, 90)]
    assert evaluate(y, scores, .8)['precision'] >= .9
    assert not grouped_metrics(y, scores, groups, .8)['network_precision_gate']
    threshold, result = grouped_operating_point(y, scores, groups)
    assert threshold == .9 and result['network_precision_gate']


@pytest.mark.parametrize('groups', [np.repeat('one', 8), np.array(['a'] * 4 + ['b'] * 3)])
def test_invalid_calibration_network_alignment_is_rejected(groups):
    with pytest.raises(ValueError):
        grouped_operating_point(np.array([0, 1] * 4), np.linspace(0, 1, 8), groups)


def test_network_roles_are_disjoint_and_test_generation_requires_freeze():
    validate_roles()
    assert len(set(seed for values in ROLES.values() for seed in values)) == 10
    for role, seeds in ROLES.items():
        for seed in seeds:
            if role == 'test':
                with pytest.raises(ValueError, match='freeze'):
                    require_seed(seed, role)
            require_seed(seed, role, {'sealed_before_test_generation': True})
            with pytest.raises(ValueError):
                require_seed(seed, 'other')
    with pytest.raises(ValueError):
        require_seed(2026101601, 'test', {'sealed_before_test_generation': True})


def test_candidate_selection_prioritizes_precision_gate_before_recall():
    results = {'bad_gate': {'network_precision_gate': False, 'recall': 1., 'f1': .99, 'average_precision': .99},
               'good_gate': {'network_precision_gate': True, 'recall': .91, 'f1': .92, 'average_precision': .97}}
    assert select_candidate(results) == 'good_gate'


def test_models_project_only_frozen_74_inputs_and_multiclass_normal_complement():
    class Model:
        classes_ = np.array([1, 0, 2])
        def predict_proba(self, data):
            assert list(data) == COLUMNS
            return np.tile([.1, .2, .7], (len(data), 1))
    features = pd.DataFrame({name: [0, 0] for name in COLUMNS})
    features['fraud_injected'] = [0, 1]
    features['fraud_topology'] = ['T1', 'T2']
    learner = AugmentedClassifier('aug_multiclass_d6')
    learner.model = Model()
    np.testing.assert_allclose(learner.scores(features), [.8, .8])
    with pytest.raises(ValueError):
        AugmentedClassifier('unknown')


def test_fusion_is_fixed_max_of_general_and_specialist_scores():
    class Model:
        def __init__(self, scores): self.values = np.array(scores)
        def scores(self, _): return self.values
    models = {name: Model([.1, .7]) for name in CANDIDATES if name != 'aug_t2_max'}
    models['t2_specialist'] = Model([.8, .2])
    scores = candidate_scores(models, None)
    assert tuple(scores) == CANDIDATES
    np.testing.assert_allclose(scores['aug_t2_max'], [.8, .7])
