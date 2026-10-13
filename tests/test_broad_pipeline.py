import numpy as np
import pandas as pd
import pytest

from procurement.broad_pipeline import canonicalize, ReviewCalibration, score_packet, length_bin, coverage_match, expert_sample
from procurement.local_patterns import LocalPatterns
from procurement.analysis import BEFORE


def test_canonical_multisets_and_microsecond_source_units():
    stamps = pd.to_datetime(["2018-01-02T00:00Z", "2018-01-01T00:00Z", "2018-01-01T00:00Z"], utc=True).as_unit("us")
    events = pd.DataFrame({"case_id": ["a"]*3, "activity": ["C", "B", "A"], "timestamp": stamps})
    sequences, times = canonicalize(events)
    assert sequences["a"] == (("A", "B"), ("C",))
    assert times["a"][1] - times["a"][0] == 86400*10**9


def scores(n=600):
    frame = pd.DataFrame({"case_id": [str(i) for i in range(n)], "item_category": ["a"]*n, "length_bin": ["5-8"]*n,
                          "max_nll": np.arange(n), "tail_nll": np.arange(n), "gap_score": np.arange(n),
                          "unknown_activity_group_count": np.zeros(n, dtype=int), "unknown_group_count": np.zeros(n, dtype=int)})
    return frame


def test_budget_strict_ties_and_same_family_not_double_counted():
    frame = scores()
    frame.loc[frame.index[-10:], ["max_nll", "tail_nll", "gap_score"]] = 999
    cal = ReviewCalibration().fit(frame)
    result = cal.apply(frame)
    assert result.review_candidate.sum() == 0
    probe = scores(1)
    probe.loc[0, ["max_nll", "tail_nll"]] = 1000
    row = cal.apply(probe).iloc[0]
    assert row.signal_families == 1
    assert row.review_tier == "single_signal"


def test_no_more_than_frozen_fraction_and_backoff():
    frame = scores()
    cal = ReviewCalibration().fit(frame)
    assert cal.apply(frame).review_candidate.sum() == 3
    probe = scores(1)
    probe.loc[0, "item_category"] = "unseen"
    assert cal.apply(probe).iloc[0].max_nll_calibration == "global"
    probe.loc[0, "max_nll"] = np.nan
    row = cal.apply(probe).iloc[0]
    assert not row.max_nll_candidate and np.isnan(row.max_nll_percentile)


def test_packet_keeps_naive_or_missing_timestamp_unavailable():
    bundle = {}  # unsafe chronology is refused before looking up the model
    case = {"case_id": "a", "item_category": BEFORE, "goods_receipt_required": True}
    for stamp in (None, "2018-01-01T00:00:00"):
        result = score_packet(bundle, case, [{"case_id": "a", "event_id": "e", "activity": "Create Purchase Order Item", "timestamp": stamp}])
        assert result["local"] is None and result["local_unavailable"]
        assert result["typed"]["coverage"]["status"] != "assessed"


def test_input_validation_and_length_bins():
    with pytest.raises(ValueError):
        canonicalize(pd.DataFrame({"case_id": ["a"], "activity": [""], "timestamp": ["2018-01-01"]}))
    assert [length_bin(n) for n in (4,5,8,9,16,17)] == ["1-4", "5-8", "5-8", "9-16", "9-16", "17+"]


def test_specific_coverage_issue_and_group_ood():
    typed = {"coverage": {"status": "partial", "issues": [{"code": "missing_event_id"}]}}
    assert coverage_match(typed, {"expected_coverage": "naive_timestamps"}) is False
    typed["coverage"]["issues"].append({"code": "timezone_unspecified"})
    assert coverage_match(typed, {"expected_coverage": "naive_timestamps"}) is True
    cal = ReviewCalibration().fit(scores())
    probe = scores(1)
    probe.loc[0, "unknown_group_count"] = 1
    assert cal.apply(probe).iloc[0].ood_candidate


def test_expert_sample_has_both_prediction_groups_and_known_design():
    frame = scores(600)
    frame["combined_candidate"] = np.arange(600) < 15
    sample, protocol = expert_sample(frame)
    again, _ = expert_sample(frame.sample(frac=1, random_state=73))
    assert sample.equals(again)
    assert len(sample) == 45  # 15 candidate census + 30 outside
    assert set(sample.review_flag) == {False, True}
    assert protocol["total_population"] == 600
    assert sample.expert_label.eq("").all()
    assert np.isclose(sample.design_weight.sum(), 600)
