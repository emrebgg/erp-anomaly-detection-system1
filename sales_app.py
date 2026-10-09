import json
import tempfile
from pathlib import Path
import joblib
import pandas as pd
import streamlit as st
from sales_audit.detector import prepare, export_findings

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
st.set_page_config(page_title="Satış denetimi · System 1", page_icon="🔎", layout="wide")
st.markdown("""<style>.stApp{background:#f4f7fb;color:#18324b}h1,h2,h3{font-family:Georgia,serif!important}h1{letter-spacing:-.02em}div[data-testid='stMetric']{border-left:4px solid #b5471a;padding-left:16px}button:focus-visible{outline:3px solid #b5471a!important}</style>""", unsafe_allow_html=True)
st.caption("SATIŞ İŞLEM LOGLARI / SYSTEM 1")
st.title("Alarmın arkasındaki kayıt.")
st.write("Şüpheli satışları bulun; işlem kaydını, olay akışını ve kontrol kanıtlarını birlikte inceleyin.")
if not (OUT / "metrics.json").exists():
    st.info("Önce demo verisini ve modelleri oluşturun: .venv\\Scripts\\python.exe demo.py")
    st.stop()

report = json.loads((OUT / "metrics.json").read_text(encoding="utf-8"))
source = st.sidebar.radio("İncelenecek veri", ["Sentetik satış demosu", "CSV yükle"])
st.sidebar.caption("Kapsam: TRY ile tek satırlı satış belgeleri; olay logları ve fatura bilgileri birlikte gerekir.")
if source == "Sentetik satış demosu":
    st.warning("Sentetik demo: ölçülen başarı gerçek şirket performansı değildir. Alarmlar hukuki ihlal kararı değildir.")
    predictions = pd.read_csv(OUT / "predictions.csv")
    packets = json.loads((OUT / "system2_input.json").read_text(encoding="utf-8"))
    json_download = (OUT / "system2_input.json").read_bytes()
else:
    st.info("İki dosyayı yükleyin. Etiket gerekmez; etiket olmadan doğruluk ölçümü gösterilmez. Şema ve örnekler README'de bulunur.")
    left, right = st.columns(2)
    tx_file = left.file_uploader("İşlem kayıtları (transactions.csv)", type="csv")
    event_file = right.file_uploader("Olay logları (events.csv)", type="csv")
    if tx_file is None or event_file is None:
        st.stop()
    try:
        tx_file.seek(0)
        event_file.seek(0)
        tx = pd.read_csv(tx_file, dtype={"case_id": str, "invoice_number": str})
        events = pd.read_csv(event_file, dtype={"case_id": str, "event_id": str})
        t, e, x, rules = prepare(tx, events)
        bundle = joblib.load(OUT / "models.joblib")
        scores = {name: -model.score_samples(x) if name == "isolation_forest" else model.predict_proba(x)[:, 1]
                  for name, model in bundle["models"].items()}
        with tempfile.TemporaryDirectory() as folder:
            predictions, packets = export_findings(t, e, scores, bundle["thresholds"], rules, Path(folder))
            json_download = (Path(folder) / "system2_input.json").read_bytes()
    except (ValueError, KeyError, pd.errors.ParserError) as exc:
        st.error(f"Dosya işlenemedi: {exc}")
        st.stop()
    st.warning("Modeller sentetik veride eğitildi. Yüklenen verideki alarmlar inceleme adayıdır; gerçek veri başarısı henüz ölçülmedi.")

a, b, c = st.columns(3)
a.metric("İşlem", len(predictions))
b.metric("İnceleme gerektiren", int(predictions.hybrid_flag.sum()))
c.metric("Kural kontrolü alarmı", int(predictions.rules_flag.sum()))
tabs = st.tabs(["İşlemleri incele", "Modelleri karşılaştır", "Kontrol kapsamı"])
with tabs[0]:
    only_flagged = st.checkbox("Yalnız inceleme gerektiren işlemler", value=True)
    shown = predictions[predictions.hybrid_flag] if only_flagged else predictions
    st.dataframe(shown, hide_index=True, width="stretch")
    by_id = {p["case_id"]: p for p in packets}
    if by_id:
        case = st.selectbox("Kanıtlarını aç", list(by_id))
        packet = by_id[case]
        st.subheader(case)
        for item in packet["evidence"]:
            st.write(f"**{item['code']}** · {item['category']}")
            st.json({"gözlenen": item["observed"], "beklenen": item["expected"]}, expanded=False)
            reference = item["legal_reference_candidate"]
            if reference:
                st.markdown(f"[Mevzuat kaynağı]({reference['source_url']}) · madde adayları: {reference['articles']}. Uygulanabilirlik değerlendirilmedi.")
        if not packet["evidence"]:
            st.info("Model işlem için alarm üretti. Ayrıntılı model açıklaması henüz eklenmedi; SHAP sonraki geliştirmedir.")
        event_view = pd.DataFrame(packet["events"])
        event_view["timestamp"] = pd.to_datetime(event_view.timestamp, utc=True).dt.tz_convert("Europe/Istanbul")
        st.caption("Olay zamanları Türkiye saatiyle gösterilir.")
        st.dataframe(event_view, hide_index=True, width="stretch")
        with st.expander("İşlem kaydı ve model skorları"):
            st.json({"transaction": packet["transaction"], "scores": packet["scores"]})
    else:
        st.info("Seçilen kontroller ve eşiklerle alarm bulunmadı.")
    st.download_button("Tahminleri CSV indir", predictions.to_csv(index=False).encode("utf-8-sig"), "predictions.csv", "text/csv")
    st.download_button("System 2 giriş paketini indir", json_download, "system2_input.json", "application/json")
with tabs[1]:
    if source != "Sentetik satış demosu":
        st.info("Yüklenen verinin doğrulanmış etiketleri bulunmadığından model başarısı hesaplanmadı.")
    else:
        st.write("900 test işlemi. Eşikler ayrı doğrulama verisinde seçildi; test verisi eşik seçmekte kullanılmadı.")
        st.dataframe(pd.DataFrame(report["metrics"]).T, width="stretch")
        st.caption("average_precision = Average Precision (AP). Hibrit, kural veya XGBoost alarmıdır.")
        st.write("Anomali türüne göre hibrit sonuçları")
        st.dataframe(pd.DataFrame(report["scenario_breakdown"]).T, width="stretch")
        laya_path = OUT / "laya_metrics.json"
        if laya_path.exists():
            lr = json.loads(laya_path.read_text(encoding="utf-8"))
            st.subheader("Laya · aynı alt kümede karşılaştırma")
            st.write(f"{lr['test_cases']} test işlemi; model: {lr['model']}. Türkçe istem, yerel çalıştırma.")
            st.dataframe(pd.DataFrame({**lr["same_subset_baselines"], "laya_multilingual": lr["metrics"]}).T, width="stretch")
            st.caption("Laya skorları gerçek şirket verisinde kalibre edilmedi. Tablodaki modeller aynı test kayıtlarında ölçüldü.")
        else:
            st.info("Laya henüz çalıştırılmadı. Kurulum ve deney komutu README'de.")
with tabs[2]:
    st.write("**Çalışan kontroller:** fatura toplamı, kayıttaki oranla KDV hesabı, mükerrer fatura kimliği, demo indirim onayı ve sevkiyat kaydı kontrolü. Modeller ayrıca fiyat bağlamını kullanır.")
    st.write("**Mevzuat:** VUK ve KDV kaynaklarına aday bağlantılar var. Ürün/tarih bazlı KDV oranı doğrulaması, fatura süre hesabı, MASAK yükümlülükleri ve otomatik hukuki uygunluk kararı uygulanmadı.")
    st.write("**System 2:** işlem, olaylar, kontrol kanıtları ve model skorları JSON olarak hazırlanıyor. SHAP, mevzuat arama ve LLM raporu sonraki aşamadır.")
    for limitation in report["limitations"]:
        st.caption(limitation)
