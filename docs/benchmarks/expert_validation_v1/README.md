# expert_validation_v1

[Uzman doğrulama protokolü](../../EXPERT_VALIDATION_PROTOCOL_2026-12-16.md) için üretilmiş dosyalar. Hepsi `python research_tools/expert_validation_v1.py build|screen` ile yeniden üretilir; model çağrısı yapılmaz.

| Dosya | Kime | İçerik |
|---|---|---|
| `rater_booklet_phase_A.md` | Değerlendirici | 23 tekil kayıt kümesi + aday hükümler; sistem çıktısı yok |
| `rater_booklet_phase_B.md` | Değerlendirici | 51 taslak (45 gerçek + 6 yerleştirilmiş hata, ayırt edilemez) ve 10 çekimserlik |
| `rater_form.xlsx` | Değerlendirici | `Bilgi`, `A_Kayitlar`, `B_Taslaklar`, `C_Cekimserlik` sayfaları, açılır listeli |
| `sample_set.json` | Koordinatör | Kitapçıkların makine okunur hali (gizli bilgi içermez) |
| `answer_key.json` | **Yalnız koordinatör** | Katman, taslak özeti, yerleştirilmiş hata sınıfı, tarama bayrakları |
| `semantic_screen_results.json` | Koordinatör | [Tarama sonuçları](../../SEMANTIC_SCREEN_V1_2026-12-16.md) ve yerleştirilmiş hata testi |

Değerlendiricilere depo erişimi verilmemelidir. Anahtar dosyası depoda bulunur ve örneklem deterministik olarak yeniden üretilebilir. Formlar dönünce: `python research_tools/expert_validation_v1.py score U1.xlsx U2.xlsx` → `expert_scores.json`.

`legal_validation: false`, `semantic_validation: false` (puanlama yapılana kadar), `expert_evaluation_performed: false`.
