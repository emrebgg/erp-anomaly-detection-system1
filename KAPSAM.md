# İlk aşama: etiketli satıcı fatura ve işlem anomalileri

**Güncel V3:** aynı üreticiden üç eğitim ve iki kalibrasyon ağı, yalnız orijinal ilk 60.000 eğitim kaydıyla birlikte kullanıldı. Beş ayrı yeni test ağının 500.000 kaydında P=%90,37 / R=%93,48; aynı kayıtlardaki V2'ye göre net 487 TP ve 238 FP artışı. T2 recall=%78,27; 326 T2 pozitif hâlâ kaçırılıyor. İki test ağında P %90'ın altında; gerçek şirket veya farklı üretici başarısı ölçülmedi. Ana arayüz üç sayfadır; diğer deneyler arşivde. [Tek çalışma notu](docs/ANA_CALISMA.md), [V3 yöntem ve sonuçlar](docs/SYNB2B_AUGMENTATION_V3.md).

**Güncel karar · uzman etiketleyici yok:** ana ölçüm hazır yayıncı etiketli SynB2B verisindedir. Satıcı faturalarının tutar/vade/hesap/tekrar örüntüleriyle sınırlandırılır; siparişten mal kabulüne bütün satın alma sürecini kapsadığı iddia edilmez. Orijinal 100.000 işlem dış yayıncı etiketlidir; ek 500.000 kayıt ve etiketi aynı sabit yayıncı üreticisinden üretilmiştir. İkisi de sentetiktir. BPI 2019 gerçek ama etiketsiz olduğundan ek süreç gösterimi olarak kalır. Yeni şirket verisi veya uzman etiketinin temin edilmesi bu ilk sentetik deneyin önkoşulu değildir; gerçek şirket başarısı iddiası için ayrıca bağımsız doğrulama gerekir. [Ana çalışma ve hoca cümlesi](docs/ANA_CALISMA.md).

## Önceki satış pilotu ve fatura deneylerinin kaydı

**Fatura ilişkileri V2 eki:** model/eşik dondurulduktan sonra aynı yayıncı üreticisiyle oluşturulan beş yeni sentetik ağda 500.000 işlem / 7.500 pozitif değerlendirildi: **%93,00 precision / %87,71 recall**, 6.578 TP / 495 FP / 922 FN. V1'e göre 536 ek pozitif ve 148 ek yanlış alarm; yakın tutarlı tekrar recall'u %28,27'den %60,87'ye çıktı. Gerçek şirket/satış etiketi veya %90 recall başarısı değildir. [Protokol ve sınırlar](docs/INVOICE_PAIR_CONTEXT_V2.md), [V2 ekranı](http://127.0.0.1:8000/etiketli-faturalar?version=v2).

**16 Ekim 2026 etiketli değerlendirme eki:** temel fatura kontrolleri için dış kaynağın 50 sentetik, doğru yapılandırılmış örneği; model ölçümü için 100.000 yayıncı etiketli sentetik B2B işlem kaydı eklendi. [Etiketli fatura deneyi](http://127.0.0.1:8000/etiketli-faturalar) bu iki kanıtı ayrı gösterir. Modelin zaman-sonrası test sonucu %98,59 precision / %91,24 recall; yakın tutarlı tekrar faturalar %30,65 recall ile zayıftır. Temel kontrollerin V2 sonucu aynı 50 örnekte geliştirilmiş uygunluk ölçümüdür; bağımsız test değildir. Bu kaynaklar gerçek şirket satış departmanında doğrulanmış başarı veya Türk mevzuatı doğrulaması sağlamaz. Aşağıdaki gerçek UCI satış pilotu ve etiket yokluğu değişmez. [Yöntem ve kaynak araştırması](docs/LABELED_INVOICE_BENCHMARK.md).

Güncel ek araştırma: [v3 fiyat bağlamı ve iki uzmanla değerlendirme](SALES_PRICE_CONTEXT_V3.md). Eski iki kat fiyat ailesinde birincil bütçede başarı artışı doğrulanmadı; v2 varsayılan kalır, v3 ayrı araştırma görünümüdür.

**15 Ekim 2026 kapsam kararı:** güncel ana pilot, bir şirketin satış departmanındaki fatura kalemleri ve iptal kayıtlarıdır. Bütün ERP sistemi veya kart ödeme sahteciliği ana hedef değildir. Yeni ekran: [Satış faturaları](http://127.0.0.1:8000/satis-faturalari). Yöntem, çalıştırma ve toplantı akışı: [SALES_INVOICE_PILOT.md](SALES_INVOICE_PILOT.md).

İlk kaynak, [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) içindeki gerçek bir çevrim içi perakendecinin 2009–2011 işlem satırlarıdır. Kaynak 1.067.371 satır içerir. İki çalışma sayfasında birebir aynı tam faturalar birleştirildikten sonra 1.044.848 satır ve 53.628 belge kalır; fatura içindeki tekrarlar korunur. Şirketin birçok müşterisi toptancıdır; kaynak fabrika veya Türkiye şirketi değildir.

Değerlendirme birimi **tam fatura/iptal belgesi**; kanıt birimi kaynak kalemidir. Ürün, miktar, birim fiyat, müşteri, ülke ve zaman alanları birlikte incelenir. Ürün geçmişinden fiyat/miktar sapmaları, belge başlığı tutarsızlıkları ve kaynağa uygun veri kalitesi sinyalleri gösterilir. İade/iptal, toptan miktar, sıfır fiyat veya satır tekrarı tek başına hile kabul edilmez.

Kaynakta gerçek anomali etiketi yoktur. Gerçek precision/recall **bilinmiyor**. Ayrı kontrollü değişiklik deneyinde amaçlanan bulgunun bulunma oranı hesaplanır; bu, gerçek fraud recall olarak sunulmaz. Gerçek başarı değerlendirmesi için hem adaylardan hem kuyruk dışından bağımsız uzman etiketi ve yeni şirket/dönem verisi gerekir.

Fatura görseli, mali belge toplamı, KDV, iskonto/onay, tahsilat, sevkiyat, muhasebe fişi ve belge bağlantıları bu kaynakta yoktur. Bunlara ilişkin kontroller, fiş/fiş görüntüsü analizi ve Türk mevzuatı gerekçelendirmesi henüz doğrulanmış kapsam değildir. System 2/LLM, tespit bulgularını ve kanıtlarını açıklamak için sonraki aşamadır.

Hocaya kapsam cümlesi: “Öneriniz doğrultusunda ilk aşamayı satış departmanının fatura ve iptal kayıtlarıyla sınırlandırdık. Gerçek satış verisinde ürün fiyatı, miktarı ve belge tutarlılığını inceleyen System 1 prototipi kurduk. İnceleme adaylarını kaynak satırlarıyla gösteriyoruz; gerçek başarıyı uzman etiketleriyle ölçmeyi planlıyoruz. Sonraki aşamada şirketin fatura, fiş ve mevzuat alanlarını ekleyeceğiz.”

## Önceki muhasebe pilotunun tarihsel kapsamı

Aşağıdaki açıklamalar önceki muhasebe deneylerinin kaydıdır; güncel satış pilotuyla aynı veri, belge türü veya başarı ölçümü değildir.

Önerilen çalışma başlığı: **ERP muhasebe fişlerinde bağlam ve kayıt ilişkileriyle anomali tespiti**.

13 Ekim etiketli kaynak ekinde SAP IDES'in satın alma muhasebe/değişiklik satırları ayrıca değerlendirildi. Bu ayrı deneyin birimi kaynak satırı, etiketi yayıncı `Fraud (2. Label)` değeridir; aşağıdaki ana fiş değerlendirmesiyle veya gerçek BPI/SALT başarısıyla birleştirilmez. Kaynak simülasyondur ve yeni şablon testinde yüksek başarı hedefi sağlanmadı. Yeni sonuçlar: [LABELED_SAP_VALIDATION.md](LABELED_SAP_VALIDATION.md).

Hocanın kapsam önerisine göre ilk prototip işletmenin **muhasebe bölümündeki fiş kayıtlarına** odaklanır. Bu seçim, elimizdeki alanlar ve etiketlerle sınanabilecek sorulara dayanır. Bütün ERP modülleri veya uçtan uca satın alma/satış zinciri için başarı iddiası taşımaz.

12 Ekim güncellemesinde gerçek SAP satış siparişleri, veri şemasına uygun ayrı bir System 1 modülüyle incelenir; gerçek satın alma logunda da ek süreç dedektörleri vardır. Bu not ana etiketli muhasebe deneyinin kapsamını tanımlar. Satış siparişi, satın alma kalemi ve muhasebe fişinin paydaları/metrikleri birleştirilmez; üç örnek üzerinden bütün ERP doğruluğu iddia edilmez. Gerçek satış kaynağı: [REAL_SALES_VALIDATION.md](REAL_SALES_VALIDATION.md).

## Araştırma sorusu ve kullanım

Tamamlanmış muhasebe fişleri; hesap, tutar, tarih, kullanıcı ve bağlantılı fiş bağlamıyla incelendiğinde, yayıncının tanımladığı anomaliler kabul edilebilir yanlış alarm yüküyle bulunabiliyor mu?

Değerlendirme birimi **tek muhasebe fişidir**. Bir fişin bütün borç/alacak satırları birlikte işlenir. Kullanıcı tam fiş satırlarını içeren CSV yükler; sistem inceleme adaylarını, kaynak satırları, ilişki göstergelerini ve model katkılarını gösterir. Çıktı bir inceleme önerisidir.

Bu sürüm geriye dönük denetim yapar: denetim zamanında bilinen kayıtlar kullanılır. İşlem anında, henüz oluşmamış kayıtları beklemeden alarm veren bir sistem olarak değerlendirilmez.

## Veri ve değerlendirilen örüntüler

Ana kaynak [DIB General Ledger 2026](https://doi.org/10.5281/zenodo.22014653): tek kurgusal şirket, 102.429 fiş, 256.232 satır ve 850 üretilmiş anomali. Veri sentetiktir. Kaynak dosya yayıncı MD5 değeriyle doğrulanır; etiket ve üretici bayrakları çıkarım girdisi değildir.

| Yayıncı türü | Muhasebe örüntüsü |
|---|---|
| M1 | Yüksek tutarlı kayıt |
| M2 | Yüksek nakit çıkışı |
| M3–M4 | Gecikmiş ve çok gecikmiş giriş |
| M5–M6 | Çalışma saati dışında ve hafta sonu giriş |
| M7 | Yayıncının gölge banka hesabı senaryosu |
| M8 | Yanlış bağlantılı mahsuplaşma |

Bunlar yayıncının senaryo etiketleridir. Hafta sonu, yüksek tutar veya geç giriş tek başına hile/ihlal kanıtı değildir. Bütün türlerde eşit başarı elde edilmedi; özellikle M8 için örnek sayısı çok azdır. Yeni sürümdeki tutarlılık kontrolünün doğrulama desteği yalnız iki alarmdır; nadir tür başarısı ayrıca sınanmalıdır. Tür sonuçları ve kaçırılan fişler ayrı gösterilir.

## İlk aşamanın teslimatı

- Sabit model ve doğrulamada seçilmiş inceleme eşikleriyle çalışan System 1.
- Tam fiş CSV şeması, veri doğrulama, etiketsiz çıkarım ve sonuç dışa aktarımı.
- Kaynak satırlar, fiş referansları ve model katkılarıyla inceleme ekranı.
- Belge bazında precision/recall, yanlış alarm, kaçırılan kayıt, tür kırılımı ve güven aralıkları.
- Kaynak, tarih ayrımı, özellikler, model/eşik seçimi ve sınırlara ilişkin tekrar üretilebilir deney kaydı.

2023 eğitim, 2024 ilk yarı doğrulama, ikinci yarı değerlendirmedir. İkinci yarı geliştirme sırasında görüldüğünden mevcut sonuçlar yeni kör test değildir. Yeni bağımsız değerlendirme ve uzman incelemesi, gerçek kullanım başarısı iddiasından önce tamamlanmalıdır. Yeni test hazırlanırken model/eşik ve kabul ölçütleri test sonuçları açılmadan sabitlenir.

Yayıncının sabitlenmiş veri üreticisi farklı rastgele seed değerleriyle ayrıca çalıştırılır. Model ve eşikler değiştirilmez; tahminler ayrı etiket dosyası açılmadan kaydedilir. Bu, aynı şirket profili ve üretici içindeki dayanıklılık deneyidir; gerçek şirket veya şirketler arası aktarım testi değildir.

Karşı fiş özellikleri ve mesai kontrolünün tasarımında üretici tanımları ve geliştirme tohumu 20261020 kullanıldı. Yeni cents_v1 sürümü aynı para ön işlemesini eğitim/çıkarımda uygular; beş modelin ortalaması ve H1'de kabul edilen kontrolleri kullanır. Seçim TRAIN/H1 kuralıyla yapılır. Bağlantılı fişte aynı kullanıcı bulunması bütün alanların/özelliklerin değişmediğini kanıtlamaz; eski sayısal recall üst sınırı iddiası kaldırıldı. Hiçbir pozitif bu tanı nedeniyle değerlendirmeden çıkarılmaz. Ayrıntı [README.md](README.md) içindedir.

## Yardımcı deneyler ve sonraki aşama

BPI 2019 gerçek, anonimleştirilmiş satın alma logu ayrı Gerçek Veri ekranında süreç türüne uygun kontroller ve olay kanıtıyla incelenir. Sonuçları ana muhasebe ölçümüne eklenmez; bağımsız anomali etiketi olmadığı için gerçek precision/recall hesaplanmaz. ERPsim ve eski satış demosu yardımcı araştırmadır, gerçek şirket başarısı değildir.

Satın alma, satış, üretim, stok ve tam ERP entegrasyonu sonraki kapsam genişlemeleridir. Muhasebe fişlerinden uçtan uca sipariş, teslimat veya ödeme zincirinin doğrulandığı varsayılmaz.

System 2/LLM ve mevzuat gerekçelendirme sonraki aşamadır. VUK/KDV/MASAK ve diğer mevzuat için ayrı kanıt alanları, kural eşlemesi ve uzman doğrulaması gerekir. Mevcut yabancı sentetik etiketler Türk mevzuatı ihlali olarak yeniden adlandırılmaz.

## Önceki muhasebe pilotunun kapsam cümlesi (tarihsel)

“Kapsam öneriniz doğrultusunda ilk prototipi, mevcut veri setiyle uyumlu olarak muhasebe bölümündeki fiş kayıtlarıyla sınırlandırıyoruz. Tutar, hesap, zaman, kullanıcı ve fişler arasındaki referans ilişkilerinden anomalileri tespit edip kaynak kayıtlarla incelemeye sunacağız. İlk aşamada System 1'in tespit başarısını ve yanlış alarm yükünü değerlendireceğiz; sonraki aşamada mevzuat gerekçelendirme ve diğer süreçlere genişlemeyi ele alacağız.”

## Gerçek kayıtlarda türlendirilmiş anomali demosu

12 Ekim türlendirme geliştirmesinde gerçek olay üzerinden gösterilecek ana örnek **BPI 2019 satın alma kalemi**dir: süreç kategorisinin izin verdiği fatura/mal kabul sırası ve fatura kapatma kontrolleri. 251.734 kalemde 16 gözlenen sıra sapması, 663 belirsizlik/inceleme sinyali vardır; gerçek doğrulanmış hile etiketi değildir. SAP satış görüntüsü ayrıca PK/FK/kalem anahtarı kısıtlarını sınar; tutar, fatura veya ödeme süreci iddiası taşımaz. Bu iki deney muhasebe sınıflandırıcısının başarı metriğine eklenmez. Hocaya demo sırasında tek bir satın alma kaleminin kaynak olayları, beklenen kategori koşulu ve bulgu türü gösterilir; bütün ERP taraması veya mevzuat hükmü söylenmez. Kontrollü hatalar ile gerçek kaynak bulguları açıkça ayrılır. Ayrıntı: [ANOMALY_RECOGNITION.md](ANOMALY_RECOGNITION.md).
