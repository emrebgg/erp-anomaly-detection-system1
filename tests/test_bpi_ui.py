from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest


def test_bpi_screen_filters_search_and_legacy_mode():
    root = Path(__file__).resolve().parents[1]
    if not (root / "outputs/bpi2019/summary.json").exists():
        pytest.skip("BPI 2019 analizi hazır değil")
    app = AppTest.from_file(str(root / "app.py")).run(timeout=60)
    assert not app.exception
    app.sidebar.checkbox[0].set_value(True).run(timeout=60)
    app.sidebar.selectbox[0].set_value("BPI 2019 · Gerçek satın alma logları").run(timeout=60)
    assert not app.exception
    assert app.metric[0].value == "79"
    query = next(x for x in app.text_input if x.label == "Belirli kalemi aç")
    query.set_value("2000000000_00001").run()
    assert not app.exception
    assert any("2000000000_00001" in x.value for x in app.subheader)
    query = next(x for x in app.text_input if x.label == "Belirli kalemi aç")
    query.set_value("missing").run()
    assert not app.exception
    assert any("bulunamadı" in x.value for x in app.warning)
    app.sidebar.selectbox[0].set_value("Satış · Önceki sentetik demo").run()
    assert not app.exception
    assert app.metric[0].value == "900"
