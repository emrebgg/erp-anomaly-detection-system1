# Satıcı Faturası ve Ödemelerde Kanıt Getirme Destekli İki Aşamalı Anomali Tespiti ve Açıklama

28 Ekim 2026. Altı aylık güncel metin; TYBS alanlarına aktarım ve danışman kontrolü içindir. Başvuru gönderilmemiştir.

- Yürütücü: Emre Berk Güç
- Proje ortağı: Ahmet Melih Bıçakçı
- Akademik danışman: İsmet Karaduman
- Üniversite: Kocaeli Sağlık ve Teknoloji Üniversitesi
- Bölüm: Bilgisayar Mühendisliği
- Süre: 6 ay

## Özet

Satıcı faturaları ve ödeme kayıtlarındaki tutarsızlıkların incelenmesi, farklı tablolarda bulunan kanıtların bir araya getirilmesini gerektirir. Aynı tutarlı iki kayıt her zaman mükerrer fatura olmadığı gibi, bakiye farkı da tek başına hatalı ödeme anlamına gelmez. Bu araştırmanın amacı, mevcut makine öğrenmesi modellerine kanıt getirme destekli bir büyük dil modeli katmanı eklenmesinin anomali tespitine ve Türkçe açıklama kalitesine katkısını ölçmektir. Çalışma; fatura tekrarı, ödeme geçerliliği, fatura-ödeme bakiyesi ve satıcı hesabı eşleşmesi aileleriyle sınırlıdır.

İlk aşamada dondurulmuş makine öğrenmesi modeli aday kayıtları belirleyecektir. İkinci aşamada büyük dil modeli, izin verilen kaynak kayıtları ve kodla hesaplanan olguları kullanarak sınıf önerisi, gerekçe, karşı kanıt, eksik bilgi ve sonraki kontrol önerileri üretecektir. İlişkili kayıt getirme, sınırlı kanıt ve sistem komutu koşulları ortak kayıtlar ve aynı çıktı denetimleriyle karşılaştırılacaktır. Gerçek sınıflar modellere verilmeyecek; teknik hata ve çekimserlik kayıtları değerlendirmeden çıkarılmayacaktır.

Altı aylık çalışma, veri ve deney protokolü, kanıt getirme ve doğrulama geliştirmesi, ayrılmış testler ve kör açıklama değerlendirmesi olarak dört iş paketinde yürütülecektir. İki sentetik kaynaktan toplam 600 yeni kayıt üzerinde precision, recall, F1 ve yanlış alarm sayıları kaynak bazında raporlanacaktır. Seçilme olasılıkları korunacak; örneklem sayımları ile ağırlıklı tahminler ayrılacaktır. Açıklamalar, model kimliği gizlenmiş değerlendirmeyle olgusal doğruluk, ilgililik, kanıt desteği ve uygulanabilirlik açısından incelenecektir. Yerel model ana araştırma koşuludur; ücretsiz uzak model erişimi sürerse ek karşılaştırma yapılacaktır.

Ön pilotlar, bazı koşullarda yakalama artışına rağmen yeni yanlış alarmlar oluştuğunu göstermiştir. Bu nedenle başarı artışı sonuç olarak varsayılmamaktadır. Beklenen çıktılar, tekrarlanabilir bir araştırma prototipi, karşılaştırmalı hata analizi ve kaynak bağlantılı açıklama değerlendirme paketidir. Bulgular gerçek işletme veya hukuki ihlal doğrulaması olarak sunulmayacaktır.

## Konunun önemi ve araştırma önerisinin bilimsel niteliği

Satıcı faturası, ödeme tahsisi, banka hareketi ve satıcı hesap geçmişi çoğu zaman ayrı tablolarda tutulur. Bu nedenle bir anomalinin bulunması ile neden inceleme gerektirdiğinin açıklanması farklı problemlerdir. Kısmi ödeme, bölünmüş tahsis veya benzer tutarlı meşru işlemler yanlış alarm oluşturabilir. Yanlış alarmlar, inceleme kapasitesini tüketirken kaçırılan kayıtlar da kontrol kapsamını sınırlar. Araştırma, bu dar muhasebe sürecinde tespit katkısını açıklama desteğiyle birlikte ve kaynak bazında ölçmeyi hedeflemektedir.

Muhasebe kayıtlarında derin otoenkoderlerle anomali puanlama üzerine çalışmalar bulunmaktadır [1]. Kanıt getirme destekli üretim yaklaşımı, dil modelinin yanıtını haricî bilgiyle beslemek için bir temel sağlamaktadır [2]. Tablosal anomali araştırmaları ise komut tasarımının ve hata türünün model davranışını değiştirebildiğini göstermektedir [3]. Finansal mutabakatta yapılan bir çalışma, doğru işlem ilişkilerine erişim ile modelin son sınıf tahmininin ayrı ölçülmesi gerektiğini ortaya koymaktadır [4]. Bu çalışmalar yöntem seçimini gerekçelendirmektedir; farklı sınıf uzaylarında yayımlanan başarı oranları projemizin başarı oranı gibi kullanılmayacaktır.

Bu proje, kaynak kayıt getirme, sistem komutu ve seçici birleşimin katkılarını aynı kayıtlar üzerinde ayırarak inceleyecektir. Bir atfın mevcut olması, açıklamanın anlam bakımından doğru olduğu şeklinde yorumlanmayacaktır. Yeni bir temel öğrenme algoritması geliştirme veya bütün muhasebe hatalarını kapsama iddiası yoktur. Araştırma katkısı, mevcut bir modelin hangi koşullarda yarar sağladığını, hangi koşullarda yanlış alarm ürettiğini ve açıklamaların hangi kanıtlara dayandığını ortak bir değerlendirme düzeniyle görünür kılmaktır.

Araştırma sorusu şudur: Kaynak kayıtları ve hesaplanmış olgularla desteklenen bir büyük dil modeli, dondurulmuş makine öğrenmesi kararlarına eklendiğinde, kaynak bazında tespit sonuçlarını ve anomali açıklamalarının değerlendirilebilirliğini nasıl değiştirir?

H1: Kanıta bağlı seçici birleşim, yalnız makine öğrenmesine göre recall artışı sağlayabilir; precision kaybı ayrıca ölçülmelidir. Önceden belirlenen yararlılık hedefi, precision kaybı en fazla iki yüzde puanı iken recall artışının en az beş yüzde puanı olmasıdır. Bu eşikler başarı vaadi değildir.

H2: İlişkili kayıtlar ve hesaplanmış olgular, yalnız ana kaydı gören koşula göre LLM görüşünü ve açıklama desteğini değiştirebilir. Birleşimdeki farkın, kanıt gerektiren karar kapısından da etkilenebileceği ayrıca incelenecektir.

H3: Güçlendirilmiş sistem komutu, sabit kanıt ve doğrulayıcı altında destek kontrollerinden geçen yanıt oranını artırabilir; tespit başarısını bütün kaynaklarda artıracağı varsayılmayacaktır.

H4: Kaynak bağlantılı açıklamalar, yalnız şablon ve sınırlı kanıt koşullarına göre insan değerlendiricilerden daha yüksek olgusal doğruluk ve uygulanabilirlik puanı alabilir. Bu hipotez otomatik atıf sayımlarıyla doğrulanmış sayılmayacaktır.

Konu, yapay zekânın hesap verilebilir karar desteğinde kullanılmasına yönelik bir araştırmadır. Kritik teknoloji alanlarıyla ilişkisi, tablosal verilerde makine öğrenmesi ve dil modeli yöntemlerinin geliştirilmesi ve sınırlarının ölçülmesi üzerinden kurulmaktadır; öncelikli alan seçimi başvuru sistemindeki güncel sınıflandırmaya göre yapılacaktır.

## Amaç ve hedefler

Araştırmanın amacı, satıcı faturası ve ödeme mutabakatında mevcut makine öğrenmesi modelini tamamlayan, kaynak bağlantılı açıklamalar üreten bir ikinci aşamanın yararını ve hata maliyetini ölçmektir. Yazılım geliştirmesi bu ölçümün aracıdır; araştırma sonucu yalnız çalışan bir arayüzden ibaret olmayacaktır.

1. İlk ayda iki sentetik kaynak için dört hedef aile, normal kayıtlar, geçerli istisnalar ve kapsam dışı durumları içeren bir kapsam tablosu; veri ayrımı, örnekleme ve değerlendirme protokolü hazırlanacaktır.

2. İkinci ve üçüncü aylarda ilişkili kayıt getirme, kesin ondalık tutar hesapları, ortak çıktı sözleşmesi ve en fazla tek onarım sonrası kaynak şablonuna dönüş akışı geliştirilecektir. Gerçek etiket veya üretici cevap alanının LLM girdisine girmediği otomatik olarak denetlenecektir.

3. Dördüncü ve beşinci aylarda, önceki pilotlardan ve geliştirme kayıtlarından ayrılmış en az beş yeni dünya/kaynak üzerinden kaynak başına 300, toplam 600 kayıt seçilecektir. Üç LLM koşulu aynı kayıtlarda karşılaştırılacak; model ve teknik hata durumlarının tamamı saklanacaktır.

4. Her kaynak için temel ML, LLM görüşü ve seçici birleşimin TP, FP, FN, TN, precision, recall ve F1 değerleri; doğru tür tahminleri, ek bulunan hedefler ve yeni yanlış alarmlar raporlanacaktır. Pozitif örneği bulunmayan aile için recall hesaplanmış gösterilmeyecektir.

5. Altıncı ayda kaynak başına 30 ortak vaka üzerinde şablon, sınırlı kanıt ve tam kanıt açıklamaları hazırlanacaktır. İki bağımsız değerlendirici hedeflenerek 60 vaka için toplam 180 metnin kör puanlanması, uyuşmazlıkların ve desteklenmeyen iddiaların incelenmesi planlanmaktadır. Değerlendirici erişimi ve gerekli etik süreçler çalışma başlamadan netleştirilecektir.

6. Kod sürümü, kaynak özetleri, örnekleme manifesti ve çıktı kilitleriyle bir tekrar üretim paketi; kaynak bazında iki sonuç tablosu ve bir açıklama değerlendirme paketi hazırlanacaktır. H1 hedefi sağlanmasa da sonuçlar ve sınırlılıklar değiştirilmeden raporlanacaktır.

## Yöntem

Araştırma tasarımı ve veriler

Çalışma, iki ayrı sentetik kaynak üzerinde eşleştirilmiş yöntem karşılaştırmasıdır. İşlem geçmişi içeren SynB2B-Fraud kaynağı [5] ile fatura, ödeme, tahsis ve banka ilişkilerini içeren FinRCA-Bench [4] ayrı değerlendirilir. Hedef aileler fatura tekrarı, ödeme geçerliliği, fatura-ödeme bakiyesi ve hesap eşleşmesidir. Bir kaynağın yapısal olarak desteklemediği aileler o kaynakta ölçülmez. Kapsam dışı sınıfı, yetersiz kanıt çekimserliğinden ayrıdır. Hedef dışı bir kayda verilen hedef alarmı, hedef tespit precision hesabında yanlış alarm sayılır.

Mevcut eğitim ve modeller ön çalışma olarak korunacaktır. Yeni destek dönemi işinde, önceden kullanılmamış en az beş üretim tohumu/kaynak ile yeni doğrulama dünyaları hazırlanacaktır. Aynı sentetik üreticiden farklı tohumlar, farklı gerçek işletme veya farklı üretici testi sayılmayacaktır. Geliştirme, kalibrasyon ve test kayıtları ayrılacak; test sonuçları görüldükten sonra komut veya eşik ayarlanmayacaktır. Başlangıçta ayrılan geliştirme kayıtlarında yöntem seçimi tamamlanacak, ardından seçilen model, komut, getirme sınırları ve birleşim kuralı dondurulacaktır.

Örnekleme

Kaynak başına 300 kayıt, dünya ve ML skor dilimi tabakalarından etikete bakılmadan seçilecektir. Beş dünya ve üç skor diliminin 15 dolu hücresinde yaklaşık 20 kayıt hedeflenir; hücre büyüklükleri ve kesin tahsis planı seçimden önce kaydedilir. Her dolu hücrede seçilme olasılığı pozitif tutulur. Aile bazında pozitif sayısı yetersiz kalırsa ek bir etiketli tanısal alt küme ayrıca hazırlanabilir; bu alt küme olasılıklı ana örneklemin genel precision/recall hesabına karıştırılmaz. 300 kayıt/kaynak, altı aylık öğrenci projesi için uygulanabilir bir araştırma hedefidir; belirli bir farkı saptama gücü sağladığı ileri sürülmez.

System 1 ve kanıt getirme

System 1, dondurulmuş makine öğrenmesi puanı ve sınıf önerisini sağlar. System 2 girdisi; birincil kayıt, izin verilen operasyonel alanlar, ilişkiyle bağlı kayıtlar, kodla hesaplanmış olgular, araştırma yöntemi kartları ve arama kapsamıdır. Fatura-ödeme-tahsis bağlantıları, açık banka referansları ve işlem tarihindeki satıcı hesap geçmişi kullanılır. Yakın tutar/zaman benzerliği kesin mükerrerlik kanıtı sayılmaz. İşlem geçmişinde gelecekteki kayda erişilmez. Kimlikler eşitlik ilişkileri korunarak maskelenir; gerçek sınıf, beklenen cevap, neden grafı ve üretici açıklamaları dışlanır. Tutar ve bakiye hesapları, kayan nokta yuvarlaması yerine kesin ondalık hesaplarla gerçekleştirilir. Yöntem kartları aile filtresi ve metin benzerliğiyle getirilir; bağlayıcı mevzuat olarak sunulmaz.

Karşılaştırma koşulları

K0, kaynak olgularının LLM kullanmadan sabit Türkçe şablonla sunulmasıdır; temel ML kararı değişmez. K1, yalnız ana operasyonel kayıt ve doğrulanmamış ML hipoteziyle çalışan LLM koşuludur. K2, aynı hipotezle ilişkili kayıt ve hesaplanmış olgu desteği alan LLM koşuludur. K2 içinde standart ve güçlendirilmiş sistem komutu, aynı kanıt paketi ve aynı doğrulayıcıyla karşılaştırılacaktır. Böylece her model için üç üretim koşulu bulunur: K1, K2 standart ve K2 güçlendirilmiş. Bunların LLM görüşleri, ML hipotezinden bağımsız kör LLM sonucu olarak adlandırılmayacaktır.

Yerelde çalıştırılabilen model ana koşuldur. Ücretsizliği çağrıdan önce doğrulanan uzak model, erişim sürdüğü sürece ikincil karşılaştırmadır. Ücretli API'ye otomatik geçiş yapılmaz. Uzak erişim sona ererse ana araştırma yerelde sürdürülür; eksik karşılaştırma açıkça raporlanır. Aynı kayıt, çıktı şeması, sıcaklık, çıktı sınırı ve onarım bütçesi korunur. Sağlayıcının sunduğu model sürümü, kullanım ve zaman bilgileri saklanır; tam deterministik tekrar garantisi verilmez.

Çıktı doğrulama ve birleşim

Model sınıf önerisi, kısa Türkçe gerekçe, kaynak/olgu atıflı iddialar, karşı kanıt, eksik bilgi ve sonraki kontrol önerileri üretir. Şema, atıf kapsamı ve ilgili kayıtlar içindeki sayı, tarih ve kimlik desteği otomatik denetlenir. En fazla bir onarım yapılır; ilk yanıt ve hata korunur. Başarısızlıkta kaynak şablonuna dönülür. Bu kontroller anlamsal veya hukuki doğruluk garantisi değildir.

Seçici birleşim, etiketten bağımsız yönlendirme ve kodla doğrulanmış olgu kapısı üzerinden ek inceleme adayları üretir. Ana analiz mevcut hedef alarmlarını korur; bu kural yanlış alarmları azaltamaz. Kaynakta ilgili hesap bulunmadığında LLM görüşü kararı tek başına değiştiremez. K1 hesaplanmış olgu içermediğinden, birleşimdeki K1-K2 farkı sabit karar kapısının etkisini de içerir. Bu nedenle ham LLM görüşleri ayrıca raporlanır. İnsan incelemesi ekranında güncel açıklama istemek, dondurulmuş deney sonucunu değiştirmez.

Değişkenler ve istatistiksel değerlendirme

Bağımsız değişkenler kanıt kapsamı, sistem komutu ve model koşuludur. Bağımlı değişkenler kaynak bazında precision, recall, F1, yanlış alarm/kaçırma sayıları, doğru tür yakalama, çekimserlik, teknik hata ve açıklama puanlarıdır. ML modeli, örneklem, çıktı denetimleri ve üretim ayarları karşılaştırmalarda sabit tutulur. Bütün model koşullarının yanıtları kilitlenmeden test etiketleri açılmaz. Geçersiz yanıtlar ve servis hataları paydadan çıkarılmaz; LLM tespitinde yetersiz kanıt, birleşimde mevcut ML kararını koruma olarak işlenir.

Örneklem sayımları ile ters seçilme olasılığıyla ağırlıklandırılmış oran tahminleri ayrı hesaplanır. Kaynak bazındaki eşleştirilmiş farklar, tabakaları ve kayıt eşleşmesini koruyan 2000 tekrar örnekleme ile belirsizlik açısından incelenecektir. Çıkarım sabit sentetik dünyalara koşulludur; dünyalar arası gerçek işletme genellemesi yapılmaz. Teknik uygulama ve yeniden örnekleme türü test etiketleri açılmadan protokole yazılacaktır. Belirsizlik genişse üstünlük iddiası kurulmaz; ek karşılaştırmalar keşifsel olarak işaretlenir.

Açıklama değerlendirmesi

Etiket veya model başarısına göre seçilmeyen 30 vaka/kaynak için K0, K1 ve geliştirmede seçilmiş K2 açıklamaları hazırlanır. Model kimliği ve gerçek test etiketi gizlenir. Her metin 1-5 ölçeğinde olgusal doğruluk, ilgililik, kanıt desteği ve sonraki kontrolün uygulanabilirliği açısından puanlanır; desteklenmeyen iddia ve karşı kanıtın bulunması ayrıca kaydedilir. Şablona dönülen çıktılar dışlanmaz; özel eşleme ile gerçek LLM yanıtlarından ayrı analiz edilir. İki değerlendirici önce bağımsız puan verecek, boyut bazında ağırlıklı kappa ve uyuşmazlıklar raporlanacaktır. İnsan katılımcı çalışmasına ilişkin etik onay veya muafiyet gerekliliği, veri toplanmadan önce üniversitenin yetkili birimi ve danışmanla netleştirilecektir. Değerlendirici erişimi henüz sağlanmış kabul edilmez.

Ön çalışmalar

Mevcut yazılım ve pilotlar destek öncesi fizibilitedir [6]. Önceki 100 kayıtlık pilotta yakalama artışı bazı kaynaklarda precision kaybıyla birlikte görülmüştür. Sonraki 30 yeni kayıttaki kontrollü pilotta iki model ve üç koşul için 180 değerlendirme tamamlanmıştır. İşlem geçmişi kaynağının 15 kaydında uzak model birleşimi precision %100 korunurken recall'ı %50'den %100'e; yerel güçlendirilmiş koşul %70'e taşımıştır. Mutabakat kaynağının 15 kaydında uzak güçlendirilmiş koşul precision'ı %100'den %66,67'ye düşürmüş, recall'ı %83,33'ten %100'e çıkarmıştır. Ödeme bakiyesi pozitif örneği bulunmamıştır. Kontrolleri 64/90 yerel ve 89/90 uzak yanıt geçmiştir; insan puanlaması yapılmamıştır. Bu küçük pilotlar aynı sentetik dünyalardan geldiği için yeni destek dönemi doğrulamasının yerine sayılmayacaktır.

## Çalışma takvimi

Takvim, desteğin yürürlüğe alınmasından itibaren göreli aylarla planlanmıştır. Altı aylık süre, son sınıf ders ve mezuniyet takvimiyle birlikte danışman tarafından kontrol edilecektir. İş paketi katkıları toplam %100'dür. Literatür, raporlama, sonuç paylaşımı ve satın alma ilgili bilimsel paketlerin içinde yürütülür; bağımsız iş adımı değildir.

| Dönem | Bilimsel faaliyet | Sorumlu | Başarı ölçütü | Katkı |
|---|---|---|---|---|
| Ay 1 | Veri ayrımı ve deney tasarımı | Emre Berk Güç ve Ahmet Melih Bıçakçı | İki kaynak için kapsam tablosu; en az beş yeni dünya/kaynak; sızıntı testleri ve dondurulabilir örnekleme protokolü | %20 |
| Ay 2-3 | Kanıt getirme ve açıklama denetimlerinin geliştirilmesi | Emre Berk Güç; Ahmet Melih Bıçakçı doğrulama desteği | Üç ortak üretim koşulu; sürümlü komutlar; kaynak hesabı, tek onarım ve şablon dönüşü; geliştirme sonunda kod/girdi kilidi | %30 |
| Ay 4-5 | Ayrılmış tespit deneyleri ve hata analizi | İki öğrenci; danışman yöntem gözetimi | Toplam 600 yeni kayıt; bütün yanıtların kaydı; iki kaynakta ML/LLM/birleşim tabloları ve eşleştirilmiş farklar | %30 |
| Ay 6 | Kör açıklama ve tekrar üretim değerlendirmesi | İki öğrenci; danışman değerlendirme koordinasyonu | 60 vaka için 180 metin; iki bağımsız puanlama hedefi; uyum analizi; bir tekrar üretim paketi ve sınırlılık raporu | %20 |

## Risk yönetimi

Riskler, araştırmanın temel tespit ve açıklama hedefini koruyacak biçimde ele alınacaktır. Test sonuçları görüldükten sonra aynı test üzerinde ayar yapılarak kazanç üretilmeyecektir.

| Risk | B planı ve sonuçların yorumu |
|---|---|
| Ücretsiz uzak model erişiminin sona ermesi | Ana karşılaştırma yerel modelle tamamlanır. Ücretli API'ye geçilmez; eksik uzak koşul ve tarihleri raporlanır. |
| Precision kaybı veya recall kazancı olmaması | Temel ML kararı korunur; olumsuz fark ve hata türleri yayımlanır. Yeni yöntem yalnız geliştirme verisinde tasarlanır ve başka testte sınanır. |
| Eksik kanıt, geçersiz metin veya uzun bağlam | Getirme sınırı ve eksik alanlar kaydedilir; tek onarım ardından kaynak şablonuna dönülür. Başarısız yanıtlar paydada kalır. |
| Seyrek hedef aileleri ve geniş belirsizlik | Ana örneklemin seçilme olasılıkları korunur. Ayrı tanısal alt küme genel oran hesabına katılmaz; yetersiz ailede sonuç ölçülemedi olarak verilir. |
| Değerlendirici veya etik sürecin gecikmesi | Yetkili birim süreci veri toplamadan başlatılır. Erişim sağlanmazsa insan doğruluğu ölçüldüğü iddia edilmez; açıklama hedefinin eksik kısmı ve otomatik ölçümlerin sınırı raporlanır. |
| Kişisel bilgisayarda zaman veya depolama kısıtı | İşler sırayla ve kesintiden devam edebilir çalıştırılır; ham yanıt ve kaynak özetleri yedeklenir. Yeni kurulum veya donanım başarının önkoşulu yapılmaz. |

## Araştırma olanakları

Çalışma ekip üyelerinin mevcut kişisel bilgisayarlarıyla yürütülecektir. Ön çalışmada kullanılan bilgisayarda 32 GB RAM ve 16 GB ekran kartı belleği bulunan bir grafik işlemci vardır; yerel model çalıştırma ortamı ve Python deney altyapısı kuruludur. Bu donanım için yeni satın alma planlanmamaktadır. Diğer kişisel bilgisayarlar belge hazırlama, sonuç inceleme ve kod kontrolünde kullanılabilir.

İki sentetik veri kaynağının yerel kopyaları, makine öğrenmesi kararları, ilişkisel kanıt getirme kodu, kayıt görüntüleme arayüzü ve deney kilitleme araçları hazırdır. Gerekli olmayan üniversite laboratuvarı, ücretli bulut, gerçek şirket verisi veya dış uzman erişimi mevcutmuş gibi varsayılmamıştır. Akademik danışman yöntem, kapsam ve bilimsel içerik kontrolünde rehberlik edecektir. Uzak modelin ücretsiz erişimi sona erse de ana araştırma yerel kaynaklarla yürütülebilecektir.

İsteğe bağlı yazılım aboneliği bütçe talebinden ayrı değerlendirilmiştir; bu giderin uygun görülmemesi araştırmanın temel yöntemini değiştirmeyecektir.

## Araştırma önerisinin yaygın etkisi

Bilimsel ve akademik çıktılar: İki kaynak için karşılaştırmalı tespit tabloları, sistem komutu ve kanıt kapsamı analizi, olumlu/olumsuz hata incelemesi ve bir açıklama değerlendirme raporu üretilecektir. Bir öğrenci araştırma sunumu veya bitirme çalışması çıktısı hazırlanması hedeflenmektedir; yayın kabulü vaat edilmemektedir.

Teknik ve toplumsal katkı: Bir karar destek prototipi, inceleme adayını hangi kaynak kayıtlara dayandırdığını ve hangi bilgilerin eksik olduğunu kullanıcıya gösterecektir. Yanlış alarmlar ve çekimserlik açıkça sunulacağından, anomali skorunun kesin hata veya hile kararı gibi kullanılmasının sınırları anlaşılabilecektir. Gerçek işletme maliyet tasarrufu veya mevzuata uygunluk kazanımı bu sentetik araştırmanın ölçülmüş çıktısı olarak ileri sürülmeyecektir.

Tekrarlanabilirlik ve araştırmacı yetiştirme: Sürümlü kod, paylaşımına izin verilen deney metaverisi, bir tekrar üretim yönergesi ve kör puanlama formu hazırlanacaktır. Veri lisansları ve kişisel veri sınırları korunarak paylaşım planlanacaktır. İki öğrenci; veri ayrımı, örnekleme, eşleştirilmiş değerlendirme ve bilimsel sınırlılıkların raporlanmasında deneyim kazanacaktır. Kod ve protokolün hazırlanması, tespit oranı artmasa da araştırma çıktısı olacaktır.

## Belirtmek istediğiniz diğer konular

Destek öncesi ön çalışmaların ayrıntıları, yayımlanmamış proje raporlarında korunmuştur [6]. Kontrol edilen 30 yeni kaydın sonuçları aşağıdadır. Her kaynak 15 kayıt içerir; bu sayılar küçük örneklem sayımlarıdır ve ağırlıklı evren tahmini değildir. Yerel ve uzak model aynı kayıtları, ML hipotezi gösterilmiş olarak değerlendirmiştir. Güçlendirilmiş komut bütün koşullarda daha iyi çıkmamıştır. Bu nedenle yeni çalışma, geliştirmeden ayrılmış veri ve önceden dondurulmuş karşılaştırmalar içermektedir.

İnsan açıklama değerlendirmesi tamamlanmamıştır. Kaynak atıf ve sayı/tarih kontrolleri, gerekçenin insan tarafından doğrulandığı şeklinde sunulmayacaktır. Kod geliştirmesi, öneri metninin düzenlenmesi ve teknik dokümantasyonda üretken yapay zekâ desteği kullanılmıştır; kullanılan araçlar ve katkıları ayrı kullanım notunda açıklanmıştır. Bilimsel sonuç, kaynak ve nihai metin kontrolünün sorumluluğu proje ekibi ve akademik danışmandadır.

| Kaynak | Temel ML P / R | Yerel birleşim P / R | Uzak birleşim P / R |
|---|---|---|---|
| İşlem geçmişi | %100 / %50 | %100 / %70 | %100 / %100 |
| Mutabakat | %100 / %83,33 | %83,33 / %83,33 | %66,67 / %100 |

## Ekler

Eklenebilecek yardımcı materyal, kör açıklama puanlama yönergesidir. Her metin için olgusal doğruluk, ilgililik, kanıt desteği ve uygulanabilirlik 1-5 puanla değerlendirilir. Ayrıca desteklenmeyen iddia ve karşı kanıt işaretlenir. İki değerlendirici önce bağımsız çalışır; model kimliği ve gerçek test etiketi gizlenir. Şablonlar ile gerçek LLM yanıtları, değerlendirme sonrasında özel eşleme üzerinden ayrılır. Katılımcı bilgileri yerine yalnız gerekli takma değerlendirici kodları tutulur.

Başvuru ekranı yardımcı dosya kabul ederse yalnız değerlendirmeye katkı sağlayan yönerge ve özet sonuç tablosu eklenmelidir. Ham kaynak veriler, API anahtarları, kişisel hesap bilgileri ve özel eşleme dosyaları başvuru paketine alınmamıştır.

## Kaynaklar

[1] Schreyer, M., Sattarov, T., Borth, D., Dengel, A. ve Reimer, B. 2017, güncellenmiş sürüm 2018. Detection of Anomalies in Large Scale Accounting Data using Deep Autoencoder Networks. arXiv:1709.05254. DOI: 10.48550/arXiv.1709.05254. https://arxiv.org/abs/1709.05254
[2] Lewis, P. ve ark. 2020. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. Advances in Neural Information Processing Systems 33. DOI: 10.48550/arXiv.2005.11401. https://arxiv.org/abs/2005.11401
[3] Roy Choudhury, M., Iyengar, A. I. K. N., Siingh, S., Puranam, S. ve Gupta, V. 2025. TABARD: A Novel Benchmark for Tabular Anomaly Analysis, Reasoning and Detection. Findings of the Association for Computational Linguistics: EMNLP 2025, 21783-21817. DOI: 10.18653/v1/2025.findings-emnlp.1189. https://aclanthology.org/2025.findings-emnlp.1189/
[4] Ghawate, P. 2026. FinRCA-Bench: Benchmarking Evidence Retrieval and Reasoning for Financial AI Systems. arXiv:2608.18534. DOI: 10.48550/arXiv.2608.18534. https://arxiv.org/abs/2608.18534
[5] Sharma, A. 2026. SynB2B-Fraud: A Synthetic Dataset for Fraud Detection in B2B Payment Networks. Veri seti, v1.0. Zenodo. DOI: 10.5281/zenodo.21668281. https://zenodo.org/records/21668281
[6] Güç, E. B. ve Bıçakçı, A. M. 2026. Satıcı faturası ve ödeme kontrolünde System 2 ön çalışma raporları. Yayımlanmamış proje çalışma kayıtları, 28 Ekim 2026. Deneyler: v2-holdout-20261028-a ve controlled-20261028-a. Dosyalar: docs/system2_v2/SONUCLAR_20261028.md ve docs/system2_controlled/SONUCLAR_20261028.md.

## Bütçe durumu

Koşullu bütçe taslağı; uygunluk teyidi ve vergiler dahil TL teklif tutarı bekleniyor. Satın alma veya abonelik başlatılmadı.
Üç aylık aday hizmet: 3 × 20 USD = 60 USD; uygulanacak vergiler ve TL toplam henüz kesinleşmedi. Bu kalem otomatik olarak uygun gider kabul edilmemiştir.
