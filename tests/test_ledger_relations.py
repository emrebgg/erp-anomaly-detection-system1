from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ledger_benchmark.relations import (
    RELATION_FEATURE_COLUMNS,
    build_relation_features,
    fit_relations,
    with_history,
)


def _entry(posting_id, entered, account, user, amount, ref_id="0", *, label=0,
           marking="", text="routine", flag=False):
    # Balanced journal lines let the snapshot amount be explicit while keeping
    # the fixture representative of the source ledger schema.
    return [
        {
            "posting_id": posting_id,
            "entered_date": entered,
            "document_date": entered,
            "posting_date": entered,
            "gl_account": account,
            "amount": amount,
            "cd_flag": "D",
            "user": user,
            "ref_id": ref_id,
            "label": label,
            "marking": marking,
            "text": text,
            "promptly": flag,
        }
    ]


def _frame(*entries):
    return pd.DataFrame([row for entry in entries for row in entry])


def test_train_pair_frequency_and_fixed_numeric_schema():
    target = _entry("T1", "2023-01-01", "4000", "u1", 100)
    source = _entry("S1", "2023-01-02", "5000", "u1", 100, "T1")
    reference = fit_relations(_frame(target, source))

    current = _entry("S2", "2024-02-01", "5000", "u2", 110, "T1")
    result = build_relation_features(
        _frame(current), reference, "2024-06-30 23:59:59"
    )

    assert list(result.columns) == RELATION_FEATURE_COLUMNS
    assert result.index.tolist() == ["S2"]
    row = result.loc["S2"]
    assert row["relation_outgoing_declared_count"] == 1
    assert row["relation_outgoing_resolved_count"] == 1
    assert row["relation_outgoing_unknown_count"] == 0
    assert row["relation_outgoing_pair_train_freq_mean_log"] == pytest.approx(np.log1p(1))
    assert row["relation_outgoing_amount_mismatch_fraction"] == 1
    assert row["relation_outgoing_user_mismatch_fraction"] == 1
    assert np.isfinite(result.to_numpy(dtype=float)).all()


def test_future_target_does_not_change_features_until_cutoff():
    reference = fit_relations(_frame(_entry("TRAIN", "2023-01-01", "4000", "u1", 100)))
    source = _entry("SRC", "2024-01-02", "5000", "u2", 100, "FUTURE")
    later_target = _entry("FUTURE", "2024-02-01", "4000", "u2", 100)
    as_of = "2024-01-31 23:59:59"

    without_future = build_relation_features(_frame(source), reference, as_of)
    historical_with_future = with_history(reference, _frame(later_target))
    with_future = build_relation_features(_frame(source), historical_with_future, as_of)

    pd.testing.assert_frame_equal(without_future, with_future.loc[["SRC"]])
    assert without_future.loc["SRC", "relation_outgoing_resolved_count"] == 0
    assert without_future.loc["SRC", "relation_outgoing_unknown_count"] == 1

    at_cutoff = build_relation_features(
        _frame(source), historical_with_future, "2024-02-02 00:00:00"
    )
    assert at_cutoff.loc["SRC", "relation_outgoing_resolved_count"] == 1


def test_sources_after_cutoff_are_rejected():
    reference = fit_relations(_frame(_entry("TRAIN", "2023-01-01", "4000", "u1", 100)))
    late = _frame(_entry("LATE", "2024-02-01", "5000", "u2", 100))
    with pytest.raises(ValueError, match="beyond"):
        build_relation_features(late, reference, "2024-01-31 23:59:59")


def test_row_order_and_label_metadata_do_not_affect_features():
    target = _entry("T", "2023-01-01", "4000", "u1", 100)
    train_source = _entry("S", "2023-01-02", "5000", "u1", 100, "T")
    reference = fit_relations(_frame(target, train_source))
    validation = _frame(
        _entry("A", "2024-01-01", "5000", "u2", 120, "T", label=1,
               marking="M8", text="suspicious", flag=True),
        _entry("B", "2024-01-03", "6000", "u3", 100, "A"),
    )
    baseline = build_relation_features(validation, reference, "2024-01-03 23:59:59")

    changed = validation.copy()
    changed["label"] = 0
    changed["marking"] = "M3"
    changed["text"] = "completely different anomaly wording"
    changed["promptly"] = ~changed["promptly"]
    relabeled = build_relation_features(changed.sample(frac=1, random_state=31), reference,
                                        "2024-01-03 23:59:59")
    pd.testing.assert_frame_equal(baseline, relabeled)

    no_refs = _frame(_entry("NOREF", "2024-01-04", "7000", "u4", 7))
    empty_graph_row = build_relation_features(no_refs, reference, "2024-01-04 23:59:59")
    assert list(empty_graph_row.columns) == RELATION_FEATURE_COLUMNS
    assert empty_graph_row.shape == (1, len(RELATION_FEATURE_COLUMNS))
    assert np.isfinite(empty_graph_row.to_numpy(dtype=float)).all()


def test_added_history_does_not_refit_train_pair_norms():
    target = _entry("T", "2023-01-01", "4000", "u1", 100)
    source = _entry("S", "2023-01-02", "5000", "u1", 100, "T")
    reference = fit_relations(_frame(target, source))
    original_counts = dict(reference.train_pair_counts)

    history = _frame(
        _entry("H1", "2024-01-01", "9999", "rare-user", 1_000_000, "H2"),
        _entry("H2", "2024-01-01", "8888", "other-user", 1_000_000),
    )
    extended = with_history(reference, history)

    assert extended is not reference
    assert extended.train_pair_counts == original_counts
    assert extended.train_documents["H1"]


def test_conflicting_same_time_reference_versions_are_ambiguous_and_order_invariant():
    reference = fit_relations(_frame(_entry("TRAIN", "2023-01-01", "4000", "u1", 100)))
    duplicate_version_a = _frame(
        _entry("DUP", "2024-01-01", "5000", "u2", 100, "A")
    )
    duplicate_version_b = _frame(
        _entry("DUP", "2024-01-01", "5000", "u2", 100, "B")
    )
    history_ab = with_history(
        with_history(reference, duplicate_version_a), duplicate_version_b
    )
    history_ba = with_history(
        with_history(reference, duplicate_version_b), duplicate_version_a
    )
    batch = _frame(
        _entry("SRC", "2024-01-02", "6000", "u3", 100, "DUP"),
        _entry("A", "2024-01-01", "7000", "u4", 100),
        _entry("B", "2024-01-01", "8000", "u5", 100),
    )

    features_ab = build_relation_features(batch, history_ab, "2024-01-03")
    features_ba = build_relation_features(batch, history_ba, "2024-01-03")

    pd.testing.assert_frame_equal(features_ab, features_ba)
    assert features_ab.loc["SRC", "relation_outgoing_resolved_count"] == 0
    assert features_ab.loc["SRC", "relation_outgoing_ambiguous_count"] == 1
    assert features_ab.loc["A", "relation_inbound_degree"] == 0
    assert features_ab.loc["B", "relation_inbound_degree"] == 0


def test_output_contains_no_raw_ids_or_metadata_and_is_sorted():
    reference = fit_relations(_frame(_entry("TRAIN", "2023-01-01", "4000", "u1", 100)))
    lines = _frame(
        _entry("z-id", "2024-01-01", "5000", "u2", 100),
        _entry("a-id", "2024-01-01", "6000", "u3", 100),
    )
    result = build_relation_features(lines, reference, "2024-01-01 23:59:59")
    assert result.index.tolist() == ["a-id", "z-id"]
    assert "label" not in result.columns
    assert "marking" not in result.columns
    assert "promptly" not in result.columns
    assert "posting_id" not in result.columns
    assert "ref_id" not in result.columns
    assert all(pd.api.types.is_numeric_dtype(dtype) for dtype in result.dtypes)
