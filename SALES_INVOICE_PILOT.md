# Satış faturası pilotu · System 1

Bu pilotun araştırma sorusu: **Bir işletmenin satış faturası/iptal kalemlerinde, ürün geçmişi ve belge tutarlılığı kullanılarak hangi işlemler kaynak kanıtıyla incelemeye ayrılabilir?** Bütün ERP, üretim, satın alma veya ödeme sahteciliği başarısı hedefiyle ölçülmez.

**Varsayılan sürüm v2 geliştirme karşılaştırmasıdır.** V1 korunur ve ekranda seçilebilir. V1 son dönemi incelendikten sonra yeni ürünlerdeki uç değer boşluğu ve dakika düzeyinde zaman farkları için v2 hazırlandı; v2 yeni kör test değildir. Gerçek precision/recall iki sürümde de bilinmiyor.

**V3 fiyat araştırması ve uzman ölçüm aracı eklendi.** Fiyat seviyeleri ve CatBoost Quantile modelleri dört sabit inceleme bütçesinde karşılaştırıldı. %1 bütçede iki kat fiyat açığı kapanmadı; v2 varsayılan kaldı. Ayrı 80 kaynak faturada 800 fiyat değişimi ve iki uzman/üçüncü hakem akışı: [v3 yöntem, sonuç ve çalıştırma](SALES_PRICE_CONTEXT_V3.md). V3 ekranda seçilebilir; gerçek precision/recall hâlâ bilinmiyor.

Gerçek çıktı yeniden üretimi, API/tarayıcı kontrolleri ve açık başarısızlıklar: [15 Ekim satış doğrulama kaydı](VALIDATION_2026-10-15_SALES.md).

| Ölçüm | V1 | V2 |
|---|---:|---:|
| Aynı son dönem belge sayısı | 9.441 | 9.441 |
| İnceleme adayı | 1.009 | 1.074 |
| V1'e göre eklenen / kaldırılan aday | — | +68 / −3 |
| Aynı 9 kontrollü ailede amaçlanan bulgu | 640 / 720 | 640 / 720 |
| Ek yeni ürün/uç miktar ailesi | değerlendirilmedi | 80 / 80 |
| İki kat fiyat değişimi ailesi | 0 / 80 | 0 / 80 |

Son dönem satırlarının **%67,33'ünde** yeterli ürün geçmişi vardır. V2 şirket geneli kontroller bu boşluk için ek bir inceleme kanalıdır; ürün bazında geçmiş üretmez. Yeni ailenin eklenmesiyle oluşan toplam **720/800** sonucu, v1'in **640/720** sonucuna eşit paydada recall artışı diye sunulmaz. Değiştirilmemiş gerçek belgelerdeki aday oranı gerçek yanlış pozitif oranı değildir.

Somut kaynak örneği `581483`: ürün `23843`, miktar **80.995**, birim fiyat **2,08 GBP**, 9 Aralık 2011 09:15. Üründe eğitim geçmişi yetersiz olduğu ve IsolationForest eşiği aşılmadığı için v1 bu belgeyi kaçırdı. V2, şirket genelinden öğrenilen büyüklük sınırlarıyla incelemeye alır. `C581484` aynı müşteri/ürün/fiyat ve zıt miktarla 09:27'de kayıtlıdır. Kaynak açık bir asıl belge referansı vermediğinden bu **olası karşı kayıt**dır; doğrulanmış düzeltme, iade tamamlanması veya hile kararı değildir. Sonradan oluşan bu kayıt, yalnız veri sonu itibarıyla geriye dönük incelemede gösterilir.

## Kaynak ve doğru kapsam

[UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), Birleşik Krallık merkezli gerçek bir çevrim içi perakendecinin 1 Aralık 2009–9 Aralık 2011 işlem satırlarıdır. Çok sayıda müşteri toptancıdır. Yayıncı: Daqing Chen; DOI: [10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D); lisans **CC BY 4.0**. Kaynak anonim ticari işlem kaydıdır; fabrika veya Türkiye şirketi değildir.

Kaynak alanları: belge numarası, ürün kodu/açıklaması, miktar, birim fiyat (GBP), zaman, müşteri ve ülke. `C` öneki yayıncı açıklamasında iptali gösterir. İptal, iade ve negatif miktar gerçek ticari akış olabilir; bunlar anomali/hile etiketi değildir.

| Kaynak işlemi | Sonuç |
|---|---:|
| Yayıncı toplamı, iki Excel sayfası | 1.067.371 satır |
| Sayfalar arasında birebir aynı tam belge | 1.088 belge |
| Bu tam kopyalardan çıkarılan satır | 22.523 satır |
| Analizde kalan | 1.044.848 satır / 53.628 belge |

Tam belge kopyaları karşılaştırılırken satır çokluğu korunur. Aynı fatura içindeki tekrarlanan satırlar silinmez. Sayfalar arasında aynı numarada farklı içerik bulunursa işlem durur. Faturadaki tekrar eden ürün kodu, mükerrer fatura kanıtı sayılmaz.

İndirilen arşiv 45.622.418 byte; SHA-256:

```text
572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb
```

Her yeni hazırlama, bu hash ile doğrulanan çalışma kitabını yeniden ayrıştırır. Değiştirilebilir yerel Parquet/JSON önbelleği kaynağın yerine geçmez. Excel formülleri çalıştırılmaz; kaynak OOXML alanları okunur. Ek Excel kütüphanesi veya LLM anahtarı gerekmez.

## Model ve kontroller

- **Ürün bağlamı:** yalnız eğitim dönemindeki pozitif miktar/pozitif fiyatlı ticari ürün satırlarından referans öğrenilir. En az 20 gözlem gerekir. Posta, indirim, manuel düzeltme gibi özel ürün kodları ticari ürün fiyatıymış gibi karşılaştırılmaz. Ürün kodu için kaynakla uyumlu `^[0-9]{5}[A-Za-z]*$` koşulu kullanılır.
- **Fiyat sapması:** referans fiyatın en az 5 katı veya en fazla beşte biri, inceleme bulgusu üretir. Referans, log fiyatların medyanının üstelidir. Promosyon ve gerçek fiyat değişimi de uyarı üretebilir.
- **Miktar sapması:** miktar hem ürün medyanının en az 10 katı olmalı hem eğitim miktarlarının 99,5. yüzdelik sınırını aşmalıdır. Bu, toptan satışlarda gereksiz uyarıyı azaltan bir önlemdir; yanlış alarm oranını kanıtlamaz.
- **Belge tutarlılığı:** tek belge numarasında farklı müşteri/ülke/zaman; iptal numarasında pozitif miktar; sıradan ticari ürün satırında negatif fiyat. Bunlar kaydın incelenmesi için gerekçedir, hukuki hüküm değildir.
- **Düzeltme bağlamı:** kaynakta gözlenen `A` öneki ve `Adjust bad debt` açıklaması birlikte ele alınır. Yalnız `A` harfinden yayıncı tarafından tanımlanmış belge türü çıkarılmaz. İptal, hizmet ve tanınan kötü alacak düzeltmesindeki negatif fiyat otomatik yapısal hata sayılmaz.
- **IsolationForest:** tam belge üzerinden tutar, kalem/ürün sayısı, miktar işaretleri ve belge düzenini sıralar. Model 42 tohumu ile sabittir. İstatistiksel eşik yalnız kalibrasyon döneminin 99,5. yüzdeliğinden alınır.
- **Veri kalitesi:** eksik müşteri, sıfır fiyat, aynı iş alanlarına sahip satır tekrarı ayrı inceleme notudur. Tek başına otomatik yapısal anomali kabul edilmez.

V2 ekleri: yalnız eğitim döneminden şirket geneli miktar **99,9. yüzdelik = 576 adet** ve mutlak kalem değeri **99,95. yüzdelik ≈ 1.142,56 GBP** öğrenilir; sıkı `>` koşulu uygulanır. Bunlar ticari limit veya hukuki eşik değildir. Meşru toptan satış ve iadeler de uyarı üretebilir. Aynı takvim gününde beş dakikayı aşmayan satır zaman farkı tek başına yapısal alarm olmaktan çıkarılır. Beş dakika toleransı kaynakta belirtilmiş gerçek değil, incelenmiş veri sonrası v2 yöntem tercihidir. Asıl model ve ürün referansları yeniden eğitilmez; v1 çıktıları ve hash'leri korunur.

Yeni üründe yeterli geçmiş yoksa referans ve oranlar `null` döner; geçmiş varmış gibi değer üretilmez. Kuyruk skoru olasılık değildir; yapısal ve ürün bağlamı uyarıları sıralama önceliği alır. Her adayın ham satırı, geçmiş destek sayısı, referans değeri ve bulgu gerekçesi gösterilir.

## Zaman ayrımı ve deney disiplini

| Bölüm | Tarih | Satır | Belge |
|---|---|---:|---:|
| Eğitim | 1 Aralık 2009–30 Kasım 2010 | 502.938 | 27.728 |
| Kalibrasyon | 1 Aralık 2010–31 Ağustos 2011 | 320.705 | 16.459 |
| Son dönem incelemesi | 1 Eylül–9 Aralık 2011 | 221.205 | 9.441 |

Bir belgenin kalemleri karşı taraflara bölünmez. Sınır aşan belge bulunursa işlem durur. Ürün referansları ve model eğitimden öğrenilir; istatistiksel eşik kalibrasyondan alınır. Kaynakta etiket olmadığından kalibrasyon, doğrulanmış normal kayıtlar üzerinde yanlış alarm kalibrasyonu değildir. Son dönemden veya enjekte edilmiş olaylardan model/eşik öğrenilmez. Eğitim bölümü skorları bağımsız değerlendirme değildir.

Model, politika, deney planı ve kod hash'leri son dönem skorlanmadan önce `freeze.json` içine yazılır. Sonuç dosyaları, gerçek kaynak, model ve uygulanan kodlar manifest ile bağlanır. API bütünlüğü her çağrıda doğrular; dosya değişirse sonuç sunmayı durdurur. Bu, yerel dosya tutarlılığı kontrolüdür; kriptografik dış imza veya yayıncı tarafından sonuç onayı değildir.

## Gerçek kuyruk ile kontrollü deneyi ayırma

Gerçek şirket kuyruğundaki aday sayısı **tespit edilmiş gerçek anomali sayısı değildir**. Yayıncı gerçek hile/anomali etiketi vermediğinden `real_precision=null` ve `real_recall=null` kalır.

Kontrollü deney, gerçek son dönem belgelerinin kopyalarına dokuz ailede 80'er değişiklik ekler: yüksek/düşük fiyat, yüksek miktar, negatif fiyat, müşteri/ülke/tarih çelişkisi, iptal işareti çelişkisi ve zorlayıcı iki kat fiyat değişimi. Model/eşik değişmez. Değiştirilmiş satırlar gerçek kuyruğa eklenmez.

Başarı için **amaçlanan yeni bulgunun** üretilmesi gerekir. Önceden var olan ilgisiz bir alarm isabet sayılmaz. Aynı başlangıç belgesi farklı ailelerde kullanılabilir; bunlar 720 bağımsız şirket vakası değildir. Değiştirilmemiş kontroller uzman tarafından normal diye doğrulanmadığı için kontrol uyarı oranı gerçek yanlış pozitif oranı diye adlandırılmaz. Yapısal kontrollerde yüksek başarı, önceden tanımlı kontrollerin çalıştığını gösterir; öğrenilmiş hile tanıma başarısı değildir.

İki kat fiyat değişimi mevcut beş kat fiyat eşiğinin altındadır. Bu ailenin kaçırılması özellikle görünür tutulur: bilinen alanlardan her kasıtlı değişikliği ayırt etmek mümkün değildir. Önce/sonra örnekleri ve kaçırmalar ekranda gösterilir. Genel gerçek precision/recall üretmek için bu sentetik hedefler kullanılmaz.

## Hocaya 5 dakikalık gösterim

1. [Satış faturalarını açın](http://127.0.0.1:8000/satis-faturalari). Tek departman, tek şirket ve gerçek ama etiketsiz kaynak kapsamını söyleyin.
2. Son dönem kuyruğundan bir fiyat/miktar adayı seçin. Ürün referansı, destek sayısı ve kaynak fiyat/miktarı karşılaştırın. Uyarının inceleme talebi olduğunu söyleyin.
3. İptal/düzeltme ve veri kalitesi ayrımını gösterin. İadenin veya çoklu ürün satırının otomatik hile olmadığını açıklayın.
4. Belge numarası alanına `581483` yazıp açın. V1'deki kaçırmayı, v2 uç miktar bulgusunu ve 12 dakika sonraki olası karşı kaydı karşılaştırın. Sonra ayrı kontrollü tabloda güçlü değişiklik ile kaçırılan iki kat fiyat değişimini gösterin. Gerçek şirket recall'ı iddiasında bulunmayın.
5. Bağımsız uzman değerlendirmesi için hem kuyruktan hem dışından 60'ar belge seçildiğini anlatın. İstenen destek: şirketten izinli yeni satış faturası/fiş alanları, iki bağımsız uzman ve çelişkili kararların uzlaştırılması.

Kör örneklemde skor, adaylık, tabaka ve hesaplanmış ürün referansları gösterilmez. CSV şablonuna `anomaly`, `normal`, `uncertain` veya `unassessable` kararı, denetçi ve gerekçe yazılabilir. Aynı uygulamanın diğer ekranları skor gösterdiğinden gerçek araştırmada ayrı inceleme oturumu gerekir. Yalnız bu sekiz alanla doğru fiyatı/iş gerekçesini doğrulamak çoğu vakada mümkün olmayabilir; belirsiz veya değerlendirilemez kayıtlar zorla normal/anomali yapılmaz. Sözleşme, fiyat listesi, sipariş ve düzeltme gerekçesi gibi bağımsız kanıtlar ayrıca istenir. Örnekleme ağırlıkları ve değerlendirilebilirlik oranı hesaba katılmadan genelleştirilmiş precision/recall yayımlanmaz. Bu sürüm şablon hazırlar; bağımsız etiket toplanmış veya gerçek metrik hesaplanmış değildir.

## Tekrar üretim

Depo kurulumunun ardından, kök dizinde:

```powershell
.venv\Scripts\python.exe -X utf8 -m sales_invoices.pipeline
.venv\Scripts\python.exe -X utf8 -m sales_invoices.pipeline_v2
.\run_web.ps1 -Rebuild
# http://127.0.0.1:8000/satis-faturalari
```

İlk komut yaklaşık 45,6 MB arşiv indirir ve tüm kaynağı işler. İkinci komut dondurulmuş v1'e bağlı v2 çıktısını üretir. Aynı tamamlanmış sürüm tekrar çağrıldığında model eğitilmez; dondurulmuş sonuç doğrulanır. Eksik veya değiştirilmiş bir sürüm üstüne yazılmaz. Yeni araştırma için ayrı çıktı dizini/sürümü kullanılır; API varsayılanı `outputs/sales_invoices_v2`, `version=v1` seçimiyle önceki sürümdür. V2'nin çalışması için v1 kaynakları ve çıktıları korunmalıdır.

```powershell
.venv\Scripts\python.exe -X utf8 -m pytest tests/test_sales_invoice_detector.py tests/test_sales_invoice_ingest.py tests/test_sales_invoice_integrity.py tests/test_sales_invoice_controlled.py tests/test_sales_invoice_api.py tests/test_sales_invoice_artifacts.py -q --basetemp outputs/pytest_sales
cd web
npm run lint
npm run build
node e2e/smoke-sales-invoices.cjs
```

Gerçek kaynak, model, satır kanıtları ve tahminler Git dışındadır. `docs/benchmarks/sales_invoices_v1` ve `sales_invoices_v2` yalnız toplu sonuç/plan kayıtları içerir. Kaynak/model bulunmayan CI ortamında gerçek çıktı testleri açıkça atlanır; bu atlama tam veri üzerinde test yapılmış anlamına gelmez.

## Sonraki veri ihtiyacı

Fatura/fiş görseli ve OCR, iskonto yetkisi, KDV hesapları, mali belge toplamı, gerçek mükerrer tahsilat, sevkiyat mutabakatı ve muhasebe bağlantıları için bu alanları içeren yeni şirket verisi gerekir. Mevcut yabancı perakende kayıtları Türk mevzuatı ihlali diye etiketlenmez. Gerçek uzman etiketleri olmadan daha fazla model denemek, yüksek gerçek precision/recall göstermez. System 2, doğrulanan System 1 kanıtlarını gerekçelendirecek sonraki katmandır.
