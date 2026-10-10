from pathlib import Path
import runpy
import streamlit as st

ROOT = Path(__file__).resolve().parent
areas = ["BPI 2019 · Gerçek satın alma logları", "Muhasebe 2026 · Kronolojik benchmark", "ERPsim · Geliştirilmiş System 1", "ERPsim · Yayıncı etiketli bağımsız test", "Veri setleri · Araştırma ve kapsam", "Satış · Önceki sentetik demo", "İşlem denetimi · Bağlam ve referanslar"]
default_area = {'ledger2026': 1, 'advanced': 2, 'context': 6}.get(st.query_params.get('view'), 0)
mode = st.sidebar.selectbox("Çalışma alanı", areas, index=default_area)
if mode.startswith('İşlem denetimi'):
    from ledger_benchmark.ui import render
    render(ROOT)
elif mode.startswith("Satış"):
    runpy.run_path(str(ROOT / "sales_app.py"), run_name="__main__")
elif mode.startswith('Muhasebe 2026'):
    st.set_page_config(page_title='System 1 · Muhasebe 2026', page_icon='🔎', layout='wide')
    from erp_benchmark.ledger_ui import render
    render(ROOT)
elif mode == 'ERPsim · Geliştirilmiş System 1':
    st.set_page_config(page_title='System 1 · Geliştirilmiş ERP', page_icon='🔎', layout='wide')
    from erp_benchmark.advanced_ui import render
    render(ROOT)
elif mode.startswith("ERPsim"):
    st.set_page_config(page_title="System 1 · ERPsim", page_icon="🔎", layout="wide")
    from erp_benchmark.ui import render
    render(ROOT)
elif mode.startswith("Veri setleri"):
    st.set_page_config(page_title="System 1 · Veri kaynakları", page_icon="🔎", layout="wide")
    st.title("System 1 veri kaynakları")
    st.markdown((ROOT / "DATASET_RESEARCH.md").read_text(encoding="utf-8"))
else:
    st.set_page_config(page_title="BPI 2019 · Denetim laboratuvarı", page_icon="🔎", layout="wide")
    from procurement.ui import render
    render(ROOT)
