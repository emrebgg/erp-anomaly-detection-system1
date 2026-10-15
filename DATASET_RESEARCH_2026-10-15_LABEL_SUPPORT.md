# Etiket desteği ve ek işlem verisi · 15 Ekim 2026

## Mevcut muhasebe pilotu

SAP ERPsim geliştirme verisinde 32.558 belgenin yalnız 18'i pozitif. Ham özet imzalarında bunlar 17 grupta yer alıyor. Üç dış katın her birinde altı pozitif belge var; tek bir kaçırma recall'ı yaklaşık 16,7 yüzde puan değiştirir. Daha fazla model denemek, bu etiket desteğini artırmaz. Yeni grup ayrımı, kaynak ilişkileri ve iç içe model/eşik seçimi [V6 protokolünde](ERP_SIM_GROUPED_V6.md) ele alınıyor.

Bu tur ana kapsam muhasebe belgeleridir. Kullanıcının onayıyla aşağıdaki kaynak ayrıca indirilip eğitildi; V6 veri veya sonucuna karıştırılmadı. [Gerçek kart deneyi](CARD_PAYMENTS_V1.md) ayrı kapsam, model ve ölçüm taşır.

## Doğrulanan ek aday: ULB/Worldline kart işlemleri

[OpenML 1597 resmî metadata API'si](https://www.openml.org/api/v1/json/data/1597) doğrudan okunabildi. Kaydın adı `creditcard`, sürümü `1`; açıklama Eylül 2013'te iki güne ait 284.807 Avrupa kart işlemi ve 492 sahtecilik etiketi bildiriyor. `V1`–`V28` anonim PCA bileşenleri, `Time` ve `Amount` alanları ile `Class` hedefi var. Kaynak araştırmacılar Andrea Dal Pozzolo, Olivier Caelen ve Gianluca Bontempi olarak belirtiliyor; Worldline–ULB iş birliği açıklanıyor. [Yayıncı Kaggle sayfası](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) bağlantısı mevcut ancak bu araştırmada sayfa gövdesi tarayıcı metni olarak alınamadı.

OpenML metadata'sında lisans alanı `Public`, kaynak dosyası `creditcard.arff` ve MD5 `178bcf9bb1f31a3dfe12d0e577884add` olarak kayıtlı. İndirilen **150.829.308 byte** dosyanın MD5'i eşleşti; yerel SHA-256 `fdaf12730dc1fc426f318b71349f24f5c5fd00aa1152940be7e7509ae3d89d2a`. Ham şema, 284.807 satır ve 492 pozitif ayrıca doğrulandı. Genel `Public` etiketi ayrıntılı yeniden dağıtım izni olarak yorumlanmamalı; rastgele bir aynanın MIT/CC0 etiketi de yayıncı koşullarının yerine geçmez. Ham dosya depoya eklenmedi.

Olası deneyde zaman sırası korunmalı; bütün negatifler değerlendirmede kalmalı; tam girdi tekrarları ayrımlar arasında kontrol edilmeli; model/eşik yalnız eğitim/doğrulamada seçilmeli. Müşteri/terminal kimlikleri açıklanmadığı için kart veya müşteri bazında bağımsız ayrım kanıtlanamaz. İki günlük anonim örneklem uzun dönem üretim başarısı göstermez. Ödeme sahteciliği etiketleri muhasebe belgesi veya Türk mevzuatı ihlali etiketi değildir.

## Simülasyon ve gerçek veri ayrımı

ULB'nin [yeniden üretilebilir sahtecilik el kitabı](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/SimulatedDataset.html), simülatörünü açıkça sentetik olarak tanımlar. Aynı kitabın [gerçek veri bölümü](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/Baseline_RealWorldData.html) Worldline işlemlerinin gizlilik nedeniyle paylaşılamadığını belirtir. Bu kapalı veri, indirilmiş/açık bir eğitim kaynağı gibi listelenemez. Simülatörde yüksek ölçüm almak da gerçek ERP doğruluğu kanıtı olmaz.
