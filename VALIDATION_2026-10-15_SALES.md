# 15 Ekim 2026 · gerçek satış faturası pilotu doğrulaması

Güncel çalışma birimi satış departmanının fatura/iptal belgesidir. Kaynak ve yöntem [SALES_INVOICE_PILOT.md](SALES_INVOICE_PILOT.md) içinde tanımlanır. Mevcut ERPsim, satın alma ve kart ödeme metrikleri bu pilotun başarısına eklenmez.

## Tam kaynak ve dondurulmuş sonuç

UCI Online Retail II arşivi 45.622.418 byte; SHA-256 `572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb`. 1.067.371 yayıncı satırından, iki sayfadaki birebir aynı 1.088 tam belgenin 22.523 kopya satırı çıkarıldı. Fatura içindeki tekrarlar korundu. Analiz 1.044.848 satır ve 53.628 belge içerir.

V1 kimliği: `502e81e305c8ea945128a1a8b5d529498f222c194970ab4f301280e34ec83eb2`.

V2 kimliği: `4fe522c88ad7e97dbbd774abe5ab18c57a210ec24a5c23636e4000055f063c2d`.

Son dönem 221.205 satır / 9.441 belgedir. V1 1.009 aday üretir. V2 68 aday ekler, 3 adayı kaldırır: **1.074 aday**. Bu, doğrulanmış anomali veya yanlış pozitif sayısı değildir. Yeterli ürün geçmişi son dönem satırlarının %67,33'ünde bulunur.

V2 eğitimden miktar 99,9. yüzdelik **576**, mutlak kalem değeri 99,95. yüzdelik **1.142,5608 GBP** sınırını öğrenir. Ürün geçmişi yetersiz olan `581483` numaralı 80.995 adetlik belge ve zıt miktarlı `C581484` kaydı artık incelemeye alınır. Okuyucu ayrıca aynı müşteri/ürün/kaynak fiyatı ve zıt miktarlı olası karşı kayıtları gösterir; kesin iptal/düzeltme veya hile sonucu çıkarmaz. İki kaynak fiyatı kuruşa yuvarlayıp farklı değerleri eşleştirmez. Kaynak satırı ve aday eşleşme sınırları, belirsizlik, tarama zamanı ve kısmi iade sınırlaması açıktır.

V2, v1'in son dönem verisi incelendikten sonra geliştirildi. **Yeni bağımsız/kör test değildir.** V1 modeli ve kaynak kalemleri değişmez; v2 manifesti v1'e bağlıdır. Her iki sürümde gerçek precision/recall `null` kalır.

## Test kanıtı

- **50 odaklı test:** gerçek kaynak ayrıştırma/kanonikleştirme, eksiksiz belge bazında zaman ayrımı, eğitim bağlamının yalıtılması, etiketsiz kalibrasyon, meşru iptal/düzeltme/veri kalitesi ayrımı, global kontroller, kontrollü değişikliklerin doğru sayımı, kaynak/kod/model/politika bütünlüğü, sürüm ve API sınırları, kimlik bağı, CSV formül kaçışı, kör paket alan beyaz listesi, dosya değişince 503 ve kesin fiyatlı karşı kayıt kontrolleri geçti.
- **6 gerçek çıktı testi:** her iki manifest ve ebeveyn bağı, belge nüfusları ve ayrık kimlikler doğrulandı. Kaydedilmiş v1 modelinden bütün son dönem skor/karar/bulguları ve kalem referansları yeniden üretildi. Kaydedilmiş ana model + global kontrollerle v2'nin bütün son dönem sonuçları yeniden üretildi. Yeniden eğitim veya eşik değişimi yapılmadı. Kontrollü sonuçlar ayrı değişiklik kayıtları ve amaçlanan bulgu kodlarından tekrar sayıldı. Toplam süre yaklaşık 104 saniye.
- **Arayüz:** `npm run build` geçti. `npm run lint` geçti; önceden var olan `button`, `badge`, `tabs` Fast Refresh uyarıları sürüyor.
- **Gerçek Edge tarayıcısı:** v1 ve v2 için dönem/kanal, ikinci sayfa, belge kanıtı, doğrudan belge açma, iki CSV çıktısı, 120 kimlikli kör örneklem ve puansız kanıt doğrulandı. 390 px genişlikte taşma yok. Rapor 503 durumuna alındığında eski rapor/kuyruk gizleniyor ve geri açılabiliyor. Tarayıcı hatası ve GET dışı istek yok.
- **Başlangıç maliyeti:** ilk v2 rapor çağrısı eski karşı kayıt indeksinde 29,07 saniye sürdü. Yalnız istenen kaynak anahtarlarını sorgulayan MultiIndex okuyucusu sonrası doğrudan soğuk v2 servis hazırlığı 1,37 saniye ölçüldü. Bu iki ölçümün kapsamı aynı değildir; uçtan uca sabit hız veya SLA iddiası değildir.

Git'e eklenen sekiz dondurulmuş kod dosyasının ve iki toplu raporun byte hash'leri gerçek çıktı manifestleriyle karşılaştırıldı. Windows/Linux satır sonu dönüşümü dondurulmuş kaynakları veya raporları değiştirmeyecek biçimde `.gitattributes` ayarlandı. Kaynak, ağırlık, ham kanıt ve tahmin tabloları Git dışındadır. CI, kaynak/model bulunmayan ortamda tam çıktı testlerini açıkça atlar; yerel tam veri kontrolünün yerine geçmez. Tam CI sonuçları ilgili GitHub PR kontrolünde bulunur.

## Kontrol deneyi ve açık başarısızlık

Dokuz ortak ailede iki sürüm de **640/720** amaçlanan bulgu üretir. Fiyatı iki katına çıkarma ailesi **0/80** kalır. V2'ye ayrı eklenen yeni ürün/uç miktar ailesi **80/80** olur. Yeni payda nedeniyle oluşan toplam 720/800 oranı, eşit deneyde recall artışı olarak sunulmaz. Yapısal senaryolar önceden yazılmış kontrolleri sınar; gerçek şirket hile başarısını ölçmez.

Etiketlenecek örneklem kuyruktan 60 ve dışından 60 belgedir. Henüz bağımsız gerçek etiket toplanmadı. Kaynakta bulunmayan KDV, iskonto onayı, belge görseli, tahsilat, sevkiyat ve mali fiş kontrolleri için ayrı şirket verisi gereklidir.
