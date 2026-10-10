import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from scipy.special import expit
from streamlit.testing.v1 import AppTest
from ledger_benchmark.artifacts import active_output


ROOT = Path(__file__).resolve().parents[1]
OUT = active_output(ROOT)
BASE = ROOT / "outputs" / "ledger2026"


def _artifacts():
    paths = [OUT / "benchmark.json", OUT / "predictions.parquet", OUT / "models.joblib"]
    if not all(path.exists() for path in paths):
        pytest.skip("Context-ledger frozen evaluation artifacts are not available")
    report = json.loads(paths[0].read_text(encoding="utf-8"))
    predictions = pd.read_parquet(paths[1])
    bundle = joblib.load(paths[2])
    return report, predictions, bundle


def _open_context_area():
    app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=120)
    assert not app.exception
    assert app.title[0].value == "Muhasebe fişlerinde anomali incelemesi"
    assert app.sidebar.selectbox[0].value == "İşlem denetimi · Bağlam ve referanslar"
    assert len(app.sidebar.selectbox[0].options) == 2
    assert app.sidebar.checkbox[0].value is False
    app.sidebar.selectbox[0].set_value("İşlem denetimi · Bağlam ve referanslar").run(timeout=120)
    assert not app.exception
    return app


def test_context_area_metrics_match_frozen_artifact_and_alarm_queue_renders():
    report, predictions, _ = _artifacts()
    assert report["holdout_previously_inspected"] is True
    model_name = report["selected_model"]
    metrics = report["metrics"][model_name]

    app = _open_context_area()

    assert app.metric[0].value == f"%{metrics['precision'] * 100:.1f}"
    assert app.metric[1].value == f"%{metrics['recall'] * 100:.1f}"
    assert app.metric[2].value == (
        f"{metrics['true_positive']} / {metrics['false_positive']} / {metrics['false_negative']}"
    )
    queue = next(element for element in app.selectbox if element.label == "İnceleme kuyruğu")
    assert queue.value == "Alarmlar"
    assert int(predictions.flag.sum()) == metrics["flagged"]
    assert not app.exception


def test_context_area_empty_alarm_queue_shows_empty_state(monkeypatch):
    _artifacts()
    import ledger_benchmark.ui as context_ui

    original_read_table = context_ui.read_table

    def read_table_with_empty_predictions(path, modified, kind="parquet"):
        if kind == "parquet" and str(path).endswith("predictions.parquet"):
            return pd.DataFrame(columns=pd.read_parquet(path).columns)
        return original_read_table(path, modified, kind)

    monkeypatch.setattr(context_ui, "read_table", read_table_with_empty_predictions)
    app = _open_context_area()

    queue = next(element for element in app.selectbox if element.label == "İnceleme kuyruğu")
    assert queue.value == "Alarmlar"
    assert any("Bu görünümde kayıt yok." in element.value for element in app.info)
    assert not app.exception


def test_operating_mode_ui_metrics_and_alarm_queue_match_frozen_mode_artifact():
    report, predictions, _ = _artifacts()
    modes = report.get("operating_modes")
    if not modes or not {"coverage", "precision"}.issubset(modes):
        pytest.skip("Coverage and precision operating modes are not available")
    app = _open_context_area()

    selector = next(element for element in app.selectbox if element.label == "İnceleme yaklaşımı")
    for mode in ("coverage", "precision"):
        artifact = modes[mode]
        selector.set_value(artifact["name"]).run(timeout=120)
        assert not app.exception
        metrics = artifact["test"]
        assert app.metric[0].value == f"%{metrics['precision'] * 100:.1f}"
        assert app.metric[1].value == f"%{metrics['recall'] * 100:.1f}"
        assert app.metric[2].value == (
            f"{metrics['true_positive']} / {metrics['false_positive']} / {metrics['false_negative']}"
        )

        queue_count = int(predictions.score.ge(artifact["threshold"]).sum())
        assert queue_count == metrics["flagged"]
        queue_text = f"{queue_count:,} belge · Model: {report['selected_model']} · Eşik: {artifact['threshold']:.6f}"
        assert any(queue_text in str(element.value) for element in app.markdown)

        selector = next(element for element in app.selectbox if element.label == "İnceleme yaklaşımı")


def test_selected_catboost_shap_logit_reconstructs_saved_component_score():
    report, predictions, bundle = _artifacts()
    selected = report["selected_model"]
    components=[key for key,model in bundle['model'].models.items() if type(model).__module__.startswith('catboost')]
    if not components:
        pytest.skip("The frozen candidate does not use CatBoost")
    selected=components[0]
    model = bundle["model"].models[selected]
    row = predictions.loc[predictions.detector.eq(selected)].iloc[0]
    features = row[bundle["model"].feature_columns[selected]].to_frame().T
    from catboost import Pool

    shap = np.asarray(model.get_feature_importance(Pool(features), type="ShapValues"))[0]
    raw_logit = float(np.asarray(model.predict(Pool(features), prediction_type="RawFormulaVal")).reshape(-1)[0])
    component_score = float(row[f"component__{selected}"])

    assert np.isfinite(shap).all()
    assert expit(float(shap.sum())) == pytest.approx(component_score, abs=1e-6)
    assert float(shap.sum()) == pytest.approx(raw_logit, abs=1e-6)

    from ledger_benchmark.ui import explain_component

    explanation = explain_component(row, bundle)
    assert 0 < len(explanation) <= 10
    assert set(explanation.columns) == {"alan", "özellik", "değer", "model_katkısı"}
    assert set(explanation["özellik"]) <= set(features.columns)


def test_explicit_control_explanation_contains_conditions_without_fake_shap():
    _,predictions,bundle=_artifacts()
    if 'reference_consistency' not in bundle['model'].models:
        pytest.skip('Released model has no explicit reference control')
    rows=predictions.loc[predictions.detector.eq('reference_consistency')]
    assert len(rows)>0
    from ledger_benchmark.ui import explain_component
    explanation=explain_component(rows.iloc[0],bundle)
    assert 'kontrol' in explanation
    assert 'model_katkısı' not in explanation


def test_h1_saved_entries_score_same_after_freeze_without_labels_and_after_row_shuffle():
    required = [OUT / "validation_scores.parquet", OUT / "models.joblib",
                OUT / "development.json", BASE / "journal_entries_4203.csv"]
    if not all(path.exists() for path in required):
        pytest.skip("Frozen H1 validation artifacts or source ledger are not available")

    development = json.loads(required[2].read_text(encoding="utf-8"))
    selected = development["selected_model"]
    cutoff = development["audit_cutoffs"]["validation"]
    validation = pd.read_parquet(required[0])
    expected = validation.head(3).set_index("entry_id")
    identifiers = set(expected.index.astype(str))
    raw = pd.read_csv(required[3], sep=";", dtype={"posting_id": str, "ref_id": str}, low_memory=False)
    lines = raw.loc[raw.posting_id.astype(str).isin(identifiers)].copy()
    assert set(lines.posting_id.astype(str)) == identifiers

    from ledger_benchmark.advanced import score_batch

    bundle = joblib.load(required[1])
    labels_and_publisher_fields = [
        "label", "marking", "promptly", "weekend", "nwh", "top_n", "high_cash",
        "gl_account_name",
    ]
    assert set(labels_and_publisher_fields) <= set(lines.columns)
    # Model input stays label-free; this assertion is about transform invariance,
    # not using validation outcomes to choose examples or tune anything.
    no_labels = lines.drop(columns=["label", "marking"])
    scored = score_batch(no_labels, bundle, as_of=cutoff).set_index("entry_id")
    np.testing.assert_allclose(scored.loc[expected.index, "score"], expected[selected], rtol=0, atol=1e-7)

    for mode in ("balanced", "coverage", "precision"):
        mode_scored = score_batch(no_labels, bundle, as_of=cutoff, mode=mode).set_index("entry_id")
        threshold = bundle["operating_thresholds"][mode]
        assert mode_scored.attrs["operating_mode"] == mode
        assert mode_scored.attrs["threshold"] == pytest.approx(threshold)
        np.testing.assert_allclose(mode_scored.loc[expected.index, "score"], scored.loc[expected.index, "score"],
                                   rtol=0, atol=1e-12)
        np.testing.assert_array_equal(mode_scored.loc[expected.index, "flag"],
                                      mode_scored.loc[expected.index, "score"].ge(threshold))

    with pytest.raises(ValueError, match="Unknown operating mode"):
        score_batch(no_labels, bundle, as_of=cutoff, mode="publisher_marking")

    mutated = lines.iloc[::-1].copy()
    for column in labels_and_publisher_fields:
        mutated[column] = -987654
    rescored = score_batch(mutated, bundle, as_of=cutoff).set_index("entry_id")
    np.testing.assert_allclose(rescored.loc[expected.index, "score"], expected[selected], rtol=0, atol=1e-7)
    np.testing.assert_array_equal(rescored.loc[expected.index, "flag"], scored.loc[expected.index, "flag"])
