# Banka ve ERP ödeme mutabakatı

3 Kasım 2026 · kullanıcı sürümü 1.4.1. Yeni `procurement_payment_v1` modülü, farklı faturalarda ortak banka referansı kullanımını hesap, gerçek banka hareketi ve ödeme dağıtım belgeleriyle birlikte inceler. Önceki tespit motoru, kaynak korpusu, hukuki gerekçe, ihale ve sözleşme modülleri değiştirilmedi.

## Kontroller ve veri anlamı

| Kontrol | Davranış ve sınır |
|---|---|
| Ortak banka referansı | Aynı kurumun farklı faturalarındaki referans tekrarını araştırır. Tek referans ayrı para çıkışı veya mükerrer ödeme kanıtı sayılmaz. Belgeli dağıtım ve farklı hesap/gerçek hareketler mutabıksa referans alarmı üretilmez. |
| Banka tutarı ve dağıtım | Bir banka hareketine bağlanan tamamlanmış ERP ödeme tutarları banka tutarıyla tam ondalık hesapla karşılaştırılır. Farklı para birimleri toplanmaz. |
| Taraf mutabakatı | Banka alıcı kurum/hak sahibi kodları ile fatura tarafları, aynı tüzel kişiye bağlayan referans mevcutsa karşılaştırılır. Kod farkı yanlış kişiye ödeme kararına dönüştürülmez. |
| Fatura toplamı | Ayrı ayrı mutabık banka hareketleri aynı faturayı toplamda fazla ödüyorsa işaret üretir. Taksitler toplamı fatura tutarını aşmıyorsa bu kontrol alarm üretmez. |
| ERP bağlantısı | Tamamlanmış ödeme için açık banka hareketi/dağıtım bağlantısı bulunmadığında kanıt eksikliği gösterir. Referans benzerliğinden otomatik bağlantı kurulmaz. |
| Banka bağlantısı | Tam olduğu bildirilen satın alma banka çıkarımında ERP dağıtımı bulunmayan hareket inceleme adayıdır. Kapsam/tamlık bilinmiyorsa kanıt eksik kalır. |
| İade/ters kayıt bağlantısı | Asıl harekete bağlanamayan iade/ters kayıt görünür kalır. Bağlı iade varsa netleştirme tamamlanmadan ödeme toplamı doğrulanmış sayılmaz. |

Her ERP ödeme satırının tutarı, o faturaya dağıtılan tutardır. **Tek banka transferi birden çok faturaya dağıtılabilir.** Aynı ERP ödeme satırı iki ayrı banka hareketine bağlanamaz; böyle bir durum için ayrı ödeme satırları gerekir. Hesap kodu ile bankanın gerçek hareket anahtarı ayrı alanlardır; referans numarası bunların yerine geçmez.

Örnek: 1.000 TRY banka transferinin 600 ve 400 TRY olarak iki faturaya belgeli dağıtımı alarm üretmez. Aynı dağıtım 900 TRY banka hareketine bağlanırsa 100 TRY fark inceleme adayıdır. Ayrı hesaplardan yapılan iki 600 TRY transfer aynı 600 TRY faturaya bağlanmışsa banka hareketleri tek tek mutabık olsa da fatura toplamı ayrıca işaretlenir.

Yalnız kaydedilmiş, tek alıcılı satın alma borç transferleri desteklenir. Çok alıcılı özet banka partileri, kur dönüşümü ve otomatik iade netleştirmesi yapılmaz. Bekleyen/ters çevrilmiş kayıtlar ayrı ele alınır; aynı anahtarlı bekleyen sürüm, tamamlanmış hareketin ikinci para çıkışı sayılmaz. Faturadan önceki ödeme için avans/kesin ödeme dayanağı istenir. Tamlık beyanı veya referans alanı, belgenin gerçekliğinin doğrulaması değildir.

## Mevzuat ve yerel model

5018 m.33, mevcut kaynak korpusunda işlem tarihleri için doğrulanmış sürüm içermiyor. 03.11.2026 tarihinde resmî konsolide adrese yapılan Windows erişim denemesi de HTTP bağlantı hatası verdi; HMB mevzuat sayfası JavaScript gerektirdi ve tek başına yeni konsolide nüsha sağlamadı. Bu girişimler eski HMB nüshasını güncel kaynak haline getirmedi. [Önceki ayrıntılı kaynak denetimi](5018_SOURCE_AUDIT.md) ve kaynak korpusu korundu.

Bu nedenle yeni modülün bütün sonuçlarında `source_promotion_allowed=false`, `legal_validation=false` ve `confirmed_violation_count=null` kalır. Kamu bütçe kapsamı dışında kalan kurumda bu hüküm uygulanmaz; operasyonel tutar/bağlantı kontrolü yapılabilir. İnceleme adayı ile hukuki aykırılık ayrı tutulur.

Yerel LLM'nin görevi **yalnız belge isteme önceliğidir**. Olgu kimliklerinin tamamı korunur; model yalnız verilen soru numaralarından 1–3 seçim yapabilir. Uygulama bu numaraları bulguya ait gerçek soru kimliklerine bağlar ve bütün olgu kimliklerini kendisi eksiksiz korur. Yeni metin, tutar, mevzuat, dayanak veya hukuki sonuç ekleyemez. Bu görev, önceki sözleşme/ihale modüllerindeki izinli hüküm seçimiyle aynı görevmiş gibi sunulmaz. Model kapalıysa veya yanıt kabul edilmezse kayıt kontrolü ve hesaplanan belge soruları devam eder.

İlk iki gerçek tarayıcı denemesinde yerel model çağrıları `ReadTimeout` ile geri döndü. 1.4.1 içinde modelin uzun olgu/soru kimliklerini tekrar yazması kaldırılıp denetlenen soru numaralarıyla seçim biçimi getirildi; çıktı bütçesi 600 tokenla sınırlandı. Başarısız çağrılar ayrı dosyalarda korundu; ilki: `output/playwright/payment-review/live-attempt-cold-timeout.json`. Soğuk yükleme/ilk istem gecikmesi başarılı seçim sayılmaz. Sonraki denemelerin gerçek çağrı, kabul ve geri dönüş sayıları `output/playwright/payment-review/result.json` içinde ayrıca tutulur.

## Kullanıcı akışı

**Banka / ERP mutabakatı** menüsünde fatura, ERP ödeme dağıtımı, banka hareketi ve bağlantı tabloları bulunur. Her ana tabloda 200; bağlantı tablosunda 400 kayıt sınırı vardır. Mutabakat JSON veya standart satın alma Excel/JSON dosyası yüklenebilir; dosya sınırı 1 MB, normalize aktarım sınırı 400 KB'dır. Standart dosyadan yalnız fatura/ödeme/kurum bağlamı alınır; banka hareketleri ve dağıtım bağlantılarının eklenmesi gerektiği önizlemede açıklanır. Sipariş/kabul/kalem denetimleri mevcut İnceleme ekranında sürer.

İnceleme otomatik kaydedilmez. Kaydetme sırasında ayrı mutabakat kimliği eşleştirilir. Not/durum takibi, yazdırılabilir rapor, yeniden açma ve önizlemeli yedek/geri yükleme desteklenir. Eski dosya yeniden incelemede değiştirilmez. Rapor olguları, kaynak kayıtları, eksik belge sorularını ve hukuki kaynak sınırını birlikte taşır. Yeniden özetlenmiş sahte bir hukuki sonuç veya farklı bağlam kayıt/yedek doğrulamasında reddedilir.

## Doğrulama

- Yeni modül ve mevcut satın alma/kaynak/gerekçe/ihale/sözleşme/masaüstü akışlarında **280 test geçti**: `output/payment-final-regression-tests.log`.
- **50 farklı kontrollü girdi, 50 durum kontrolü**: [girdiler](research/2026-11-03/payment-controls-v1/inputs-and-expectations.json), [rapor](research/2026-11-03/payment-controls-v1/report.json). Beklentiler geliştirici tarafından tanımlandı; bağımsız hukuk etiketi, gerçek kurum başarımı veya precision/recall değildir.
- Karşı örnekler: tek transfer/çok fatura, farklı hesapta aynı referans, taksit sınırı, tamamlanmış/bekleyen sürümler, aynı gerçek hareketin tekrar aktarımı, avans, ters kayıt, para birimi ve taraf eşleştirme eksikleri.
- Web derlemesi ve tip kontrolü geçti; lint hatası yok, önceki üç Fast Refresh uyarısı sürüyor.
- Gerçek Edge kullanıcı akışı geçti: form, tutar ve taraf farkı, belgeli toplu ödeme karşı örneği, kayıt/rapor/yeniden açma, bozuk dosyada girdinin korunması ve 390 px görünüm. `output/playwright/payment-review/result.json` üç gerçek model POST'unu ayrı sayar: iki başarısız zaman aşımı, yeni kısa seçim biçimiyle bir kabul. Kabul edilen çağrı bu donanım/koşullarda yaklaşık 90 saniye model işleme zamanı aldı; bu hız veya hukuk doğruluğu genellemesi değildir.
- Kontrollü çalışma bütünlüğünü yeniden doğrulama: `python -m research_tools.audit_payment_controls verify`.

## Kullanıma hazır dağıtım

[Windows x64 1.4.1 paketi](../output/releases/2026-11-03/satinalma-inceleme-windows-x64-1.4.1.zip) 47.439.510 bayttır. 4.718 dosya manifestle doğrulandı; kullanıcı veritabanı içermez. Temiz çıkarılan kopya kendi çalışma ortamıyla başlangıç kontrolünü geçti. Üç sentetik ödeme mutabakatını ve önceki sürümden iki sentetik sözleşme incelemesini yedekten geri yükleyip raporlarını açtı: [dağıtım doğrulaması](../output/payment-release-verification.json).

Önceki tespit/kaynak/gerekçe/ihale/sözleşme bileşenlerinin 49 Python dosyası 1.3.0 paketiyle birebir aynı: `output/payment-frozen-check.json`. 8780 kullanıcı uygulamasında yeni ekran, yardım/kapsam, kaynak sağlığı ve çalışma alanı sürüm eşleşmesi doğrulandı: `output/payment-user-instance.json`. Geçici 8781 test hizmeti kapatıldı; kullanıcı kayıtları değiştirilmedi. 1.4.0 ara adayı son kullanıcı paketi olarak önerilmez; model seçim biçimi için 1.4.1 kullanılır.

## Sonraki öncelikler

1. Banka ve ERP kaynaklarından alan eşleştirme/aktarım tamlığı araçları; kurum içi hesap ve taraf kodlarının belgeye bağlı yönetimi.
2. 5018 m.33 için yeterli güncel resmî metin ve değişiklik delili; mevcut kaynak eşiğini gevşetmeden ayrı sürümde değerlendirme.
3. İhtiyaç kimliği eksik/farklı alımlarda ürün ve kurum ilişkilerinden bölünme incelemesi; bağımsız ihtiyaç karşı örnekleri.
4. İlan/teklif değerlendirmesi ve teknik şartname için ayrı veri ve kaynak sözleşmeleri; bağımsız etiketli tespit değerlendirmesi.
