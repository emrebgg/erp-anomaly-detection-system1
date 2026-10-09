from pathlib import Path
import re

import joblib
import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from erp_benchmark import inference


CATEGORICAL = ["material", "base unit of measure", "transaction", "account type", "vendor"]
NUMERIC = ["amount in local currency", "amount", "quantity"]
GERMAN = {
    "Material": "material",
    "Basismengeneinheit": "base unit of measure",
    "Transaktionscode": "transaction",
    "Kontotyp": "account type",
    "Lieferant": "vendor",
    "Betrag lokal": "amount in local currency",
    "Betrag": "amount",
    "Menge": "quantity",
    "Belegnummer": "Belegnummer",
}


class ToyEngineer:
    def transform(self, frame):
        features = frame[CATEGORICAL + NUMERIC].copy()
        features.columns = [re.sub(r"[^A-Za-z0-9_]", "_", column) for column in features.columns]
        return features


def toy_predict(model, matrix):
    field = "amount_in_local_currency"
    if model["unit"] == "document":
        field += "__mean"
    return matrix[field].to_numpy(dtype=float)


@pytest.fixture
def toy_bundle(monkeypatch):
    monkeypatch.setattr(inference, "_schema", lambda raw_dir=None: (pd.DataFrame(), GERMAN))
    monkeypatch.setattr(inference, "predict", toy_predict)
    return {
        "categorical": CATEGORICAL,
        "numeric": NUMERIC,
        "engineer": ToyEngineer(),
        "models": {"row": {"unit": "row"}, "document": {"unit": "document"}},
        "thresholds": {"row": 100.0, "document": 100.0},
    }


def make_upload():
    return pd.DataFrame(
        {
            "Belegnummer": ["001", "001", "002", "002", "003"],
            "Position": ["1", "2", "1", "2", "1"],
            "Transaktionsart": ["meta-a"] * 5,
            "Erfassungsuhrzeit": ["08:00"] * 5,
            "material": ["M1", "M2", "M1", "M1", "M3"],
            "base unit of measure": ["EA"] * 5,
            "transaction": ["T1", "T1", "T2", "T2", "T1"],
            "account type": ["K"] * 5,
            "vendor": ["V1", "V2", "V1", "V1", "V3"],
            "amount in local currency": [50.0, 150.0, 200.0, 250.0, 75.0],
            "amount": [45.0, 140.0, 190.0, 235.0, 70.0],
            "quantity": [1.0, 2.0, 3.0, 4.0, 1.0],
        }
    )


def test_inference_accepts_upload_without_label_and_emits_row_document_keys(toy_bundle):
    result = inference.infer(toy_bundle, make_upload())
    assert len(result["rows"]) == 5
    assert set(result["documents"].Belegnummer) == {"001", "002", "003"}
    assert result["rows"].record_id.tolist() == [f"upload:row:{i}" for i in range(5)]
    assert result["rows"].document_id.tolist() == [
        "upload:001", "upload:001", "upload:002", "upload:002", "upload:003"
    ]
    assert "Label" not in result["rows"].columns


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("amount", "not-an-amount", "Invalid numeric values"),
        ("amount", np.inf, "Non-finite numeric values"),
        ("Belegnummer", "   ", "Belegnummer is required"),
    ],
)
def test_inference_rejects_invalid_upload_values(toy_bundle, column, value, message):
    frame = make_upload()
    frame[column] = frame[column].astype(object)
    frame.loc[0, column] = value
    with pytest.raises(ValueError, match=message):
        inference.infer(toy_bundle, frame)


def test_label_and_optional_metadata_changes_do_not_change_scores(toy_bundle):
    frame = make_upload()
    baseline = inference.infer(toy_bundle, frame)
    changed = frame.copy()
    changed["Label"] = ["Fraud", "Other", "Fraud", "Other", "Fraud"]
    changed["Position"] = "999"
    changed["Transaktionsart"] = "changed metadata"
    changed["Erfassungsuhrzeit"] = "23:59"
    result = inference.infer(toy_bundle, changed)
    np.testing.assert_array_equal(baseline["rows"].row_score, result["rows"].row_score)
    np.testing.assert_array_equal(baseline["rows"].document_score, result["rows"].document_score)
    np.testing.assert_array_equal(baseline["rows"].row_flag, result["rows"].row_flag)
    np.testing.assert_array_equal(baseline["rows"].document_flag, result["rows"].document_flag)


def test_german_and_english_headers_produce_the_same_scores(toy_bundle):
    frame = make_upload()
    german = frame.rename(columns={english: local for local, english in GERMAN.items()})
    english_result = inference.infer(toy_bundle, frame)
    german_result = inference.infer(toy_bundle, german)
    np.testing.assert_array_equal(english_result["rows"].row_score, german_result["rows"].row_score)
    np.testing.assert_array_equal(english_result["rows"].document_score, german_result["rows"].document_score)
    np.testing.assert_array_equal(english_result["rows"].row_flag, german_result["rows"].row_flag)


def test_document_scores_and_row_scores_are_invariant_to_input_order(toy_bundle):
    frame = make_upload()
    baseline = inference.infer(toy_bundle, frame)
    order = np.random.default_rng(23).permutation(len(frame))
    shuffled = inference.infer(toy_bundle, frame.iloc[order].reset_index(drop=True))
    compare = ["Belegnummer", "Position", "row_score", "document_score", "row_flag", "document_flag"]
    left = baseline["rows"][compare].sort_values(["Belegnummer", "Position"]).reset_index(drop=True)
    right = shuffled["rows"][compare].sort_values(["Belegnummer", "Position"]).reset_index(drop=True)
    assert_frame_equal(left, right)
    ldocs = baseline["documents"].set_index("Belegnummer").sort_index()
    rdocs = shuffled["documents"].set_index("Belegnummer").sort_index()
    assert_frame_equal(ldocs[["rows", "score", "flag"]], rdocs[["rows", "score", "flag"]])


def test_real_bundle_scores_normal_documents_without_or_with_changed_labels(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    artifact = root / "outputs" / "erpsim_advanced" / "models.joblib"
    raw = root / "data" / "erpsim" / "raw"
    if not artifact.exists() or not (raw / "normal_2.csv").exists():
        pytest.skip("Finalized advanced model or normal_2 source data is not available")

    bundle = joblib.load(artifact)
    normal = pd.read_csv(raw / "normal_2.csv", encoding="latin1", dtype=str)
    info = pd.read_csv(raw / "column_information.csv", index_col=0).T
    normal.columns = info.en.tolist()
    documents = normal.Belegnummer.drop_duplicates().head(5)
    upload = normal[normal.Belegnummer.isin(documents)].copy()
    upload = upload[list(bundle["categorical"]) + list(bundle["numeric"]) + [
        "Belegnummer", "Position", "Transaktionsart", "Erfassungsuhrzeit"
    ]]

    first = inference.infer(bundle, upload)
    changed = upload.copy()
    changed["Label"] = "deliberately altered"
    second = inference.infer(bundle, changed)
    np.testing.assert_array_equal(first["rows"].row_score, second["rows"].row_score)
    np.testing.assert_array_equal(first["rows"].document_score, second["rows"].document_score)
    assert first["rows"].record_id.is_unique
    assert first["rows"].document_id.nunique() == len(documents)
    assert np.isfinite(first["rows"].row_score).all()
    assert np.isfinite(first["rows"].document_score).all()
