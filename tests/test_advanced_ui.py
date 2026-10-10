import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]
ADVANCED_OUT = ROOT / "outputs" / "erpsim_advanced"


def require_saved_benchmark():
    required = [
        ADVANCED_OUT / "benchmark.json",
        ADVANCED_OUT / "predictions.parquet",
        ADVANCED_OUT / "models.joblib",
        ROOT / "outputs" / "erpsim" / "benchmark.json",
    ]
    if not all(path.exists() for path in required):
        pytest.skip("Advanced UI benchmark artifacts are not available")
    return json.loads(required[0].read_text(encoding="utf-8"))


def test_advanced_ui_displays_unit_matched_metrics_and_document_filters():
    report = require_saved_benchmark()
    app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=90)
    assert not app.exception

    app.sidebar.checkbox[0].set_value(True).run(timeout=90)
    app.sidebar.selectbox[0].set_value("ERPsim · Geliştirilmiş System 1").run(timeout=90)
    assert not app.exception
    row = report["results"]["row"]
    assert app.metric[0].value == f"%{row['precision'] * 100:.1f}"
    assert app.metric[1].value == f"%{row['recall'] * 100:.1f}"
    assert app.metric[2].value == f"{row['tp']} / {row['fp']}"
    assert app.metric[3].value == str(row["fn"])

    unit = next(x for x in app.radio if x.label == "Değerlendirme birimi")
    unit.set_value("Muhasebe belgesi").run(timeout=90)
    assert not app.exception
    document = report["results"]["document"]
    assert app.metric[0].value == f"%{document['precision'] * 100:.1f}"
    assert app.metric[1].value == f"%{document['recall'] * 100:.1f}"
    assert app.metric[2].value == f"{document['tp']} / {document['fp']}"
    assert app.metric[3].value == str(document["fn"])

    queue = next(x for x in app.selectbox if x.label == "Belge kuyruğu")
    queue.set_value("Kaçırılan hileli belgeler").run(timeout=90)
    assert not app.exception
    queue = next(x for x in app.selectbox if x.label == "Belge kuyruğu")
    queue.set_value("Yanlış alarm belgeleri").run(timeout=90)
    assert not app.exception
