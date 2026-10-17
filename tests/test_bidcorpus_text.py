import numpy as np
import pytest

from general_benchmark.bidcorpus import choose_threshold, estimator, evaluate, normalized_text_hash


def test_duplicate_audit_covers_case_spacing_and_unicode():
    assert normalized_text_hash('  AÇÃO  Financeira\n') == normalized_text_hash('ação financeira')


def test_validation_threshold_ties_choose_highest():
    y = np.array([[0, 1], [1, 0]])
    assert choose_threshold(y, np.array([[.01, .99], [.99, .01]])) == .9


def test_multilabel_precision_recall_and_subset_accuracy_are_distinct():
    y = np.zeros((2, 7), dtype=int)
    y[0, 0] = y[1, 1] = 1
    score = y.astype(float)
    score[0, 2] = 1
    r = evaluate(y, score, .5)
    assert r['subset_accuracy'] == .5
    assert r['precision_micro'] == pytest.approx(2 / 3)
    assert r['recall_micro'] == 1
    assert r['per_label']['certidao_protesto']['tp'] == 1


def test_text_estimator_rejects_unknown_family():
    with pytest.raises(ValueError):
        estimator('chosen_from_test')
