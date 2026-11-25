from copy import deepcopy

import numpy as np
import pytest

from procurement_desktop.dataset_library.inspection import inspect, training_reference


def test_field_replacement_measures_signed_response_without_mutation():
    names = ['amount', 'constant', 'currency=EUR', 'currency=TRY', 'missingindicator_amount']
    train = np.array([[10, 8, 1, 0, 0], [20, 8, 1, 0, 0], [30, 8, 0, 1, 1]], dtype=float)
    matrix = np.array([[90, 8, 0, 1, 1]], dtype=float)
    saved_train, saved_matrix = train.copy(), matrix.copy()
    predict = lambda x: x[:, 0] / 100 - .2 * x[:, 3] + .1 * x[:, 4]
    reference = training_reference(names, train)
    saved_reference = deepcopy(reference)
    result = inspect(matrix, predict(matrix), predict, reference)[0]
    assert [r['field'] for r in result] == ['amount', 'currency']
    assert result[0]['score_delta'] == pytest.approx(.8)
    assert result[0]['reference'] == {'amount': 20., 'missingindicator_amount': 0.}
    assert result[1]['score_delta'] == pytest.approx(-.2)
    assert result[1]['direction'] == 'lowers_score'
    assert result[1]['reference'] == {'currency=EUR': 1.}
    np.testing.assert_array_equal(train, saved_train)
    np.testing.assert_array_equal(matrix, saved_matrix)
    for first, saved in zip(reference, saved_reference, strict=True):
        np.testing.assert_array_equal(first['reference'], saved['reference'])


def test_top_three_ties_are_stable_and_zero_response_has_no_invented_reason():
    train = np.zeros((3, 5))
    names = ['z', 'c', 'b', 'a', 'ignored']
    reference = training_reference(names, train)
    x = np.array([[1, 1, 1, 1, 0]], dtype=float)
    result = inspect(x, x.sum(axis=1), lambda m: m.sum(axis=1), reference)
    assert [r['field'] for r in result[0]] == ['a', 'b', 'c']
    assert inspect(x, np.array([.7]), lambda m: np.full(len(m), .7), reference) == [[]]
    assert inspect(x[:0], np.array([]), lambda m: m.sum(axis=1), reference) == []


def test_categorical_reference_is_observed_joint_vector_and_cancellation_propagates():
    names = ['category=a', 'category=b']
    train = np.array([[1, 0], [0, 1]], dtype=float)
    reference = training_reference(names, train)
    assert any(np.array_equal(reference[0]['reference'], row) for row in train)
    def cancel():
        raise InterruptedError('cancelled')
    with pytest.raises(InterruptedError):
        inspect(train, train.sum(axis=1), lambda m: m.sum(axis=1), reference, cancel)
