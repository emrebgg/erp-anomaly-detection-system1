# Tezin araştırma çerçevesi ve kanıt planı

2 Kasım 2026. Önerilen başlık: **ERP ve Hastane Satın Alma Süreçlerinde Anomali Tespiti ve Mevzuat Kaynaklarına Dayalı LLM Destekli İnceleme**. Bu belge genel tez yöntem taslağıdır; kurumun tez şablonu, danışman kararı veya tamamlanmış bağımsız uzman değerlendirmesi yerine geçmez.

**Erişim kararı:** Kullanıcı uzman ve gerçek kurum verisine erişemediğini bildirdi. Mevcut tez planı bunları beklemeden sentetik kontrol deneyleri ve kaynak/çıktı sözleşmesi denetimleriyle ilerler. Hukuki doğruluk, insan okunabilirliği ve gerçek hastane başarısı ölçülmemiş kalır; bu alanlar için yapay uzman etiketi üretilmez. Ayrıntı: [uzman erişimi olmadan çalışma kapsamı](THESIS_NO_EXPERT_ROUTE.md).

## Araştırma soruları

Son ek: [tipli kanıt ve sunum seçimi deneyi](PROCUREMENT_GROUNDING_RESULTS.md) aynı serbest metin görevinde ek alanların etkisini ve ayrı bir sınırlandırılmış oluşturucuyu karşılaştırır. Bu çalışma üçüncü soruyu genişletir. 60 yeni sentetik girdide 126 benzersiz çağrı yapıldı; ek alanlar sözleşme geçişini 43/46'dan 37/46'ya düşürdü. Bu bir anlam doğruluğu düşüşü olarak yorumlanmaz. Ayrı sunum görevinin 34/34'ü ve model çağrılmayan referans aynı içerik sınırlarını tasarım gereği korur. Okunabilirlik katkısı ölçülmedi.

| Soru | Karşılaştırma / ölçüm | Mevcut kanıt | İddia sınırı |
|---|---|---|---|
| AS1: Göreve odaklanan model mükerrer fatura tespitini değiştiriyor mu? | Aynı eğitim satırları ve girdilerle ikili / çok sınıflı CatBoost ve HGB; yeni kalibrasyon ve yeni değerlendirme ağları | `repeat_specialist_v1` planı, gerçek model dosyaları, kilitli skorlar ve sonuç raporu | Bir sentetik üreticide belirli hedef; genel hastane, bütün anomali aileleri veya hukuki başarı değil |
| AS2: Hesaplanan satın alma işaretleri tarih ve kurum kapsamına göre kaynaklara izlenebilir biçimde bağlanabiliyor mu? | Beyan edilmiş kontrol ve izinli kaynak beklentileri; eksik belge, kapsam dışı ve yürürlük sınırı durumları | Tekilleştirilmiş V2 kontrol verisi, kaynak özeti, olgu/kayıt atıfları ve kaynak politikası sonuçları | Geliştirici beklentisine göre politika uyumu; bağımsız hukuk uzmanı hükmü değil |
| AS3: Çıktı şeması açıklamanın kanıt kimliklerine ve metin sözleşmesine bağlılığını değiştiriyor mu? | Aynı 48 vakada şablon, JSON ve kesin kimlik şeması; ham çıktı kapsama/atıf/sözleşme denetimi, başarısızlıklar ve sınırlı sözcük bayrakları | Üretimden önce yazılmış eşleşmiş deney planı; yerel model ham cevapları kilitlendikten sonra sonuçlandırılır | Sözleşme geçişi anlam/hukuk doğruluğu değil; insan puanları ölçülmedi |

Tezin katkısı hazır öğreniciyi yeni bir algoritma diye sunmak değildir. Savunulabilir katkı; satın alma kayıtlarının bağlamı, hedefe özgü deney, kaynakların tarih/kapsam sınırı ve model gerekçesinin denetlenebilirliğini ayrı ölçen tekrar üretilebilir iş akışıdır. Başarısız karşılaştırmalar ve belirsiz vakalar da raporlanır.

## Veri birimleri ve etiket anlamları

| Veri | Birim | Etiket / değerlendirme anlamı |
|---|---|---|
| SynB2B | Sentetik işlem | Üreticinin enjekte ettiği işlem ailesi; gerçek hile veya Türk mevzuatı ihlali değildir |
| FinRCA | Birincil kaydı verilen sentetik finans vakası | Yayıncı hata türü; bütün defterde otomatik keşifle aynı görev değildir |
| BPI 2019 | Gerçek açık satın alma süreç kalemi ve olaylar | Türk hastanesine ait hukuki ihlal etiketi yoktur |
| Satın alma kontrol V2 | 1.016 farklı sentetik girdi, 1.152 kontrol sorusu | Geliştiricinin önceden yazdığı kontrol/kaynak beklentisi; bağımsız test veya uzman etiketi değildir |
| Resmî mevzuat paketi | 17 dosya, 26 seçili parça | Dosya bütünlüğü ve seçili hüküm/tarih delili; bütün kanunun veya somut işlemin hukuken doğrulandığı anlamına gelmez |

Bu birimler toplanarak tek bir eğitim büyüklüğü veya ortak başarı yüzdesi oluşturulmaz. Aynı kaydı farklı eğitim tohumlarıyla puanlamak yeni gözlem üretmez. Aynı girdi birden çok kontrol sorusu taşıyabilir; soru ve fiziksel girdi sayısı ayrı tutulur.

## Deney tasarımı

AS1 için asıl karşılaştırma önceden kaydedilir; model/girdi bütçesi sabitlenir; bütün modeller aynı kalibrasyon eşiği kuralına tabi tutulur. İki öğrenici kullanılması yöntemin yalnız bir öğrenicideki sonuca indirgenmesini önler; ikincil ölçüler keşifsel sınırlarıyla sunulur. Test sonuçlarına göre yöntem seçilmez. Ayrıntı: [uzman model planı](REPEAT_SPECIALIST_PLAN.md).

AS2 için aynı olgunun tam/eksik aktarımı, işlem tarihi, kurum kapsamı ve farklı belge bağlantıları sınanır. Aynı girdiyi paylaşan karşı koşullar birlikte gruplanır. V2 bölümleri geliştirmede görüldüğü için bağımsız kör değerlendirme diye adlandırılmaz. Ayrıntı: [veri kalitesi V2](PROCUREMENT_DATA_V2.md).

AS3 için örnek seçimi üretimden önce yazılır. İstem, model kimliği ve kaynak paketi özetleri korunur; geçmeyen çağrılar ana sonuçtan çıkarılmaz. İki LLM kolunda yalnız JSON/şema üretim biçimi değişir. Bulgusuz vakalarda çağrı yapılmaz ve bunlar başarı paydasına eklenmez. İddiaların olgu ve kaynak kimlikleri eşleşse bile cümlede miktar/tutar karışması veya yanlış eksik belge anlatımı bulunabilir. Sabit sözcük taramaları bu sınırı görünür kılan inceleme bayraklarıdır; bütün metnin anlam doğruluğu için puan oluşturmaz. Ayrıntı: [eşleşmiş LLM deneyi planı](PROCUREMENT_LLM_PLAN.md); önceki pilot: [gerçek LLM koşusu](PROCUREMENT_STUDY_2026-11-02.md).

## Ölçümler ve sonuç yazımı

- Anomali tespiti: hedefe özgü AP, precision, recall, 1.000 normal kayıtta yanlış alarm; %1/%5 inceleme bütçesinde yakalama. Genel accuracy tek başına kullanılmaz.
- Çekimserlik: karar noktası bulunmayan modeller, eksik kanıt ve kapsam dışı durumlar ayrı açıklanır. Kaçırılan pozitifler çekimserlik bahanesiyle paydadan çıkarılmaz.
- Kaynak seçimi: izinli kaynak listesi, işlem günündeki seçili hüküm ve beyan edilen kurum kapsamı; hukuki yorum doğruluğu ayrı kalır.
- Gerekçe: hesaplanan olgu/kaynak kimliği sözleşmesi ve reddetme kodları ölçülür. Miktar/tutar ve eksik belge için tanımlı sözcük örüntüleri yalnız bayraktır. Tam anlam desteği, hukuki yorum ve okunabilirlik için sayısal başarı oranı verilmez.
- Belirsizlik: ML karşılaştırmasında önce eğitim tohumlarını ağ içinde ortala, sonra eşleşmiş ağları örnekle. Beş ağla üretilen aralığın üreticiye koşullu ve sınırlı olduğu yazılır.
- Verim: model eğitimi, tablosal çıkarım, kaynak doğrulama ve LLM çağrı süresi ayrı verilir. Tek toplu iş ölçümü bütün uygulamanın hızlanması diye sunulmaz.

Her tabloda veri birimi, değerlendirme grubu, etiket kaynağı, çalışma noktası, payda ve kapsam dipnotu bulunmalıdır. Önceki testlerle yeni testlerin farklı boyutları, sınıf oranları veya görev tanımları varsa doğrudan model sıralaması yapılmaz. Olumsuz sonuç veya sağlanmayan kabul koşulu sonuç bölümünde kalır.

## Gelecek çalışma: erişim sağlanırsa bağımsız insan değerlendirmesi

Bu bölüm mevcut çalışmanın tamamlanması için beklenen bir adım değildir. Erişim olmadığı için uygulanmayan ek dış doğrulama taslağıdır.

1. Danışmanla hedef kurum, alım usulü ve ilk anomali aileleri belirlenir. Vaka seçimi ve dışlanan belgeler puanlar görülmeden kayda alınır.
2. Kurum erişim yetkileri ve kimlikten arındırma ile gerçek kayıtlar hazırlanır. Alarm veren ve vermeyen kayıtlardan örnek alınır; yalnız alarm kuyruğu precision/recall ölçümü sağlamaz. Örnekleme olasılıkları kaydedilir.
3. İki incelemeci önce otomatik sonuçları ve birbirinin notlarını görmeden işlem/kaynak belgelerini inceler. Mevcut uygulamada model çıktısı gösterilen ekranın kullanılması bağımsız kör inceleme sayılmaz; kayıtlar ayrı paketten değerlendirilir.
4. İşlem işareti, mevzuat ilişkisi ve LLM gerekçesi farklı formlarda puanlanır. Önceki model cevabı insan alanına kopyalanmaz. Değerlendirilemeyen / ek belge gereken seçenekleri korunur.
5. İlk bağımsız görüşler dondurulur; ardından görüş ayrılıkları uzman uzlaşmasıyla ele alınır. Uzlaşma sonucu ilk görüşlerin üzerine yazılmaz.
6. İncelemeciler arası uyum, değerlendirilebilirlik ve nihai uzman etiketiyle model ölçümleri ayrı raporlanır. Cohen kappa her iki incelemecinin aynı tek sınıfı verdiği gibi yozlaşmış durumda tanımsız olabilir; sıfır veya tam uyum diye uydurulmaz.

Bu protokol henüz uygulanmış uzman doğrulaması değildir. Uzman kimliği, kurumdan veri erişimi ve insan puanları mevcut otomatik testlerden üretilmez. Başka bir LLM'nin onayı da hukuk uzmanı etiketi yapılmaz. 5018 m.33'ün güncel değişiklik zinciri ve gerçek kurum kapsamı açık kalır.

## Geçerlilik tehditleri

**İç geçerlilik:** özelliklere cevap/gelecek bilgisi sızması, eşik seçiminde test kullanımı, aynı girdinin farklı bölümlere düşmesi, eski sonuçların yeni diye sunulması. Karşılık: izin listeli girdiler, tarih sırası testleri, içerik özetleri, grup birleştirme ve kademeli model/eşik/tahmin kilitleri.

**Ölçüm geçerliliği:** üretici etiketi ile gerçek hileyi; kontrol işareti ile kesin ihlali; atıf eşleşmesiyle doğru anlamı; çekimserlikle normal kararı karıştırma. Karşılık: ayrı çıktı ve ölçüm katmanları, açık veri sözleşmesi, ölçülmeyen anlam/hukuk/okunabilirlik alanlarını boş bırakma. Sözcük bayraklarının kapsaması ve yanlış alarm oranı bilinmiyor.

**Dış geçerlilik:** aynı sentetik üretici, anonimleştirilmiş yabancı süreç verisi, farklı ağ boyutları, eksik bağlam ve gerçek hastane belgelerinin bulunmaması. Karşılık: sınırlı iddia, kaynak bazında raporlama ve ayrı kurum/dönem pilotu; bu sınırlar yalnız örnek sayısını büyüterek çözülmez.

**İstatistiksel geçerlilik:** az sayıda ağ, ilişkili varyantlar, eğitim tohumlarını bağımsız satır sayma ve çok sayıda ölçümden yalnız olumlu olanı seçme. Karşılık: birincil karşılaştırma, eşleşmiş ağ düzeyi analiz, bütün kolların ve başarısız koşulların raporlanması.

## Literatür ile ilişki

CatBoost, ordered boosting ve kategorik özellik işlemenin yerleşik bir öğrenicisidir. Bu projede hazır uygulama kullanılır; söz konusu algoritmik yenilikler tez katkısı olarak sahiplenilmez. [Prokhorenkova ve diğerleri, NeurIPS 2018](https://proceedings.neurips.cc/paper_files/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html).

RAG çalışması üretici model ile dış bilgi belleğini birlikte kullanır. Buradaki mevcut yöntem ise sabit resmî metinler, açık kontrol-kaynak eşlemesi ve tarih/kapsam filtresiyle sınırlandırılmıştır; eğitilmiş anlamsal getirici başarısı ölçülmüş değildir. [Lewis ve diğerleri, 2020](https://arxiv.org/abs/2005.11401).

ALCE, doğruluk ve atıf kalitesini ayrı boyutlarda değerlendirir. Bu ayrım gerekçe değerlendirmesi için yararlıdır; ALCE'deki genel soru-cevap ölçümlerini Türk satın alma hukukunda uzman doğruluğu saymayız. [Gao ve diğerleri, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/).

Hukuki halüsinasyon çalışması belirli modelleri Amerikan içtihat sorularında sınar. Buradan bizim modelimizin veya Türk mevzuatı görevimizin hata yüzdesi çıkarılmaz; yanlış hukuki varsayımın sorgulanması ve kapsamın açık yazılması için yöntemsel dayanak olarak kullanılır. [Dahl ve diğerleri, Journal of Legal Analysis 2024](https://doi.org/10.1093/jla/laae003).

## Önerilen tez bölüm sırası

1. Problem, satın alma kapsamı ve araştırma soruları.
2. Anomali tespiti, kaynak destekli üretim ve hukuki gerekçe değerlendirmesi literatürü.
3. Veri kaynakları, etiket anlamı, tekilleştirme, grup/tarih ayrımları.
4. Sistem mimarisi, kanıt zinciri ve mevzuat kaynak yönetimi.
5. Önceden belirlenmiş deneyler, karşılaştırmalar ve ölçümler.
6. Sonuçlar, başarısız koşullar, hata türleri ve maliyet.
7. Geçerlilik sınırları, gerçek kurum/uzman pilotu ve gelecek çalışma.

Nicel sonuçlar yalnız ilgili kilitli rapordan yazılır. Yeni deneyin sonuç metni [ayrı raporda](REPEAT_SPECIALIST_RESULTS.md) üretilir. Tez özeti veya sonuç bölümüne bağımsız uzman doğrulaması yapılmış gibi bir cümle eklenmez.
