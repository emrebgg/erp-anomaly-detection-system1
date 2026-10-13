import numpy as np
import pytest
from labeled_erp.pipeline import validate_split, threshold_from_validation, metrics, SPLIT


def test_split_holds_out_every_copy_of_selected_template():
    validate_split()
    broken = {key: list(value) for key,value in SPLIT.items()}
    broken["test_templates"].append(1)
    with pytest.raises(ValueError):
        validate_split(broken)


def test_validation_selection_rejects_nonfinite_and_requires_supported_point():
    y = np.array([0]*40 + [1]*20)
    scores = np.array([.1]*40 + [.9]*20)
    threshold, choice = threshold_from_validation(y, scores)
    assert choice["target_met"] and metrics(y, scores, threshold)["tp"] == 20
    with pytest.raises(ValueError):
        threshold_from_validation(y, np.full(60,np.nan))
    threshold, choice = threshold_from_validation([0,1], [.1,.9])
    assert not choice["target_met"]  # one TP cannot establish the target


def test_empty_novel_subset_has_no_fabricated_accuracy():
    result = metrics([], [], .5)
    assert result["records"] == 0 and result["precision"] is None and result["recall"] is None
    assert metrics([0,1,1], [.8,.9,.1], .5) == {"records":3,"tp":1,"fp":1,"fn":1,"tn":0,
                                             "precision":.5,"recall":.5,"f1":.5,
                                             "average_precision": pytest.approx(5/6),"threshold":.5}
