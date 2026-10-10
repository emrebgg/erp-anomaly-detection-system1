from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ledger_benchmark.controls import UserHoursControl
from ledger_benchmark.counterparts import (build_counterpart_features, counterpart_columns,
                                           fit_counterparts)
from ledger_benchmark.habits import HABIT_COLUMNS, build_habit_features, fit_habits
from ledger_benchmark.relations import fit_relations, with_history


def _entry(posting_id, entered, account, user, amount, ref_id="0", *, document=None,
           label=0, marking="", text="routine", flag=False):
    return [{"posting_id": posting_id, "entered_date": entered,
             "document_date": document or entered[:10], "posting_date": document or entered[:10],
             "gl_account": account, "amount": amount, "cd_flag": "D", "user": user,
             "ref_id": ref_id, "label": label, "marking": marking, "text": text, "promptly": flag}]


def _frame(*entries):
    return pd.DataFrame([row for entry in entries for row in entry])


def _train():
    return _frame(_entry("T1", "2023-01-02 10:00:00", "4000", "u1", 100),
                  _entry("S1", "2023-01-04 11:00:00", "5000", "u1", 100, "T1"),
                  _entry("T2", "2023-01-05 09:00:00", "4000", "u2", 50),
                  _entry("S2", "2023-01-06 09:30:00", "5000", "u2", 50, "T2"))


def test_counterpart_features_describe_both_sides_of_a_link():
    train = _train()
    relations, reference = fit_relations(train), fit_counterparts(train)
    batch = _frame(
        # Saturday 06:15, entered twelve days after its document date.
        _entry("INV", "2024-01-13 06:15:00", "4000", "u2", 80, document="2024-01-01"),
        _entry("PAY", "2024-01-15 12:00:00", "5000", "u1", 80, "INV"),
    )
    result = build_counterpart_features(batch, relations, reference, "2024-01-31 23:59:59")

    assert list(result.columns) == counterpart_columns(reference)
    assert result.index.tolist() == ["INV", "PAY"]
    pay, inv = result.loc["PAY"], result.loc["INV"]
    assert pay["counterpart_outgoing_user_u2"] == 1 and pay["counterpart_outgoing_user_u1"] == 0
    assert pay["counterpart_outgoing_lag_days_mean"] == 12
    assert pay["counterpart_outgoing_weekend_fraction"] == 1
    assert pay["counterpart_outgoing_offhours_fraction"] == 1
    assert pay["counterpart_outgoing_hour_mean"] == pytest.approx(6.25)
    assert pay["counterpart_outgoing_gross_log_mean"] == pytest.approx(np.log1p(80))
    # (u1 -> u2) was never linked in TRAIN; the account signature was seen twice.
    assert pay["counterpart_outgoing_user_pair_unseen_fraction"] == 1
    assert pay["counterpart_outgoing_signature_train_freq_log_mean"] == pytest.approx(np.log1p(2))
    assert not pay.filter(like="counterpart_inbound_").any()
    assert inv["counterpart_inbound_user_u1"] == 1
    assert inv["counterpart_inbound_weekend_fraction"] == 0
    assert inv["counterpart_inbound_user_pair_unseen_fraction"] == 1
    assert not inv.filter(like="counterpart_outgoing_").any()


def test_counterpart_features_ignore_labels_metadata_row_order_and_future_targets():
    train = _train()
    relations, reference = fit_relations(train), fit_counterparts(train)
    batch = _frame(_entry("A", "2024-01-02 10:00:00", "5000", "u2", 120, "T1", label=1,
                          marking="M8", text="suspicious", flag=True),
                   _entry("B", "2024-01-03 10:00:00", "5000", "u1", 100, "LATER"))
    as_of = "2024-01-31 23:59:59"
    baseline = build_counterpart_features(batch, relations, reference, as_of)
    changed = batch.assign(label=0, marking="M3", text="other wording", promptly=False)
    pd.testing.assert_frame_equal(
        baseline, build_counterpart_features(changed.sample(frac=1, random_state=5), relations, reference, as_of))
    assert baseline.loc["A", "counterpart_outgoing_user_u1"] == 1
    assert not baseline.loc["B"].any()

    later = _frame(_entry("LATER", "2024-02-10 10:00:00", "4000", "u2", 100))
    with_later = with_history(relations, later)
    pd.testing.assert_frame_equal(baseline, build_counterpart_features(batch, with_later, reference, as_of))
    visible = build_counterpart_features(batch, with_later, reference, "2024-02-28 23:59:59")
    assert visible.loc["B", "counterpart_outgoing_user_u2"] == 1
    with pytest.raises(ValueError, match="beyond"):
        build_counterpart_features(later, relations, reference, as_of)


def test_habits_use_only_link_consistent_training_entries():
    train = _frame(
        _entry("I1", "2023-01-02 10:00:00", "4000", "u1", 10),
        _entry("P1", "2023-01-03 10:00:00", "5000", "u1", 10, "I1"),
        # Off-hours entry whose linked entry carries another user: not a habit of u1.
        _entry("I2", "2023-01-04 05:00:00", "4000", "u1", 10),
        _entry("P2", "2023-01-05 05:00:00", "5000", "u2", 10, "I2"),
        # Unlinked off-hours entry: no link evidence either way, so it is left out.
        _entry("I3", "2023-01-06 22:00:00", "4000", "u1", 10),
    )
    reference = fit_habits(train)
    assert reference.user_counts == {("u1",): (2, 0)}

    batch = _frame(_entry("X", "2024-01-02 19:30:00", "4000", "u1", 10, label=1, marking="M5"),
                   _entry("Y", "2024-01-02 17:59:59", "4000", "u1", 10),
                   _entry("Z", "2024-01-02 03:00:00", "4000", "new-user", 10))
    result = build_habit_features(batch, reference)
    assert list(result.columns) == HABIT_COLUMNS
    assert result.loc["X"].tolist() == [2, pytest.approx(1 / 4), 1]
    assert result.loc["Y", "habit_entry_offhours"] == 0
    assert result.loc["Z"].tolist() == [0, pytest.approx(1 / 2), 1]
    relabeled = batch.assign(label=0, marking="", text="x").sample(frac=1, random_state=2)
    pd.testing.assert_frame_equal(result, build_habit_features(relabeled, reference))


def test_user_hours_control_needs_support_a_rare_habit_and_an_off_hours_entry():
    x = pd.DataFrame({"habit_user_support": [5000, 5000, 5000, 200, 0],
                      "habit_user_offhours_rate": [.0005, .0005, .01, .0005, .5],
                      "habit_entry_offhours": [1, 0, 1, 1, 1]})
    np.testing.assert_array_equal(UserHoursControl().predict_proba(x)[:, 1], [1, 0, 0, 0, 0])
