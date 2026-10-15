import numpy as np
import pytest

from erpsim_context.fold_overlap_v5 import summarize


def test_group_overlap_counts_include_all_documents_and_positive_matches():
    result = summarize(["a", "a", "b", "b", "c"], [0, 0, 1, 1, 0], [0, 1, 1, 2, 0])
    assert result["documents"] == 5
    assert result["input_groups"] == 3
    assert result["groups_spanning_folds"] == 2
    assert result["documents_in_spanning_groups"] == 4
    assert result["positive_groups_spanning_folds"] == 1
    assert result["positive_documents_in_spanning_groups"] == 2
    assert sum(row["validation_documents"] for row in result["folds"]) == 5
    assert [row["positive_validation_documents_with_group_in_training"] for row in result["folds"]] == [0, 1, 1]


def test_repeated_group_within_one_fold_is_not_training_overlap():
    result = summarize(["a", "a", "b"], [0, 1, 0], [0, 0, 1])
    assert result["groups_spanning_folds"] == 0
    assert result["positive_documents_in_spanning_groups"] == 0


@pytest.mark.parametrize("groups,labels,folds", [([], [], []), (["a"], [1], [3]),
    (["a"], [np.nan], [0]), (["a"], [2], [0]), ([""], [0], [0]), (["a"], [0, 1], [0])])
def test_invalid_or_incomplete_document_inputs_are_rejected(groups, labels, folds):
    with pytest.raises(ValueError):
        summarize(groups, labels, folds)
