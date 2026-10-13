import numpy as np
import pandas as pd
import pytest
from labeled_erp.pipeline_v2 import study_splits, select_model, pooled_metrics, FOLDS


def test_outer_template_groups_cover_all_source_once_and_keep_validation_separate():
    splits = study_splits()
    test = []
    for name, split in splits.items():
        train, val, held = [set(split[x + "_templates"]) for x in ("train", "validation", "test")]
        assert not train & val and not train & held and not val & held
        if name != "primary":
            test.extend(held)
    assert sorted(test) == list(range(1, 23))


def test_model_selection_obeys_validation_operating_point_then_ap():
    choices = {
        "high_ap": {"target_met": False, "f1": .3, "precision": .8},
        "better_f1": {"target_met": False, "f1": .7, "precision": .8},
        "supported_target": {"target_met": True, "f1": .6, "precision": .91},
    }
    ap = {"high_ap": .99, "better_f1": .8, "supported_target": .7}
    assert select_model(choices, ap) == "supported_target"
    assert select_model({k: v for k, v in choices.items() if k != "supported_target"}, ap) == "better_f1"


def test_pooled_decisions_do_not_invent_a_shared_threshold_or_rank_metric():
    rows = pd.DataFrame({"label": [1, 1, 0, 0], "predicted": [1, 0, 1, 0]})
    result = pooled_metrics(rows)
    assert [result[x] for x in ("tp", "fp", "fn", "tn")] == [1, 1, 1, 1]
    assert result["precision"] == .5 and result["recall"] == .5
    assert result["average_precision"] is None and "threshold" not in result
