import itertools

import numpy as np
import pandas as pd
import pytest

import erpsim_context.feature_audit_v5 as feature_audit_v5
from erpsim_context.feature_audit_v5 import (
    audit_frames,
    normalized_input_fingerprints,
    theoretical_group_oracle,
)


def _frames(values, labels, ids=None):
    if ids is None:
        ids = [f"doc-{index}" for index in range(len(labels))]
    features = pd.DataFrame(values, index=pd.Index(ids, name="document_id"), columns=["category", "amount"])
    truth = pd.DataFrame({"is_fraud": labels}, index=features.index.copy())
    return features, truth


def test_mixed_pure_and_negative_only_groups_keep_all_documents():
    features, truth = _frames(
        [[" A ", 1], ["A", 1], ["B", 2], ["B", 2], ["C", 3]],
        [True, False, True, True, False],
    )
    report = audit_frames(features, truth, ["category"])
    assert report["documents"] == 5
    assert report["positive_documents"] == 3
    assert report["negative_documents"] == 2
    assert report["unique_normalized_input_groups"] == 3
    assert report["duplicate_documents"] == 2
    assert report["mixed_label_groups"] == 1
    assert report["positive_documents_in_mixed_groups"] == 1
    assert report["negative_documents_in_mixed_groups"] == 1
    assert report["unavoidable_fp_at_100_percent_recall"] == 1
    assert report["unavoidable_fn_at_zero_fp"] == 1


def test_hash_ignores_target_and_document_ids_and_is_row_order_independent():
    features, truth = _frames([["A", 1], ["A", 1]], [True, True], ["one", "two"])
    first = dict(zip(features.index, normalized_input_fingerprints(features, ["category"]), strict=True))
    changed = features.copy()
    changed.index = pd.Index(["unrelated-1", "unrelated-2"], name="document_id")
    changed_truth = truth.copy()
    changed_truth.index = changed.index.copy()
    changed_truth["is_fraud"] = [True, False]
    second = normalized_input_fingerprints(changed, ["category"])
    assert second == list(first.values())
    original_report = audit_frames(features, truth, ["category"])
    changed_report = audit_frames(changed, changed_truth, ["category"])
    assert original_report["unique_normalized_input_groups"] == changed_report["unique_normalized_input_groups"]
    assert original_report["mixed_label_groups"] != changed_report["mixed_label_groups"]
    permutation = changed.iloc[::-1]
    reverse_hashes = normalized_input_fingerprints(permutation, ["category"])
    assert reverse_hashes == list(reversed(second))
    assert changed_truth.is_fraud.tolist() == [True, False]  # target never enters the fingerprint API


def test_missing_categories_and_numeric_nans_collapse_but_zero_stays_distinct():
    features, _ = _frames(
        [[None, np.nan], ["   ", float("nan")], ["__MISSING__", np.nan], ["A", 0.0], ["A", -0.0]],
        [False] * 5,
    )
    hashes = normalized_input_fingerprints(features, ["category"])
    assert hashes[0] == hashes[1] == hashes[2]
    assert hashes[3] == hashes[4]
    assert hashes[0] != hashes[3]


def test_labels_and_ids_are_rejected_as_features():
    features, _ = _frames([["A", 1]], [True])
    with pytest.raises(ValueError, match="cannot be features"):
        normalized_input_fingerprints(features.assign(is_fraud=True), ["category"])
    with pytest.raises(ValueError, match="cannot be features"):
        normalized_input_fingerprints(features.assign(document_id="doc-0"), ["category"])


@pytest.mark.parametrize("feature_frame", [
    pd.DataFrame([["A", 1], ["B", 2]], columns=["category", "category"]),
    pd.DataFrame([["A", "not-numeric"]], columns=["category", "amount"]),
])
def test_invalid_feature_schema_is_rejected(feature_frame):
    with pytest.raises((TypeError, ValueError)):
        normalized_input_fingerprints(feature_frame, ["category"])


def test_document_ids_must_be_unique_and_nonmissing_and_truth_must_align():
    features, truth = _frames([["A", 1], ["A", 1]], [True, False], ["same", "same"])
    with pytest.raises(ValueError, match="unique nonmissing IDs"):
        audit_frames(features, truth, ["category"])
    features.index = pd.Index(["ok", None], name="document_id")
    truth.index = features.index
    with pytest.raises(ValueError, match="unique nonmissing IDs"):
        audit_frames(features, truth, ["category"])
    features.index = pd.Index(["a", "b"], name="document_id")
    with pytest.raises(ValueError, match="align exactly"):
        audit_frames(features, truth, ["category"])


def test_hash_collision_guard_compares_canonical_normalized_rows(monkeypatch):
    class ConstantDigest:
        def hexdigest(self):
            return "same-digest"

    features, truth = _frames([["A", 1], ["B", 2]], [True, False])
    monkeypatch.setattr(feature_audit_v5.hashlib, "sha256", lambda _payload: ConstantDigest())
    with pytest.raises(RuntimeError, match="SHA-256 collision"):
        audit_frames(features, truth, ["category"])


def test_oracle_prefix_matches_bruteforce_for_small_non_tied_groups():
    # Each group has a distinct positive share so descending-share prefixes
    # contain the exact maximizing set for this fixture.
    groups = [
        {"fingerprint": "g1", "size": 3, "positive": 3, "negative": 0},
        {"fingerprint": "g2", "size": 4, "positive": 2, "negative": 2},
        {"fingerprint": "g3", "size": 3, "positive": 0, "negative": 3},
    ]
    result = theoretical_group_oracle(groups, positive_documents=5)
    best = 0.0
    for decisions in itertools.product((False, True), repeat=len(groups)):
        tp = sum(group["positive"] for group, use in zip(groups, decisions, strict=True) if use)
        fp = sum(group["negative"] for group, use in zip(groups, decisions, strict=True) if use)
        fn = 5 - tp
        denominator = 2 * tp + fp + fn
        score = 2 * tp / denominator if denominator else 0.0
        best = max(best, score)
    assert result["f1"] == pytest.approx(best)
    assert result["tp"] + result["fn"] == 5


def test_negative_only_input_has_zero_oracle_f1_and_preserves_negatives():
    features, truth = _frames([["A", 1], ["B", 2]], [False, False])
    report = audit_frames(features, truth, ["category"])
    assert report["negative_documents"] == 2
    assert report["unavoidable_fp_at_100_percent_recall"] == 0
    assert report["unavoidable_fn_at_zero_fp"] == 0
    assert report["identical_input_group_oracle"]["best_f1"] == 0
