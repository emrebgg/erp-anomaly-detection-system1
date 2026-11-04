# Satın alma inceleme masası ve veri aktarımı

Bu kayıt arayüz yenilemesinin tarihsel notudur. Ardından kontrol motoru `procurement_legal_v4` olarak genişletildi: [güncel hastane kontrol ve mevzuat kapsamı](PROCUREMENT_LEGAL_V4.md).

1 Kasım 2026. Bu geliştirme arayüzü ve veri kabulünü yeniler. Kontrol motoru sözleşmesi `procurement_legal_v3` olarak kalır; model, eşik veya eğitim verisi değiştirilmedi.

## Kullanım

1. Ana sayfa satın alma incelemesine açılır. Bir örnek seçin veya **Dosya yükle** ile Excel/JSON aktarın.
2. Kurum ve mevzuat kapsamını gerektiğinde açıp düzenleyin. Belge tamlığı tahmin edilmez.
3. **İncelemeyi başlat** seçilir. Sonuçta bir bulgu seçilip **Değerlendirme**, **Kayıtlar** ve **Mevzuat** sekmelerinde incelenir.
4. **Raporu indir** kanıt raporunu; **Verileri düzenle** hazırlık ekranını açar. Değişiklik veya yeni dosya eski sonucu geçersiz kılar.

Ana menü **İnceleme**, **Veri aktarımı**, **Mevzuat** başlıklarından oluşur. Eski model/araştırma ekranlarının adresleri korunur; bağlantılar **Çalışmalar → Araştırma çalışmaları** içindedir. Deney metrikleri operasyonel bulgulardan ayrıdır. İnceleme modundaki erişim sınırlamaları korunur.

İlk ekranda çalışma örneği ve isteğe bağlı yerel açıklama dışında açık düzenleme alanı yoktur. Sonuç görünümünde formlar kapanır, yalnız seçilen bulgunun ayrıntısı gösterilir. Tüm kontrol listesi, kaynak dökümü ve model karar izi ayrıca açılabilir. Sadeleştirme eksik kanıtı veya hukuki sonuç belirlenmediğini gizlemez.

## Excel ve JSON önizlemesi

`/veri-kaynaklari` sayfasında boş şablon ve dolu sentetik örnek indirilir. Şablonlar sekiz sayfadır: Kullanim, Faturalar, Odemeler, Siparisler, Kabuller, SiparisKalemleri, FaturaKalemleri, KabulKalemleri. Türkçe başlık ve seçenekler açık sözlükle API alanlarına çevrilir. Benzer adla tahmini eşleme yapılmaz.

Kullanim sayfasında denetim tarihi zorunludur; ülke/kurum/kapsam bilinmiyor, tamlık beyanları yanlış varsayımıyla başlar. Boş şablon kayıtların yokluğunu veya uygunluğu kanıtlamaz. Dolu örnek açıkça sentetiktir. Kimlikler metin, miktar/fiyatlar sayı ve tarihler gün olarak saklanır. Formüllü hesaplama şablonun parçası değildir.

`POST /api/procurement-legal/import-preview` tek multipart dosyası alır:

- Excel en fazla 1 MiB, JSON en fazla 256 KiB. Dönüştürülmüş inceleme girdisi de 256 KiB sınırındadır. Ana tablo başına 200, kalem tablosu başına 400 kayıt kabul edilir.
- Açılmış ZIP toplamı 8 MiB ve 150 üyeyle sınırlıdır. XML varlıkları güvenli ayrıştırılır. Formül, dış bağlantı, makro/ekli nesne ve sınırı aşan hücre/satır reddedilir.
- Bildirilen çalışma sayfası boyutu gerçek hücreleri saklayamaz. Başlıksız veya tekrarlayan sütun, fazladan veri ve tanınmayan sayfa sessizce atılmaz.
- Fatura/ödeme/sipariş durumu, fatura kaleminin türü ve kabul kaleminin teslim/iade türü açıkça bildirilir. Sayısal kimlikler ve saat içeren tarihler sessizce düzeltilmez.
- Eksik bağlı kayıt, kısmi aktarım olarak uyarılır; tutar/ürün benzerliğiyle bağlantı kurulmaz. Çıktı, normalleştirilmiş girdi, tablo sayıları, uyarılar ve girdi özetini taşır. Alan hataları sayfa/satır/alan olarak gösterilir.
- Yükleme analiz veya LLM çağrısı başlatmaz. Dosya kalıcı olarak saklanmaz; açıklama yöntemi inceleme ekranında ayrıca seçilir. Hasta verisi gerekmez.

Okuyucu `openpyxl==3.1.5`, XML koruması `defusedxml==0.7.1` kullanır. Şablonlar bundled Artifact Tool ile üretildi; sekiz sayfanın görüntüsü ve çıktı hücreleri kontrol edildi. Excel tarihleri ve sayısal kimlik ayrımı ayrıca yeniden okuma testinden geçti.

## Veri kaynakları

- **Kurum kayıtları:** yeni Excel/JSON aktarım yolu. Varsayılan belge ve kapsam tamlığı yoktur.
- **BPI Challenge 2019:** mevcut yerel açık veri erişilebilir hale getirildi; tekrar indirilmedi. [Yayıncının süreç açıklaması](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/), 76.349 siparişte 251.734 kalem ve 1.595.923 olay belirtir. [Yayıncı kaydı](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), lisans CC BY 4.0. Yerel ham XES'in tamamı, `af63bc687fc4152f2123b05c3af7772b37ef3fce2d3f67f812666c9e356baae7` özeti ve manifest ile karşılaştırıldı. Kaynak değişirse doğrulanmış etiketi kaldırılır. Gerçek hastane veya Türk mevzuatı ihlal etiketi değildir; tutarlar anonimleştirilmiştir.
- **SynB2B / FinRCA:** yeni sade model kuyruğu yalnız özgün tahmin, skor ve kayıt referansını gösterir. Yayıncı cevapları bu API'ye verilmez. Seçilen kayıt, sunucuda yeniden doğrulanan kanıt paketiyle incelemeye aktarılır. Sınıf/eşik korunur; ülke ve eksik belgeler uydurulmaz.

`GET /api/procurement-legal/datasets` kaynak türü ve yerel doğrulama durumunu, `GET /model-cases` cevap etiketi olmayan kuyruğu verir. Veri kaynakları birlikte bir başarı yüzdesine çevrilmez. Yeni model eğitimi veya mevcut benchmark sonuçlarının yeniden adlandırılması yapılmadı.

## Mevzuat durumu

16 resmî dosya ve 23 seçili metin parçası korunur. Mevzuat kütüphanesi doğrulanan hüküm kapsamını ve kalan eksikleri ayrı gösterir. 5018 m.33 için güncel MBS PDF, HTML ve DOCX yolları yeniden denendi. Ücretsiz çalışanın çıplak alan adı için bildirdiği erişim ana oturumdaki indirme ve web okumasında doğrulanamadı; bağlantı sıfırlaması/zaman aşımı sürüyor. HMB 2024 metni 2026 güncel hukuk dayanağı olarak yükseltilmedi.

LLM'nin hukuki gerekçesinin uzman değerlendirmesi ve gerçek kurum etiketi açık kalır. 44 geliştirici senaryosundaki 106 kontrol/12 kaynak politikası beklentisi bu sürümde tekrar karşılandı. Bu set bağımsız kör sınama değildir ve gerçek hastane başarısı göstermez.

## Doğrulama

- 242 ilgili Python testi geçti; bunların 26'sı yeni veri aktarımı, dosya sınırları, veri kaybı, şablon bütünlüğü, veri kökeni ve cevap etiketi sınırları içindir.
- Üretim web derlemesi geçti. Lint hatası ve yeni uyarı yok; üç eski ortak bileşen uyarısı korunur.
- Gerçek Edge / gerçek yerel API: ana sayfa yönlendirmesi, tek bulgu ayrıntısı, kalem kontrolleri, kamu/özel ayrımı, parasal limit, Excel önizleme/hata satırı, indirme, model aktarımı, kaynak arama ve araştırma raporu kontrol edildi.
- Girdi değişince eski sonuç temizleniyor; geç yanıt geri gelmiyor. Bozuk hukuki karar ve tarih doğrulaması yanıtları gösterilmiyor. 390 pikselde yatay taşma ve tarayıcı hatası yok.

Tekrar tarayıcı kontrolü: `cd web` ardından `npm run smoke:procurement -- http://127.0.0.1:8775`.
Önceki iki `smoke-procurement-legal*.cjs` komutu güncel akışa yönlenir.

Ücretsiz OpenCode UX ve mevcut veri kaynağı incelemeleri tamamlandı; dosya okuyucu incelemesi zaman aşımına uğradığı için doğrulama sayılmadı. Uygulama ve test denetimi ana oturumda yapıldı. Ücretli modele geçilmedi. Commit/push veya dış sisteme veri gönderimi yapılmadı.
