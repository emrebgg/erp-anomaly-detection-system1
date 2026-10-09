import html
import json
import platform
from pathlib import Path
import joblib
import pandas as pd
from .ingest import obtain, normalize, DOI
from .analysis import extract, RULES, packet_for
from .benchmark import benchmark, apply_models, shap_for


def run(root: Path, refresh=False):
    data, out = root / "data" / "bpi2019", root / "outputs" / "bpi2019"
    out.mkdir(parents=True, exist_ok=True)
    xes, metadata = obtain(data)
    norm = data / "normalized"
    if refresh or not (norm / "manifest.json").exists():
        normalize(xes, norm, metadata)
    cases = pd.read_parquet(norm / "cases.parquet")
    events = pd.read_parquet(norm / "events.parquet")
    print("Tam gerçek log üzerinde süreç kontrolleri hesaplanıyor...", flush=True)
    frame, ordered = extract(cases, events)
    bundle, experiment = benchmark(frame, ordered, out)
    print("Gerçek loglar üzerinde modeller sıralama yapıyor...", flush=True)
    audit = apply_models(bundle, frame)
    audit.to_parquet(out / "audit.parquet", index=False, compression="zstd")
    listing = audit[["case_id", "purchase_document", "vendor", "spend_area", "item_category",
                     "control_codes", "control_count", "duration_days", "if_percentile", "isolation_forest_score",
                     "xgboost_score", "lightgbm_score", "review_flag", "priority"]].sort_values("priority", ascending=False)
    listing.to_csv(out / "real_log_findings.csv", index=False)
    manifest = json.loads((norm / "manifest.json").read_text(encoding="utf-8"))
    summary = {"schema_version": "2.0", "manifest": manifest,
        "original_cases": len(audit), "original_events": len(events),
        "control_flagged_cases": int(audit.control_flag.sum()),
        "statistical_flagged_cases": int(audit.isolation_forest_flag.sum()),
        "review_candidates": int(audit.review_flag.sum()),
        "control_counts": {code: int(audit[code].sum()) for code in RULES},
        "categories": {str(k): int(v) for k, v in audit.item_category.value_counts().items()},
        "coverage": {"control_eligible": int(audit.control_eligible.sum()),
                     "supervised_model_scope": int(audit.supervised_scope.sum()),
                     "excluded_rework": int((~audit.control_eligible).sum()),
                     "complex_traces": int(audit.complex_trace.sum()),
                     "without_clearing_event": int(audit.clear_count.eq(0).sum()),
                     "ties_in_core_times": int(audit.time_tie_core.sum()),
                     "cases_with_out_of_context_event_year": int(audit.out_of_context_event_count.gt(0).sum())},
        "real_precision": None, "real_recall": None, "rule_catalog": RULES,
        "shap_model": "xgboost trained on controlled mutations; contributions explain that model's score",
        "system2_status": "evidence_export_only", "runtime": {"python": platform.python_version()},
        "unsupported": ["Actual invoice monetary three-way matching", "Duplicate invoice confirmation",
                        "Approval limit splitting", "VUK/KDV/MASAK violation classification", "LLM/RAG explanation"],
        "amount_semantics": "Cumulative net worth is anonymized and repeated across event types. Do not sum event snapshots or treat them as actual invoice amounts.",
        "observed_deviation_semantics": "Flags concern recorded process ordering/absence; missing or external records can explain a flag. No fraud/legal verdict.",
        "first_event_control_semantics": "Ordering controls compare first core events; repeated/reversed posting needs document-level matching outside this prototype."}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    chosen = audit[audit.review_flag].sort_values("priority", ascending=False).head(100)
    packets = []
    for _, row in chosen.iterrows():
        shap, base = shap_for(bundle, pd.DataFrame([row]))
        packet = packet_for(row, ordered, {name: {"score": float(row[f"{name}_score"]),
                            "threshold": float(bundle["thresholds"][name]),
                            "in_training_scope": True if name == "isolation_forest" else bool(row.supervised_scope)} for name in bundle["models"]}, shap)
        packet["shap_base_log_odds"] = base
        packets.append(packet)
    (out / "system2_sample.json").write_text(json.dumps(packets, ensure_ascii=False, indent=2), encoding="utf-8")
    export_reports(out)
    print(json.dumps({k: summary[k] for k in ["control_flagged_cases", "statistical_flagged_cases", "review_candidates", "control_counts", "coverage"]}, indent=2), flush=True)
    return summary, experiment


def export_reports(out: Path):
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    experiment = json.loads((out / "benchmark.json").read_text(encoding="utf-8"))
    counts = pd.DataFrame([{ "Kontrol": spec["title"], "Kalem": summary["control_counts"][code]} for code, spec in RULES.items()])
    metrics = pd.DataFrame(experiment["metrics"]).T[["precision", "recall", "f1", "average_precision", "tp", "fp", "fn"]].round(4)
    splits = pd.DataFrame({k: v for k, v in experiment["splits"].items() if k != "purged"}).T
    laya_html, laya_md = "<p>BPI 2019 Laya deneyi çalıştırılmadı.</p>", "BPI 2019 Laya deneyi çalıştırılmadı."
    if (out / "laya_benchmark.json").exists():
        lr = json.loads((out / "laya_benchmark.json").read_text(encoding="utf-8"))
        comparison = pd.DataFrame({**lr["same_subset_baselines"], "laya_multilingual": lr["metrics"]}).T[["precision", "recall", "f1", "fp"]].round(4)
        laya_html = f"<p>Aynı {lr['test_cases']} kontrollü test izinde, Türkçe istemle karşılaştırma.</p>" + comparison.to_html(border=0)
        laya_md = f"Aynı {lr['test_cases']} kontrollü test izinde karşılaştırma:\n\n{comparison.to_string()}"
    manifest = summary["manifest"]
    text = f'''# BPI Challenge 2019 — System 1 prototip raporu

## Amaç ve gerçek veri

Gerçek, anonim satın alma loglarında süreç sapmalarını ve istatistiksel inceleme adaylarını belirlemek; bulguları olay kayıtları ve model açıklamalarıyla sunmak.

Kaynak: van Dongen, B.F. (2019), BPI Challenge 2019, 4TU.ResearchData. {DOI}
Lisans: CC BY 4.0. Yayıncı MD5 doğrulandı: `{manifest['md5']}`.
SHA256: `{manifest['sha256']}`.

251.734 kalem, 76.349 satın alma belgesi, 1.595.923 olay ve 42 aktivite tam olarak işlendi. Kaynak dosya 728.558.522 bayt. Yerel event_id, özgün iz kimliği ve olay sıra numarasından oluşturulur; fatura numarası değildir.

## Gerçek log bulguları

- Süreç kontrolüyle işaretlenen kalem: {summary['control_flagged_cases']:,}
- Isolation Forest ile istatistiksel aday: {summary['statistical_flagged_cases']:,}
- Birleşik inceleme kuyruğu: {summary['review_candidates']:,}

{counts.to_string(index=False)}

Bir kalem birden fazla kontrolle işaretlenebilir; satır sayıları toplanıp benzersiz alarm sayısı olarak kullanılmamalı. Bunlar doğrulanmış hile/ihlal sayıları değildir. Gerçek log için uzman anomali etiketleri olmadığından precision ve recall hesaplanmadı.

## Kontrol kapsamı

Kategoriler ayrı ele alınır. Invoice-before-GR akışındaki erken fatura normal kabul edilir; 2-way akışında mal kabul aranmaz; konsinyede PO düzeyinde fatura beklenmez. İptal, geri alma, miktar/fiyat değişimi içeren kalemler otomatik sıra kararından çıkarılır; istatistiksel sıralamada kalır. Aynı zaman damgaları kesin erken/geç kararına dönüştürülmez. Sıra kontrolleri ilk çekirdek olayları karşılaştırır.

Kontrol uygulanabilir kalem: {summary['coverage']['control_eligible']:,}. Geri alma/değişiklik veya eksik başlangıç nedeniyle otomatik sıra kararından çıkarılan: {summary['coverage']['excluded_rework']:,}. Kapatma olayı bulunmayan: {summary['coverage']['without_clearing_event']:,}.

`Cumulative net worth` anonimleştirilmiş bir olay özelliğidir. Aynı kalemin farklı olaylarındaki değerler toplanmaz. Çoklu faturaları, kısmi mal kabulleri veya gerçek parasal maruziyeti bu alanla doğruladığımız iddia edilmez. Gözlenen aykırı tarihler saklanır; model deneyinin ayrık pencereleri dışında kalan belgeler ayrılır.

## Modeller ve değerlendirme

Isolation Forest değiştirilmemiş gerçek eğitim izlerinde etiketsiz eğitilir. Model eşik değeri, değiştirilmemiş doğrulama izlerindeki skorların %98 yüzdeliğidir; bu bir inceleme bütçesidir, doğruluk garantisi değildir.

Kontrollü test tablosundaki `isolation_forest` satırı için eşik, diğer modeller gibi etiketli kontrollü doğrulama izlerinde seçilir. `isolation_forest_budget` satırı ise gerçek inceleme kuyruğundaki %98 bütçe eşiğini kullanır. İki eşik farklı amaçlara sahiptir; deney etiketiyle seçilen eşik gerçek log performansı kalibrasyonu değildir.

XGBoost ve LightGBM gerçek, referans kontrolleriyle tutarlı izlerden üretilen kontrollü olay değişikliklerinde eğitilir. Kontrol sonucu booleanları özellik olarak verilmez. Özellikler olay sayıları, zaman farkları, süre, anonim net değer, kaynak sayısı, yeniden işleme ve eğitim izlerinden öğrenilen varyant/akran bağlamıdır. SHAP katkıları XGBoost kararını açıklar; hukuki gerekçe veya nedensellik değildir.

### Ayrım ve sızıntı kontrolü

{splits.to_string()}

Zaman sınırını aşan/uygun pencere dışında kalan {experiment['splits']['purged']['cases']:,} kalem model deneyinden çıkarıldı. Aynı satın alma belgesinin kalemleri ve değiştirilmiş kopyaları farklı bölümlere geçmez. Bağlam istatistikleri ve ön işleme yalnız eğitim döneminde öğrenilir; denetimli model eşikleri doğrulama döneminde seçilir. Bütün log ise gerçek bulgu taramasında korunur. Değerlendirme geriye dönük tam izlere aittir; çevrim içi erken uyarı başarısı iddia edilmez.

### Kontrollü test sonuçları

{metrics.to_string()}

{json.dumps(experiment['experiment_counts'], ensure_ascii=False, indent=2)}

Etiketler mal kabul olayının silinmesi, kapatma sırasının değiştirilmesi, GR tabanlı akışta fatura olayının öne alınması gibi **kontrollü değişiklikleri** tanımlar. Testte eğitimde kullanılmayan fatura girişi silme senaryosu da vardır. Referans izler uzman tarafından normal olarak doğrulanmamıştır. Sonuçlar gerçek hile veya mevzuat tespit doğruluğu değildir. Kontrollerin kusursuz sonucu, senaryoların kontrol tanımlarına dayanması nedeniyle yöntemsel bir doğrulamadır; yeni anomali keşfinin kanıtı değildir.

### Laya

{laya_md}

Laya skorları gerçek şirket verisinde kalibre edilmedi; ana karar yoluna otomatik katılmaz.

## System 2 ve mevzuat

Tek işlem için olay zamanları/kimlikleri, kontrol kanıtı, model skorları ve SHAP katkıları JSON olarak dışa aktarılır. System 2 RAG/LLM katmanı henüz uygulanmadı. BPI verisi Hollanda kaynaklıdır ve vergi oranı, gerçek fatura kimliği, müşteri kimlik tespiti gibi Türk mevzuatı kontrollerini destekleyen alanları içermez. VUK/KDV/MASAK ihlal etiketleri bu veriye otomatik atanmaz. Sonraki aşamada mevzuat uygulanabilirliği ve gerekli ERP alanları ayrı doğrulanmalıdır.

## Yeniden üretim

`.venv\\Scripts\\python.exe bpi2019.py --laya` ile tüm analiz ve isteğe bağlı Laya deneyi yeniden üretilir. Veri önbelleği kullanılır. Arayüz `app.py` üzerinden açılır. `summary.json`, `benchmark.json`, `audit.parquet`, `real_log_findings.csv` ve deney etiketi dosyaları incelemeye açıktır. Tam sürüm listesi `outputs/environment.txt` içindedir.
'''
    (out / "PROTOTIP_RAPORU.md").write_text(text, encoding="utf-8")
    html_report = f'''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BPI 2019 · Denetim laboratuvarı</title><style>
    body{{margin:0;color:#16324b;background:#f2f6fa;font:16px/1.6 'Segoe UI',sans-serif}}main{{max-width:1200px;margin:auto;padding:32px}}h1,h2{{font-family:Georgia,serif;font-weight:500}}h1{{font-size:40px}}table{{border-collapse:collapse;width:100%;background:white}}td,th{{padding:10px;text-align:right;border-bottom:1px solid #cbd8e5}}th:first-child{{text-align:left}}.notice{{border-left:5px solid #b5471a;background:#fff3dd;padding:16px}}.scroll{{overflow:auto}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:white;padding:24px}}a{{color:#165f82}}</style><main><h1>Satın alma denetim laboratuvarı</h1><p>BPI Challenge 2019 · 251.734 kalem · 1.595.923 olay · Tam gerçek log</p><p class="notice">Gerçek bulgu sayıları, doğrulanmış hile sayıları değildir. Model başarı tablosu gerçek izlere uygulanan kontrollü değişiklikleri ölçer.</p><h2>Gerçek log inceleme kuyruğu</h2><p>{summary['control_flagged_cases']:,} süreç sapması adayı · {summary['statistical_flagged_cases']:,} istatistiksel aday · {summary['review_candidates']:,} birleşik aday.</p><div class="scroll">{counts.to_html(index=False,border=0)}</div><h2>Kontrollü test</h2><div class="scroll">{metrics.to_html(border=0)}</div><h2>Laya · aynı alt küme</h2><div class="scroll">{laya_html}</div><h2>Yöntem, veri kökeni ve sınırlar</h2><pre>{html.escape(text)}</pre></main></html>'''
    (out / "report.html").write_text(html_report, encoding="utf-8")
