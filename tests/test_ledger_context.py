import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal

import pytest

from ledger_benchmark.context import (CONTEXT_FEATURE_COLUMNS, build_context_features,
                                      fit_context, with_history)


def _lines():
    return pd.DataFrame([
        {"posting_id": "train-1", "entered_date": "2023-01-02 10:00:00",
         "document_date": "2023-01-01", "posting_date": "2023-01-01",
         "gl_account": "A", "amount": 100.0, "cd_flag": "D", "user": "u1",
         "ref_id": "0", "text": "Original invoice", "label": 0, "marking": 0,
         "promptly": 1, "weekend": 0, "nwh": 0, "high_cash": 0,
         "gl_account_name": "Cash"},
        {"posting_id": "train-2", "entered_date": "2023-01-03 10:00:00",
         "document_date": "2023-01-02", "posting_date": "2023-01-02",
         "gl_account": "A", "amount": 200.0, "cd_flag": "C", "user": "u1",
         "ref_id": "0", "text": "Second invoice", "label": 0, "marking": 0,
         "promptly": 1, "weekend": 0, "nwh": 0, "high_cash": 0,
         "gl_account_name": "Cash"},
        {"posting_id": "source", "entered_date": "2023-01-05 10:00:00",
         "document_date": "2023-01-04", "posting_date": "2023-01-04",
         "gl_account": "A", "amount": 150.0, "cd_flag": "D", "user": "u1",
         "ref_id": "train-1", "text": "Source invoice", "label": 1, "marking": 8,
         "promptly": 0, "weekend": 1, "nwh": 1, "high_cash": 1,
         "gl_account_name": "Cash"},
        {"posting_id": "unknown", "entered_date": "2023-01-06 10:00:00",
         "document_date": "2023-01-05", "posting_date": "2023-01-05",
         "gl_account": "A", "amount": 175.0, "cd_flag": "C", "user": "u2",
         "ref_id": "not-in-history", "text": "Unknown source", "label": 0,
         "marking": 0, "promptly": 1, "weekend": 0, "nwh": 0,
         "high_cash": 0, "gl_account_name": "Cash"},
    ])


def test_context_features_ignore_labels_generator_metadata_and_row_order():
    lines = _lines()
    reference = fit_context(lines[lines.posting_id.str.startswith("train-")])
    original = build_context_features(lines, reference)

    changed = lines.copy()
    changed["label"] = 1 - changed["label"]
    changed["marking"] = 8 - changed["marking"]
    for column in ("promptly", "weekend", "nwh", "high_cash"):
        changed[column] = 99
    changed["gl_account_name"] = "mutated metadata"
    permuted = build_context_features(changed.iloc[::-1], reference)

    assert_frame_equal(original.sort_index(), permuted.sort_index())
    assert not {"label", "marking", "promptly", "weekend", "nwh", "high_cash",
                "gl_account_name", "text", "posting_id"}.intersection(original.columns)
    assert np.isfinite(original.to_numpy(dtype=float)).all()


def test_future_reference_target_does_not_change_past_source_features():
    lines = _lines()
    reference = fit_context(lines[lines.posting_id.str.startswith("train-")])
    source = lines[lines.posting_id.eq("source")].copy()
    source["ref_id"] = "future-target"
    before = build_context_features(source, reference).loc["source"]

    future_target = pd.DataFrame([{
        "posting_id": "future-target", "entered_date": "2023-01-20 10:00:00",
        "document_date": "2023-01-19", "posting_date": "2023-01-19",
        "gl_account": "B", "amount": 9000.0, "cd_flag": "C", "user": "u9",
        "ref_id": "0", "text": "Future linked target",
    }])
    with_future = build_context_features(pd.concat([source, future_target], ignore_index=True), reference)
    after = with_future.loc["source"]

    assert_frame_equal(before.to_frame().T, after.to_frame().T)
    assert before["context_ref_resolved_count"] == 0
    assert before["context_ref_unknown_count"] == 1


def test_earlier_reference_resolves_but_unknown_reference_is_explicitly_unresolved():
    lines = _lines()
    reference = fit_context(lines[lines.posting_id.str.startswith("train-")])
    features = build_context_features(lines[lines.posting_id.isin(["source", "unknown"])], reference)

    assert features.loc["source", "context_ref_declared_count"] == 1
    assert features.loc["source", "context_ref_resolved_count"] == 1
    assert features.loc["source", "context_ref_unknown_count"] == 0
    assert features.loc["source", "context_ref_amount_changed_fraction"] == 1
    assert features.loc["unknown", "context_ref_declared_count"] == 1
    assert features.loc["unknown", "context_ref_resolved_count"] == 0
    assert features.loc["unknown", "context_ref_unknown_count"] == 1


def test_validation_extreme_does_not_change_train_amount_norms_or_other_validation_rows():
    lines = _lines()
    train = lines[lines.posting_id.str.startswith("train-")]
    reference = fit_context(train)
    validation = lines[lines.posting_id.isin(["source", "unknown"])].copy()
    before = build_context_features(validation, reference)
    original_norms = (dict(reference.account_amount_median), dict(reference.account_amount_q90),
                      reference.global_amount_median)

    extreme = validation[validation.posting_id.eq("source")].copy()
    extreme["posting_id"] = "validation-extreme"
    extreme["ref_id"] = "0"
    extreme["amount"] = 1_000_000_000.0
    with_extreme = build_context_features(pd.concat([validation, extreme], ignore_index=True), reference)

    assert original_norms == (reference.account_amount_median, reference.account_amount_q90,
                              reference.global_amount_median)
    assert_frame_equal(before.sort_index(), with_extreme.loc[before.index].sort_index())
    assert with_extreme.loc["validation-extreme", "context_amount_over_account_train_q90_fraction"] == 1


def test_period_end_cutoff_resolves_target_entered_after_source_but_by_cutoff():
    lines = _lines()
    train = lines[lines.posting_id.str.startswith("train-")]
    reference = fit_context(train)
    source = lines[lines.posting_id.eq("source")].copy()
    source["ref_id"] = "future-target"
    target = pd.DataFrame([{
        "posting_id": "future-target", "entered_date": "2023-01-20 10:00:00",
        "document_date": "2023-01-19", "posting_date": "2023-01-19",
        "gl_account": "B", "amount": 9000.0, "cd_flag": "C", "user": "u9",
        "ref_id": "0", "text": "Later posted target",
    }])

    features = build_context_features(
        pd.concat([source, target], ignore_index=True), reference, as_of="2023-01-31 23:59:59"
    )

    assert features.loc["source", "context_ref_resolved_count"] == 1
    assert features.loc["source", "context_ref_unknown_count"] == 0
    assert features.loc["source", "context_ref_target_age_days_mean"] < 0


def test_period_end_cutoff_does_not_resolve_target_entered_after_cutoff():
    lines = _lines()
    train = lines[lines.posting_id.str.startswith("train-")]
    reference = fit_context(train)
    source = lines[lines.posting_id.eq("source")].copy()
    source["ref_id"] = "future-target"
    late_target = pd.DataFrame([{
        "posting_id": "future-target", "entered_date": "2023-01-20 10:00:00",
        "document_date": "2023-01-19", "posting_date": "2023-01-19",
        "gl_account": "B", "amount": 9000.0, "cd_flag": "C", "user": "u9",
        "ref_id": "0", "text": "After cutoff",
    }])
    history = with_history(reference, late_target)

    features = build_context_features(source, history, as_of="2023-01-15 23:59:59")

    assert features.loc["source", "context_ref_resolved_count"] == 0
    assert features.loc["source", "context_ref_unknown_count"] == 1


def test_period_end_cutoff_rejects_source_entry_after_cutoff():
    lines = _lines()
    train = lines[lines.posting_id.str.startswith("train-")]
    reference = fit_context(train)
    after_cutoff = lines[lines.posting_id.eq("source")].copy()

    with pytest.raises(ValueError, match="beyond the declared as_of"):
        build_context_features(after_cutoff, reference, as_of="2023-01-04 23:59:59")


def test_adding_history_preserves_training_only_amount_norms():
    lines = _lines()
    train = lines[lines.posting_id.str.startswith("train-")]
    reference = fit_context(train)
    norms = (dict(reference.account_amount_median), dict(reference.account_amount_q90),
             dict(reference.account_line_counts), reference.global_amount_median)
    historical = lines[lines.posting_id.eq("source")].copy()

    expanded = with_history(reference, historical)

    assert (expanded.account_amount_median, expanded.account_amount_q90,
            expanded.account_line_counts, expanded.global_amount_median) == norms


def test_context_schema_is_fixed_for_unlinked_inputs_without_text_and_empty_batches():
    lines = _lines()
    train = lines[lines.posting_id.str.startswith("train-")]
    reference = fit_context(train)
    unlinked = lines[lines.posting_id.eq("source")].copy()
    unlinked["ref_id"] = "0"
    unlinked = unlinked.drop(columns=["text"])

    features = build_context_features(unlinked, reference)
    empty = build_context_features(unlinked.iloc[:0], reference)

    assert features.columns.tolist() == CONTEXT_FEATURE_COLUMNS
    assert empty.columns.tolist() == CONTEXT_FEATURE_COLUMNS
    assert features.shape == (1, 21)
    assert empty.shape == (0, 21)
