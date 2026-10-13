import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd

from erpsim_context.documents import document_inputs, schema
from erpsim_context import models
from erpsim_context.pipeline import folds, metrics, operating_point


def _row_features(frame):
    """Compact row-feature fixture with all document aggregation inputs."""
    from erpsim_context.features import CATEGORICAL, NUMERIC

    values = {}
    for name in CATEGORICAL:
        values[name] = pd.Series([f"{name}-a", f"{name}-b", f"{name}-a"], index=frame.index)
    for name in NUMERIC:
        values[name] = pd.Series([1.0, 2.0, 3.0], index=frame.index)
    return pd.DataFrame(values, index=frame.index)


def _source():
    return pd.DataFrame({
        "document_id": ["run-a:doc-1", "run-a:doc-1", "run-a:doc-2"],
        "is_fraud": [False, True, False],
        "Label": ["NonFraud", "Fraud", "NonFraud"],
    })


def test_document_model_inputs_ignore_labels_and_bijective_document_renaming():
    source = _source()
    rows = _row_features(source)
    original = document_inputs(source, rows)

    changed = source.copy()
    changed["is_fraud"] = ~changed["is_fraud"]
    changed["Label"] = "changed label"
    changed["document_id"] = changed["document_id"].replace({
        "run-a:doc-1": "other-run:alpha", "run-a:doc-2": "other-run:beta",
    })
    renamed = document_inputs(changed, rows)
    renamed.index = original.index
    pd.testing.assert_frame_equal(original, renamed)
    assert set(schema()["categorical"] + schema()["numeric"]) == set(original.columns)
    assert not {"Label", "is_fraud", "document_id", "Belegnummer", "Position"} & set(original.columns)


def test_document_folds_assign_all_rows_of_each_document_together():
    truth = pd.DataFrame({
        "is_fraud": [False, True] * 9,
    }, index=[f"run:doc-{i}" for i in range(18)])
    assignment = folds(truth)
    rows = pd.DataFrame({
        "document_id": [doc for doc in truth.index for _ in range(4)],
        "source_row": range(len(truth) * 4),
    })
    row_folds = rows["document_id"].map(dict(zip(truth.index, assignment)))
    assert all(group.nunique() == 1 for _, group in row_folds.groupby(rows.document_id))
    assert set(assignment) == {0, 1, 2}


def test_tabicl_training_context_keeps_every_positive_and_scores_full_evaluation(monkeypatch):
    captured = {}

    class FakeTabICL:
        def __init__(self, **kwargs):
            captured["init"] = kwargs
            self.classes_ = np.array([0, 1])

        def fit(self, x, y):
            captured["fit_rows"] = len(x)
            captured["fit_labels"] = np.asarray(y).copy()

        def predict_proba(self, x):
            return np.tile([0.75, 0.25], (len(x), 1))

    original = models.context_positions
    monkeypatch.setattr(models, "context_positions", lambda y: original(y, limit=8))
    monkeypatch.setitem(sys.modules, "tabicl", SimpleNamespace(TabICLClassifier=FakeTabICL))
    columns = schema()["categorical"] + schema()["numeric"]
    train = pd.DataFrame({column: ["A", "B"] * 6 for column in schema()["categorical"]})
    train = pd.concat([train, pd.DataFrame({column: [float(i)] * 12 for i, column in enumerate(schema()["numeric"])})], axis=1)
    y = np.array([1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0])

    model = models.DocumentModel("tabicl_2", checkpoint="unused").fit(train[columns], y)
    assert set(model.context_positions[y[model.context_positions] == 1]) == set(np.flatnonzero(y == 1))
    assert captured["fit_rows"] == 8
    assert int(captured["fit_labels"].sum()) == int(y.sum())

    evaluation = pd.concat([train.iloc[[0, 1]]] * 151, ignore_index=True)
    assert len(evaluation) == 302
    assert len(model.scores(evaluation)) == len(evaluation)


def test_catboost_receives_only_schema_features_and_explicit_categorical_contract(monkeypatch):
    captured = {}

    class FakeCatBoost:
        classes_ = np.array([0, 1])

        def __init__(self, **kwargs):
            captured["init"] = kwargs

        def fit(self, x, y, *, cat_features):
            captured["columns"] = list(x.columns)
            captured["cat_features"] = list(cat_features)
            captured["labels"] = np.asarray(y).copy()

    monkeypatch.setattr(models, "CatBoostClassifier", FakeCatBoost)
    spec = schema()
    data = {column: ["A", "B", "A", "B"] for column in spec["categorical"]}
    data.update({column: [0.0, 1.0, 2.0, 3.0] for column in spec["numeric"]})
    x = pd.DataFrame(data)
    model = models.DocumentModel("catboost_sqrt").fit(x, np.array([0, 1, 0, 1]))
    assert captured["columns"] == list(x.columns)
    assert captured["cat_features"] == spec["categorical"]
    assert len(captured["labels"]) == len(x)
    assert model.columns == list(x.columns)


def test_tabicl_save_temporarily_drops_runtime_cache_and_restores_it(monkeypatch):
    class FakeTabICL:
        pass

    marker = object()
    model = models.DocumentModel("tabicl_2")
    model.model = FakeTabICL()
    model.model.model_kv_cache_ = marker
    observed = {}

    def fake_dump(value, path, compress):
        observed["cache"] = value.model.model_kv_cache_
        observed["save_cache"] = value.model._save_kv_cache
        observed["save_weights"] = value.model._save_model_weights

    monkeypatch.setattr(models.joblib, "dump", fake_dump)
    model.save("unused.joblib")
    assert observed == {"cache": None, "save_cache": False, "save_weights": False}
    assert model.model.model_kv_cache_ is marker
    assert not hasattr(model.model, "_save_kv_cache")
    assert not hasattr(model.model, "_save_model_weights")


def test_negative_only_metrics_report_undefined_recall_and_ap_as_null():
    result = metrics([0, 0, 0], [0.1, 0.2, 0.3], threshold=0.25)
    assert result["recall"] is None
    assert result["recall_interval95"] is None
    assert result["average_precision"] is None


def test_six_positives_with_poor_recall_cannot_claim_both_90_targets():
    y = np.array([1] * 6 + [0] * 30)
    scores = np.array([0.99, 0.98, 0.97, 0.96, 0.20, 0.10] + list(np.linspace(0.30, 0.01, 30)))
    threshold, selection = operating_point(y, scores)
    assert selection["both_90_targets_met"] is False
    assert selection["strategy"].startswith("Both precision and recall >=.90")
    assert selection["recall"] < 0.9
    assert np.isfinite(threshold)
