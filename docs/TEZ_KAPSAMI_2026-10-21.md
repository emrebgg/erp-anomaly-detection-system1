# Tez kapsam kararı · 21 Ekim 2026

**24 Ekim deney güncellemesi:** Kapsam kararı korundu. System 1 V3, satıcı fatura tekrarları için geçmiş işlem ritminin ek katkısını iki öğrenicide aynı eğitim kayıtları/ayarlarıyla sınadı. Altı yeni eğitim ve 511.250 yeni sentetik test kaydı tamamlandı. Yeni özellikler bazı ölçütleri artırdı; güçlü eski HGB karşısında genel üstünlük ve toplam kabul sağlanmadı. FinRCA modeli/eşiği aynıdır. [V3 raporu](PAYABLES_MODEL_V3.md), [plan](PAYABLES_MODEL_V3_PLAN.md), [deney omurgası](TEZ_DENEY_OMURGASI.md). System 2/LLM ayrı aşama; mobil kapsam dışıdır.

**Son geliştirme · System 1 V2:** dar kapsam korunarak 21 model karşılaştırıldı ve 511.250 farklı yeni sentetik kayıt test edildi. SynB2B'de aynı yeni kayıtlarda doğru fatura tekrarı recall %31,98'den %51,40'a yükseldi; genel P/R %92,11/%75,70. FinRCA %93,20/%99,85. Kabul koşulları birlikte geçilmedi. Masaüstü inceleme ve tez şekilleri hazır; mobil çalışma yapılmadı. [Sonuçlar](PAYABLES_MODEL_V2.md), [kalan hatalar](PAYABLES_MODEL_V2_ERRORS.md), [deney omurgası](TEZ_DENEY_OMURGASI.md).

**Son kullanıcı kararı:** gerçek veri ve uzman erişimi muhtemelen olmayacak; bunlar ilk sentetik deneyin tamamlanma önkoşulu değildir. System 1 anomali tespiti ve tür tahmini yapar; ikinci aşamada System 2/LLM anlamlandırma ve mevzuat gerekçelendirmesi yapacaktır. Mevcut çalışma sentetik etiketlerle ölçülür; gerçek işletme ve hukuken doğrulanmış ihlal başarısı iddia edilmez. [Yeni model deney planı](PAYABLES_MODEL_PLAN_2026-10-21.md).

**Önceki V1 deneyi:** dokuz sabit model, kendi 204.500 farklı yeni sentetik test kaydı; adayın SynB2B P/R **%90,68/%66,50**, FinRCA **%96,48/%98,31**. Kabul hedefi geçilmedi. Tür tahmini ve yayıncı cevaplarından arındırılmış System 2 kanıt paketi hazır; LLM henüz çalıştırılmadı. [V1 sonuçları ve sınırlar](PAYABLES_MODEL_V1.md).

Bu karar, hocanın mevcut veri setleriyle uyumlu tek bir bölüm/iş süreciyle başlama önerisini uygular. Önceki deneylerin sonuçlarını değiştirmez; bundan sonraki ana araştırma ve sunum kapsamını belirler. Eski notlarda geçen satış, muhasebe fişi veya genel benchmark öncelikleri yerine bu belge esas alınır.

## Seçilen bölüm ve süreç

**Bölüm:** muhasebe/finans, satıcı borç hesapları.

**Süreç:** satıcı faturalarının kayıtlarda incelenmesi ve ilgili ödemelerle mutabakatı. Başlangıç noktası kayda alınmış satıcı faturası/ödeme; çıktı, kaynak kayıtlarla desteklenen inceleme adayıdır. İnceleme geriye dönüktür.

Sipariş, satıcı kartı, banka hareketi ve muhasebe fişi yalnız bu sürece kanıt sağladığında kullanılır. Birden fazla tablonun okunması, o tabloların ait olduğu bütün ERP modüllerinin denetlendiği anlamına gelmez. Satın alma talebi, ihale, üretim, stok ve satış operasyonları ayrı ana hedef yapılmaz.

**Önerilen tez başlığı:** ERP'de Satıcı Faturası ve Ödeme Kayıtlarında Açıklanabilir Anomali Tespiti.

**Araştırma sorusu:** satıcı faturası, işlem geçmişi ve ilişkili ödeme/banka kayıtlarının birlikte kullanılması, yalnız tek kayda bakan aynı kapasiteli bir modele göre anomali tespitini ve inceleme yükünü nasıl değiştirir?

Mevzuat destekli inceleme ikinci iş paketidir: tespit edilen bulgunun hangi düzenleme açısından incelenebileceğini, mevcut kanıtı ve eksik bilgiyi göstermek. Bu paketin başarısı, modelin anomali tespit başarısından ayrı değerlendirilir.

## İlk kontrol aileleri

| Aile | İncelenecek örnek | Gerekli kanıt |
|---|---|---|
| Fatura tekrarı | Aynı veya yakın tutarlı mükerrer fatura adayı | Fatura kimliği, satıcı, tarih, tutar, önceki kayıtlar |
| Ödeme geçerliliği ve tekrarı | Geçerli faturaya bağlanamayan ödeme veya iki kez ödeme | Fatura durumu, ödeme, tahsis/eşleşme kayıtları |
| Fatura–ödeme bakiyesi | Açıklanamayan kalan bakiye veya tutar farkı | Para birimi, fatura toplamı, ödemeler, izin verilen kısmi ödeme/istisnalar |
| Satıcı hesabı ve ödeme eşleşmesi | Hesap değişikliğiyle çelişen ödeme veya banka–ERP eşleşme farkı | Tarihsel satıcı hesabı, ödeme ve banka kayıtları; tolerans ve zaman bilgisi |

Bunlar inceleme başlıklarıdır. Tutar farkı, gecikme, ortak hesap veya kısmi ödeme tek başına hile ya da hukuki ihlal etiketi yapılmaz. Tarihsel hesap bilgisi yoksa güncel satıcı kartından geçmiş türetilmez.

FinRCA'nın bütün 15 hata türü bu dar başlığın otomatik hedefi değildir. Yeni deneyden önce bu ailelere karşılık gelen yayıncı sınıfları, geçerli istisnalar, kapsam dışı sınıflar ve ölçüm paydaları yazılı olarak sabitlenir. Kapsam dışı kayıtlar normal sınıfa çevrilmez; kapsam ve karar verilemeyen kayıtlar ayrıca raporlanır. Önceki 15 sınıflı deneyin yüzdeleri yeni dar kapsamın ölçümü diye yeniden sunulmaz.

## Veri setlerinin görevleri

| Kaynak | Bu tezdeki rolü | Birim ve sınır |
|---|---|---|
| SynB2B-Fraud | Fatura/işlem geçmişi, yakın tekrar ve hesap örüntüleri için ana etiketli deneylerden biri | Sentetik işlem kaydı; tam mali fatura veya uzman doğrulanmış gerçek hile vakası değil. Sipariş, mal kabul ve Türk vergi alanlarının varlığı varsayılmaz. |
| FinRCA-AI-Bench | Fatura–ödeme–banka ilişkileri ve geçerli istisnalar için ikinci ana etiketli deney | Sentetik mutabakat vakası; mevcut sınıflandırma deneyinde başlangıç kaydı verilir. Tam kayıt taraması ayrı deneydir ve tüm kayıtların etiketi bilinmez. |
| BPI Challenge 2019 | İhtiyaç halinde gerçek süreç kaydıyla yardımcı gösterim | Gerçek satın alma olay günlüğü; mevcut çalışmada bağımsız anomali etiketi yok. Ana precision/recall ölçümüne eklenmez. |
| DMwR2 sales, UCI satışları, DataCo, Avrupa ihale/kartel ve genel benchmark'lar | Önceki araştırmalar ve olası ileriki genişleme | Ana tez deney tablosuyla birleştirilmez; farklı bölüm, hedef ve etiket anlamları korunur. |

SynB2B ve FinRCA sonuçları kaynak bazında ayrı verilir. Ortak model deneyi yapılması, farklı pozitif oranlarına ve etiket anlamlarına sahip bu kaynakların tek bir işletme başarısı yüzdesi olarak toplanmasını gerektirmez. Aynı sentetik üreticinin yeni rastgele tohumları, gerçek şirket veya farklı üretici doğrulaması sayılmaz.

Yerel kanıtlar: [SynB2B V3](SYNB2B_AUGMENTATION_V3.md), [FinRCA karşılaştırması](FINRCA_COMPARISON.md), [ortak finans V2](JOINT_FINANCE_V2.md), [tam kayıt taraması](FINRCA_DISCOVERY_V1.md), [son dayanıklılık ve alarm yükü deneyi](RESEARCH_PHASE2_2026-10-21.md).

## Mevzuat kapsamı ve veri koşulu

İlk mevzuat kaynak grubu **VUK, KDV ve MASAK** olarak korunur. Bunlar kaynak/kural inceleme kapsamıdır; mevcut yabancı sentetik etiketler bu düzenlemelere aykırılık etiketi değildir.

| Kaynak grubu | Dar süreçte hazırlanacak inceleme | Uygulamadan önce gerekli bilgi |
|---|---|---|
| VUK | Satıcı faturası ve ilişkili kayıtlar için belge/kayıt kontrol listesi | Belge türü, zorunlu alanlar, ilgili olay ve kayıt tarihleri, taraf bilgileri, işlem tarihinde geçerli düzenleme ve istisnalar |
| KDV | Sağlanan vergi alanlarında aritmetik kontrolü ile hukuki vergi değerlendirmesini ayrı ele alma | Matrah, KDV tutarı/oranı, mal veya hizmet türü, işlem tarihi, istisna/tevkifat bilgisi ve taraf statüleri |
| MASAK | İşlem örüntüsünün ilgili yükümlü ve sektör bakımından inceleme gerektirip gerektirmediğine ilişkin kaynak eşlemesi | İşletmenin yükümlü/ sektör statüsü, taraf ve işlem bağlamı, ilgili güncel rehber; model alarmından otomatik bildirim sonucu çıkarılmaz |

MASAK'ın resmi açıklaması yükümlülükleri yükümlü ve işlem bağlamında ele alır; bu nedenle uygulama kapsamı genel bir şirket varsayımıyla belirlenmez. Kaynak: [MASAK yükümlülükler açıklaması](https://masak.hmb.gov.tr/yukumlulukler), [güncellenen sektörel rehberler duyurusu](https://masak.hmb.gov.tr/duyuru/supheli-islem-bildirim-rehberleri-guncellenmistir-rehberlere-buradan-erisim-saglayabilirsiniz).

VUK/KDV için resmi kaynak giriş noktası [GİB mevzuat araması](https://gib.gov.tr/mevzuat/arama?tur=vergi-mevzuati). Bu kapsam kararı madde düzeyinde hukuki doğrulama veya güncel vergi oranı uygulaması içermez. Her uygulanacak kural için resmi metin, madde, yürürlük aralığı, gereken veri ve uzman doğrulama durumu ayrıca kaydedilir. İşlem tarihindeki metin esas alınır.

Eksik alanlar nedeniyle kontrol yapılamıyorsa sonuç **yetersiz kanıt / değerlendirilemedi** olur. Öğretici formdaki sağlanmış vergi tutarının toplamla uyumlu olması, doğru vergi oranının veya KDV mevzuatına uygunluğun doğrulandığı anlamına gelmez.

**Sonraki genişleme:** önce TTK, KGK düzenlemeleri ve ilgili TMS/TFRS; daha sonra ihtiyaç halinde KVKK. Bunlar ayrı veri ve doğrulama gerektiren iş paketleridir. Satış, üretim, stok veya uçtan uca satın alma genişlemesi de ayrıca kararlaştırılır.

## Değerlendirme ve teslimat

1. Veri/kontrol eşlemesi: yukarıdaki dört aile için mevcut alan, eksik alan, kaynak etiket ve değerlendirme birimi tablosu hazırlanır. Modelin göreceği alanlarla yalnız değerlendirmede kullanılacak etiket/cevap alanları ayrılır.
2. Dar deney protokolü: aynı eğitim ve bilgi bütçesinde tek kayıt temel modeli, ilişkili kayıtları kullanan aday ve güçlü kontrol karşılaştırılır. Eğitim/kalibrasyon/test ayrımı ve gruplar tanımlanır; model ve eşikler yeni test açılmadan dondurulur. Önceki testler yeniden kör test diye sunulmaz.
3. Başarı ve iş yükü: kaynak/aile bazında precision, recall, AP, yanlış alarm, kaçırma ve uygun güven aralıkları; ayrıca %1/%5 inceleme kapasitesinde yakalama, kapsama ve yetersiz kanıt oranı verilir. Tam taramada bilinmeyen etiketler negatif yapılmaz; tüm evren precision/recall'ı bilinmiyorsa bu açıkça korunur.
4. İnceleme çıktısı: kayıt ve ilişkileri, model skoru/katkıları, kontrol bulgusu, kanıt ve eksik bilgi gösterilir. Model katkıları nedensel veya hukuki gerekçe sayılmaz. Yeni dar kapsam modelinin ölçümleri [sonuç raporundadır](PAYABLES_MODEL_V1.md); aynı üreticilerden sentetik test sınırı korunur.
5. Mevzuat destekli açıklama: resmi kaynak ve sürüm bilgisiyle desteklenen gerekçeler hazırlanır. System 2/LLM eklenirse kaynak doğruluğu, bulgu–madde uygunluğu ve eksik kanıtta çekimserlik ayrı sınanır. LLM veya model çıktısı doğruluk etiketi yapılmaz; uzman yoksa hukuki geçerlilik ölçümü tamamlanmış sayılmaz.

Bu kapsam kararının ardından alan/etiket eşlemesi ve ana ekran önce [V1 kapsam ayrımı](PAYABLES_PILOT_V1.md) olarak uygulandı; ardından [kapsama özel yeni model](PAYABLES_MODEL_V1.md) eğitildi ve yeni testlerle ölçüldü. Önceki model/deney dosyaları korunur. System 2'ye aktarım sözleşmesi hazır; LLM/mevzuat gerekçelendirmesi ikinci aşamada kurulacaktır.

## Hocaya sunulacak kapsam cümlesi

> Öneriniz doğrultusunda çalışmayı muhasebe/finans bölümündeki satıcı faturası ve ödeme kayıtlarıyla sınırlandırıyoruz. Mevcut SynB2B ve FinRCA veri setleri üzerinden mükerrer kayıt, ödeme ve bakiye tutarsızlıkları ile hesap/eşleşme sorunlarına odaklanacağız. Anomali tespitini kaynak kayıtlarla açıklayıp yanlış alarm ve inceleme yüküyle birlikte değerlendireceğiz. VUK, KDV ve MASAK ilk mevzuat kaynaklarımız olacak; veriyle doğrulanabilen kontrolleri ve ek bilgi gerektiren hukuki değerlendirmeleri ayrı göstereceğiz. Sonuçlara göre TTK, KGK ve TMS/TFRS, daha sonra gerekirse KVKK ve diğer süreçlere genişleyeceğiz.

## Dış kaynak kontrolü

21 Ekim 2026'da [FinRCA yayıncı README'si](https://github.com/PratikGhawate/FinRCA-AI-Bench/blob/main/README.md) ve [makale özeti](https://arxiv.org/abs/2608.18534) sentetik, satıcı borçlarından banka mutabakatına uzanan dar görev tanımı için incelendi. Yerel deneyler sabit kaynak sürümlerine dayanır; güncel README'nin değişmesi eski deney protokolünü değiştirmez. SynB2B'nin [yayıncı kaydı](https://zenodo.org/records/21668281) bu tur web aracıyla açılamadı; buradaki alan/etiket sınırı yereldeki daha önce doğrulanmış protokolden alınmıştır.
