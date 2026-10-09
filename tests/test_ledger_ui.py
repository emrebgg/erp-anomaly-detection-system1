import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from scipy.special import expit
from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "ledger2026"


def saved_artifacts():
    required = [OUT / "benchmark.json", OUT / "predictions.parquet", OUT / "models.joblib"]
    if not all(path.exists() for path in required):
        pytest.skip("Ledger benchmark artifacts are not available")
    report = json.loads(required[0].read_text(encoding="utf-8"))
    predictions = pd.read_parquet(required[1])
    bundle = joblib.load(required[2])
    return report, predictions, bundle


def test_ledger_2026_ui_metrics_match_artifact_and_queue_filters_render():
    report, predictions, _ = saved_artifacts()
    model_name = report["selected_model"]
    metrics = report["metrics"][model_name]

    app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=90)
    assert not app.exception
    app.sidebar.selectbox[0].set_value("Muhasebe 2026 · Kronolojik benchmark").run(timeout=90)
    assert not app.exception
    assert app.metric[0].value == f"%{metrics['precision'] * 100:.1f}"
    assert app.metric[1].value == f"%{metrics['recall'] * 100:.1f}"
    assert app.metric[2].value == (
        f"{int((predictions.flag & predictions.label.eq(1)).sum())} / "
        f"{int((predictions.flag & predictions.label.eq(0)).sum())}"
    )
    assert app.metric[3].value == str(int((~predictions.flag & predictions.label.eq(1)).sum()))

    queue = next(x for x in app.selectbox if x.label == "Muhasebe inceleme kuyruğu")
    queue.set_value("Yanlış alarmlar").run(timeout=90)
    assert not app.exception
    queue = next(x for x in app.selectbox if x.label == "Muhasebe inceleme kuyruğu")
    queue.set_value("Kaçırılan anomaliler").run(timeout=90)
    assert not app.exception


def test_ledger_ui_tree_shap_contributions_reconstruct_selected_model_probability():
    report, predictions, bundle = saved_artifacts()
    model_name = report["selected_model"]
    if model_name not in {"lightgbm", "xgboost"}:
        pytest.skip("Selected model does not expose additive tree contributions")

    model = bundle["model"]
    row = predictions.iloc[[0]]
    features = row[bundle["feature_columns"]]
    if model_name == "lightgbm":
        contributions = np.asarray(model.predict(features, pred_contrib=True))[0]
    else:
        from xgboost import DMatrix

        contributions = np.asarray(
            model.get_booster().predict(DMatrix(features), pred_contribs=True)
        )[0]
    probability = float(model.predict_proba(features)[0, 1])
    assert np.isfinite(contributions).all()
    assert len(contributions) == len(bundle["feature_columns"]) + 1
    assert expit(float(contributions.sum())) == pytest.approx(probability, abs=1e-6)


def test_real_ledger_batch_inference_matches_saved_tp_fp_fn_and_ignores_generator_fields():
    required = [
        OUT / "benchmark.json",
        OUT / "predictions.parquet",
        OUT / "models.joblib",
        OUT / "journal_entries_4203.csv",
    ]
    if not all(path.exists() for path in required):
        pytest.skip("Ledger benchmark, model, prediction, or source artifacts are not available")

    predictions = pd.read_parquet(required[1])
    bundle = joblib.load(required[2])
    positive_flagged = predictions.loc[predictions.label.eq(1) & predictions.flag].iloc[0]
    false_alarm = predictions.loc[predictions.label.eq(0) & predictions.flag].iloc[0]
    missed_positive = predictions.loc[predictions.label.eq(1) & ~predictions.flag].iloc[0]
    selected = pd.DataFrame([positive_flagged, false_alarm, missed_positive])
    selected_ids = selected.entry_id.astype(str).tolist()

    source = pd.read_csv(
        required[3], sep=";", dtype={"posting_id": str, "ref_id": str}, low_memory=False
    )
    lines = source.loc[source.posting_id.astype(str).isin(selected_ids)].copy()
    ignored = [
        "label", "marking", "promptly", "weekend", "nwh", "top_n", "high_cash",
        "gl_account_name", "text",
    ]
    assert set(ignored) <= set(lines.columns)
    full_lines = lines.copy()
    lines = full_lines.drop(columns=ignored)
    assert set(lines.posting_id.astype(str)) == set(selected_ids)

    from ledger_benchmark.core import score_batch

    scored = score_batch(lines, bundle).set_index("entry_id").sort_index()
    expected = selected.set_index("entry_id").sort_index()
    np.testing.assert_allclose(scored.loc[expected.index, "score"], expected.score, rtol=0, atol=1e-7)
    np.testing.assert_array_equal(scored.loc[expected.index, "flag"], expected.flag.astype(bool))

    reversed_lines = full_lines.iloc[::-1].copy()
    for column in ("label", "marking", "promptly", "weekend", "nwh", "top_n", "high_cash"):
        reversed_lines[column] = -987654
    reversed_lines["gl_account_name"] = "changed account name"
    reversed_lines["text"] = "changed free text"
    rescored = score_batch(reversed_lines, bundle).set_index("entry_id").sort_index()
    np.testing.assert_allclose(rescored.loc[expected.index, "score"], expected.score, rtol=0, atol=1e-7)
    np.testing.assert_array_equal(rescored.loc[expected.index, "flag"], expected.flag.astype(bool))
