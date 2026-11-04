# System 1 V3 · geçmiş işlem ritmi deneyi

24 Ekim 2026. Geliştirmede seçilen profil: **Geçmiş ritmi eklenen CatBoost**. Aynı 360.000 SynB2B eğitim kaydıyla altı yeni model eğitildi; 12 farklı eski model yeniden kullanıldı. Üç ayrı yeni kalibrasyon ağı ve iki kaynakta **511.250 benzersiz yeni test kaydı** kullanıldı. Üç eğitim tohumu kayıt sayısını üçe katlamaz.

**Önceden tanımlanan toplam kabul koşulları birlikte karşılanmadı.** Otomatik üretim terfisi yapılmadı. System 2/LLM ve mevzuat gerekçelendirmesi sonraki aşamadır. Mobil çalışma yapılmadı.

## Kontrollü özellik karşılaştırması

Aynı kayıtlar, sıra, kohort ağırlıkları, model ayarları ve eğitim tohumları korundu. Temel modeller V2 kaynak CatBoost/HGB ağırlıklarından aynen kullanıldı. Ek 16 sayısal alan; geçmiş aralıkların düzenliliği, tutar adımları, ikinci adayla fark ve en yakın adayın daha önce gözlenmiş bağlamını temsil eder. Tek grubun toplam katkısı ölçülür; hangi tek sütunun nedensel katkı sağladığı çıkarılamaz.

Yeni SynB2B özellikleri yalnız kesin önceki zamanları görür; aynı zaman kayıtları birbirini görmez. Ham kimlikler, yayıncı cevapları ve üretici günlükleri özellik değildir. Eski tarihli sonradan gelen kayıtlar için yeniden hesaplama gerekir. Gerçek zamanlı sisteme uygulama veya geliş sırası doğrulaması yapılmadı.

Dört profil arasında seçim, artık bilinen üç V2 kalibrasyon ağında tekrar AP üzerinden yapıldı. Ardından üç ayrı yeni kalibrasyon ağı üretildi. Temel ve ek gruplu kollar her ağda precision≥%92 ve en az10TP koşuluyla aynı eşik kuralına tabi tutuldu. Bu olasılık kalibrasyonu değildir. Orijinal eşiği korunmuş V2 ve güçlü V1 HGB ayrıca verilir; bu eski modellerin çalışma noktaları farklıdır.

[Önceden yazılan plan](PAYABLES_MODEL_V3_PLAN.md) · [makine planı](benchmarks/payables_model_v3/plan.json) · [seçim](benchmarks/payables_model_v3/selection.json) · [model/eşik dondurma](benchmarks/payables_model_v3/freeze.json) · [bütün tahminleri kilitleme](benchmarks/payables_model_v3/prediction_lock.json) · [tam sonuçlar](benchmarks/payables_model_v3/report.json).

## Yeni testlerde SynB2B

Beş test ağı × üç eğitim tohumu ortalamalarıdır. Hedef precision normal ve kapsam dışı hedef alarmlarını birlikte sayar. Doğru türle tekrar recall yalnız alarm değil, doğru hata ailesi tahmini gerektirir.

| Yöntem | Hedef precision | Hedef recall | Hedef AP | Tekrar tür recall | Tekrar AP | 1.000 normalde yanlış alarm |
|---|---:|---:|---:|---:|---:|---:|
| Temel kaynak CatBoost | %93,74 | %70,42 | %93,87 | %40,84 | %75,39 | 0.284 |
| Temel kaynak HGB | %93,01 | %61,87 | %86,95 | %23,78 | %62,03 | 0.283 |
| Geçmiş ritmi eklenen CatBoost **(seçilen)** | %92,39 | %73,70 | %93,97 | %47,40 | %75,80 | 0.366 |
| Geçmiş ritmi eklenen HGB | %93,12 | %63,30 | %88,10 | %26,60 | %63,96 | 0.284 |
| V2 CatBoost · orijinal eşik | %91,03 | %75,80 | %93,87 | %51,60 | %75,39 | 0.449 |
| Güçlü V1 HGB · orijinal eşik | %89,39 | %76,87 | %93,54 | %53,73 | %74,32 | 0.556 |

## Ek özellik grubunun eşleşmiş farkları

Fark ek özellikli model eksi aynı ayarlı temel modeldir. Önce üç eğitim tohumu her ağda ortalanır, ardından beş ağ 10.000 kez eşleşmiş bootstrap ile örneklenir. %95 aralıklar sabit sentetik üreticiye koşulludur; gerçek şirket belirsizliği değildir. Çoklu karşılaştırma düzeltmesi uygulanmadı; bunlar önceden belirlenen iki öğreniciye ait tahmini farklardır, bağımsız doğrulama sayılmaz.

| Öğrenici | Ölçüm | Fark (puan) | %95 aralık (puan) |
|---|---|---:|---|
| catboost | Tekrar AP | +0,40 | [-0,56; +1,26] |
| catboost | Tekrar tür recall | +6,56 | [+5,18; +8,24] |
| catboost | Hedef recall | +3,28 | [+2,59; +4,12] |
| catboost | Hedef AP | +0,10 | [+0,01; +0,19] |
| hgb | Tekrar AP | +1,92 | [+1,02; +2,83] |
| hgb | Tekrar tür recall | +2,82 | [+1,62; +3,96] |
| hgb | Hedef recall | +1,43 | [+0,81; +2,02] |
| hgb | Hedef AP | +1,15 | [+0,68; +1,56] |

**catboost:** Tekrar AP için önceden belirlenen pozitif alt sınır koşulu sağlanmadı.

**hgb:** Tekrar AP için önceden belirlenen pozitif alt sınır koşulu sağlandı.

Seçilen profil − güçlü sabit V1 HGB doğru türle tekrar recall farkı **-6,33 puan**, %95 aralık **[-8,33; -4,22]**. Eski HGB ortak kaynak eğitimi ve farklı kapasite/özellik sayısıyla güçlü bir referanstır; saf özellik katkısı bu farktan çıkarılamaz.

## Korunan FinRCA modeli

FinRCA modeli, ağırlıkları ve eşiği V2 ile bire bir aynıdır. Bu kaynakta yeni özellik veya eğitim yoktur. Yeni beş test dünyasında yeniden ölçülür; V2 raporundaki sayısal farklar yeni test örneklerinden kaynaklanabilir. Başlangıç kaydı verilmiş geriye dönük vaka görevidir, bütün şirket defterinde keşif değildir.

| Hedef precision | Hedef recall | Hedef AP | 1.000 normalde yanlış alarm |
|---:|---:|---:|---:|
| %92,26 | %99,89 | %99,91 | 56.267 |

## Önceden belirlenen hata katmanları

Yalnız gösterim eğitim tohumu11, beş SynB2B test ağı, 500.000 işlem ve 1.500 tekrar hedefidir. Üç tohum ortalaması değildir. Aday aynı alıcı/satıcı/banka/vadede geçmiş yedi günde tutarca en yakın kayıttır. Katmanlar test öncesinde planlandı; sonuçlar modele/eşiğe geri beslenmedi. Bu tablo nedensel bir açıklama değildir.

| Aday yaşı | Tekrar hedefi | Seçilen doğru tür | V2 doğru tür | Güçlü V1 HGB doğru tür | Seçilen kaçırılan | Normalde tekrar alarmı |
|---|---:|---:|---:|---:|---:|---:|
| Aday gözlenmiyor | 0 | 0 | 0 | 0 | 0 | 0 |
| 0–1 gün | 203 | 161 | 180 | 167 | 42 | 28 |
| 1–3 gün | 464 | 335 | 372 | 357 | 129 | 86 |
| 3–7 gün | 833 | 203 | 227 | 270 | 630 | 69 |

[Hata katmanları ve bütün sayımlar](benchmarks/payables_model_v3/diagnostics.json). Normal tekrar alarmı yalnız tekrar tahminidir; yukarıdaki toplam yanlış alarm bütün hedef ailelerini kapsar.

## Kapsam ve tezde kullanılabilecek sonuç

Kabul için ek gruplu model seçilmesi, iki kaynakta hedef P/R≥%90, SynB2B doğru türle tekrar recall≥%80, aynı ayarlı temel modele göre tekrar AP alt sınırının pozitif ve hedef AP farkının negatif olmaması, güçlü eski HGB karşısında tekrar tür recall farkının alt sınırının pozitif olması birlikte aranır. Hiçbir koşul testten sonra değiştirilmedi.

Katkı, belirli bir muhasebe/finans sürecinde geçmiş bağlamı, kaynak farkları, hata ailesi ve yanlış alarm yükünü birlikte değerlendiren tekrar üretilebilir deneydir. Hazır öğreniciler kullanılır. Gerçek veri/uzman erişimi bu sentetik araştırmanın önkoşulu değildir; sonuçlar gerçek hile, gerçek işletme genellemesi, uzman veya hukuki doğrulama olarak sunulmaz. Gerçek şirkete ilişkin iddialar ileride ayrı doğrulama gerektirir.

System 2 paketi model hipotezi, operasyonel kayıtlar ve sayısal katkılardan oluşur; yayıncı cevapları/gizli nedenler aktarılmaz. CatBoost için TreeSHAP, HGB için medyan referanslı ve özellik sırasına bağlı yol katkıları kullanılır. Yol katkıları SHAP değildir; iki yöntem de ham sınıf skorları farkını açıklar, neden veya hukuki doğruluk sağlamaz. Sınırlı kaynak kaydı getirme, 90 günlük bütün girdileri tamamlamayabilir; kanıtın eksiksizliği doğrulanmadı.

![Aynı ayarlı özellik karşılaştırması](figures/payables_model_v3/feature_ablation.png)

[Şekil SVG](figures/payables_model_v3/feature_ablation.svg) · [Deney omurgası](TEZ_DENEY_OMURGASI.md) · [System 1–2 sözleşmesi](SYSTEM1_SYSTEM2_CONTRACT.md).

Yeniden doğrulama: `.venv/Scripts/python.exe -m payables_model_v3.pipeline verify`. Kayıtlı sonuçların üzerine yazılmaz. Yeni deney sırası: `prepare → training → train (üç worker-seed) → select → calibration → materialize calibration → calibrate → test → materialize test → predict → evaluate → reporting`.
