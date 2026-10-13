import json
import io
import joblib

import numpy as np
import pandas as pd
import pytest

from procurement.local_patterns_v2 import LocalPatternsV2


def _data(hours_by_case, category_by_case=None, sequence=(('PO',), ('GR',))):
    ids = list(hours_by_case)
    categories = category_by_case or {case_id: 'A' for case_id in ids}
    rows = pd.DataFrame({'case_id': ids, 'item_category': [categories[c] for c in ids]})
    sequences = {case_id: sequence for case_id in ids}
    times = {case_id: (pd.Timestamp('2020-01-01T00:00:00Z'),
                       pd.Timestamp('2020-01-01T00:00:00Z') + pd.Timedelta(hours=hours_by_case[case_id]))
             for case_id in ids}
    return rows, sequences, times


def _query(model, case_id, category, hours, sequence=(('PO',), ('GR',))):
    start = pd.Timestamp('2021-01-01T00:00:00Z')
    return model.inspect(case_id, category, sequence,
                         (start, start + pd.Timedelta(hours=hours)))


def test_empirical_tail_tie_mass_is_zero_and_long_gap_gets_surprisal():
    rows, sequences, times = _data({f't{i}': 1.0 for i in range(40)})
    model = LocalPatternsV2(min_category_cases=1).fit(rows, sequences, times)
    usual = _query(model, 'usual', 'A', 1.0)
    delayed = _query(model, 'delayed', 'A', 90 * 24.0)
    assert usual['gap_score'] == pytest.approx(0.0)
    assert delayed['gap_score'] > usual['gap_score']
    evidence = delayed['worst_gaps'][0]
    assert evidence['direction'] == 'long'
    assert evidence['reference_scope'] == 'category_transition'
    assert evidence['train_support'] == 40
    assert evidence['train_min_log1p_gap_hours'] == pytest.approx(np.log1p(1.0))
    assert evidence['train_median_log1p_gap_hours'] == pytest.approx(np.log1p(1.0))
    assert evidence['train_max_log1p_gap_hours'] == pytest.approx(np.log1p(1.0))
    json.dumps(delayed, allow_nan=False)


def test_category_transition_reference_accounts_for_different_timing_scales():
    durations = {**{f'a{i}': 1.0 for i in range(40)}, **{f'b{i}': 10.0 for i in range(40)}}
    categories = {**{case_id: 'A' for case_id in list(durations)[:40]},
                  **{case_id: 'B' for case_id in list(durations)[40:]}}
    rows, sequences, times = _data(durations, categories)
    model = LocalPatternsV2(min_category_cases=30).fit(rows, sequences, times)
    ordinary_a = _query(model, 'qa', 'A', 1.0)
    short_for_b = _query(model, 'qb', 'B', 1.0)
    assert ordinary_a['gap_score'] == pytest.approx(0.0)
    assert short_for_b['gap_score'] > 0
    assert short_for_b['worst_gaps'][0]['direction'] == 'short'
    assert short_for_b['worst_gaps'][0]['reference_scope'] == 'category_transition'


def test_microsecond_gap_is_scored_as_short_without_fabricating_event_order():
    rows, sequences, times = _data({f't{i}': 24.0 for i in range(40)})
    model = LocalPatternsV2(min_category_cases=1).fit(rows, sequences, times)
    detail = _query(model, 'micro', 'A', 1 / 3_600_000_000)
    assert detail['worst_gaps'][0]['gap_hours'] == pytest.approx(1 / 3_600_000_000)
    assert detail['worst_gaps'][0]['direction'] == 'short'
    assert detail['gap_score'] > 0


def test_sparse_category_backs_off_global_transition_and_marks_scope():
    durations = {**{f'a{i}': 2.0 for i in range(40)}, 'sparse': 2.0}
    categories = {case_id: 'A' for case_id in list(durations)[:-1]}
    categories['sparse'] = 'rare'
    rows, sequences, times = _data(durations, categories)
    model = LocalPatternsV2(min_category_cases=30).fit(rows, sequences, times)
    detail = _query(model, 'query', 'rare', 200.0)
    assert detail['known_category'] is False
    assert detail['worst_gaps'][0]['reference_scope'] == 'global_transition'
    assert detail['worst_gaps'][0]['train_support'] == 41


def test_unseen_scoring_gaps_do_not_update_train_reference():
    rows, sequences, times = _data({f't{i}': 1.0 for i in range(40)})
    model = LocalPatternsV2(min_category_cases=1).fit(rows, sequences, times)
    before = model.gap_empirical_category_transition[('A', (('PO',), ('GR',)))].copy()
    first = _query(model, 'future', 'A', 500.0)
    second = _query(model, 'future', 'A', 500.0)
    after = model.gap_empirical_category_transition[('A', (('PO',), ('GR',)))]
    np.testing.assert_array_equal(after, before)
    assert first['gap_score'] == second['gap_score']
    assert len(after) == 40


def test_serialized_median_cache_is_used_without_scoring_time_median(monkeypatch):
    rows, sequences, times = _data({f't{i}': 1.0 for i in range(40)})
    model = LocalPatternsV2(min_category_cases=1).fit(rows, sequences, times)
    serialized = io.BytesIO()
    joblib.dump(model, serialized)
    serialized.seek(0)
    restored = joblib.load(serialized)
    expected = _query(restored, 'before-patch', 'A', 50.0)['gap_score']

    def no_scoring_median(*args, **kwargs):
        raise AssertionError('scoring attempted to recompute a TRAIN median')

    monkeypatch.setattr(np, 'median', no_scoring_median)
    result = _query(restored, 'after-patch', 'A', 50.0)
    assert result['gap_score'] == expected
    assert result['worst_gaps'][0]['direction'] == 'long'


def test_missing_invalid_or_reversed_score_times_report_no_empirical_gap():
    rows, sequences, times = _data({f't{i}': 1.0 for i in range(40)})
    model = LocalPatternsV2(min_category_cases=1).fit(rows, sequences, times)
    row = pd.DataFrame({'case_id': ['missing'], 'item_category': ['A']})
    absent = model.score(row, {'missing': (('PO',), ('GR',))}).iloc[0]
    assert absent.timing_coverage_status == 'absent'
    assert np.isnan(absent.gap_score)
    invalid = model.inspect('invalid', 'A', (('PO',), ('GR',)),
                             ('2021-01-02T00:00:00Z', 'bad-time'))
    assert invalid['timing_coverage_status'] == 'invalid'
    assert invalid['gap_score'] is None
    reversed_times = model.inspect('reversed', 'A', (('PO',), ('GR',)),
                                   ('2021-01-02T00:00:00Z', '2021-01-01T00:00:00Z'))
    assert reversed_times['timing_coverage_status'] == 'invalid'
    assert reversed_times['gap_score'] is None
    json.dumps(invalid, allow_nan=False)


def test_empty_training_timestamp_alignment_is_rejected():
    rows, sequences, times = _data({'t': 1.0})
    with pytest.raises(ValueError, match='group_times length'):
        LocalPatternsV2().fit(rows, sequences, {'t': ('2020-01-01T00:00:00Z',)})
