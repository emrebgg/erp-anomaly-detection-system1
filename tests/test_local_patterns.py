import json

import numpy as np
import pandas as pd
import pytest

from procurement.local_patterns import END, START, UNK, LocalPatterns


def _fit(rows, sequences, times=None, **kwargs):
    return LocalPatterns(min_category_cases=kwargs.pop("min_category_cases", 1),
                         **kwargs).fit(rows, sequences, times)


def test_local_maximum_surprisal_survives_normal_trace_padding():
    normal = (("PO",), ("GR",), ("IR",), ("CI",))
    sequences = {f"train-{index}": normal for index in range(60)}
    train = pd.DataFrame({"case_id": list(sequences), "item_category": ["A"] * len(sequences)})
    model = _fit(train, sequences)
    rare = (("PO",), ("GR",), ("IR",), ("RARE",), ("CI",))
    padded = rare + (("PO",), ("GR",), ("IR",), ("CI",)) * 12
    scored = model.score(
        pd.DataFrame({"case_id": ["short", "padded"], "item_category": ["A", "A"]}),
        {"short": rare, "padded": padded},
    )
    assert scored.loc[0, "max_nll"] == scored.loc[1, "max_nll"]
    assert scored.loc[0, "max_nll"] > scored.loc[0, "mean_nll"]
    assert scored.loc[1, "max_nll"] > scored.loc[1, "mean_nll"]


def test_tied_timestamp_group_is_one_order_invariant_multiset_and_not_an_edge():
    rows = pd.DataFrame({"case_id": [f"t{i}" for i in range(60)], "item_category": ["A"] * 60})
    sequences = {case_id: (("GR", "IR"), ("CI",)) for case_id in rows.case_id}
    times = {case_id: ("2020-01-01T00:00:00Z", "2020-01-01T01:00:00Z") for case_id in rows.case_id}
    model = _fit(rows, sequences, times)
    left = model.inspect("left", "A", (("GR", "IR"), ("CI",)), times["t0"])
    right = model.inspect("right", "A", (("IR", "GR"), ("CI",)), times["t0"])
    assert left["mean_nll"] == right["mean_nll"]
    assert left["max_nll"] == right["max_nll"]
    assert all(item["from_group"] != ["GR"] or item["to_group"] != ["IR"]
               for item in left["worst_transitions"])
    assert left["valid_gap_count"] == 1


def test_conditional_gap_score_flags_delayed_transition_and_explains_interval():
    sequence = (("PO",), ("GR",))
    rows = pd.DataFrame({"case_id": [f"t{i}" for i in range(40)], "item_category": ["A"] * 40})
    sequences = {case_id: sequence for case_id in rows.case_id}
    times = {case_id: (pd.Timestamp("2020-01-01", tz="UTC"),
                       pd.Timestamp("2020-01-01 01:00", tz="UTC")) for case_id in rows.case_id}
    model = _fit(rows, sequences, times, min_gap_transitions=30)
    usual = model.score(pd.DataFrame({"case_id": ["usual"], "item_category": ["A"]}),
                        {"usual": sequence}, {"usual": times["t0"]}).iloc[0]
    delayed_times = (pd.Timestamp("2020-01-01", tz="UTC"), pd.Timestamp("2020-01-05", tz="UTC"))
    delayed = model.inspect("delayed", "A", sequence, delayed_times)
    assert delayed["gap_score"] > usual.gap_score
    assert delayed["worst_gaps"][0]["backoff"] == "category_transition"
    assert delayed["worst_gaps"][0]["train_support"] == 40
    assert delayed["worst_gaps"][0]["gap_hours"] == 96.0


def test_sparse_category_uses_global_reference_and_marks_backoff():
    normal = (("PO",), ("GR",))
    sequences = {f"a{i}": normal for i in range(50)}
    sequences["rare"] = normal
    rows = pd.DataFrame({"case_id": list(sequences),
                         "item_category": ["A"] * 50 + ["B"]})
    model = LocalPatterns(min_category_cases=50).fit(rows, sequences)
    detail = model.inspect("query", "B", normal)
    assert detail["known_category"] is False
    assert detail["category_backoff"] is True
    assert detail["worst_transitions"]
    assert all(item["category_backoff"] for item in detail["worst_transitions"])


def test_unknown_activity_does_not_mutate_train_vocabulary_or_reference_counts():
    normal = (("PO",), ("GR",))
    sequences = {f"a{i}": normal for i in range(50)}
    rows = pd.DataFrame({"case_id": list(sequences), "item_category": ["A"] * 50})
    model = LocalPatterns(min_category_cases=50).fit(rows, sequences)
    vocab_before = set(model.vocabulary)
    count_before = dict(model.global_first_stats)
    detail = model.inspect("ood", "A", (("FUTURE_ACTIVITY",),))
    assert detail["coverage_status"] == "all_groups_unseen"
    assert detail["unknown_group_count"] == 1
    assert detail["unknown_activity_group_count"] == 1
    assert set(model.vocabulary) == vocab_before
    assert model.global_first_stats == count_before
    json.dumps(detail, allow_nan=False)


def test_empty_trace_has_insufficient_coverage_and_missing_case_fails():
    normal = (("PO",), ("GR",))
    sequences = {f"a{i}": normal for i in range(50)}
    rows = pd.DataFrame({"case_id": list(sequences), "item_category": ["A"] * 50})
    model = LocalPatterns(min_category_cases=1).fit(rows, sequences)
    empty = model.score(pd.DataFrame({"case_id": ["empty"], "item_category": ["A"]}), {"empty": ()}).iloc[0]
    assert empty.coverage_status == "insufficient_sequence_coverage"
    assert np.isnan(empty.mean_nll)
    assert np.isnan(empty.max_nll)
    with pytest.raises(ValueError, match="missing scoring sequence"):
        model.score(pd.DataFrame({"case_id": ["missing"], "item_category": ["A"]}), {})


def test_invalid_or_negative_timestamps_are_not_converted_to_zero_gap():
    sequence = (("PO",), ("GR",))
    rows = pd.DataFrame({"case_id": [f"t{i}" for i in range(30)], "item_category": ["A"] * 30})
    sequences = {case_id: sequence for case_id in rows.case_id}
    train_times = {case_id: ("2020-01-01T00:00:00Z", "2020-01-01T01:00:00Z")
                   for case_id in rows.case_id}
    model = LocalPatterns(min_category_cases=1).fit(rows, sequences, train_times)
    result = model.inspect("bad", "A", sequence,
                           ("2020-01-02T00:00:00Z", "not-a-time"))
    assert result["invalid_gap_count"] == 1
    assert result["gap_score"] is None
    assert result["timing_status"] == "invalid"
    assert result["timing_coverage_status"] == "invalid"
    json.dumps(result, allow_nan=False)


def test_group_times_must_align_with_groups():
    rows = pd.DataFrame({"case_id": [f"t{i}" for i in range(30)], "item_category": ["A"] * 30})
    sequences = {case_id: (("PO",), ("GR",)) for case_id in rows.case_id}
    with pytest.raises(ValueError, match="group_times length"):
        LocalPatterns().fit(rows, sequences, {"t0": ["2020-01-01"]})


def test_additive_transition_probabilities_normalize_over_states_unk_and_end():
    sequence = (("PO",), ("GR",), ("CI",))
    rows = pd.DataFrame({"case_id": [f"t{i}" for i in range(50)], "item_category": ["A"] * 50})
    sequences = {case_id: sequence for case_id in rows.case_id}
    model = LocalPatterns(min_category_cases=1, min_second_order_transitions=10_000).fit(rows, sequences)
    context = (START, ("PO",))
    previous = ("PO",)
    targets = [*model.vocabulary, UNK, END]
    probabilities = [model.transition_probability("A", context, previous, target) for target in targets]
    assert model.target_vocabulary_size == len(targets)
    assert sum(probabilities) == pytest.approx(1.0)


def test_missing_categories_always_back_off_and_bulk_scores_omit_evidence():
    sequence = (("PO",), ("GR",))
    rows = pd.DataFrame({"case_id": [f"t{i}" for i in range(50)], "item_category": [None] * 50})
    sequences = {case_id: sequence for case_id in rows.case_id}
    model = LocalPatterns(min_category_cases=1).fit(rows, sequences)
    result = model.score(pd.DataFrame({"case_id": ["q"], "item_category": [None]}), {"q": sequence})
    detail = model.inspect("q", None, sequence)
    assert None not in model.known_categories
    assert result.loc[0, "known_category"] is False or not result.loc[0, "known_category"]
    assert "_transitions" not in result.columns
    assert detail["category_backoff"] is True
    assert detail["timing_coverage_status"] == "absent"
    json.dumps(detail, allow_nan=False)


def test_invalid_training_times_and_empty_training_sequences_are_rejected():
    rows = pd.DataFrame({"case_id": ["a"], "item_category": ["A"]})
    with pytest.raises(ValueError, match="empty training sequence"):
        LocalPatterns().fit(rows, {"a": ()})
    sequence = (("PO",), ("GR",))
    with pytest.raises(ValueError, match="invalid training timestamp"):
        LocalPatterns().fit(rows, {"a": sequence}, {"a": ("2020-01-01", "bad-time")})
    with pytest.raises(ValueError, match="reversed training timestamps"):
        LocalPatterns().fit(rows, {"a": sequence}, {"a": ("2020-01-02", "2020-01-01")})


def test_activity_values_must_not_be_null_or_reserved():
    rows = pd.DataFrame({"case_id": ["a"], "item_category": ["A"]})
    with pytest.raises(ValueError, match="activities must be nonblank"):
        LocalPatterns().fit(rows, {"a": ((None,),)})
    with pytest.raises(ValueError, match="reserved model token"):
        LocalPatterns().fit(rows, {"a": (("__END__",),)})

