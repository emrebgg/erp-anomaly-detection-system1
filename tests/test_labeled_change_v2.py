import numpy as np
import pandas as pd
import pytest

from labeled_erp.change_features_v2 import feature_frame, feature_schema


def source_rows():
    return pd.DataFrame({
        "MANDANT": ["100", "100", "100", "100", "100"],
        "OBJECTCLAS": ["EINKBELEG"] * 5,
        "OBJECTID": ["po-1"] * 5,
        "CHANGENR": ["1", "1", "1", "2", "2"],
        "TABKEY": ["line-1", "line-2", "line-3", "line-1", "line-1"],
        "TABNAME": ["EKKO", "EKKO", "EKKO", "LFBK", "EKKO"],
        "FNAME": ["NETPR", "FRGKE", "KEY", "BANKN", "RLWRT"],
        "TCODE": ["ME22N"] * 5,
        "CHNGIND": ["U", "U", "I", "U", "U"],
        "VALUE_OLD": ["10,00", "B", "", "0001234567", "1.000,00"],
        "VALUE_NEW": ["12,50", "R", "", "0009876543", "1.200,00"],
        "USERNAME": ["alice", "bob", "bob", "alice", "alice"],
        "_template_id": [1, 1, 1, 1, 1],
        "_row_id": [f"r{i}" for i in range(5)],
        "_instance_id": [None] * 5,
        "_label": [0, 0, 1, 0, 1],
        "_process_label": [0, 0, 1, 0, 1],
        "Prozess": ["P2P"] * 5,
    })


def test_schema_is_stable_and_contains_no_raw_ids_values_or_labels():
    source = source_rows()
    result = feature_frame(source)
    schema = feature_schema()
    assert list(result.columns) == schema["categorical"] + schema["numeric"]
    assert result.index.equals(source.index)
    assert not set(result.columns) & {
        "MANDANT", "OBJECTID", "CHANGENR", "TABKEY", "USERNAME", "VALUE_OLD", "VALUE_NEW",
        "_row_id", "_template_id", "_label", "_process_label", "Prozess",
    }
    assert "alice" not in result.astype(str).to_string()
    assert "0001234567" not in result.astype(str).to_string()


def test_label_mutations_and_bijective_identifier_renaming_preserve_features():
    source = source_rows()
    baseline = feature_frame(source)
    altered = source.copy()
    altered["_label"] = 1 - altered["_label"]
    altered["_process_label"] = 1 - altered["_process_label"]
    altered["Prozess"] = "OTHER"
    altered["_row_id"] = [f"new-{i}" for i in range(len(altered))]
    altered["MANDANT"] = altered["MANDANT"].map({"100": "900"})
    altered["OBJECTID"] = altered["OBJECTID"].map({"po-1": "new-object"})
    altered["CHANGENR"] = altered["CHANGENR"].map({"1": "77", "2": "88"})
    altered["TABKEY"] = altered["TABKEY"].map({"line-1": "x", "line-2": "y", "line-3": "z"})
    altered["USERNAME"] = altered["USERNAME"].map({"alice": "u1", "bob": "u2"})
    altered["_template_id"] = altered["_template_id"].map({1: 31})
    pd.testing.assert_frame_equal(baseline, feature_frame(altered))


def test_document_context_changes_with_a_related_source_row():
    source = source_rows()
    baseline = feature_frame(source)
    added = source.iloc[[0]].copy()
    added["FNAME"] = "NETWR"
    added["TABKEY"] = "new-line"
    added["_row_id"] = "new-row"
    augmented = pd.concat([source, added], ignore_index=True)
    changed = feature_frame(augmented)
    # Same change document now has an additional amount-field row.
    assert changed.loc[0, "document_change_row_count"] == baseline.loc[0, "document_change_row_count"] + 1
    assert changed.loc[0, "document_price_order_field_count"] == baseline.loc[0, "document_price_order_field_count"] + 1


def test_replicating_document_with_new_change_number_does_not_change_original_features():
    source = source_rows()
    baseline = feature_frame(source)
    duplicate_doc = source.iloc[[0, 1, 2]].copy()
    duplicate_doc["CHANGENR"] = "replicated-document"
    duplicate_doc["_row_id"] = ["replicated-0", "replicated-1", "replicated-2"]
    augmented = pd.concat([source, duplicate_doc], ignore_index=True)
    augmented_features = feature_frame(augmented)
    # No context crosses change-document boundaries, even for the same object.
    pd.testing.assert_frame_equal(baseline.reset_index(drop=True), augmented_features.iloc[:len(source)].reset_index(drop=True))


def test_template_namespace_prevents_same_change_counters_from_merging():
    source = source_rows().iloc[[0, 1]].copy()
    other_template = source.iloc[[0]].copy()
    other_template["_template_id"] = 2
    together = pd.concat([source, other_template], ignore_index=True)
    result = feature_frame(together)
    assert result.loc[0, "document_change_row_count"] == 2
    assert result.loc[1, "document_change_row_count"] == 2
    assert result.loc[2, "document_change_row_count"] == 1


def test_missing_or_blank_document_keys_make_document_context_unknown():
    source = source_rows()
    source.loc[[0, 1], "CHANGENR"] = ""
    source.loc[2, "MANDANT"] = None
    result = feature_frame(source)
    assert result.loc[[0, 1, 2], "document_change_row_count"].isna().all()
    assert result.loc[[0, 1, 2], [
        "document_has_bank_payee_address_payment", "document_has_price_order",
        "document_has_status_approval",
    ]].isna().all().all()


def test_amount_changes_are_parsed_but_numeric_identifier_values_are_suppressed():
    source = source_rows()
    features = feature_frame(source)
    assert features.loc[0, "amount_delta"] == pytest.approx(2.5)
    assert features.loc[0, "amount_increased"] == 1
    assert features.loc[4, "amount_delta"] == pytest.approx(200.0)
    # BANKN values are numeric-looking IDs and never become amount features.
    assert np.isnan(features.loc[3, "amount_old"])
    assert np.isnan(features.loc[3, "amount_new"])
    assert features.loc[3, "amount_parse_error"] == 0
    # KEY rows have no generic value-change or length signal either.
    assert features.loc[2, "value_changed_semantic"] == 0
    assert features.loc[2, "old_empty_semantic"] == 0


def test_status_transitions_are_encoded_only_for_known_semantic_fields():
    source = source_rows().iloc[[1, 3]].copy().reset_index(drop=True)
    source.loc[1, "FNAME"] = "BANKN"
    source.loc[1, "VALUE_OLD"] = "0"
    source.loc[1, "VALUE_NEW"] = "1"
    features = feature_frame(source)
    assert features.loc[0, "status_transition_known"] == 1
    assert features.loc[0, "status_transition_changed"] == 1
    assert features.loc[1, "status_transition_known"] == 0
    assert features.loc[1, "value_changed_semantic"] == 0
