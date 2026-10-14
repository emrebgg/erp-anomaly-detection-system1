# 14 Ekim 2026 · ERPsim v4 ve toplantı gösterimi

Bu kayıt, aynı günün [v2/v3 doğrulama kaydına](VALIDATION_2026-10-14.md) ek bir geliştirme iterasyonudur. Önceki deneylerin modelleri, kaynak kodları ve sonuçları değiştirilmemiştir.

## Deney ve sonuç

ERPsim muhasebe belgesi pilotunda v2/v3'ün beş sabit sınıflandırıcı çıktısından 12 ortalama/maksimum birleşimi oluşturuldu. Yeni sınıflandırıcı eğitilmedi. Üç geliştirme katının her birinde beş ebeveyn modeli, kendi dondurulmuş özellik referanslarıyla tekrar çalıştırıldı: **15 uygulama, bütün OOF skorlarında sıfır fark**. Bu bir yeniden tahmin kontrolüdür; önceki v3'ün bağımsız yeniden eğitim denetimi ayrı kayıtta kalır.

Geliştirme seçimi, eşikler, bağımlılıklar ve birleşim tanımı stres koşularına geçilmeden donduruldu. Sonraki `fraud_3` ve `normal_1` uygulamalarındaki beş ebeveyn skorunun tamamı ebeveyn tahmin dosyalarıyla `1e-12` toleransta eşleşti. Seçim yalnız OOF geliştirme verisinden gelir; stres sonuçlarına göre daha iyi görünen başka aday etkinleştirilmemiştir.

| Seçilen `four_max` | Belge | Pozitif | TP | FP | FN | Precision | Recall | AP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| OOF geliştirme | 32.558 | 18 | 13 | 12 | 5 | %52,00 | %72,22 | 0,47024 |
| Önceden görülmüş `fraud_3` | 10.207 | 14 | 7 | 2 | 7 | %77,78 | %50,00 | 0,71235 |
| Negatif `normal_1` | 17.087 | 0 | 0 | 3 | 0 | Yorumlanmaz | Ölçülmez | Ölçülmez |

Önceki seçilmiş v3'e göre OOF precision/F1 düştü, recall/AP arttı. Stres koşusundaki TP/FP/FN sayıları aynı kaldı; AP `0,55324 → 0,71235` oldu. Önceki oldadvanced OOF seçimine göre F1/AP/TP kapısı geçildi. Precision ve recall'ın birlikte %90 olması hedefi **sağlanmadı**. Geçiş kapısı üretim onayı değildir; varsayılan eski ERPsim ekranı v1 olarak kalır.

Veri yayıncının SAP ERPsim oyun simülasyonudur. `fraud_3` önceden görülmüştür; OOF seçimi bağımsız başarı ölçümü değildir. Burada gerçek şirket precision/recall, yeni kör test veya Türk mevzuatı ihlali iddiası yoktur. Yöntem, bütün adaylar ve senaryolar: [ERP_SIM_FUSION_V4.md](ERP_SIM_FUSION_V4.md).

## Kaynak ve ölçüm bağı

Analiz kimliği: `39d1bade66d59ae09658a4323da1d431f5aebabd27d7d9879cd412e83a860726`.

Yayınlanan metadata, tamamlanan yerel dosyaların aynı byte'larla kopyasıdır: [plan](docs/benchmarks/erpsim_fusion_v4/plan.json), [freeze](docs/benchmarks/erpsim_fusion_v4/freeze.json), [rapor](docs/benchmarks/erpsim_fusion_v4/report.json), [manifest](docs/benchmarks/erpsim_fusion_v4/manifest.json), [geliştirme seçimi](docs/benchmarks/erpsim_fusion_v4/development_selection.json), [yeniden tahmin kaydı](docs/benchmarks/erpsim_fusion_v4/development_replay.json). Ham kaynaklar, etiket satırları, tahmin parquet'leri ve modeller Git dışındadır. Manifest bu özel yerel dosyaları da listeler; metadata kopyası çalıştırılabilir model paketi değildir.

API her rapor/örnek/kanıt isteğinden önce dosya byte'larını yeniden doğrular. v4 kaynak bağı, ebeveynlerin kaynak/kod ve model/çıktı bağımlılıklarını kapsar. Aynı bağımlılıkların her bileşen kanıtında tekrar hash'lenmesi kaldırıldı; bütünlük kontrolü için dosya zamanı veya önbellek varsayımı kullanılmaz. Hatalı bütünlükte API 503 döndürür ve önbellekteki sonuçları sunmaz. Tanınmayan model 422, tanınmayan belge 404 olarak kalır.

## Toplantı ekranı

`/hoca-demo?version=v4` kapsam, ölçüm ve tek belge kanıtını üç adımda gösterir. TP/FP/FN/TN sayıları, model kararı ve yayıncı etiketi ayrıdır. Bileşenlerin kendi eşik/alarmları ve maksimuma katkı veren satırlar incelenebilir. Kaynak sütunları model girdileriyle birlikte açılır; skorlar kalibre edilmiş hile olasılıkları veya nedensel açıklama değildir.

%90 hedefi ile önceki modele göre geliştirme kapısı ayrı gösterilir. Aynı URL'nin eski yanıtı tarayıcıda kalmış olsa bile yeni istek hata verirse ilgili sonuç/kanıt gizlenir. Bu davranış ayrıntılı ERPsim sayfasında da uygulanır. Dar ekranda büyük tablolar kendi kapsayıcısında kayar; 390 px sayfa genişliği korunur.

## Doğrulama

Sabit birleşim formülleri, eksiksiz belge eşleşmesi, sınır/eşik kararları, ebeveyn kanıtı ve gerçek paket seçimleri ayrı testlerle kontrol edildi. Ham etiketlerden belge paydaları yeniden üretildi; 17.087 negatif belgenin tamamı korunuyor. Değiştirilmiş çıktı testi ayrı kopyada yapılır; dondurulmuş dosyalar değiştirilmez.

API sözleşme testleri: **8 geçti**. Gerçek `ErpsimReview` public yöntemleri ve yalnız sentetik test verisiyle, yöntem çağrısı başına tek kontrol, bütünlük hatasında 503 ve eski veri sızıntısı olmaması, kurtarma ve 422/404 davranışı doğrulandı. Test okuyucu kurulumunu taklit eder; gerçek ilk açılıştaki v4/ebeveyn yükleme ve başlangıç doğrulamaları bu çağrı sayımına dahil değildir. Sıcak isteklerde kurulan okuyucu korunur ve her yanıttan önce tekrar doğrulanır.

Arayüz derleme ve lint geçti. Lint, önceden var olan üç ortak UI dosyasındaki Fast Refresh uyarılarını bildirir; yeni toplantı sayfasında uyarı yoktur.

Son odaklı yerel kontrol **82 test geçti**: birleşim formülleri, gerçek v4 paketinin beş kontrolü, v1/v2/v3 API uyumluluğu, kanıt sözleşmeleri ve dosya doğrulaması dahil. Korumalı ortamda TestClient aşaması takıldığından bu koşu sonlandırılıp yerel ağ kısıtı dışında tekrarlandı; ikinci koşu 12,05 saniyede geçti. Yeni bir veri seçimi veya eğitim yapılmadı.

Gerçek Microsoft Edge tarayıcı kontrolü geçti: **12 aday, 48 sonuç sayfası, 75 API GET ve 28 bileşen kontrolü**. Arayüzden TP/FP/FN/TN örnekleri açıldı; v3/v4 geçişi, kendi eşikleriyle ebeveyn bayrakları, ham kaynak sütunları ve maksimum/ortalama kararları kontrol edildi. **390 px** mobil sayfada taşma yok. Tarayıcı hatası ve GET dışı istek yok. Dar kapsamlı sahte GET 503 yanıtlarıyla önbellekteki rapor/örneklerin gizlenmesi ve kanıt hatası ayrıca geçti. Kaynak/model dosyaları değiştirilmedi.

Yerel görüntüler `outputs/teacher-demo-desktop.png` ve `outputs/teacher-demo-mobile.png` altında incelendi. Görüntüler ve test çıktıları Git dışındadır. Temiz CI klonu ham veri ve ağırlıkları içermez; gerçek paket kontrollerinin atlanması bağımsız veri doğrulaması yerine geçmez.

İlk temiz Linux CI koşusunda yeni sentetik kanıt testinin dosya okuyucusu Windows yol ayracını varsaydığı için dört test başarısız oldu. Test taklidi `Path(path).name` kullanacak şekilde düzeltildi. Deney kodu, model paketi ve sonuçlar değişmedi; beş ilgili servis testi yerelde tekrar geçti. Güncel temiz CI durumu [PR #8](https://github.com/Wrindzler/erp-anomaly-detection-system1/pull/8) üzerindedir.
