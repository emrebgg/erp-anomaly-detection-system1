"""Scientific protocol checks for the label-free comparison, independent of downloaded data."""
import inspect

import numpy as np
import pytest
from sklearn.model_selection import train_test_split

from general_benchmark.core import UnsupervisedSuite, empirical_rank, evaluate, partitions


def data():
    rng = np.random.RandomState(31)
    x = rng.normal(size=(300, 5))
    y = np.zeros(300, dtype=int)
    y[-40:] = 1
    return x, y


def test_no_targets_accepted_by_estimator_fit():
    assert list(inspect.signature(UnsupervisedSuite.fit).parameters) == ['self', 'x']
    x, y = data()
    with pytest.raises(TypeError):
        UnsupervisedSuite(1).fit(x, y)


def test_official_style_split_matches_upstream_rng_consumption():
    rng = np.random.RandomState(3)
    x = rng.normal(size=(10021, 3))
    y = np.arange(len(x)) % 13 == 0
    upstream_rng = np.random.RandomState(2)
    source = upstream_rng.choice(np.arange(len(y)), 10000, replace=False)
    expected_train, expected_test = train_test_split(source, test_size=.3, stratify=y[source], random_state=upstream_rng)
    split = partitions(x, y, 2, 'adbench_style')
    np.testing.assert_array_equal(split['train_ids'], expected_train)
    np.testing.assert_array_equal(split['test_ids'], expected_test)


def test_group_holdout_never_shares_duplicate_inputs():
    x, y = data()
    x, y = np.repeat(x, 3, axis=0), np.repeat(y, 3)
    split = partitions(x, y, 3, 'group_holdout')
    assert split['audit']['train_test_shared_input_groups'] == 0
    assert split['audit']['distinct_input_groups'] == 300
    assert len(split['train_ids']) + len(split['test_ids']) == len(y)
    assert not set(split['train_ids']) & set(split['test_ids'])


def test_scaler_cannot_read_extreme_test_values():
    x, y = data()
    first = partitions(x, y, 1, 'adbench_style')
    x[first['test_ids']] *= 10000
    second = partitions(x, y, 1, 'adbench_style')
    np.testing.assert_array_equal(first['train_x'], second['train_x'])
    assert np.max(np.abs(second['test_x'])) > 10


def test_conflicting_duplicate_labels_are_visible_and_kept_together():
    x, y = data()
    x[-1] = x[0]
    result = partitions(x, y, 1, 'group_holdout')
    assert result['audit']['conflicting_label_groups'] == 1
    assert (0 in result['train_ids']) == (len(x) - 1 in result['train_ids'])


def test_empirical_ranks_use_fixed_training_reference_and_midties():
    assert empirical_rank([0, 1, 1, 2], [1])[0] == .5
    single = empirical_rank([0, 1, 2], [1.5])[0]
    assert empirical_rank([0, 1, 2], [1000, 1.5, -1000])[1] == single
    with pytest.raises(ValueError):
        empirical_rank([], [1])


def test_queue_budget_never_uses_number_of_true_anomalies():
    ids = np.arange(100)
    scores = ids.astype(float)
    y = np.zeros(100, dtype=int)
    y[-10:] = 1
    first = evaluate(y, scores, ids)
    y[-40:] = 1
    second = evaluate(y, scores, ids)
    assert first['top_5pct']['reviewed'] == second['top_5pct']['reviewed'] == 5
    assert first['top_5pct']['precision'] == second['top_5pct']['precision'] == 1
    assert first['top_5pct']['recall'] != second['top_5pct']['recall']


def test_budget_ties_break_by_source_id_not_ground_truth():
    y = np.zeros(100, dtype=int)
    y[0] = 1
    assert evaluate(y, np.ones(100), np.arange(100))['top_1pct']['tp'] == 1
    assert evaluate(y, np.ones(100), np.arange(100)[::-1])['top_1pct']['tp'] == 0


def test_frozen_suite_scores_invariant_to_test_batch_and_order():
    x, y = data()
    split = partitions(x, y, 1, 'adbench_style')
    suite = UnsupervisedSuite(1).fit(split['train_x'])
    before = suite.scores(split['test_x'][:3])
    batch = suite.scores(split['test_x'])
    for method, scores in before.items():
        np.testing.assert_allclose(scores, batch[method][:3], rtol=1e-12, atol=1e-12)


def test_metrics_reject_unaligned_or_nonfinite_scores():
    with pytest.raises(ValueError):
        evaluate([0, 1], [np.nan, 1], [0, 1])
    with pytest.raises(ValueError):
        evaluate([0, 1], [0, 1], [0, 0])
