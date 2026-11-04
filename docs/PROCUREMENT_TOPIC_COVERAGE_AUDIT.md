# Tez başlığını karşılama denetimi — 2 Kasım 2026

**Sonraki sürüm 1.2.0:** Bildirim aşamasının bir bölümü için onay–tebliğ sırası ve 4734 m.41/3 takvim alt sınırı eklendi. [Yeni modül, veri ve kaynak delili](PROCUREMENT_TENDER_V1.md). Aşağıdaki matris 1.1.0 denetiminin kaydıdır; ilan/teklif değerlendirmesi ve bütün sözleşme yaptırımları için tam kapsam sağlanmış değildir.

**İncelenen başlık:** ERP veya hastane sistemlerinin satın alma süreçlerinde anomalilerin tespit edilmesi ve LLM ile ilgili kanun, yönetmelik ve mevzuata göre gerekçelendirilmesi.

**Sonuç:** Seçili satın alma kontrolleri için çalışan teknik zincir vardır: kayıt → anomali → hesaplanan olgu → işlem tarihindeki hüküm → koşullu uygulama → eksik unsur/alternatif açıklama → kayıtlı rapor. Bu denetimde LLM'nin yalnız anlatım seçmesi eksik bulundu ve dayanak/belge/karşı açıklama seçimiyle genişletildi. Sistem bütün satın alma aşamalarını denetleyen veya kesin hukuki aykırılık kararı veren bir ürün olarak sunulamaz. Bu iki iddia için kapsam ve doğrulama eksikleri sürer.

Yeni kullanıcı sürümü **1.1.0**: [uygulama](http://127.0.0.1:8780), [Windows paketi](../output/releases/2026-11-02/satinalma-inceleme-windows-x64-1.1.0.zip), [kılavuz](../KULLANIM.md).

## Gereksinim–kanıt matrisi

| Başlığın gereği | Karşılama durumu | Somut uygulama ve sınır |
|---|---|---|
| ERP/satın alma verisini kullanma | Çalışıyor; dosya aktarımıyla sınırlı | Excel/JSON, yedi ilişkili tablo; sipariş, fatura, ödeme, kabul ve kalem bağlantıları. Canlı ERP/HBYS bağlantısı yok. |
| Hastane satın almasına özgü değerlendirme | Seçili kontroller çalışıyor | Kamu/özel hastane ayrımı; 22/f ürün–gerekçe üst verisi. Klinik karar ve hasta kayıtları kapsam dışı. |
| Anomali tespiti | Seçili ailelerde çalışıyor | Fatura tekrarı, ödeme farkı, kabul, miktar/fiyat, alacak notu ilişkisi, standart limit, alım bölünmesi işareti, belge ve tarih sırası. |
| Tespit yönteminin açıklığı | Açıkça ayrıldı | Yerel kullanıcı sürümü deterministik kayıt kontrollerini kullanır. Öğrenilmiş modeller ayrı araştırma uygulamasındadır; başarıları yeni hastane dosyalarına aktarılmış sayılmaz. |
| Hangi hükümle ilişkili olduğunu gösterme | Çalışıyor | Kaynak kimliği, kanun/yönetmelik/tebliğ, madde, seçili fıkra metni, resmî dosya ve sürüm delili. Her anomaliye zorla madde atanmaz. |
| Neden olası aykırılık olduğunu gerekçelendirme | Koşullu olarak çalışıyor | Hükmün koşulu, bulgu–hüküm bağlantısı, asıl belgeler doğrulanırsa yapılabilecek değerlendirme, eksik unsur ve karşı açıklamalar birlikte gösterilir. |
| LLM katkısı | Çalışıyor; denetlenen seçim görevi | Yerel LLM izinli dayanakları, belge sorularını ve alternatif açıklamaları önceliklendirir; olgu kimlikleri korunur. Serbest ve bağımsız hukuk görüşü üretimi olarak sunulmaz. |
| Tarih ve kurum kapsamı | Çalışıyor; kaynak boşlukları var | İşlem tarihindeki sürüm esas alınır. Kamu hükümleri her özel/yabancı kayda uygulanmaz. 5018 m.33 güncel zinciri tamamlanmadığı için LLM dayanağına alınmaz. |
| Kanıta kadar izlenebilirlik | Çalışıyor | Olgu kimliği, kaynak kayıt kimlikleri, hüküm parçası ve inceleme kimliği; kaydedilmiş görüntü ve ayrı gerekçe özeti. |
| Son kullanıcı akışı | Çalışıyor | Yerel açılış, yükleme, kaydetme, not/durum geçmişi, arama, rapor, önizlemeli yedek ve eski sürüm dosyaları. |
| Tekrarlanabilir değerlendirme | Çalışıyor; geliştirici kontrolleri | 68 farklı kontrollü girdi, 116 bulgu gerekçesi; gerçek yerel model çağrıları ve ham yanıtları ayrı kaydedildi. Bağımsız hukuk testi değildir. |
| Gerçek kurumda başarı ve uzman hukuk doğruluğu | Ölçülmedi | Erişim yokluğu nedeniyle üretilmiş etiket veya başarı iddiası yok. Yapısal kabul hukuk doğruluğu sayılmaz. |
| Satın almanın bütün alt aşamaları | Karşılanmıyor | Teknik şartname, ilan/teklif değerlendirme, komisyon kararları ve bütün sözleşme yaptırımları otomatik denetlenmiyor. |

## Kontrol–dayanak ayrımı

| Bulgu ailesi | İlgili kaynak | Hukuki yorumun sınırı |
|---|---|---|
| ERP fatura kimliği tekrarı | VUK m.230, seçili bent 1–3 | **Kimlik bağlamı.** Tek belge iki kez aktarılmış olabilir; bu maddeden otomatik ihlal çıkarılmaz. |
| Ayrı ödemelerin fatura toplamını aşması | 5018 m.33 ile ilişki | **Dayanak tamamlanmadı.** Güncel sürüm zinciri eksik; avans/mahsup, banka ve hak sahibi dayanakları ayrıca gerekir. |
| Ödeme öncesi teslim/kabul | 5018 m.33 ile ilişki | Kaynak boşluğu ve özel ödeme usulleri nedeniyle kesin aykırılık sonucu yok. |
| Net kabul ve kısmi kabul | Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik m.2 ve 24 | Uygulanabilir ihale/sözleşme rejimi, kısmi kabul koşulu ve asıl belgeler gerekir; doğrudan temine otomatik uygulanmaz. |
| Aynı ihtiyacın bölünmesi işareti | 4734 m.5/3; Doğrudan Temin Tebliği m.14, seçili fıkralar | Tek ihtiyaç ve eşik altında kalma amacı doğrulanmalıdır. Yedi günlük araştırma penceresi kanuni süre değildir. |
| Standart 22/d limit karşılaştırması | Doğrudan Temin Tebliği m.14; ilgili yıllık limit tebliği | İşlem tarihi, yararlanıcı idare, KDV esası, standart/özel limit kolu birlikte gerekir. 22/f için aynı limit uygulanmaz. |
| Onay ve piyasa fiyat araştırması | Doğrudan Temin Tebliği m.4/2 | ERP referansı eksikliği gerçek belge yokluğuyla aynı değildir; asıl dosya doğrulanmalıdır. |
| Onay–araştırma sırası | Doğrudan Temin Tebliği m.4/2 | Asıl belgeler ve tarih/saat doğrulanırsa koşullu çelişki incelenir. Aynı gün kayıtlarında sıra otomatik belirlenmez. |
| Hastane 22/f ürün–gerekçe ilişkisi | 4734 m.22/1-(f) | Tıbbi ürün adı veya üst veri kodu yeterli değildir; somut ürün ve gerekçe koşulları gerekir. |
| Kalem fiyatı/miktarı; alacak bağlantısı | Hesaplanan mutabakat bulgusu | Yeterli hüküm bağlantısı yoksa **mevzuat eşlemesi yapılmadı** denir; sözleşmesel fark doğrudan kanun ihlali sayılmaz. |

Kaynak dizini [KİK'in resmî mevzuat sayfası](https://www.kik.gov.tr/Mevzuat.aspx?AnaSayfa=true&keyword=4734) üzerinden kontrol edildi; sayfa kanun, uygulama/kabul yönetmelikleri ve tebliğleri ayrı gösterir. Kaynak metinler için uygulamanın sabitlenmiş resmî dosya paketi kullanılır. Dizinin erişilebilir olması, bütün değişiklik zincirlerinin veya bütün mevzuatın güncel olduğunun doğrulaması değildir. Bu geliştirme kaynak paketini veya önceki tarih politikasını terfi ettirmedi.

## Bu denetimde giderilen esas eksikler

1. **LLM yalnız sunum seçiyordu.** Ayrı `procurement_reasoning` katmanı eklendi. Tarih/kapsam bakımından izinli hüküm parçaları, olgular ve koşullu uygulama LLM'ye birlikte verilir. Model; dayanak ve takip önceliği seçer. Yabancı kimlik, başka bulgunun olgusu, eksiltilmiş olgu listesi, bağlamdan ihlal çıkarımı ve kesin sonuç reddedilir. Hata halinde bütün koşulları koruyan model çağrısız gerekçe kullanılır.
2. **Her kaynak aynı hukuki ağırlıkta görünüyordu.** Koşullu aykırılık şüphesi, yalnız bağlam, eksik hukuki dayanak ve mevzuat eşlemesi yok ayrıldı. Operasyonel anomali ile norm ihlali aynı çıktı değildir.
3. **Rapor olgu ve kaynak adresini gösteriyor, uygulama zincirini eksik taşıyordu.** Bulgu–hüküm bağlantısı, koşullu uygulama, ilgili resmî metin, eksik unsurlar, alternatifler ve kayıt kimlikleri rapora eklendi. Eski kayıtların yeni katmanı içeriyormuş gibi gösterilmesi engellendi.
4. **Kapsamın tüm satın alma süreci olduğu sanılabilirdi.** Yardım ekranına desteklenen aşamalar ve otomatik denetlenmeyenler eklendi. Bir toplam “kapsam yüzdesi” uydurulmadı.

## Ölçüm kanıtı ve nasıl okunmalı?

- [Önceden yazılan plan](research/2026-11-02/procurement-topic-acceptance-v1/plan.json), [68 girdi](research/2026-11-02/procurement-topic-acceptance-v1/inputs.json), [kontrol raporu](research/2026-11-02/procurement-topic-acceptance-v1/report.json), [tek tek gerekçeler](research/2026-11-02/procurement-topic-acceptance-v1/contract-results.json).
- 68 girdinin 68'i farklıdır; 116 bulgu gerekçesi 11 pozitif bulgu ailesine yayılır. Örnekler mevcut geliştirici senaryolarından türetilmiş veya yeniden kullanılmıştır. Yeni kurum, bağımsız test veya bağımsız uzman etiketi değildir.
- [Yerel LLM raporu](research/2026-11-02/procurement-topic-acceptance-v1/live-results.json): dört planlı girdide **üç gerçek model POST'u**, üç kabul edilen seçim, sıfır geri dönüş ve bir çağrısız örnek. Onay sırası, tıbbi 22/f ve karma bulguda model izinli dayanakları seçti; yalnız 5018 dayanağı kalan örnekte çağrı yapılmadı. Ham istek/yanıtlar aynı klasördedir.
- Tarayıcı akışında bir ek gerçek yerel model çağrısı yapıldı; bu, onay sırası girdisinin tekrar doğrulamasıdır ve bağımsız vaka sayısını artırmaz. Kayıt: `output/playwright/legal-reasoning/result.json`.
- Geniş ilgili kontrol: `output/topic-regression-tests.log` — **130 test geçti**. Eski motorun ayrıntılı kontrolleri: `output/topic-engine-tests.log` — **177 test geçti**. Son eski dosya/rapor uyumu: `output/topic-final-storage-tests.log` — **17 test geçti**. Bu çalışmaların sayıları aynı deneyin bağımsız örneklem büyüklüğü değildir.
- Gerçek Edge akışları: `smoke-local-application.cjs`, `smoke-local-findings.cjs`, `smoke-legal-reasoning.cjs`. Model seçimi, kayıtlı gerekçe, rapor, eski işlemler, yedek ve 390 px görünüm denetlendi. Ekran görüntüleri `output/playwright/legal-reasoning` altındadır.
- Denetim yeniden doğrulaması: `python -m research_tools.audit_procurement_topic verify`. Yeni çalışma önceki dondurulmuş motor, kaynak, veri ve deney sonuçlarının yerine yazılmadı.
- Son 1.1.0 ZIP'inin 4.691 dosyası manifestle doğrulandı ve temiz klasöre çıkarılan kopya kendi ortamıyla başlangıç kontrolünü geçti. Pakete kullanıcı veritabanı eklenmedi. Dondurulmuş motor/açıklama uygulamasının 28 dosyası önceki paket ve çalışma alanıyla birebir eşleşti. Kayıtlar: `output/topic-release-verification.json`, `output/topic-sealed-check.json`. Çalışan kullanıcı sürümü 8780 adresindedir; test hizmetleri kapatıldı.

**Bu sayılar semantik/hukuki doğruluk, gerçek kurum precision/recall veya mahkeme değerlendirmesi değildir.** İzinli kimliklerden seçim yapılması, seçilen ilişkinin hukuken yeterli olduğunu ispatlamaz. Metin üretimi hesaplanan kanıt ve sürümlü koşul açıklamalarına bağlıdır; modelin bağımsız hukuk muhakemesi başarısı ölçülmedi.

## Başlık tezde nasıl savunulabilir?

Savunulabilir iddia: “ERP ve hastane satın alma kayıtlarında seçili anomali ailelerini tespit eden; olguları işlem tarihindeki resmî mevzuat parçalarıyla ilişkilendiren, yerel LLM ile denetlenen dayanak/takip seçimi yapan ve koşullu gerekçeyi kayıt düzeyinde izlenebilir sunan bir prototip geliştirilmiştir.”

Savunulamayacak iddia: “Bütün ERP/satın alma işlemlerinin hangi kanunu kesin ihlal ettiğini doğru tespit ediyor; gerçek hastanede ve uzmanlarca başarısı doğrulandı.”

Uzman ve kurum verisi beklemeden yapılabilecek sonraki çalışmalar; yeni resmî kaynak sürümlerinin değişiklik zincirini belgelemek, tarih/kapsam ve karşı örnek senaryolarını ayrı sürümde genişletmek, aktarım hatalarını azaltmak ve uzman gerektirmeyen gerçek kullanım görevlerini gözlemlemektir. Gerçek kurum başarısı veya hukuk doğruluğu ancak o değerlendirme gerçekten yapıldıktan sonra iddia edilmelidir.
