# Gerçek BPI gösteriminin kaynak ve hesap doğrulaması

9 Kasım 2026. Bu kayıt, arayüzde gösterilen veri ve gerekçelerin gerçekten
kaynak olaylardan hesaplandığı iddiasını sınar. Hile veya hukuk doğruluğu ölçümü değildir.

## Tam özgün kaynakta sonuç

`full_source_audit.json` son motor dosyası kimliğine bağlıdır.

| Denetim | Sonuç |
|---|---:|
| Özgün XES'te incelenen kalem | 251.734 |
| Özgün XES'te incelenen olay | 1.595.923 |
| Özgün–normalize olay farkı | 0 |
| Altı kontrolün iki uygulaması arasındaki fark | 0 |
| Sayısal olgu veya kaynak olay bağlantısı farkı | 0 |
| Paket örneklemi–özgün kaynak farkı | 0 |
| Birebir doğrulanan paket kalemi / olayı | 87 / 2.082 |

Tam kaynağın bu **altı deterministik kontrolle** taranması 79 inceleme adayı,
210.125 işaretsiz ve 41.530 kapsam dışı kalem verdi. Kontrol sayıları:
mal kabul yokken kapatma 51, mal kabulden önce kapatma 14, fatura girişi
yokken kapatma 3, fatura girişinden önce kapatma 11; diğer ikisi sıfır.
Bu sayılar geçmişteki ML veya daha geniş araştırma kuyruklarının yerine geçmez.

**Arayüz 87 kalemlik amaçlı örneklemi analiz eder:** 27 aday, 48 işaretsiz ve
12 kapsam dışı. Tam veri taraması bu denetim aracında çalıştırılmıştır;
arayüzün 251.734 kalemi taradığı iddia edilmez.

## Kanıt nasıl üretildi?

1. 728 MB özgün XES'in SHA-256 değeri, kaynak ve örneklemdeki sabit değerle
   karşılaştırıldı.
2. Mevcut vektör tabanlı `procurement.analysis.extract`, normalize kaynak
   kayıtlarında yeniden çalıştırıldı. Önceden saklanmış alarm/tahmin dosyası okunmadı.
3. Özgün XES bağımsız döngüyle bütün izleri kapsayacak şekilde okundu.
   Her olayın kimliği, etkinliği, zamanı, kaynağı ve sıra numarası normalize
   kayıtla karşılaştırıldı. Her kalem, arayüzün kullandığı hafif kontrol
   motorundan geçirildi; altı kontrol ve kapsam durumu birebir karşılaştırıldı.
4. Her bulgudaki olay kimlikleri, fark hesabı, sıfır/olay sayıları ve açıklamadaki
   tarihler özgün kayıtlarla sınandı. Kaynakta bulunmayan olay sıfır sayılmadan
   önce kalemin bütün olayları incelendi.
5. Paketteki 87 kalemin bütün alanları ve 2.082 olayı özgün izlerle eşleşti.
6. `2000013508_00001` kaleminin bellekteki deneme kopyasında kapatma zamanı
   kabul zamanına eşitlendi. Yeniden hesapta ilgili sıra bulgusu kayboldu;
   özgün ve paket dosyaları değiştirilmedi.
7. Hazırlama komutu tekrar çalıştırıldı; örneklem aynı SHA-256 ile üretildi.
   Satır sonu biçimi farklı işletim sistemlerinde de aynı dosyayı üretir.
8. Yayıncının çevrimiçi `api.figshare.com/v2/articles/12715853` kaydı yeniden
   okundu. DOI, lisans, dosya boyutu ve yayıncı MD5 değeri yerel dosyayla eşleşti:
   `publisher_source_verification.json`.

Tam kaynak denetimi yaklaşık 143 saniye sürdü. Denetim, motor dosyası çalışma
sırasında değişirse başarı kaydı üretmez.

## Bu turda giderilen görünürlük kusurları

- Sekme değiştirip dönmek, bitmiş sonuçları artık kaldırmaz.
- Dayanak olayları sayısal gerekçenin hemen altında ayrıca görünür; 25 olaylık
  geçmiş sayfalamasının arkasında kalmaz.
- Kayıt yokluğunda bütün geçmiş incelenir; yalnız doğrudan kapatma olayları
  vurgulanır. Bütün sıradan olaylar anomali gibi renklendirilmez.
- Bir günden kısa farklar saniyeyle gösterilir; 1 milisaniye fark “0 gün” olmaz.
- Birden çok bulgu varsa sayı ve ayrı başlıkları görünür.

Gemini 3.8 Flash Medium ile dört dosyada sınırlı salt okunur kod incelemesi
tamamlandı; model kimliği ve başarılı son durum köprüden doğrulandı.
Bu inceleme uzman veri etiketi veya bağımsız hukuk değerlendirmesi sayılmaz.

## Temiz Windows paketi

Yeni arşiv: `output/local-build/releases/Cerno-20261109-dataset-final.zip`.
Dosya kimliği `package_verification.json` içinde; 7.859 üyenin tamamı
manifestle doğrulandı, yeni klasöre çıkarıldı. Kullanıcı veritabanı pakete alınmadı.

Çıkarılan kopyanın kendi Python 3.14 ortamında açılış ve canlı örneklem analizi
geçti. Tam araştırma verisi ve PyArrow bulunmadan aynı sonuç alındı.
Paketin motor dosyası kimliği tam kaynak denetimindeki motorla aynı.

Bu temiz kopyada **10 gerçek tarayıcı kabul adımı** geçti. Özellikle ikinci
olay sayfasına düşen dayanağın üstte görünmesi ve sekme değiştirince seçili
kanıtın kaybolmaması sınandı. Hatalı çağrıdan sonra eski sonuç gösterilmedi;
yeniden deneme gerçek API ile çalıştı. 320/390/768/1440 genişlikler, koyu tema,
girdi/rapor indirme ve durum/akış filtreleri geçti. Harici istek, tarayıcı hatası
ve oluşan kullanıcı kaydı sıfır: `portable_acceptance.json`.

Son durumda **29 Python testi**, **64 arayüz birim testi**, üretim derlemesi
ve kod denetimi başarılı. Taşınabilir kabulün ekran/JSON dosyaları
`output/playwright/dataset-demo-portable` içindedir.

## Tekrar üretim

```powershell
.\.venv\Scripts\python.exe -m research_tools.audit_dataset_demo --output output/tests/full-source-audit.json
.\.venv\Scripts\python.exe -m research_tools.prepare_dataset_demo
.\.venv\Scripts\python.exe -m pytest tests/test_dataset_demo.py -q
```

İlk iki komut büyük özgün kaynağı ve araştırma bağımlılıklarını ister.
Taşınabilir uygulama bunları gerektirmez; pakette yalnız atıflı küçük örneklem bulunur.

İki kontrol uygulaması aynı süreç tanımlarını kullanır. Eşleşmeleri bağımsız
uzman anomali etiketi, nedensellik, precision/recall veya mevzuat ihlali kanıtı değildir.
