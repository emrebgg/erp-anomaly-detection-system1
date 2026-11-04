# Gerçek Avrupa satın alma verisinde grup ayrımlı karşılaştırma

21 Ekim 2026. Yeni `cartel_grouped_v1` deneyi tamamlandı. Bu, aynı yöntemlerin gerçek kartel dönemi sınıflandırmasına ayrı eğitilmesidir; fatura modelinin ağırlıkları aktarılmadı. Mevcut üretim modeli değiştirilmedi.

## Veri ve ayrım

[Yayıncı kaydı](https://zenodo.org/records/17595875) ve [CEU kaynak açıklaması](https://research.ceu.edu/en/datasets/public-procurement-cartels-a-large-sample-testing-of-screens-usin/). Yedi ülkedeki satın alma kayıtları, belgelenmiş kartel üyeliği/dönemi ile kartel sonrası dönem etiketlerini içerir. Her pozitif sözleşme için ayrı hile hükmü olduğu veya bütün negatiflerin bağımsız denetlenmiş meşru işlem olduğu söylenmez. Önceki dosya denetimine göre kaynak CC BY-NC 3.0 lisanslıdır.

SHA-256 ile sabitlenmiş yerel etiketli önbellek kullanıldı. Etiketsiz milyonlarca satır negatif yapılmadı. Ham 18.807 etiketli satırdan, HU/SE/PT için kaybeden teklifler ve 2022 yılı çıkarıldı: 3.180 kaybeden teklif, 11 yıl kaydı; sonuç **15.616 kayıt / 6.548 pozitif / 9.068 negatif**.

| Bölüm | Kayıt | Pozitif | Kartel grubu |
|---|---:|---:|---:|
| Eğitim | 8.633 | 3.089 | 48 |
| Kalibrasyon | 3.458 | 1.310 | 4 |
| Test | 3.525 | 2.149 | 21 |

Beş katlı `StratifiedGroupKFold` (seed 2026102041), test katı 0, kalibrasyon katı 1, eğitim katları 2–4 olarak eğitimden önce sabitlendi. Kartel grupları bölümler arasında ortak değil. **İki tedarikçi eğitim ve testte ortak**; tam şirket veya ilişki bileşeni bağımsızlığı iddia edilmez. Kalibrasyonun yalnız dört kartel grubuna dayanması önemli bir sınırlamadır. Ayrım geleceğe tahmin değildir.

## Yöntem

Temel görünüm teklif sayısı, konsorsiyum/alt yüklenici, göreli fiyat, pozitif tutarların logaritması, yıl, ülke ve CPV kategorisini kullanır. Kimlikler ve etiketler predictor değildir. R Date alanları doğrulanmış tarih sayılmadığından kullanılmadı. `tender_year` geriye dönük dönem göstergesidir; etiketin dönem tanımıyla ilişkisi genelleme yorumunu sınırlar.

Bağlam görünümü, yalnız eğitimden hesaplanan tedarikçi/alıcı sayımları, tedarikçi pazar çeşitliliği ve ülke–CPV fiyat referansları ekler. Kategori sözlüğü ve toplulaştırmalar testten öğrenilmez. Bu görünüm, yayıncının bütün veri üzerinde ürettiği şirket-yıl ekranlarının tam tekrarı değildir.

CatBoost 300 ağaç / derinlik 6; HGB 150 iterasyon / 31 yaprak. Her görünüm ve yöntem aynı kayıt/girdilere erişir; eşit süre veya eşit kapasite iddia edilmez. 11/22/33 eğitim tohumlarıyla **12 fit**. Her modelin eşiği yalnız kalibrasyonda seçildi. Bütün modeller ve eşikler sabitlendikten sonra tüm test tahminleri kilitlendi; değerlendirme ardından açıldı.

Önceden ilan edilen ana aday bağlamlı CatBoost; güçlü kontrol bağlamlı HGB; özellik katkısı kontrolü temel CatBoost. Testte iyi çıkan temel yöntem sonradan ana aday yapılmadı.

## Sonuç

Aynı 3.525 test kaydında üç eğitim tohumu ortalaması:

| Görünüm / yöntem | Precision | Recall | AP | 10.000 negatifte yanlış alarm |
|---|---:|---:|---:|---:|
| Temel CatBoost | %93,75 | %93,18 | %98,69 | 971,41 |
| Temel HGB | %92,27 | %90,04 | %97,93 | 1.177,33 |
| Bağlamlı CatBoost — önceden seçilen aday | %88,48 | %91,27 | %97,34 | 1.862,89 |
| Bağlamlı HGB | %91,01 | %84,32 | %95,97 | 1.300,87 |

Bağlamlı CatBoost'un aynı girdili HGB'ye ortalama AP farkı **+1,37 yüzde puan**; her eğitim tohumunun kartel-grubu bootstrap aralığı sıfırı içeriyor. Güvenilir genel üstünlük kanıtı yok. Eğitim tohumu 11 için fark +1,80 puan, koşullu %95 aralık **−3,17…+4,17**; 22 için +1,02, **−3,18…+4,26**; 33 için +1,28, **−4,27…+2,29**.

Bağlamlı CatBoost'un temel CatBoost'a AP farkı **−1,35 puan**. Ek bağlam kazanç sağlamadı. Üç tohumun farkı da negatif; ikisinde koşullu aralığın tamamı negatif. Bu başarısız özellik hipotezi korunur. Yeni geliştirme, görülmüş testte ayar yaparak kör başarıya dönüştürülmez.

Test pozitif oranı %60,96. Bu koşuldaki precision ve AP, milyonlarca etiketsiz sözleşmede beklenen başarının tahmini değildir. En riskli %5'te bilinen pozitif yakalama yaklaşık %8,24; yüksek pozitif taban oranı nedeniyle bu küçük inceleme bütçesinde recall doğal olarak sınırlıdır. Genel accuracy yerine yanlış alarm ve inceleme bütçesi de raporlandı.

Bootstrap: aynı karteldeki bütün satırlar birlikte, iki yöntem için aynı çekilişlerle, 200 tekrar. Aralıklar sabit test skorları ve gözlenen 21 grup koşulundadır; yeniden eğitim, model seçimi veya yeni ülke/şirket belirsizliğini bütünüyle kapsamaz.

## Tekrarlama ve doğrulama

```powershell
.venv/Scripts/python.exe -X utf8 -m cartel_benchmark.pipeline prepare
.venv/Scripts/python.exe -X utf8 -m cartel_benchmark.pipeline train
.venv/Scripts/python.exe -X utf8 -m cartel_benchmark.pipeline predict
.venv/Scripts/python.exe -X utf8 -m cartel_benchmark.pipeline evaluate
.venv/Scripts/python.exe -X utf8 -m cartel_benchmark.pipeline verify
```

Tamamlanmış sürümün mevcut dosyaları doğrulanır; üzerine yazılmaz. Kaynak, kod, bölümleme, ön işleme, model ve tahmin dosyaları hash ile bağlanır. API yalnız doğrulanmış metadatayı sunar, eğitim başlatmaz. Bu yerel dosya bütünlüğü zinciridir; bağımsız üçüncü taraf ön kaydı veya kriptografik zaman damgası değildir.

[Plan](benchmarks/cartel_grouped_v1/plan.json), [bütün sonuçlar](benchmarks/cartel_grouped_v1/report.json), [yayın kontrolü](benchmarks/cartel_grouped_v1/publication.json). Ekran: `/karsilastirmalar` → **Yeni gerçek veri · Avrupa kamu ihale kartelleri**.

Bu deney yayıncının bütün R kodunu, özelliklerini ve değerlendirme rejimini yeniden üretmedi. Makaleyi geçme, SOTA, Türkiye mevzuatı, gerçek fatura hilesi veya üretim başarısı iddiası yoktur.
