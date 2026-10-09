from pathlib import Path
from streamlit.testing.v1 import AppTest
import pytest


def test_demo_and_upload_screen_render_without_exceptions():
    root = Path(__file__).resolve().parents[1]
    if not (root / "outputs" / "metrics.json").exists():
        pytest.skip("UI testi için önce demo.py çalıştırılmalı")
    app = AppTest.from_file(str(root / "sales_app.py")).run(timeout=60)
    assert not app.exception
    assert app.metric[0].value == "900"
    app.sidebar.radio[0].set_value("CSV yükle").run()
    assert not app.exception
