from pathlib import Path
import runpy
import streamlit as st

ROOT = Path(__file__).resolve().parent
primary = ["İşlem denetimi · Bağlam ve referanslar", "Muhasebe 2026 · Kronolojik benchmark"]
auxiliary = ["BPI 2019 · Gerçek satın alma logları", "ERPsim · Geliştirilmiş System 1", "ERPsim · Yayıncı etiketli bağımsız test", "Veri setleri · Araştırma ve kapsam", "Satış · Önceki sentetik demo"]
requested = {'context': primary[0], 'ledger2026': primary[1], 'bpi2019': auxiliary[0],
             'advanced': auxiliary[1], 'erpsim': auxiliary[2], 'datasets': auxiliary[3],
             'sales': auxiliary[4]}.get(st.query_params.get('view'), primary[0])
st.sidebar.markdown('**İlk aşama: muhasebe fişlerinde anomali tespiti**')
st.sidebar.caption('Birim: muhasebe · Analiz: tamamlanmış kayıtların geriye dönük denetimi')
show_auxiliary = st.sidebar.checkbox('Yardımcı araştırma deneylerini göster', value=requested in auxiliary)
areas = primary + auxiliary if show_auxiliary else primary
default_area = areas.index(requested) if requested in areas else 0
mode = st.sidebar.selectbox("Çalışma alanı", areas, index=default_area)
if mode in auxiliary:
    st.sidebar.info('Yardımcı araştırma deneyi. İlk aşamadaki muhasebe prototipinin başarı ölçümüne dahil değildir.')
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
