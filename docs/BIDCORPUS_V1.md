# BidCorpus · uzman etiketli ihale risk işaretleri

Gerçek Brezilya kamu ihale belgelerinin yeterlilik metinlerindeki yedi risk işareti sınıflandırılır. **Uzman risk etiketi, kesinleşmiş yolsuzluk veya ödeme/fatura hilesi değildir.** Bu çalışma etiketli öğrenmedir; genel etiketsiz öğrenme deneyiyle veya SynB2B ile birleştirilmez.

[Yayıncı veri kartı](https://huggingface.co/datasets/tcepi/bidCorpus) ve [makale](https://pmc.ncbi.nlm.nih.gov/articles/PMC11715116/). Yalnız `bidCorpus_gold` alt kümesi; commit `7dd1c1fc7fa8e4187bd25d6462be38c5947e3943`, kartta Apache-2.0. Model/zayıf etiketli büyük alt kümeler ve sentetik metinler kullanılmadı. Kaynak şeması, boyut ve SHA-256 doğrulanır. Ham metinler ve ağırlıklar Git'e eklenmez.

## Bölümler ve modeller

HF'deki 1.454 eğitim / 182 doğrulama / 182 test bölümleri korundu. NFKC, casefold, boşluk birleştirme sonrası tam metin hash kesişimleri üç bölüm çifti için de sıfırdır. Yakın kopya ihale şablonları veya aynı alıcılar açısından bağımsızlık kanıtlanamaz.

Temel model: kelime TF-IDF (1–2 gram, min_df=2, en fazla 30.000 alan), yedi One-vs-Rest lojistik regresyon (C=4, liblinear, max_iter=1000, seed42). Yeni aday aynı kelime alanına karakter TF-IDF ekler (char_wb 3–5 gram, min_df=2, en fazla 60.000 alan). TF-IDF sözlüğü ve IDF yalnız eğitimde öğrenilir. Sınıf ağırlığı, yeniden örnekleme, LLM veya testte refit yoktur.

İki yöntem de önceden sabittir; testten kazanan model seçilmez. Her yöntemde tek global eşik, yalnız doğrulamada micro F1'i en çoklayan 0,10…0,90 / 0,05 adım ızgarasından seçildi; eşitlikte yüksek eşik. Temel eşik 0,35, kelime+karakter eşiği 0,30. İki model, eşik ve doğrulama sonuçları ilk test dönüşüm/tahmininden önce donduruldu.

## Aynı 182 test belgesindeki sonuç

| Yöntem | Precision micro | Recall micro | F1 micro | F1 macro | Bütün etiketleri doğru belge oranı |
|---|---:|---:|---:|---:|---:|
| Kelime temel modeli | %81,82 | %87,80 | %84,71 | %87,64 | %70,88 |
| Kelime + karakter | %84,58 | %93,66 | %88,89 | %90,65 | %77,47 |

Micro F1 **+4,18 yüzde puan**. Etiket kararlarında TP180→192, FP40→35, FN25→13; bir belgede birden fazla etiket bulunabilir. Bu sayılar 192 bağımsız hile vakası demek değildir. Testte toplam 205 pozitif etiket kararı vardır. Her türün TP/FP/FN ve AP'si [toplu raporda](benchmarks/bidcorpus_text_v1/report.json); bazı türlerde yalnız 2–5 pozitif test örneği bulunduğundan kararlılık sınırlıdır.

Makale Tablo9'da JurisBERT için F1 %92,93 bildirir. Açıklama beş kat ortalamasıdır; bu deney HF'deki tek yayıncı bölümünü kullanır. Makaledeki F1 averaging ve kat indeksleri eşleştirilmediğinden doğrudan üstünlük iddiası yoktur. Buradaki artış **aynı düzenle yeniden eğitilen kelime temel modeline** göredir. Bu standart metin bileşimi yeni araştırma katkısı/SOTA olarak sunulmaz.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m general_benchmark.bidcorpus
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_bidcorpus_text.py tests/test_research_artifacts.py -q
```

Çıktı `outputs/bidcorpus_text_v1`. Tamamlanmış paket yalnız doğrulanır; yarım veya farklı paket üzerine yazılmaz. Yerel artefakt testi kaydedilmiş modelleri kaynak test metinlerinde yeniden çalıştırıp skorları ve tüm metrikleri doğrular. API `/api/research/bidcorpus`, ekran `/karsilastirmalar`. Sonraki model geliştirmelerinde bu test artık görülmüştür.
