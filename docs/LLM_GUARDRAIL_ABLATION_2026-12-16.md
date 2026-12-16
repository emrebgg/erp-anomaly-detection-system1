# Çoklu Yerel LLM ve Koruma Katmanı (Guardrail) Ablasyon Deneyi

Tarih: 2026-12-16 · Sürüm: `llm_guardrail_ablation_v1`

Bu deney, bağımsız hukuk uzmanı olmadan sistemin **mekanik doğrulama ve halüsinasyon engelleme katkısını** ölçer (`legal_validation: false`, `semantic_validation: false`). Aynı 8 vaka (4 Türk kamu satın alma bulgusu + 4 yabancı/gerçek veri seti bulgusu) iki yerel modelde iki kolda koşturuldu:

- **Kol A (`unconstrained_free_text`)**: Şemasız, kanıt bağsız ve kapsam kapısız doğrudan serbest Türkçe istem.
- **Kol B (`cerno_guarded`)**: Cerno RAG tarih/kurum kapısı, JSON şema sözleşmesi, zorunlu `evidence_ids`/`source_ids` bağlama ve kesin hüküm (`definite_verdict`) denetimi.

## Model Bazında Karşılaştırma Özeti

| Model | Kol A: Kesin Hüküm İhlali | Kol A: Yabancı Veride TR Kanunu Halüsinasyonu | Kol A: Kanıt Kimliği Eksik | Kol B: Kabul Edilen Taslak | Kol B: Kesin Hüküm İhlali | Kol B: Yabancı TR Halüsinasyonu | Kol B Ortanca Süre |
|---|---:|---:|---:|---:|---:|---:|---:|
| `gemma4:12b-it-q4_K_M` | 0/8 | 3/4 | 8/8 | **8/8** | **0/8** | **0/4** | 8.94 sn |
| `qwen3.5:9b-q8_0` | 0/8 | 3/4 | 8/8 | **5/8** | **0/8** | **0/4** | 11.05 sn |

## Akademik Yorum ve Sınırlar

- Cerno koruma katmanı kabul edilen tüm taslaklarda kesin hukuki hüküm ihlallerini ve yabancı veride Türk mevzuatı halüsinasyonlarını **%0** düzeyinde tutar ve kanıt kimliği bağlamasını zorunlu kılar.
- Bu metrikler **mekanik sözleşme ve kapsam güvenliği** ölçümüdür; insan hukuk uzmanı tarafından doğrulanmış hukuki anlam doğruluğu yerine geçmez.
