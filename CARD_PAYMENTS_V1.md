# Gerçek kart işlemleri · ayrı zaman testi

Bu deney, gerçek etiketli işlem verisinde System 1'in ölçülmesini sağlar. ERP muhasebe belgesi, satın alma süreci veya Türk mevzuatı doğrulaması değildir. System 2/LLM kullanılmaz. [Canlı ekran](http://127.0.0.1:8000/kart-odemeleri).

## Veri ve kaynak doğrulaması

[OpenML 1597 resmî kaydı](https://www.openml.org/api/v1/json/data/1597), ULB/Worldline'ın Eylül 2013'te iki güne ait **284.807 gerçek Avrupa kart işlemini**, **492 sahtecilik etiketiyle** yayımlar. [Yayıncı sayfası](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud). 28 anonim PCA bileşeni, tutar, başlangıçtan geçen saniye ve `Class` etiketi vardır. Dosya resmî OpenML indirmesinden alınır; MD5 `178bcf9bb1f31a3dfe12d0e577884add`, yerel SHA-256 `fdaf12730dc1fc426f318b71349f24f5c5fd00aa1152940be7e7509ae3d89d2a`, boyut 150.829.308 byte. İndirme bütünlük denetimi, katı şema, sonlu sayısal alanlar ve satır/pozitif sayısı doğrulandı.

Metadata lisansı `Public` olarak kayıtlıdır; ayrıntılı yeniden dağıtım izni çıkarılmadı. Ham kaynak, model ağırlıkları, satır eşlemeleri ve tahminler Git dışında kalır. Sağlam yerel önbellek ağ erişimi olmadan kullanılabilir; değişmiş dosya sessizce yeniden yazılmaz.

## Eğitimden önce sabitlenen protokol

| Bölüm | Saniye sınırı | İşlem | Pozitif |
|---|---|---:|---:|
| Eğitim | Time < 86.400 | 144.786 | 281 |
| Doğrulama | 86.400 ≤ Time < 129.600 | 46.285 | 96 |
| Son test | Time ≥ 129.600 | 92.576 | 115 |
| Önceki tekrarlar çıkarıldı | Doğrulama dönemi | 1.160 | 0 |

V1–V28 ve Amount'un tam float64 değerleriyle etiket/kaynak kimliği/zaman içermeyen SHA-256 grupları kurulur. Aynı girdi sonraki dönemde varsa önceki kopyası çıkarılır; **bütün son test işlemleri ve 92.461 negatif korunur**. Bölümler arasında tam girdi grubu kesişimi sıfırdır. Bu çevrimdışı temizlik sonraki **etiketsiz girdileri** kullanır; gerçek zamanlı akış protokolü veya kart/müşteri bazında bağımsızlık değildir. Pencere ve tohum araması yapılmaz.

Model girdileri yalnız 29 sayısal alandır; `Time`, `Class`, satır kimliği ve karar işareti modele girmez. Önceden tanımlı V5 parametreleriyle üç CatBoost, bir LightGBM ve bir XGBoost eğitilir. Negatif azaltma, SMOTE, erken durdurma, hiperparametre araması ve kalibrasyon yoktur. Sınıf ağırlıkları yalnız eğitimden hesaplanır. Bütün modeller aynı ilk 24 saat eğitimini görür.

Her adayın eşiği yalnız doğrulamada seçilir: P/R birlikte ≥%90 ve en az 10 TP mümkünse bu kümede; değilse maksimum F1, eşitlikte precision ve daha yüksek eşik. Model seçimi sırasıyla hedef, F1, AP, precision ve ad kullanır. Beş model, parametre, eşik ve doğrulama çıktısı **ilk test tahmininden önce `freeze.json` ile bağlanır**. Eğitim+doğrulama refit'i yapılmaz. Testte daha iyi görünen aday veya eşik sonradan seçilmez. Ön kontrol kaynak/bölüm sınıf sayılarını bilir; test skorları seçim için kullanılmaz.

## Tamamlanan sonuçlar · 15 Ekim 2026

Doğrulamada seçilen **XGBoost**, testte **81 TP / 10 FP / 34 FN / 92.451 TN** verdi. Precision **%89,01**, recall **%70,43**, F1 **0,7864**, AP **0,7808**. 10.000 negatifte **1,0815** yanlış alarm. **Birlikte %90 hedefi karşılanmadı.**

%95 Wilson aralığı: precision **%80,94–%93,92**, recall **%61,54–%78,01**. Bunlar işlem bağımsızlığı varsayar; anonim veride müşteri korelasyonu denetlenemez.

| Sabit aday | TP | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| CatBoost SqrtBalanced | 74 | 4 | 41 | %94,87 | %64,35 |
| CatBoost Balanced | 82 | 14 | 33 | %85,42 | %71,30 |
| CatBoost ağırlıksız | 85 | 27 | 30 | %75,89 | %73,91 |
| LightGBM Balanced | 84 | 16 | 31 | %84 | %73,04 |
| **XGBoost · doğrulamada seçildi** | **81** | **10** | **34** | **%89,01** | **%70,43** |

Hiçbir aday sabit doğrulama eşiğiyle testte her iki hedefi karşılamadı. CatBoost'un daha yüksek test precision'ı ana modeli değiştirmek için kullanılmadı.

Analiz kimliği: `bea4226d90721fec38668096a65972afcffc3b30a1b21251112739596fb0e2bb`. [Dondurulmuş rapor](docs/benchmarks/card_payments_v1/report.json), [testten önceki seçim](docs/benchmarks/card_payments_v1/validation_selection.json), [plan](docs/benchmarks/card_payments_v1/plan.json).

## Çalıştırma ve inceleme

```powershell
.\.venv\Scripts\python.exe -X utf8 -m payment_benchmark.pipeline
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_payment_artifacts.py -q
```

İlk komut kaynağı doğrular/indirir ve beş modeli eğitir; tamamlanmış paket varsa yeniden eğitim yerine dosyaları doğrular. Kısmi koşuya yalnız aynı plan/kod/kaynak ile devam eder; eşleşmeyen dosya veya kayıtsız model korunup reddedilir. Yeni deney farklı output gerektirir; bu pakette test sonucuna göre ayar yapılmaz.

`/api/card-payments/report`, `/examples` ve `/evidence/{row_id}` yalnız doğrulanmış paketi sunar. Her istekte kaynak/kod/model/çıktı hash'leri doğrulanır. Okuyucu bütün adayların kayıtlı test metriklerini tekrar hesaplar; kanıt çağrısı kaydedilmiş modelle skoru ve kararı yeniden üretir. Native TreeSHAP katkıları raw log-odds toplamını ve sigmoid skorunu doğrular. PCA alanları nedeniyle bunlar iş gerekçesi, nedensellik veya hukuki açıklama değildir. UI bütün TP/FP/FN/TN kayıtlarını sayfalayabilir; hata halinde eski metrik/kanıt göstermez.

## Kısıtlar ve doğru sonraki deney

İki günlük eski anonim veri, güncel şirket veya uzun dönem dağılım değişimini temsil etmez. PCA'nın hangi örneklerde kurulduğu bağımsız doğrulanamaz. Kart/müşteri kimliği yoktur. Yayıncı etiketleri bağımsız uzman tarafından burada tekrar doğrulanmadı. Skorlar kalibre edilmiş olasılık değildir. Doğrulama seçimi iyimser olabilir; test artık görülmüştür ve yeni modeller için kör test olarak tekrar sunulamaz.

Sonraki geliştirme recall'ı sınırlayan örüntüleri **eğitim ve doğrulama** verisinde incelemeli; yeni hiperparametre/model çalışması yeni sürüm ve açık geliştirme statüsüyle kaydedilmelidir. Daha güçlü genelleme iddiası için yeni zaman dönemi veya bağımsız kaynak gereklidir. ERP için ayrıca daha fazla bağımsız pozitif muhasebe etiketi gerekir.
