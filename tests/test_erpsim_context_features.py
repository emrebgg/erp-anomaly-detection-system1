import copy
import pickle

import numpy as np
import pandas as pd
import pytest

from erpsim_context.features import ContextFeatures, feature_schema


def _frame(rows=12):
    data = {
        "inventory account": [f"inv-{i % 3}" for i in range(rows)],
        "valuation class": ["3000"] * rows,
        "line item display possible": ["X"] * rows,
        "P&L statement account type": ["N"] * rows,
        "business unit": ["BU1"] * rows,
        "group indicator": ["A"] * rows,
        "IND EKBE": ["X"] * rows,
        "IND items not copyable": [""] * rows,
        "cost centre": [f"cc-{i % 2}" for i in range(rows)],
        "credit control area": ["CA1"] * rows,
        "regular account assignment": ["X"] * rows,
        "partner profit center": ["P1"] * rows,
        "profit center": ["P1"] * rows,
        "invoice reference": [f"invref-{i}" for i in range(rows)],
        "debit/credit indicator": ["S" if i % 2 == 0 else "H" for i in range(rows)],
        "blocking reason quantity": [""] * rows,
        "tax code": ["V0"] * rows,
        "valuation area": ["PLANT1"] * rows,
        "jurisdiction": [""] * rows,
        "sales-related": [""] * rows,
        "open item management": ["X"] * rows,
        "plant": ["PLANT1"] * rows,
        "terms of payment": ["0001"] * rows,
        "payment block": [""] * rows,
        "alternative account number": [f"alt-{i % 3}" for i in range(rows)],
        "base unit of measure": ["EA"] * rows,
        "purchase order price unit": ["1"] * rows,
        "stock posting": ["X"] * rows,
        "order unit": ["EA"] * rows,
        "posting key": ["40" if i % 2 == 0 else "50" for i in range(rows)],
        "posting line id": [f"line-{i}" for i in range(rows)],
        "unit of entry": ["EA"] * rows,
        "G/L account": [f"gl-{i % 2}" for i in range(rows)],
        "account type": ["S" if i % 2 == 0 else "M" for i in range(rows)],
        "cost element": [f"ce-{i % 2}" for i in range(rows)],
        "vendor": [f"vendor-{i % 4}" for i in range(rows)],
        "material": ["material-1"] * rows,
        "price control": ["V"] * rows,
        "general ledger account": [f"gl-{i % 2}" for i in range(rows)],
        "transaction": ["BSX"] * rows,
        "G/L transaction type": [""] * rows,
        "value string": [""] * rows,
        "amount in local currency": [100.0 + i * 10 for i in range(rows)],
        "amount": [100.0 + i * 10 for i in range(rows)],
        "amount_5": [5.0 + i for i in range(rows)],
        "total stock": [20.0 + i for i in range(rows)],
        "total value": [200.0 + i * 10 for i in range(rows)],
        "credit control amount": [0.0] * rows,
        "quantity in order unit": [2.0 + i for i in range(rows)],
        "quantity in entry unit": [2.0 + i for i in range(rows)],
        "quantity": [2.0 + i for i in range(rows)],
        "cash discount base": [4.0 + i for i in range(rows)],
        "Label": ["NonFraud"] * rows,
        "Belegnummer": [f"doc-{i // 3}" for i in range(rows)],
        "Position": [str(i % 3 + 1) for i in range(rows)],
        "Transaktionsart": ["hidden-type"] * rows,
        "Erfassungsuhrzeit": [f"1200{i:02d}" for i in range(rows)],
        "is_fraud": [False] * rows,
        "source_row": list(range(rows)),
        "record_id": [f"run:row:{i}" for i in range(rows)],
        "document_id": [f"run:doc:{i // 3}" for i in range(rows)],
    }
    return pd.DataFrame(data)


def test_schema_and_transform_are_whitelisted_and_label_free():
    source = _frame()
    transformer = ContextFeatures().fit(source)
    features = transformer.transform(source)
    schema = feature_schema()
    assert list(features.columns) == schema["categorical"] + schema["numeric"]
    assert features.index.equals(source.index)
    assert not set(features.columns) & set(schema["excluded"])
    assert not set(features.columns) & {
        "Label", "Belegnummer", "Position", "Transaktionsart", "Erfassungsuhrzeit",
        "is_fraud", "source_row", "record_id", "document_id", "material", "vendor",
        "G/L account", "invoice reference",
    }
    assert "hidden-type" not in features.astype(str).to_string()


def test_labels_metadata_and_bijective_group_id_renaming_do_not_change_features():
    train = _frame()
    validation = _frame()
    baseline = ContextFeatures().fit(train).transform(validation)

    train2, validation2 = train.copy(), validation.copy()
    for frame in (train2, validation2):
        frame["Label"] = "Fraud"
        frame["is_fraud"] = True
        frame["Transaktionsart"] = "other"
        frame["Erfassungsuhrzeit"] = "999999"
        frame["Belegnummer"] = frame["Belegnummer"].map({f"doc-{i}": f"renamed-{i}" for i in range(4)})
        frame["document_id"] = frame["document_id"].map({f"run:doc:{i}": f"renamed-run:doc:{i}" for i in range(4)})
        frame["Position"] = frame["Position"].map({"1": "p-a", "2": "p-b", "3": "p-c"})
        frame["material"] = "mat-renamed"
        frame["vendor"] = frame["vendor"].map({f"vendor-{i}": f"supplier-{i}" for i in range(4)})
        frame["G/L account"] = frame["G/L account"].map({"gl-0": "chart-a", "gl-1": "chart-b"})
        frame["source_row"] = -1
        frame["record_id"] = "changed"

    changed = ContextFeatures().fit(train2).transform(validation2)
    pd.testing.assert_frame_equal(baseline, changed)


def test_validation_transform_does_not_change_fitted_normal_references():
    train = _frame()
    validation = _frame().copy()
    transformer = ContextFeatures().fit(train)
    reference_before = copy.deepcopy(transformer.reference)
    validation["amount in local currency"] = validation["amount in local currency"] * 100
    validation["total stock"] = 0.0
    transformer.transform(validation)
    assert transformer.reference == reference_before


def test_fitted_transformer_is_serializable_and_preserves_duplicate_input_indices():
    source = _frame()
    source.index = [i // 2 for i in range(len(source))]
    transformer = ContextFeatures().fit(source)
    restored = pickle.loads(pickle.dumps(transformer))
    before = transformer.transform(source)
    after = restored.transform(source)
    assert before.index.equals(source.index)
    pd.testing.assert_frame_equal(before, after)


def test_document_financial_contributions_deduplicate_positions_and_expose_quality_counts():
    source = _frame(6)
    source = source.iloc[:3].copy().reset_index(drop=True)
    engine = ContextFeatures().fit(_frame())
    baseline = engine.transform(source)

    duplicate = source.iloc[[0]].copy()
    duplicate["source_row"] = 999
    duplicate["record_id"] = "run:duplicate-row"
    joined = pd.concat([source, duplicate], ignore_index=True)
    after = engine.transform(joined)

    assert after.loc[0, "document_source_row_count"] == 4
    assert after.loc[0, "document_unique_position_count"] == 3
    assert after.loc[0, "document_duplicate_position_row_count"] == 1
    assert after.loc[0, "document_duplicate_position_group_size"] == 2
    for column in (
        "document_signed_local_net", "document_gross_local_amount", "document_amount_local_min",
        "document_amount_local_max", "document_amount_local_std", "document_quantity_min",
        "document_quantity_max", "document_quantity_std",
    ):
        assert after.loc[0, column] == pytest.approx(baseline.loc[0, column])


def test_missing_peer_and_document_context_stays_unknown_and_zero_denominator_ratios_are_missing():
    train = _frame()
    transformer = ContextFeatures().fit(train)
    row = _frame(1)
    row.loc[0, "material"] = None
    row.loc[0, "base unit of measure"] = None
    row.loc[0, "transaction"] = None
    row.loc[0, "document_id"] = None
    row.loc[0, "quantity"] = 0.0
    row.loc[0, "total stock"] = 0.0
    features = transformer.transform(row)
    assert pd.isna(features.loc[0, "peer_unit_local_price_log_ratio"])
    assert pd.isna(features.loc[0, "peer_unit_local_price_robust_deviation"])
    assert pd.isna(features.loc[0, "peer_unit_local_price_support_log"])
    assert pd.isna(features.loc[0, "document_source_row_count"])
    assert pd.isna(features.loc[0, "document_signed_local_net"])
    assert pd.isna(features.loc[0, "unit_local_price"])
    assert pd.isna(features.loc[0, "unit_stock_price"])


def test_missing_position_makes_document_totals_and_ratios_unknown():
    source = _frame(3)
    source.loc[1, "Position"] = None
    features = ContextFeatures().fit(_frame()).transform(source)
    assert features["document_missing_position_row_count"].eq(1).all()
    assert features["document_unique_position_count"].isna().all()
    assert features["document_signed_local_net"].isna().all()
    assert features["document_gross_local_amount"].isna().all()
    assert features["document_local_net_to_gross_ratio"].isna().all()
    assert features["row_local_amount_share_of_document_gross"].isna().all()


@pytest.mark.parametrize(
    ("conflict_column", "expected_count"),
    [
        ("amount in local currency", "document_amount_conflict_position_group_count"),
        ("debit/credit indicator", "document_direction_conflict_position_group_count"),
        ("account type", "document_role_conflict_position_group_count"),
    ],
)
def test_conflicting_duplicate_positions_are_counted_and_document_totals_suppressed(conflict_column, expected_count):
    source = _frame(3)
    duplicate = source.iloc[[0]].copy()
    if conflict_column == "amount in local currency":
        duplicate[conflict_column] += 90
        duplicate["amount"] += 90
    elif conflict_column == "debit/credit indicator":
        duplicate[conflict_column] = "H" if duplicate.iloc[0][conflict_column] == "S" else "S"
    else:
        duplicate[conflict_column] = "D"
    duplicate["record_id"] = "run:conflicting-duplicate"
    source = pd.concat([source, duplicate], ignore_index=True)

    features = ContextFeatures().fit(_frame()).transform(source)

    assert features.loc[0, "row_position_conflict"] == 1
    assert features.loc[3, "row_position_conflict"] == 1
    assert features.loc[1, "row_position_conflict"] == 0
    assert features.loc[0, "document_position_conflict_group_count"] == 1
    assert features.loc[0, expected_count] == 1
    assert features.loc[0, "document_signed_local_net"] != features.loc[0, "document_signed_local_net"]
    assert features.loc[0, "document_gross_local_amount"] != features.loc[0, "document_gross_local_amount"]
    assert features.loc[0, "document_local_net_to_gross_ratio"] != features.loc[0, "document_local_net_to_gross_ratio"]


def test_fit_rejects_non_dataframe_and_transform_requires_fit():
    with pytest.raises(TypeError, match="normal_train"):
        ContextFeatures().fit([])
    with pytest.raises(RuntimeError, match="fitted"):
        ContextFeatures().transform(_frame())
