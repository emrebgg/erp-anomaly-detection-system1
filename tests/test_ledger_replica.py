import pandas as pd
import pytest
from ledger_benchmark.replication import validate_namespace, validate_policies

from prepare_ledger_replica import (
    EXECUTED_CELLS,
    LABEL_COLUMNS,
    SEED,
    _freeze_record,
    canonical_json_hash,
    namespace_posting_ids,
    split_features_and_labels,
    vetted_cell_sources,
)


def test_replica_freezes_seed_config_and_reviewed_generation_only():
    assert SEED == 20261010
    assert max(EXECUTED_CELLS) < 84
    assert 84 not in EXECUTED_CELLS  # notebook's broad CSV export is replaced by split exports
    assert not set(range(85, 109)) & set(EXECUTED_CELLS)  # analysis/PCA/clipboard/report cells

    # Minimal notebook cells exercise deterministic seed substitution without
    # executing any publisher code in this unit test.
    cells = [{"cell_type": "code", "source": [""]} for _ in range(max(EXECUTED_CELLS) + 1)]
    cells[1]["source"] = ["SEED = 42\n"]
    for index in EXECUTED_CELLS:
        cells[index]["cell_type"] = "code"
    selected = vetted_cell_sources({"cells": cells})
    assert selected[0] == (1, "SEED = 20261010")

    freeze1 = _freeze_record(b"pinned-notebook", selected, SEED)
    freeze2 = _freeze_record(b"pinned-notebook", selected, SEED)
    assert freeze1["generator"]["code_sha256"] == freeze2["generator"]["code_sha256"]
    assert canonical_json_hash(freeze1["configuration"]) == freeze1["configuration_sha256"]
    assert freeze1["purpose"].startswith("same-generator seed replication")


def test_feature_and_label_sidecars_keep_rows_aligned_without_generator_markings_in_features():
    frame = pd.DataFrame(
        {
            "posting_id": ["a_1", "a_1", "b_1"],
            "amount": [10.0, 10.0, 20.0],
            "gl_account": ["1000", "1600", "1100"],
            "text": ["purchase", "purchase", "sale"],
            "label": [0, 0, 1],
            "marking": [0, 0, 7],
            "promptly": [1, 1, 2],
            "weekend": [0, 0, 1],
            "nwh": [0, 0, 0],
            "top_n": [0, 0, 1],
            "high_cash": [0, 0, 0],
        }
    )
    features, labels = split_features_and_labels(frame)

    assert len(features) == len(labels) == 3
    assert features["posting_id"].equals(labels["posting_id"])
    assert not set(LABEL_COLUMNS) & set(features.columns)
    assert set(LABEL_COLUMNS) <= set(labels.columns)
    assert labels.loc[2, "marking"] == 7


def test_split_rejects_incomplete_outcome_sidecar_schema():
    with __import__("pytest").raises(ValueError, match="missing expected label columns"):
        split_features_and_labels(pd.DataFrame({"posting_id": ["a_1"], "amount": [2.0]}))


def test_replica_ids_and_references_are_isolated_in_both_sidecars():
    source = pd.DataFrame(
        {
            "posting_id": ["a_1", "b_1", "c_1"],
            "ref_id": ["0", "a_1", None],
            "amount": [1.0, 1.0, 2.0],
            "label": [0, 0, 1],
            "marking": [0, 0, 8],
            "promptly": [0, 0, 1],
            "weekend": [0, 0, 0],
            "nwh": [0, 0, 0],
            "top_n": [0, 0, 0],
            "high_cash": [0, 0, 0],
        }
    )
    namespaced = namespace_posting_ids(source)
    features, labels = split_features_and_labels(namespaced)

    assert features["posting_id"].tolist() == [
        "replica20261010:a_1", "replica20261010:b_1", "replica20261010:c_1"
    ]
    assert features["ref_id"].tolist()[:2] == ["0", "replica20261010:a_1"]
    assert pd.isna(features.loc[2, "ref_id"])
    assert labels["posting_id"].equals(features["posting_id"])
    assert set(labels["posting_id"]).isdisjoint({"a_1", "b_1", "c_1"})


def test_replica_rejects_reference_into_original_ledger_even_with_valid_posting_ids():
    features=pd.DataFrame({'posting_id':['replica20261011:a_1']*4,
                           'ref_id':['0','0.0',None,'replica20261011:b_1']})
    validate_namespace(features,20261011)
    features.loc[3,'ref_id']='b_1'
    with pytest.raises(ValueError,match='references must be isolated'):
        validate_namespace(features,20261011)


def test_replication_rejects_mismatched_policy_thresholds():
    bundle={'model_name':'frozen','operating_thresholds':{'balanced':.5}}
    policies={'selected_model':'frozen','modes':{'balanced':{'threshold':.5}}}
    validate_policies(bundle,policies)
    policies['modes']['balanced']['threshold']=.4
    with pytest.raises(ValueError,match='thresholds do not match'):
        validate_policies(bundle,policies)
