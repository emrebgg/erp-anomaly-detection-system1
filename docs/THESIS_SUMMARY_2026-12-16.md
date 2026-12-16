# Tez Özeti ve Güncel Sistem Durumu

Tarih: 16 Aralık 2026 · Dal: `main` · Uygulama: **Cerno 1.20.6** (`http://127.0.0.1:8780/`)

## 1. Sistem Mimarisi

Sistem iki katmanlı, kanıta bağlı bir karar destek mimarisi olarak çalışır:

1. **System 1 — Anomali Tespiti (Kural + ML + Süreç Madenciliği)**
   - **Canlı 100k B2B Fatura ML (`CatBoost`, 1.000 ağaç, 74 girdi)**: Yalnızca geçmiş işlemlere bakan özelliklerle canlı puanlama (`29.1 sn`; Precision `%90,26`, Recall `%93,33`, F1 `%91,77`, Doğruluk `%99,75`, `TP: 1.400`, `FP: 151`, `FN: 100`, `TN: 98.349`).
   - **Çoklu Veri Kütüphanesi (19 paket / 13 aile)**: `LightGBM`, `XGBoost`, `HistGradientBoosting`, `ExtraTrees` ve `HybridGBDTEnsemble` adayları, sızıntısız grup/kronolojik ayrımla doğrulamada seçilir.
   - **Türk Kamu Satın Alma Kuralları & Süreç Madenciliği**: Sipariş, ihale, sözleşme, fatura, kabul, banka mutabakatı ve yıllık alım sınırı kontrolleri.
2. **System 2 — RAG + Yerel LLM Gerekçelendirme (`gemma4:12b-it-q4_K_M`)**
   - İşlem tarihi (`≤ 03.11.2026` doğrulanmış aralık) ve kurum kapsamı kapısından geçen resmî mevzuat parçaları getirilir (`25` doğrulanmış belge).
   - Şema sözleşmesi, zorunlu `evidence_ids` / `source_ids` bağlama, kesin hukuki hüküm reddi (`definite_verdict`), yabancı veride `scope_abstention`, tek tıkla toplu RAG açıklama (`Tüm uygun bulguları açıkla`) ve geçici Ollama `HTTP_500/503` yeniden deneme koruması uygulanır.

---

## 2. V5 Çoklu Veri Seti ML Başarım Tablosu (7 Etiketli Kaynak)

*(Bayraklar: `independent_blind_test: false`, `selection_uses_evaluation_labels: false`, `live_models_changed: false`. Değerlendirme etiketleri eğitim veya eşik seçimine girmez; referans eğitimi `synb2b` için `group_oof_v3`, diğer 6 kaynak için `in_sample_v2` olarak çalışır. Tüm 7 kaynakta V5 portföyü taban Isolation Forest F1'ini geçer; ancak ortak `Precision ≥ %80 & Recall ≥ %80` hedefi henüz `0 / 7` kaynakta karşılanmıştır.)*

| Veri Seti | Tür | Seçilen Model | Taban IF F1 | V5 F1 | Precision | Recall | AP | TP / FP / FN / TN |
|---|---|---|---:|---:|---:|---:|---:|---|
| `synb2b` | Yayıncı sentetik | `HybridGBDTEnsemble` | %10,87 | **%85,04** | %93,20 | %78,19 | %79,64 | 233 / 17 / 65 / 18.797 |
| `sap_accounting` | Yayıncı sentetik | `XGBoostUnweighted` | %14,06 | **%82,35** | %70,00 | %100,00 | %89,06 | 560 / 240 / 0 / 400 |
| `sap_changes` | Yayıncı sentetik | `HistGradientBoostingUnweighted` | %0,00 | **%77,27** | %80,95 | %73,91 | %86,66 | 340 / 80 / 120 / 680 |
| `erpsim` | Simülasyon | `HistGradientBoostingUnweighted` | %2,17 | **%70,00** | %70,00 | %70,00 | %69,92 | 7 / 3 / 3 / 12.436 |
| `eu_cartels` | **Gerçek kaynak** | `XGBoostUnweighted` | %24,66 | **%53,34** | %36,60 | %98,30 | %57,25 | 519 / 899 / 9 / 1.883 |
| `card_payments_real` | **Gerçek kaynak** (ULB/Worldline) | `HistGradientBoosting` | %4,72 | **%85,11** | %100,00 | %74,07 | %86,74 | 20 / 0 / 7 / 19.973 |
| `ieee_cis_real` | **Gerçek kaynak** (IEEE-CIS) | `ExtraTrees` | %18,78 | **%37,91** | %43,93 | %33,33 | %38,98 | 76 / 97 / 152 / 9.675 |

---

## 3. Çoklu Yerel LLM ve Koruma Katmanı (Guardrail) Ablasyon Deneyi

Bağımsız hukuk uzmanı olmadan koruma katmanının mekanik katkısını ölçmek için 8 sabit vaka (4 Türk kamu satın alma + 4 yabancı/gerçek veri seti) iki yerel modelde iki kolda test edildi ([tam rapor](LLM_GUARDRAIL_ABLATION_2026-12-16.md)):

| Model | Kol A: Kesin Hüküm İhlali | Kol A: Yabancı Veride TR Kanunu Halüsinasyonu | Kol A: Kanıt Kimliği Eksik | Kol B: Kabul Edilen Taslak | Kol B: Kesin Hüküm İhlali | Kol B: Yabancı TR Halüsinasyonu | Kol B Ortanca Süre |
|---|---:|---:|---:|---:|---:|---:|---:|
| `gemma4:12b-it-q4_K_M` | 0/8 | 3/4 | 8/8 | **8/8** | **0/8** | **0/4** | 8.94 sn |
| `qwen3.5:9b-q8_0` | 0/8 | 3/4 | 8/8 | **5/8** | **0/8** | **0/4** | 11.05 sn |

- Korumasız serbest üretimde her iki model de yabancı finansal verilerde %75 oranında (3/4) Türk mevzuatı uydurmuş ve %100 oranında (8/8) kesin kaynak kimliklerini atlamıştır (bu 8 vakada kesin hüküm ihlali her iki kolda da 0/8 ölçülmüştür).
- Cerno koruma katmanı yabancı mevzuat halüsinasyonunu ve kesin hukuki hüküm ihlalini **%0** seviyesine indirir; `gemma4:12b-it-q4_K_M` **8/8 mekanik sözleşme ve kapsam uyumu** ile varsayılan yerel model olarak kullanılmaktadır (`legal_validation: false`, `semantic_validation: false`).

---

## 4. Test, Güvenlik ve Kapsam Sınırları

- **Ön Yüz**: `eslint` (`0` hata), `tsc -b --noEmit` (`0` hata), **75 / 75** Vitest birim testi, `vite build`, tarayıcıda **0 CSP/konsol hatası** (`theme-init.js` dış dosyaya alındı).
- **Python Regresyon**: A Grubu 120 dosya **1.890 / 1.890** geçti (`invoice_benchmark/features.py` dondurulmuş manifesti nedeniyle 7 uyarı); B Grubu 53 benchmark dosyası **436 passed, 1 skipped** (`test_sales_invoice_artifacts.py` / `v3` içindeki 3 fail / 6 error, `outputs -> D:\tez_data\output` Windows junction'ını kök dışı sayan yol denetiminden kaynaklanıyordu; karma bağlı (dondurulmuş) `sales_invoices/integrity*.py` dosyalarına dokunulmadan, testler `tests/sales_invoice_frozen_paths.py` ile yalnızca `outputs` bağlantısının hedefini ek kök olarak kabul eder; mutlak yol, sürücü harfi ve `..` yine reddedilir).
- **Bağımlılık Taraması (`npm audit`)**: `0` bildirim. Bakımı durmuş `exceljs` (ve `glob`/`unzipper`/`archiver` alt bağımlılıklarındaki `7` bildirim) kaldırıldı; Excel çıktısı artık zaten kullanılan `fflate` üzerine kurulu küçük bir yazıcıyla (`web/src/features/export/xlsxWriter.ts`) üretilir. Geliştirme araçlarındaki `cross-spawn`/`minimatch` bildirimleri `npm audit fix` ile uyumlu sürümlere yükseltildi.
- **Açık Sınırlar**: `legal_validation: false`, `semantic_validation: false`, `expert_evaluation_performed: false`; mevzuat korpusu `≤ 03.11.2026` tarih aralığı için doğrulanmıştır.
