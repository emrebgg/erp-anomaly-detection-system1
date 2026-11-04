# TÜBİTAK 2209-A · 2026 araştırma önerisi taslağı

28 Ekim 2026. TYBS alanlarına aktarılmak üzere hazırlanmıştır. Başvuru gönderilmemiştir. Mevcut ön çalışmalar ile destek döneminde yapılacak araştırma ayrı belirtilmiştir.

- Proje yürütücüsü: **Emre Berk Güç**
- Proje ortağı: **Ahmet Melih Bıçakçı**
- Akademik danışman: **İsmet Karaduman**
- Üniversite ve bölüm: **Kocaeli Sağlık ve Teknoloji Üniversitesi · Bilgisayar Mühendisliği · 4. sınıf**
- Önerilen süre: **8 ay**

## Proje başlığı

**Satıcı Faturası ve Ödemelerde Kanıt Getirme Destekli İki Aşamalı Anomali Tespiti ve Açıklama**

## Özet

Satıcı faturaları ile ödeme ve banka kayıtlarının mutabakatı, ilişkili tablolara dağılmış kanıtların birlikte incelenmesini gerektirir. Bu proje, muhasebe/finans alanında mükerrer fatura, ödeme geçerliliği, bakiye ve hesap eşleşmesi sorunlarını inceleyen iki aşamalı bir karar destek yaklaşımını değerlendirmeyi amaçlamaktadır. Mevcut makine öğrenmesi modelleri System 1 olarak kullanılacaktır. System 2 katmanında büyük dil modelleri, ilişkisel kayıt getirme ve araştırma yöntemi kartlarından oluşan RAG desteğiyle anomali adaylarını değerlendirecek; kaynak kayıtlara ve kodla hesaplanan olgulara bağlı Türkçe gerekçeler, karşı kanıtlar ve sonraki kontrol önerileri üretecektir. Gerçek sınıflar modele verilmeyecek; ML tahmininin gösterilmediği kör koşul ile doğrulanmamış hipotez olarak gösterildiği destekli koşul ayrı tanımlanacaktır. Yerel model ile ücretsiz erişimi doğrulanan API modeli ortak kanıt ve çıktı sözleşmesiyle karşılaştırılacaktır. Seçici birleşim, kaynakla desteklenen yeni alarmları değerlendirecek; teknik hata ve çekimserlikte mevcut model kararını koruyacaktır. SynB2B ve FinRCA sentetik kaynaklarında ML, yalnız LLM ve birleşik sistem için precision, recall, F1, yanlış alarm ve kaçırma sayıları ayrı raporlanacaktır. Örneklem sonuçları ve seçim ağırlıklı evren tahminleri ayrılacaktır. Açıklamalarda atıf geçerliliği ve sayısal izlenebilirlik otomatik ölçülecek; anlamsal doğruluk, ilgililik ve uygulanabilirlik destek döneminde insan değerlendirmesiyle incelenecektir. Önceden görülmüş testler keşifsel ön çalışma olacak; doğrulama için ayrı veri ve dondurulmuş protokol hazırlanacaktır. Precision ve recall artışı araştırma hipotezidir. Sekiz aylık çalışma; veri protokolü, kanıt getirme, yeni deney ve insan açıklama değerlendirmesi aşamalarında yürütülecektir. Çalışma sentetik verilerle sınırlıdır; gerçek işletme veya hukuki ihlal doğrulaması iddiası taşımaz.

## 1. Araştırma önerisinin bilimsel niteliği

### 1.1. Konunun önemi ve araştırma sorusu

Satıcı faturası ve ödeme kayıtlarında aynı tutarın tekrar etmesi veya ödemeyle fatura arasında fark bulunması her zaman hata anlamına gelmez. Kısmi ödeme, bölünmüş tahsis, iptal ve bekleyen banka mutabakatı gibi geçerli durumların ayırt edilmesi gerekir. Makine öğrenmesi ilişkisel göstergelerden yararlansa da nadir hata ailelerini kaçırabilir; LLM ise eksik kanıtı kesin sonuç gibi yorumlayabilir. İki yöntemin birlikte kullanılması ancak kazançları, yeni hataları ve teknik başarısızlıkları aynı değerlendirme içinde ölçüldüğünde savunulabilir.

**Araştırma sorusu:** İzin verilen operasyonel kanıtı kullanan bir LLM'nin, önceden belirlenmiş seçim kuralıyla mevcut makine öğrenmesi kararlarına eklenmesi, kaynak bazında tespit başarısını ve inceleme yükünü nasıl değiştirir?

**H1:** Seçici birleşim, yalnız makine öğrenmesine kıyasla kaynak bazında recall veya F1 artışı sağlayabilir. Precision kaybı ayrıca ölçülecektir; iki ölçütün birlikte artacağı varsayılmayacaktır.

**H2:** Yerel ve API tabanlı LLM'lerin ortak kanıt üzerindeki başarısı, çekimserlik ve teknik hata oranları bakımından farklılaşabilir.

**H3:** Kanıtı eksik vakalarda çekimserlik ve mevcut modele dönüş, kesin fakat dayanıksız kararların etkisini sınırlayabilir. Bunun yanlış alarm ve kaçırma üzerindeki bedeli de raporlanacaktır.

**H4:** İlişkisel kanıt getirme ve hesaplanmış olgulara bağlanan açıklamalar, insan değerlendiriciler açısından olgusal doğruluk, anomaliyle ilgililik ve uygulanabilir sonraki kontrol üretiminde katkı sağlayabilir. Atıf kimliğinin mevcut olması bu hipotezin doğrulanması sayılmaz.

**H5:** Atıf kapsamına bağlı metin/sayı/tarih kontrolleri ve gerektiğinde şablon gözlemlerine dönüş, kullanıcıya gösterilen desteklenmeyen ayrıntıları sınırlayabilir. Bu hipotez, LLM yanıt kapsamı ve şablona dönüş oranıyla birlikte değerlendirilecektir; şablon çıktısı başarılı LLM yanıtı olarak sayılmayacaktır.

FinRCA-Bench çalışması [1], aynı LLM ve istem korunurken kanıt getirme yönteminin değişmesinin sonuçları önemli ölçüde etkilediğini göstermektedir. Çalışmada TPGR + LLM için 16 sınıflı tam doğruluk %72,44; Dense RAG + LLM için %2,05 olarak bildirilmiştir. Zorunlu kayıtların getirilmesine ilişkin recall sırasıyla %77,70 ve %0,83'tür. **Bu son değerler anomali yakalama recall'ı değildir.** Farklı sınıf uzayı ve kanıt erişimi nedeniyle bu oranlar projemizin precision/recall sonuçlarıyla doğrudan karşılaştırılmayacaktır.

Önerilen katkı, mevcut dar süreçte makine öğrenmesi, kaynak kayıtlarla çalışan LLM ve seçici birleşimin aynı kayıtlar üzerinde karşılaştırılması; teknik hataların ve eksik kanıtın etkisinin görünür kılınmasıdır. Yeni bir temel öğrenme algoritması veya dünyada ilk sistem iddiası kurulmamaktadır. Muhasebe fişlerinde otoenkoder yaklaşımı [6], tablosal LLM hata analizi [7], mevzuat yönlendirmeli veri doğrulama [8] ve siber güvenlikte LLM precision/recall karşılaştırmaları [9] ilgili önceki çalışmalardır. Yöntem, veri ve hedef farklılıkları LLM_LITERATUR_KARSILASTIRMASI.md dosyasında ayrılmıştır. Kullanılan SynB2B veri kaydı [5] sentetik olarak tanımlanmıştır; FinRCA yayıncı kodu MIT, SynB2B kaydı CC BY 4.0 lisanslıdır. Sabit yerel kaynak sürümleri deney manifestlerinde korunur.

### 1.2. Amaç ve ölçülebilir hedefler

1. Dört hedef aile için veri alanlarını, etiketleri ve geçerli istisnaları eşlemek; desteklenmeyen aileleri ayrıca belirtmek.
2. LLM girdilerinde cevap, doğru etiket ve üretici günlüklerinin bulunmadığını otomatik kontrollerle sınamak.
3. Tamamlanmış ön pilotların ve 30 kayıtlık kontrollü ön çalışmanın sınırlılıklarını temel alarak destek döneminde geliştirmeden ayrılmış yeni kayıtlar ve sabit koşullarla yerel/API değerlendirmesi yürütmek; çağrı durumunu ve döndürülebilen kullanım bilgisini kaydetmek. Ön pilot yeni proje işi olarak sayılmayacaktır.
4. Kaynak bazında ML, LLM ve birleşik kararların precision, recall, F1 ve hata sayılarını eksik çağrıları dışlamadan hesaplamak.
5. Destek dönemi doğrulamasında, ön çalışma üzerinden gerekçelendirilecek örneklem büyüklüğü ve karşılaştırma ölçütlerini yeni testler açılmadan sabitlemek. Önerilen yararlılık hedefi, precision'da iki yüzde puanından fazla kayıp olmadan recall'da en az beş yüzde puanı artıştır; bu hedef ilk pilotun başarı sonucu değildir.
6. Kanıt kayıt kimliklerine ve hesaplanmış olgulara izlenebilen Türkçe açıklamalar üretmek; otomatik atıf/olgu bağlantısı ölçümlerini insan değerlendirmesinden ayırmak. Destek döneminde model kimliği gizlenmiş açıklamaları doğruluk, ilgililik, karşı kanıt ve sonraki kontrol boyutlarında puanlamak; ikinci değerlendirici uyuşmazlıklarını kaydetmek. Olumsuz sonuçları da korumak.

## 2. Yöntem

### Veri ve değerlendirme birimi

SynB2B'de sentetik fatura/işlem kayıtları; FinRCA'da başlangıç kaydı verilmiş sentetik mutabakat vakaları incelenecektir. Dört hedef aile fatura tekrarı, ödeme geçerliliği/tekrarı, ödeme bakiyesi ve hesap eşleşmesidir. Altı temel sınıf normal, bu dört aile ve kapsam dışıdır. **Yetersiz kanıt ayrı bir çekimserlik durumudur; kapsam dışı sınıfıyla birleştirilmez.** SynB2B'nin desteklemediği ödeme aileleri ölçülmüş sayılmaz. BPI 2019 ihtiyaç halinde yalnız süreç gösteriminde kullanılacak, etiketli başarı hesabına eklenmeyecektir.

### System 1 ve System 2

Mevcut V3 modeli ve karar eşikleri korunur. Pilot, yayımlanmış 11 numaralı eğitim tohumunun dondurulmuş kararlarını kullanır; önceki raporların üç eğitim tohumu ortalamasıyla karıştırılmaz. LLM girdisi birincil kayıt, izin verilen operasyonel alanlar, ilgili kayıtlar, hesaplanmış olgular, araştırma yöntemi kartları ve arama kapsamından oluşur. Gerçek etiket, beklenen cevap, neden grafı, mutasyon günlüğü ve test ağı kimliği gönderilmez. İlk V1 pilotu ML tahmini ve skoru göstermemiştir. V2 kör koşulunda da gösterilmez; destekli koşulunda ise doğrulanmamış ve kalibre edilmemiş model hipotezi olarak ayrı alanda gösterilir. Bu iki koşul tek deneymiş gibi birleştirilmez; çalıştırılmayan kol ölçülmüş sayılmaz.

V2'de FinRCA kanıtı fatura–ödeme tahsisi bağlantıları boyunca kapanan bileşen, açık banka referansları ve kaynak işlemli muhasebe satırlarından getirilir. Yakın tutarlı fatura adayları açık bağlantılardan ayrı tutulur. Hesap değişim geçmişi ödeme tarihiyle eşleştirilir. SynB2B'de kesin geçmiş işlemler yakın tutar, kısa zaman ve satıcı geçmişi adaylarının birleşimiyle getirilir; yapısal olarak bulunmayan fatura numarası ve tahsis tablosu eksik kanıt şartı yapılmaz. Yöntem kartları aile filtresi ve TF-IDF ile sıralanır; hukuki standart olarak sunulmaz. Tutar, bakiye ve farklar Decimal ile hesaplanıp kaynak kimlikleriyle verilir. Kimliklerdeki anlamlı üreteç ipuçları eşitlik ilişkileri korunarak maskelenir; neden açıklaması ve tekrar bayrağı gibi cevap vekili alanlar dışlanır.

Yerel Ollama üzerinde kurulu Qwen3.5:9b-q8_0 ve EVREN üzerinden ücretsizliği doğrulanan DeepSeek V4.1 Flash aynı istem ve çıktı şemasıyla çalıştırılır. Ücretsiz erişim her çalıştırmada denetlenir; fiyat doğrulanamazsa ücretli yedeğe geçilmez. Yerel koşul çevrim dışı çalışabilir; EVREN koşulunda yalnız sentetik operasyonel kanıt, kullanıcının yetkilendirdiği hizmete gönderilir. Anahtar kod, rapor veya arayüze yazılmaz.

LLM çıktısı sınıf, kısa Türkçe gerekçe, olgu/kayıt/yöntem kartı atıflı iddialar, karşı kanıt, eksik bilgi ve sonraki kontrollerdir. Atıf kimliklerinin sağlanan kayıtlarda bulunması ve her olgunun kaynaklarının iddiada kapsanması doğrulanır. Çıktı sözleşmesi hatasında en fazla bir düzeltme çağrısı yapılır; ilk yanıt ve hata saklanır, gerçek sınıf verilmez. Bu kontrol gerekçenin semantik veya hukuki doğruluğunu kanıtlamaz. Sıcaklık sıfır, düşünme kapalı, sabit tohum ve çıktı sınırı kullanılır; sağlayıcı/model kimliği kaydedilir. Tam deterministik tekrar garantisi verilmez.

![System 1 ve System 2 araştırma mimarisi](SYSTEM2_MIMARI.png)

Destek dönemindeki açıklama değerlendirmesinde kaynak başına en az 30 açıklama, model kimlikleri gizlenerek iki değerlendirici tarafından puanlanacaktır. Doğruluk, ilgililik, karşı kanıt ve sonraki kontrol 0–2 puanla; uydurulmuş bilgi varlığı ayrıca evet/hayır olarak kaydedilecektir. Değerlendiriciler önce bağımsız puan verecek; uyum oranı ve uyuşmazlıklar raporlanacaktır. Seçilmiş açıklamaların örnekleme kapsamı belirtilecek; bu sonuçlar tüm kaynaklar için kanıtlanmış genelleme sayılmayacaktır.

Uzman değerlendirmesi başlamadan, insan katılımcı ve veri toplama tasarımının gerektirdiği etik kurul onayı veya muafiyet süreci üniversitenin ilgili birimi ve danışmanla netleştirilecektir. Uzman erişimi henüz sağlanmış sayılmaz. Katılım ve paylaşım koşulları açıklanacak; yalnız gerekli takma değerlendirici kodları tutulacak, kişisel bilgiler ve serbest metinler izinsiz yayımlanmayacaktır.

### Gerekçelendirme koşullarının ayrı karşılaştırılması

Destek dönemi deneyi üç koşulu aynı kayıtlarda karşılaştıracaktır: K0, LLM kullanmadan hesaplanmış olguların sabit Türkçe şablonla sunulması; K1, modelin yalnız doğrulanmamış ML hipotezini gördüğü sınırlı kanıt koşulu; K2, ilişkisel kanıt ve hesaplanmış olgularla desteklenen koşul. K0 modelden bağımsız olarak bir kez üretilir. K1 ile K2 arasındaki fark kanıt erişimidir; yalnız istem etkisi diye sunulmaz. İstem etkisi ayrıca aynı kanıt korunarak sınanır. Her koşulda çekimserlik ve başarısızlık kabul edilir; dayanaksız açıklama üretmeye zorlanmaz.

Desteklenmeyen iddia var/yok gibi önceden belirlenmiş ikili sonuçlar, aynı vakadaki iki koşul için eşleştirilmiş olarak karşılaştırılabilir. Kullanılacak test ve çoklu karşılaştırma kararı veriler açılmadan sabitlenir. İddialar bağımsız vakalarmış gibi sayılmaz. Sayısal destek kontrolü, insanın anlamsal iddia etiketlemesinin yerine geçmez; şema/atıf geçerliliği, metinsel destek, LLM yanıt kapsamı, şablona dönüş ve uzman puanları ayrı raporlanır.

Yeni V3 uygulaması atıf kapsamındaki sayı, ISO tarih, para birimi ve maskelenmiş kimlikleri denetler; metindeki olgu kodunun yapılandırılmış atıf listesiyle uyumunu arar. Reddedilen yanıt için en fazla bir düzeltme yapılır. Başarısızlıkta kaynak gözlemleri gösterilir ve bunun LLM yanıtı olmadığı açıkça belirtilir. Bu açıklama geliştirmesi V2 tespit oranlarını değiştirmez. K1/K2 tam karşılaştırmasının tamamlandığı iddia edilmez.

### Seçici birleşim ve hata yönetimi

İlk V1 birleşimi, alarm, desteklenen bilgi eksikliği veya eşik yarısındaki inceleme bölgesinde geçerli LLM kararını kullanmıştır; olumsuz sonuçları korunur. V2'de yönlendirme, sabit yakın-tutar/kısa-zaman ve hesap uyuşmazlığı adaylarını da kapsar. Yeni alarm veya tür değişikliği için ilgili aileyi destekleyen, atıflı hesaplanmış olgu gerekir. LLM'nin normal demesi hedef alarmını tek başına kapatamaz: ödeme bakiyesi alarmı ancak birincil faturanın bütün yerel tahsislerinin aynı para biriminde dengeli olduğu doğrulanıp karşı kanıta bağlanırsa kapatılabilir. Alarm kapatmayan ikinci birleşim koşulu da gösterilir. LLM çekimserliği, geçersiz JSON/atıf ve teknik hatada ML korunur. Her kural yeni yanıtlar ve değerlendirme etiketleri açılmadan sabitlenir; sonuçlara göre sessizce değiştirilmez.

Yalnız LLM koşulunun ölçülebilmesi için pilot örneklemin tamamı değerlendirilir. Birleşik sistem sütunu bu yanıtları yalnız yönlendirme kuralının seçtiği kayıtlarda kullanır. Böylece örneklem dışındaki çağrı sayısının fiilen yapılmış olduğu ileri sürülmez.

### Örnekleme, ölçüm ve doğrulama

İlk pilot, beş SynB2B ve beş FinRCA test ağındaki kayıtları kaynak/ağ/model skor bölgesi tabakalarına ayırır. Her dolu tabakadan pozitif seçim olasılığıyla basit rastgele örnek alınır; gerçek etiket örnek seçiminde kullanılmaz. Her kaydın dahil edilme olasılığı ve ağırlığı saklanır. Alarm olmayan düşük skorlu kayıtlar da örneklenir; yalnız bilinen yanlışlardan seçilmiş bir kurtarma deneyi yapılmaz.

İstem, şema, seçim kuralı, girdiler ve ML kararlarının özetleri dondurulur. Yanıtlar kilitlenmeden değerlendirici etiketleri açılmaz. Bununla birlikte V3 testleri önceden incelendiği için bu çalışma **keşifsel pilot** olarak adlandırılır. Destek dönemi doğrulamasında geliştirme/kalibrasyon ve yeni testler ayrılacak; aynı üreticiden yeni tohumlar farklı üretici veya gerçek işletme doğrulaması sayılmayacaktır.

Her kaynak için aynı pilot kayıtlardaki TP/FP/FN/TN, precision, recall, F1, aile yakalama, ek bulunan ve kaybedilen hedefler raporlanır. LLM çekimserliği veya hatası kayıtları paydadan çıkarmaz: yalnız LLM taramasında hedef alarmı yok sayılır, birleşik koşulda ML kararı korunur. Normal ve kapsam dışı kayıtlara verilen hedef alarmları precision paydasına girer.

Doğrudan örneklem sonuçları, alarm grupları fazla örneklendiği için evren dağılımını temsil etmez. Ters dahil edilme olasılığıyla ağırlıklandırılan karışıklık toplamlarından ayrıca keşifsel evren oran tahminleri hesaplanır. Bunlar tam evrende LLM çalıştırılmış sonuçlar değildir; küçük pilot için üstünlük veya güven aralığı iddiası kurulmaz. Daha büyük doğrulamada örnekleme tasarımına uygun eşleştirilmiş belirsizlik analizi yapılacaktır.

## 3. Proje yönetimi

### 3.1. Çalışma takvimi

| Ay | Bilimsel iş paketi | Sorumlu | Başarı ölçütü | Katkı |
|---|---|---|---|---:|
| 1–2 | Veri/etiket eşlemesi ve deney protokolü | Emre Berk Güç, Ahmet Melih Bıçakçı; danışman gözetimi | Kapsam tablosu, cevap sızıntısı kontrolleri, sabit örnekleme manifesti | %20 |
| 3–4 | Kanıt getirme ve seçici birleşimin geliştirilmesi | Emre Berk Güç; Ahmet Melih Bıçakçı doğrulama desteği | Ortak çıktı şeması, çağrı günlüğü, çekimserlik ve hata dönüşü | %30 |
| 5–6 | Dondurulmuş yeni deney ve hata analizi | İki öğrenci; danışman yöntem değerlendirmesi | Kaynak bazında karşılaştırmalar; bütün çağrıların paydada izlenmesi | %30 |
| 7–8 | Açıklama prototipinin ve tekrarlanabilirliğin değerlendirilmesi | İki öğrenci; danışman kontrolü | İzlenebilir atıflar, yeniden hesaplanabilen tablolar ve sınırlılık analizi | %20 |

Görev dağılımı danışman ve ekip tarafından kesinleştirilecektir. Literatür, raporlama, paylaşım ve satın alma ilgili paketlerin içinde yürütülür; ayrı bilimsel iş adımı değildir.

### 3.2. Risk yönetimi

| Risk | B planı |
|---|---|
| Ücretsiz API erişiminin kesilmesi | Ücretli yedeğe geçmeden yerel koşulla sürdürmek; eksik API koşulunu açıkça bildirmek |
| LLM'nin kazanç sağlamaması | Olumsuz farkı ve yeni hataları korumak; geliştirme verisinde yeni yaklaşım tasarlayıp başka testte sınamak |
| Bağlamın eksik veya fazla uzun olması | Sınırlı kanıtı ve kesilmeyi kaydetmek; çekimserliği değerlendirmek; yeni getirme yöntemini ayrı deney yapmak |
| Seyrek pozitiflerden kaynaklanan belirsizlik | Düşük skorlu tabakaların seçim olasılığını sıfırlamadan örneklemi büyütmek; belirsiz sonuçta üstünlük ileri sürmemek |
| Gerçek veri veya uzman bulunamaması | Sentetik çalışma hedeflerini tamamlamak; hukuki ve gerçek işletme genellemesi iddiasını sınırlandırmak |

### 3.3. Araştırma olanakları ve bütçe

Mevcut bilgisayarda 32 GB RAM, 16 GB NVIDIA RTX 5070 Ti ve kurulu yerel modeller bulunmaktadır. Ön çalışma verileri, Python deney altyapısı ve masaüstü inceleme arayüzü hazırdır. Üniversitenin sağladığı olanaklar **[danışmanla tamamlanacak]**.

2209-A üst sınırı 12.000 TL olmakla birlikte bu tutarın tamamı talep edilmiş sayılmaz. Mevcut donanım, yerel model ve şu anda ücretsiz API için yeni ücret varsayılmamıştır. Kesin destek talebi, gerekli uygun giderlerin miktarı ve belgeli fiyatları belirlendikten sonra yazılacaktır. **[Gerekli gider / miktar / birim fiyat / gerekçe / teklif]** tablosu tamamlanmalıdır. Konferans katılımı, yayın, patent, konaklama ve gündelik giderleri bu bütçeye yazılmayacaktır [2].

## 4. Yaygın etki ve beklenen çıktılar

İki aşamalı bir araştırma prototipi, kaynak bazında karşılaştırmalı sonuç tabloları, olumlu/olumsuz hata analizi ve tekrar üretim yönergesi hazırlanacaktır. Kod ve paylaşımına izin verilen deney metaverisi, veri lisansları gözetilerek yayıma hazırlanabilir. Tez veya öğrenci araştırma sunumu üretilebilir; yayın kabulü veya ticari kullanım başarısı vaat edilmez. Yerel koşulun belgelenmesi, API olmadan tekrarlama imkânını destekler. Araştırma çıktıları insan incelemesine yardımcıdır; otomatik hile veya mevzuat ihlali kararı değildir.

## 5. Tamamlanmış ön çalışma ve yeni araştırmanın ayrımı

Mevcut V3, 511.250 benzersiz sentetik test kaydında raporlanmıştır. SynB2B'de seçilen modelin hedef precision/recall'ı %92,39/%73,70, doğru türle mükerrer yakalama oranı %47,40'tır. FinRCA modeli değiştirilmemiştir. Toplam kabul koşulları sağlanmamıştır [4]. Bu oranlar önceki deneyin üç eğitim tohumu ve beş ağ ortalamalarıdır; yeni LLM pilotunun sonucu değildir.

İlk System 2 V1 pilotu 100 ortak kayıtta iki modelle tamamlandı. İki LLM de bu pilotta ML tahmini ve skorunu görmedi; birleşim ML kararını daha sonra kullandı. Aşağıdaki değerler doğrudan aynı pilot örneklemindeki ikili hedef tespit oranlarıdır; ağırlıklı evren tahmini veya yeni V2 koşulunun sonucu değildir [10].

| Kaynak | Yalnız ML P / R | EVREN ile V1 birleşim P / R | Yerel modelle V1 birleşim P / R |
|---|---|---|---|
| SynB2B · 45 kayıt | %86,67 / %68,42 | %100 / %31,58 | %86,67 / %68,42 |
| FinRCA · 55 kayıt | %94,74 / %94,74 | %84,21 / %84,21 | %94,74 / %94,74 |

Yerel model 94 çekimserlik ve 5 geçersiz atıf üretti. V1 birlikte precision/recall artışı göstermedi; bu olumsuz sonuç korunur. Destek dönemi işi, tamamlanmış pilotu tekrar yapılacak gibi göstermek yerine ayrı geliştirme/doğrulama tasarımı, yeni testler, getirme/istem karşılaştırmaları, örneklem büyüklüğü ve açıklama kalitesinin sistematik incelenmesidir. H1 ve H4 bu yeni araştırma için hipotezdir; ön çalışmaların başarı iddiası değildir.

Sonraki V2 ön çalışmasında ilişkisel getirme, hesaplanmış olgular, yöntem kartları ve kaynaklı açıklama uygulanmış; V1 kayıtlarıyla çakışmayan yeni 100 kayıt iki sağlayıcıyla değerlendirilmiştir. Bu kayıtlar aynı önceden incelenmiş sentetik dünyalardan gelir. Her iki V2 koşulu ML hipotezi desteklidir; kör koşul sonucu değildir. EVREN birleşimi SynB2B örnekleminde ML P/R %80/%60 değerlerini %69,23/%90'a değiştirmiş; 6 ek hedef ve 5 ek yanlış alarm üretmiştir. F1 %68,57'den %78,26'ya çıkmıştır. Yerel birleşim bu kaynakta ML ile aynı kalmıştır. FinRCA'da ML %89,47/%100; yerel birleşim %80,95/%100; EVREN birleşimi %73,91/%100 vermiştir. Bu doğrudan örneklem sonuçları ağırlıklı evren tahminleri değildir. Precision kaybı nedeniyle yararlılık hedefi sağlanmamış; ana ML kararı korunmuştur [11].

V2'de yerel 82, EVREN 75 yanıt şema/yapılandırılmış atıf kontrolünü geçmiştir. Teknik başarısızlıklar paydada kalmıştır. Ayrıca 21 yerel ve 19 EVREN yanıtında metindeki olgu/kayıt kodu ile atıf listesinin uyuşmazlığı görülmüş ve arayüzde işaretlenmiştir. Atıf kontrolü anlamsal doğruluk yerine kullanılmamıştır. 60 açıklamalık kör pilot puanlama formu hazırlanmış, insan değerlendirmesi henüz yapılmamıştır. Bu tamamlanmış ön çalışmalar, destek dönemindeki bağımsız doğrulama ve getirme/istem ayrıştırma araştırmasının yerine sayılmayacaktır.

V3 açıklama geliştirmesinde, daha önce görülmüş üç kayıt iki modelle kontrol edilmiştir. Son turdaki altı yanıt metin/atıf ve atıf kapsamına bağlı literal destek denetimini geçmiştir; yerel modelin tekrar adayında çekimserliği sürmektedir. Eski 100 girdinin kaynak şablonları da çıktı sözleşmesini geçmiştir. Bunlar geliştirme/yeniden kontrol sonuçlarıdır; yeni precision/recall ölçümü veya tamamlanmış anlamsal uzman değerlendirmesi değildir. Ayrıntılar: ../system2_v3/UYGULAMA_VE_SONUCLAR_20261028.md.

30 yeni kayıttaki kontrollü ön çalışmada, aynı doğrulayıcı ve üretim ayarlarıyla önceki/güçlendirilmiş komut ile ilişkili/yalnız ana kayıt kanıtı karşılaştırılmıştır (iki model × üç koşul × 30 kayıt). Bütün koşullar ML hipotezini görmüştür. SynB2B’nin 15 kaydında EVREN birleşimi iki tam kanıt komutunda da ML precision %100 değerini koruyup recall’ı %50’den %100’e; yerel güçlendirilmiş komut %70’e çıkarmıştır. FinRCA’nın 15 kaydında güçlendirilmiş EVREN birleşimi ML P/R %100/%83,33 değerlerini %66,67/%100’e değiştirmiş; 1 ek hedef ve 3 yeni yanlış alarm üretmiştir. Yerel güçlendirilmiş komut FinRCA’da recall kazandırmamış ve precision’ı %83,33’e düşürmüştür. Güçlendirilmiş komutun genel üstünlüğü gösterilmemiştir. Bu küçük, aynı sentetik dünyalardan gelen örneklem yeni dünya veya gerçek şirket doğrulaması değildir; ödeme bakiyesi pozitif örneği bulunmadığından o ailenin recall’ı ölçülmemiştir. 180 değerlendirmenin tamamı paydada tutulmuş; 64 yerel ve 89 API yanıtı mekanik destek kontrollerini geçmiştir. Güncel 60 açıklamalık kör form hazırlanmış, insan puanları henüz toplanmamıştır. Bu sonuçlar destek dönemi için bağımsız doğrulama, hata inceleme ve açıklama değerlendirme araştırmasını gerekçelendiren ön çalışmadır [12].

## Kaynaklar

[1] Ghawate, P. (2026). FinRCA-Bench: Benchmarking Evidence Retrieval and Reasoning for Financial AI Systems. arXiv:2608.18534. DOI:10.48550/arXiv.2608.18534. https://arxiv.org/abs/2608.18534

[2] TÜBİTAK. 2209-A program sayfası. Erişim:28.10.2026. https://tubitak.gov.tr/tr/burslar/lisans-onlisans/destek-programlari/2209-universite-ogrencileri-arastirma-projeleri-destekleme-programi

[3] TÜBİTAK. 2026 çağrı duyurusu ve başvuru içeriği bilgi notu. https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_2026_Yili_Cagri_Duyurusu.pdf ; https://tubitak.gov.tr/sites/default/files/2026-10/2209-A_Basvuru_Icerigi_Bilgi_Notu.pdf

[4] Proje ön çalışma raporu. docs/PAYABLES_MODEL_V3.md ve docs/TEZ_DENEY_OMURGASI.md. Sayısal sonuçlar ve kapsam sınırları yerel deney kayıtlarıyla ilişkilidir.

[5] Sharma,A. (2026). SynB2B-Fraud: A Synthetic Dataset for Fraud Detection in B2B Payment Networks. Zenodo. DOI:10.5281/zenodo.21668281. https://zenodo.org/records/21668281

[6] Schreyer,M., Sattarov,T., Borth,D., Dengel,A. ve Reimer,B. (2017; güncellenmiş sürüm2018). Detection of Anomalies in Large Scale Accounting Data using Deep Autoencoder Networks. DOI:10.48550/arXiv.1709.05254. https://arxiv.org/abs/1709.05254

[7] Roy Choudhury,M. ve ark. (2025). TABARD: A Novel Benchmark for Tabular Anomaly Analysis, Reasoning and Detection. Findings of EMNLP 2025. https://aclanthology.org/2025.findings-emnlp.1189/

[8] Huang,H. ve ark. (2026). Integrating Data Validation with Large Language Models for Regulation-Guided Tabular Anomaly Detection. ACL 2026. DOI:10.18653/v1/2026.acl-long.297. https://aclanthology.org/2026.acl-long.297/

[9] Zhao,X., Leng,X., Wang,L., Wang,N. ve Liu,Y. (2025). Efficient anomaly detection in tabular cybersecurity data using large language models. Scientific Reports 15, 3344. DOI:10.1038/s41598-025-88050-z. https://www.nature.com/articles/s41598-025-88050-z

[10] Proje System 2 pilot raporu (28.10.2026). SYSTEM2_PILOT_SONUCLARI.md; ilgili dondurulmuş deney:pilot-20261028-b.

[11] Proje System 2 V2 sonuç raporu (28.10.2026). ../system2_v2/SONUCLAR_20261028.md; dondurulmuş deney: v2-holdout-20261028-a. Ham yanıt, kaynak, kod ve değerlendirme kilitleri yerel deney dizinindedir.

[12] Proje kontrollü System 2 pilot raporu (28.10.2026). ../system2_controlled/SONUCLAR_20261028.md; deney: controlled-20261028-a. Aynı sentetik dünyalarda kayıt düzeyinde ayrılmış, ortak doğrulayıcılı komut/kanıt karşılaştırması.

## Başvuru öncesi tamamlanacaklar

Danışman ve ekip onayı, kesin bütçe ve kurumun sağlayacağı olanaklar tamamlanacaktır. Yapay zekâ araçları taslak ve yazılım geliştirme desteğinde kullanılmıştır; kullanılan araçlar ve katkıları başvuru sisteminin ve güncel TÜBİTAK rehberinin gerektirdiği biçimde beyan edilmelidir. Nihai metin, kaynaklar, sayısal sonuçlar ve bilimsel iddialar ekip ile akademik danışman tarafından kontrol edilmelidir.
