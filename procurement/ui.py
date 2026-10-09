import html
import json
from pathlib import Path
import joblib
import pandas as pd
import streamlit as st
from .analysis import RULES, packet_for
from .benchmark import shap_for
from .reviews import load_reviews, save_review


@st.cache_data(show_spinner=False)
def load_audit(path, modified):
    return pd.read_parquet(path)


@st.cache_resource(show_spinner=False)
def load_bundle(path, modified):
    return joblib.load(path)


def render(root: Path):
    out, norm = root / "outputs" / "bpi2019", root / "data" / "bpi2019" / "normalized"
    st.markdown("""<style>.stApp{background:#f2f6fa;color:#16324b}h1,h2,h3{font-family:Georgia,serif!important}h1{letter-spacing:-.02em}.provenance{border-left:5px solid #167e83;background:#e8f4f3;padding:12px 16px;font-size:14px}.trace-rail{display:flex;gap:8px;overflow-x:auto;padding:12px 0}.trace-event{min-width:170px;border:1px solid #c9d8e5;border-top:4px solid #53708c;background:#fff;padding:12px;border-radius:6px;font-size:13px}.trace-event small{display:block;font-variant-numeric:tabular-nums;color:#526b83}.trace-event.goods{border-top-color:#167e83}.trace-event.invoice{border-top-color:#c37519}.trace-event.clear{border-top-color:#b44338}.trace-event strong{display:block}button:focus-visible{outline:3px solid #167e83!important}</style>""", unsafe_allow_html=True)
    st.caption("GERÇEK ERP OLAY LOGLARI / PURCHASE-TO-PAY / SYSTEM 1")
    st.title("Satın alma denetim laboratuvarı")
    st.write("Sipariş, mal kabul, fatura ve kapatma kayıtlarını birlikte inceleyin. Her bulgu için olay akışını ve kontrol kanıtını açın.")
    if not (out / "summary.json").exists():
        st.info("BPI 2019 analizi hazırlanıyor. Yeniden oluşturma komutu: .venv\\Scripts\\python.exe bpi2019.py --laya")
        st.stop()
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    experiment = json.loads((out / "benchmark.json").read_text(encoding="utf-8"))
    manifest = summary["manifest"]
    st.markdown(f"<div class='provenance'>BPI Challenge 2019 · {manifest['cases']:,} satın alma kalemi · {manifest['events']:,} olay · Yayıncı MD5 doğrulandı · CC BY 4.0</div>", unsafe_allow_html=True)
    st.caption("Kaynak: van Dongen, B.F. (2019), 4TU.ResearchData. [Veri kaydı](" + manifest["doi"] + ")")
    st.info("Gerçek logda uzman anomali etiketleri yok. Bulgu sayıları inceleme adaylarıdır; doğruluk tablosu gerçek izlere uygulanan kontrollü değişikliklere aittir.")
    audit = load_audit(str(out / "audit.parquet"), (out / "audit.parquet").stat().st_mtime)
    bundle = load_bundle(str(out / "models.joblib"), (out / "models.joblib").stat().st_mtime)
    a, b, c = st.columns(3)
    a.metric("Süreç kontrolü adayı", f"{summary['control_flagged_cases']:,}")
    b.metric("İstatistiksel aday", f"{summary['statistical_flagged_cases']:,}")
    c.metric("İnceleme kuyruğu", f"{summary['review_candidates']:,}")
    tabs = st.tabs(["Gerçek logları incele", "Kontrollü deney", "Yöntem ve sınırlar", "İnceleme etiketleri"])
    with tabs[0]:
        left, middle, right = st.columns([2, 2, 1])
        category = left.selectbox("Süreç türü", ["Tümü"] + sorted(audit.item_category.unique()))
        view = middle.selectbox("Bulgu türü", ["Tüm inceleme adayları", "Süreç kontrolü sapmaları", "Yalnız istatistiksel adaylar", "Tüm kalemler"])
        limit = right.selectbox("Gösterilecek kalem", [100, 300, 1000])
        code = st.selectbox("Kontrol filtresi", ["Tüm kontroller"] + list(RULES), format_func=lambda key: RULES[key]["title"] if key in RULES else key)
        shown = audit
        if category != "Tümü":
            shown = shown[shown.item_category.eq(category)]
        if view == "Tüm inceleme adayları":
            shown = shown[shown.review_flag]
        elif view == "Süreç kontrolü sapmaları":
            shown = shown[shown.control_flag]
        elif view == "Yalnız istatistiksel adaylar":
            shown = shown[shown.isolation_forest_flag & ~shown.control_flag]
        if code != "Tüm kontroller":
            shown = shown[shown[code]]
        ranked = shown.sort_values("priority", ascending=False)
        st.caption(f"Filtreyle eşleşen {len(ranked):,} kalem; en yüksek öncelikli ilk {limit} gösteriliyor. Öncelik ve yüzdelik değerler hile olasılığı değildir.")
        columns = {"case_id": "Kalem", "purchase_document": "Sipariş", "item_category": "Akış", "vendor": "Satıcı",
                   "control_codes": "Kontroller", "duration_days": "İz süresi (gün)", "if_percentile": "IF yüzdelik"}
        st.dataframe(ranked.head(limit)[list(columns)].rename(columns=columns), hide_index=True, width="stretch")
        st.download_button("Filtrelenmiş bulguları CSV indir", ranked[list(columns)].to_csv(index=False).encode("utf-8-sig"), "bpi2019_findings.csv", "text/csv")
        query = st.text_input("Belirli kalemi aç", placeholder="Örnek: 2000000000_00001")
        row = None
        if query:
            selected = audit[audit.case_id.eq(query.strip())]
            if selected.empty:
                st.warning("Kalem bulunamadı. Sipariş numarası ve kalem numarasını alt çizgiyle birlikte girin.")
            else:
                row = selected.iloc[0]
        elif not ranked.empty:
            selected_id = st.selectbox("Kanıt dosyasını aç", ranked.head(limit).case_id.tolist())
            row = audit[audit.case_id.eq(selected_id)].iloc[0]
        else:
            st.info("Seçilen filtrelerle kalem bulunmadı.")
        if row is not None:
            render_case(row, out, norm, bundle)
    with tabs[1]:
        st.subheader("Gerçek izlere kontrollü değişiklik uygulanan deney")
        st.write("Bu tablonun etiketleri gerçek şirket hileleri değildir. Başlangıç izleri desteklenen kontrollerle tutarlı olan gerçek BPI kayıtlarıdır; olay silme ve sıra değiştirme senaryolarının tespitini ölçüyoruz.")
        st.dataframe(pd.DataFrame(experiment["metrics"]).T, width="stretch")
        st.caption("AP = Average Precision. Kontrollerin kusursuz skoru, kontrol tanımlarından üretilen senaryoların yakalanmasını doğrular; bilinmeyen hile keşfi başarısı değildir.")
        st.caption("isolation_forest: kontrollü doğrulama etiketleriyle seçilen deney eşiği. isolation_forest_budget: gerçek kuyrukta kullanılan %98 bütçe eşiği. IF model eğitimi iki durumda da etiketsizdir.")
        st.dataframe(pd.DataFrame(experiment["experiment_counts"]).T, width="stretch")
        st.write("Senaryo bazında test sonuçları")
        st.dataframe(pd.DataFrame(experiment["per_scenario"]), hide_index=True, width="stretch")
        st.write("Ayrık sipariş ve zaman pencereleri")
        st.dataframe(pd.DataFrame({k: v for k, v in experiment["splits"].items() if k != "purged"}).T, width="stretch")
        st.caption(f"Sınırları aşan veya seçili pencereler dışında kalan {experiment['splits']['purged']['cases']:,} kalem model deneyinden çıkarıldı; tam gerçek log analizinde tutuldu.")
        lr_path = out / "laya_benchmark.json"
        if lr_path.exists():
            lr = json.loads(lr_path.read_text(encoding="utf-8"))
            st.subheader(f"Laya · aynı {lr['test_cases']} kontrollü test izi")
            st.dataframe(pd.DataFrame({**lr["same_subset_baselines"], "laya_multilingual": lr["metrics"]}).T, width="stretch")
            st.caption("Yerel çok dilli Laya, Türkçe istem. Skorlar gerçek şirket verisinde kalibre edilmedi. Laya ana inceleme kuyruğuna katılmıyor.")
        st.download_button("Deney raporunu JSON indir", (out / "benchmark.json").read_bytes(), "bpi2019_benchmark.json", "application/json")
    with tabs[2]:
        st.subheader("Hangi akışta hangi kontrol uygulanır?")
        st.dataframe(pd.DataFrame([{ "Kontrol": v["title"], "Kapsam": v["scope"]} for v in RULES.values()]), hide_index=True, width="stretch")
        st.write("Invoice-before-GR akışında erken fatura girişi normaldir. 2-way akışında mal kabul zorunlu değildir. Konsinye akışında PO seviyesinde fatura beklenmez.")
        st.write("**Tutar kontrolünün sınırı:** kümülatif net değerler olay türleri arasında toplanmaz. Belge düzeyinde fatura tutarı ve eşleştirme kimlikleri olmadan parasal üçlü eşleştirme veya mükerrer fatura doğrulaması yapılmaz.")
        st.write("**Mevzuat:** bu Hollanda kaynaklı loga VUK, KDV veya MASAK ihlali etiketi atanmaz. Türk mevzuatını değerlendirmek için uygulanabilirlik ve gerekli alanlar ayrıca hazırlanmalıdır.")
        st.write("**Model açıklaması:** SHAP, kontrollü deneyde eğitilen XGBoost'un kararına hangi özelliklerin katkı verdiğini gösterir. System 2 için kanıt paketi hazırdır; RAG/LLM gerekçelendirmesi henüz eklenmedi.")
        st.json(summary["coverage"], expanded=True)
        st.caption("Ham log 1948–2020 tarih değerleri içeriyor. Bu değerler silinmedi; bağlam dışı tarihler veri kalitesi incelemesidir. Resource sayısı NONE gibi eksik kaynak değerlerini de içerir.")
        st.download_button("Veri kökeni ve yöntem raporunu indir", (out / "PROTOTIP_RAPORU.md").read_bytes(), "BPI2019_PROTOTIP_RAPORU.md", "text/markdown")
    with tabs[3]:
        reviews = load_reviews(out / "reviews.sqlite3")
        if len(reviews):
            reviews["updated_at"] = pd.to_datetime(reviews.updated_at, utc=True).dt.tz_convert("Europe/Istanbul")
        st.write("Kaydedilen insan incelemeleri. Etiketler otomatik model eğitimine eklenmez.")
        st.dataframe(reviews, hide_index=True, width="stretch")
        st.caption("Yalnız öncelikli alarmları etiketlemek tüm veri için recall ölçmeye yetmez. Gerçek performans değerlendirmesi için ayrıca rastgele örnekleme ve bağımsız uzman incelemesi gerekir.")
        st.download_button("İnceleme etiketlerini CSV indir", reviews.to_csv(index=False).encode("utf-8-sig"), "review_labels.csv", "text/csv")


def render_case(row, out, norm, bundle):
    events = pd.read_parquet(norm / "events.parquet", filters=[("case_id", "=", row.case_id)])
    contributions, base = shap_for(bundle, pd.DataFrame([row]))
    scores = {name: {"score": float(row[f"{name}_score"]), "threshold": float(bundle["thresholds"][name]),
                     "flag": bool(row[f"{name}_flag"]),
                     "in_training_scope": True if name == "isolation_forest" else bool(row.get("supervised_scope", False))} for name in bundle["models"]}
    packet = packet_for(row, events, scores, contributions)
    packet["shap_base_log_odds"] = base
    st.subheader(f"{row.case_id} · {row.item_category}")
    st.write(f"**Satıcı:** {row.vendor} · **Harcama alanı:** {row.spend_area} · **Geri işleme/değişiklik olayı:** {int(row.rework_count)}")
    if not row.control_eligible:
        st.warning("Bu iz değişiklik/geri alma veya eksik başlangıç içeriyor. Otomatik süreç sırası kararı uygulanmadı; kayıtlar ayrıca incelenmeli.")
    elif not packet["evidence"]:
        st.write("Desteklenen süreç kontrollerinde sapma bulunmadı. İstatistiksel aday, normal fakat nadir bir işlem olabilir.")
    for evidence in packet["evidence"]:
        st.error(evidence["title"]) if evidence["severity"] == "high" else st.warning(evidence["title"])
        st.write(evidence["meaning"])
        local_times = {key: None if value is None else pd.Timestamp(value).tz_convert("Europe/Istanbul").isoformat() for key, value in evidence["observed"].items()}
        st.json({"gözlenen_zamanlar_Türkiye": local_times, "bağlam": evidence["context"]}, expanded=False)
    st.caption("Sıra kontrolleri ilk çekirdek olayları karşılaştırır. Aynı zamanlı olaylar için kesin önce/sonra kararı verilmez.")
    ordered = events.sort_values(["timestamp", "source_order"]).copy()
    ordered["yerel_zaman"] = ordered.timestamp.dt.tz_convert("Europe/Istanbul")
    core = ordered[ordered.activity.isin(["Create Purchase Order Item", "Record Goods Receipt", "Record Invoice Receipt", "Clear Invoice"])]
    # Keep the first event of every core activity visible, even in long traces.
    trace_excerpt = core
    if len(core) > 30:
        anchors = core.groupby("activity", sort=False).head(1)
        trace_excerpt = pd.concat([core.head(26), anchors]).drop_duplicates("event_id").sort_values(["timestamp", "source_order"])
    boxes = []
    for event in trace_excerpt.itertuples():
        color = "goods" if event.activity == "Record Goods Receipt" else "invoice" if event.activity == "Record Invoice Receipt" else "clear" if event.activity == "Clear Invoice" else ""
        boxes.append(f"<div class='trace-event {color}'><strong>{html.escape(event.activity)}</strong><small>{event.yerel_zaman.strftime('%d.%m.%Y %H:%M:%S')}</small><small>{html.escape(event.resource)}</small></div>")
    st.markdown("<div class='trace-rail'>" + "".join(boxes) + "</div>", unsafe_allow_html=True)
    if len(core) > 30:
        st.caption(f"Şeritte {len(core)} çekirdek olayın özeti: ilk olaylar ve her aktivitenin ilk kaydı. Zaman boşlukları özetlemeden kaynaklanabilir; tam kayıt aşağıda.")
    with st.expander("Tüm olaylar ve anonim net değer", expanded=False):
        st.caption("Türkiye saati. Net değer anonimleştirilmiş kümülatif özelliktir; olayları toplayarak gerçek fatura tutarı hesaplanmaz.")
        st.dataframe(ordered[["event_id", "activity", "yerel_zaman", "resource", "cumulative_net", "source_order"]], hide_index=True, width="stretch")
    with st.expander("Model skorları ve SHAP açıklaması"):
        if not row.get("supervised_scope", False):
            st.warning("Bu iz denetimli deneyin tekil 3-way kayıt kapsamı dışında. XGBoost/LightGBM skorları bu iz türünde doğrulanmadı; SHAP yalnız matematiksel model katkısını gösterir.")
        st.json(scores)
        st.write("XGBoost skoruna en büyük katkılar")
        st.dataframe(pd.DataFrame(contributions), hide_index=True, width="stretch")
        st.caption("Katkılar log-odds ölçeğindedir. XGBoost kontrollü olay değişikliklerinde eğitildi; bu açıklama hukuki gerekçe değildir.")
    existing = load_reviews(out / "reviews.sqlite3")
    existing = existing[existing.case_id.eq(row.case_id)]
    current = existing.iloc[0].to_dict() if len(existing) else {"verdict": "uncertain", "note": "", "reviewer": ""}
    with st.form(f"review_form_{row.case_id}"):
        st.write("İnsan incelemesi")
        decision = st.selectbox("İnceleme sonucu", ["uncertain", "anomaly", "normal"], index=["uncertain", "anomaly", "normal"].index(current["verdict"]), format_func=lambda x: {"uncertain": "Belirsiz / belge gerekli", "anomaly": "İncelemeyle anomali", "normal": "Normal / açıklanabilir"}[x])
        note = st.text_area("Dayanak veya açıklama", value=current["note"])
        reviewer = st.text_input("İnceleyen", value=current["reviewer"])
        if st.form_submit_button("İnceleme sonucunu kaydet"):
            save_review(out / "reviews.sqlite3", row.case_id, decision, note, reviewer)
            st.success("İnceleme sonucu bu kalem için kaydedildi.")
    st.download_button("Bu kalemin System 2 kanıt paketini indir", json.dumps(packet, ensure_ascii=False, indent=2).encode("utf-8"), f"{row.case_id}_evidence.json", "application/json")
