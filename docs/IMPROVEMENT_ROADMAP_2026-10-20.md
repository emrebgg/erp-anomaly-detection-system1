# Projeyi geliştirme ve yeni veri üzerinde değerlendirme kararı

20 Ekim 2026. Bu not mevcut sonuçların incelemesi ve önerilen deney planıdır. Bu çalışma sırasında yeni model eğitilmedi. Avrupa verisinin önbellek bütünlüğü ve grup/sınıf dağılımı yeniden kontrol edildi.

## Öncelik

En değerli sonraki adım, **gerçek veride bağımsız değerlendirme ile mevcut özelliklerin katkısını ölçen kontrollü deneyleri birlikte yürütmek**. Yeni algoritma eklemekten önce güçlü HGB kontrolünün neden iyi çalıştığını anlamak gerekiyor.

Fatura anomalisini, kartel dönemi sınıflandırmasını, satıştaki şüphe durumunu ve yaptırım ilişkili risk sıralamasını ayrı görevler olarak ele almalıyız. Aynı yöntem bu kaynaklarda yeniden eğitilebilir. Mevcut 232 girdili model dosyasını hepsine değişmeden uygulayabildiğimiz gösterilmiş değildir.

## Mevcut kanıt ne söylüyor?

| Deney | Doğrulanmış sonuç | Geliştirme açısından anlamı |
|---|---|---|
| Üretimdeki SynB2B V3 | 500.000 yeni sentetik işlemde precision %90,37 / recall %93,48 | Aynı üreticide dayanıklılık kanıtı; gerçek şirket veya farklı üretici başarısı değil. |
| Ortak finans V2 | Yeni SynB2B gruplarında P %90,25 / R %92,16; FinRCA gruplarında %96,67 / %98,71 | İki kaynakta da eğitim var. Başarılı ortak eğitim, eğitimde görülmeyen kaynağa aktarım anlamına gelmez. |
| Aynı girdili HGB kontrolü | SynB2B P %90,32 / R %93,29; altı grubun eşit ağırlıklı AP farkı CatBoost−HGB −0,1652 yüzde puan | CatBoost bütün ölçülerde en güçlü yöntem değil. |
| Yalnız SynB2B'de eğitilip FinRCA'ya değişmeden uygulanan model | Skorlanan pozitiflerde recall %8,83–16,50; tüm pozitiflerde tespit %3,53–6,60 | Görev, gözlenebilirlik ve veri kaynağı farkı önemli bir açık. |
| DMwR2 satış denetimi V1 | P %86,68 / R %85,64 | Satışa yakın mevcut etiketli değerlendirme; şirket ve denetim yönteminin açıklanmaması dış geçerliliği sınırlıyor. |

Kaynaklar: [ana çalışma](ANA_CALISMA.md), [ortak finans V2](JOINT_FINANCE_V2.md), [aktarım deneyi](PORTABLE_INVOICE_TRANSFER.md), [satış V1](SALES_AUDIT_V1.md). V3 ile ortak finans V2'nin farklı testlerdeki yüzdeleri doğrudan model sıralaması için kullanılmamalı.

## Model ve değerlendirmede yapılabilecek somut iyileştirmeler

### 1. Hangi geçmiş bilgisinin fayda sağladığını ayırmak

V2, 159 girdiye 72 geçmiş göstergesi ve bir gözlenme alanı ekliyor. Bunların hangisinin kazancı getirdiği topluca ölçülmüş, ayrı ayrı ölçülmemiş. Önerilen karşılaştırma: temel 159 girdi; yalnız fatura çifti geçmişi; yalnız diğer geçmiş/banka göstergeleri; tüm 232 girdi. Her görünümde CatBoost ve HGB aynı bilgilere erişmeli. Özellik grupları eğitimden önce listelenmeli.

Geliştirme verisinde anlamlı bir gerekçe çıkarsa CatBoost/HGB birleşimi de sınırlı bir aday olabilir. Önceki stacking denemelerinin her kaynakta kazanç sağlamadığı dikkate alınmalı; birleşimin otomatik olarak daha iyi olduğu varsayılmamalı.

Ölçümler: AP, kalibrasyonda sabitlenmiş çalışma noktasında precision/recall, tür bazında kaçırma, 10.000 normal kayıttaki yanlış alarm, eğitim ve çıkarım süresi. Model/eşik/yöntem seçimi görülmüş V2 testlerinde yapılmamalı.

### 2. Eksik ilişki verisine dayanıklılığı ölçmek

[`joint_finance_v2/features.py`](../joint_finance_v2/features.py) içinde FinRCA'nın ek 72 alanı eksik, `context_observed=0`; SynB2B'de bu bağlam gözlenmiş durumda. Bu alan eksikliğinin kaynakla güçlü biçimde ilişkili olması, modelin kaynaklara farklı davranabilmesini mümkün kılıyor. Bu gözlem tek başına etiket sızıntısı veya hata kanıtı değildir.

Öneri: geliştirme içinde banka geçmişi, geçmiş fatura desteği ve ilişki tablolarını ayrı ayrı kaldırarak stres testi yapmak; yeni satıcı ve geçmişi olmayan kayıtları ayrıca ölçmek. Sadece `context_observed` alanını kaldırmak yeterli kontrol değildir; diğer alanların eksiklik örüntüsü de kaynağı ayırabilir. Eksiklik rejimleri ve hangi özelliklerin karar anında gözlenebildiği önceden tanımlanmalı. Eksik tarihsel bilgi güncel satıcı kartından uydurulmamalı.

### 3. Eğitim kararlılığı ve gerçek aktarım için daha zor ayrımlar kurmak

Ortak finans V2 tek eğitim tohumu kullanıyor. En az üç, bütçe uygunsa beş eğitim tohumu; yeni kalibrasyon; model seçiminin ardından açılacak yeni test önerilir. Eğitim tohumları aynı kayıtları tekrar puanladığında kayıt sayısı çoğaltılmış sayılmaz.

Üç ayrı genelleme sorusu ölçülebilir: daha sonraki dönem; eğitimde olmayan şirket/satıcı veya ilişki bileşeni; eğitimde bulunmayan hata ailesi. Aynı üreticinin yeni rastgele tohumları da yararlı bir dayanıklılık testidir, fakat bu üç sorunun yerini tutmaz. Bir hata ailesini dışarıda bırakmak, ancak o hata mevcut girdilerden gözlenebiliyorsa anlamlıdır. Karar verilemeyen vakaların kapsaması ve tüm pozitiflerde tespit oranı ayrıca korunmalı; zor vakalar ana paydadan sessizce çıkarılmamalı.

### 4. FinRCA'da verilen vakadan bütün kayıtları taramaya geçmek

Mevcut FinRCA görevi incelenecek başlangıç kaydını sağlıyor. Operasyonel kullanım için aday vaka bulma aşaması da sınanmalı: tüm uygun faturalar/ödemeler/banka hareketleri üzerinde tarama; ardından doğru kaynak kayıtla eşleştirme. Veri birimi ve aynı hataya ait birden fazla alarmın nasıl birleştirileceği önceden tanımlanmalı.

Ayrı ölçümler: aday bulma kapsaması; vaka düzeyinde tespit; meşru istisna yanlış alarmı; hata türü; gösterilen kanıt kaydının doğruluğu. Mevcut SHAP açıklaması model skorunun katkılarını gösterir; tek başına doğru neden veya doğru kanıt ilişkisi bulunduğunu ispatlamaz. Tüm defteri tarama deneyi için yeni test ve yeni doğruluk eşlemesi gerekir.

### 5. İnceleme yükü ve gerçek etiket ihtiyacını merkeze almak

FinRCA V2 testinde pozitif oranı %66,7, SynB2B'de %1,5. Bu iki görevdeki precision değerleri aynı operasyonel koşulu temsil etmiyor. FinRCA'nın normal vakalarında 153/2.250 yanlış alarm var: %6,8.

Eşiği testte ayarlamadan, en yüksek skorlu %1 ve %5 kayıt incelendiğinde bilinen pozitiflerin ne kadarının yakalandığı ve inceleme başına verim raporlanmalı. AP ve tür kırılımları korunmalı. Güven aralıkları satır bağımsızlığı varsaymak yerine uygun şirket/kartel/vaka gruplarını dikkate almalı.

Gerçek faturalarda başarı ölçmek için hem alarm verilen hem verilmeyen kayıtlardan örnek alan, mümkünse iki bağımsız değerlendiricili etiketleme gerekir. İnceleme sonucunun yetersiz kanıt olabileceği korunmalı. Model tahmini veya LLM açıklaması doğruluk etiketi yapılmamalı.

## Modelin henüz denenmediği öncelikli kaynaklar

Aşağıdaki ilk dört kaynak daha önce araştırılmış ve yerelde incelenmiş; kayıtlı notlarda model deneyi tamamlanmamış. Sayılar mevcut yerel anlık görüntülere aittir. Yeni kaynağın varlığı bu tur keşfedilmiş gibi sunulmuyor.

| Öncelik / kaynak | Elimizde ne var? | Uygun deney | Temel sınır |
|---|---|---|---|
| 1 — [Avrupa kamu ihale kartelleri](https://research.ceu.edu/en/datasets/public-procurement-cartels-a-large-sample-testing-of-screens-usin/) | 3.861.477 ham satır; filtre öncesi 18.807 etiketli satır, 7 ülke, 73 kartel grubu. Parquet önbelleği hazır. | Yayıncı temel modellerini aynı protokolde yeniden üretmek; ardından bağlam katkısı ve dış kartel/ülke testi. | Gerçek veri fakat etiket belgelenmiş kartel dönemi / sonrası ilişkisi. Her sözleşmeye ayrı hile hükmü değil. CC BY-NC 3.0, önceki yerel kaynak kontrolüne göre. |
| 2 — [DataCo V5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) | 180.519 kalem, 65.752 sipariş; 1.488 siparişte `SUSPECTED_FRAUD`. Özgün CSV ve sözlük yerelde. | Sipariş düzeyinde, zaman sıralı şüphe durumu sınıflandırması; ham tablo ile satış bağlamı karşılaştırması. | Kesinleşmiş hile etiketi değil. Sonuç sonrası alanlar ciddi sızıntı riski. Özgün yayıncı CC BY 4.0 bildiriyor. |
| 3 — [Brezilya kamu satın alma ağı](https://zenodo.org/records/17859755) | 799.554 sözleşme, 18.788 tedarikçi, 468 yaptırım işareti, 1.894 ortak sahiplik çifti. Arşiv yerelde. | Bilinen pozitifler ve etiketsizler altında tedarikçi risk sıralaması; tablo modeli ile ilişki bağlamının katkısı. | Yaptırım tedarikçi işaretidir; her sözleşmenin hile etiketi değil. İşaretsizler doğrulanmış normal değil. Arşiv içi CC BY 4.0 daha önce kontrol edilmiş. |
| 4 — [BPS sağlık satın alma fiyatları](https://dadosabertos.saude.gov.br/dataset/bps) | İncelenen 2025 kopyasında 29.338 satır; ürün kodu, miktar, birim fiyat, taraf ve tarih. | Aynı ürün/birim/ambalaj/dönem/miktarda fiyat karşılaştırması ve inceleme kuyruğu. | Hazır anomali etiketi yok; ilk aşamada gerçek precision/recall üretilemez. Veri kaynağı Brezilya. |

Bu öncelik sırası akademik karşılaştırmayı öne alır. Satış departmanı kapsamı korunacaksa DataCo ilk yeni deney olabilir; Avrupa kartelleri o durumda ayrı satın alma araştırması olarak tutulmalı. İkisi mevcut modelin aynı ağırlıklarla aktarımı olarak sunulmamalı.

### Avrupa kartel verisinde bu tur ek doğrulama

İki Parquet dosyasının SHA-256 değerleri önceki manifestle eşleşti. Etiketli ham kopyada 8.045 pozitif, 10.762 negatif bulunuyor. 73 grubun 50'sinde iki sınıf, **23'ünde yalnız bir sınıf** var; grup büyüklükleri 1–2.779 satır, medyan 77. Bu sayılar yayıncı filtrelerinden önceye aittir ve son eğitim örneklemi değildir. [Yeni sayım kaydı](research/2026-10-20/cartel_split_feasibility.json).

Yayıncının HU/SE/PT için kazanan teklif filtresi, yıl/diğer kapsam filtreleri ve şirket-yıl göstergeleri yeniden kurulmalı. Sonra etiket ve grup dağılımları tekrar sayılmalı. Yalnız tek sınıflı bir kartel grubundan ROC-AUC hesaplanamaz; AP ve diğer grup metriklerinin geçerliliği de açıkça belirtilmeli. Katlar dışındaki tahminlerden toplu sıralama metrikleri ve geçerli grup sonuçları birlikte raporlanabilir.

Üç aşama önerisi: yayıncı sonucunu yeniden üretme; aynı ayrımda bağlam katkısı; ayrı protokolde görülmemiş kartel/ülke değerlendirmesi. Yayıncı tekrar üretimi tarihsel karşılaştırmadır; model seçimi ise yalnız eğitim/geliştirmede yapılmalı. Etiketsiz 3.842.670 satır negatif yapılmamalı. Yayıncının bütün dönemden hesapladığı göstergeler varsa, bunların çevrimiçi veya geleceğe tahmin testinde kullanılabilirliği ayrıca denetlenmeli. R Date dönüşümleri daha önce tamamlanmış sayılmadığı için eğitimden önce doğrulanmalı.

### DataCo için kritik hazırlık

Yerel özellik denetiminde şüpheli 4.062 kalemin tamamı `TRANSFER` ve `Shipping canceled` görünüyor. Ödeme türü, karar anında biliniyorsa kullanılabilir; bunun tek başına neyi açıkladığı basit bir temel modelle ölçülmeli. `Delivery Status`, gerçekleşen sevkiyat süresi/tarihi, `Late_delivery_risk` ve hedefin kendisi olan `Order Status` çıkarım girdisi yapılmamalı. Diğer her alanın da ne zaman oluştuğu kontrol edilmeli.

Kalemler sipariş düzeyinde birleştirilmeli veya aynı sipariş kesinlikle farklı bölümlere düşmemeli. Zaman testi ve mümkünse ayrı müşteri testi farklı sorular olarak raporlanmalı. Diğer durumlar, şüphe işaretinin yokluğu olarak ele alınabilir; hepsinin bağımsız olarak doğrulanmış meşru işlem olduğu varsayılmamalı. [Yerel özellik kanıtı](research/2026-10-19/dataco_feature_audit.json).

### BPS için güncel erişim notu

Resmî portal bu tur açıldı ve 20 Ekim 2026 tarihli güncelleme gösteriyor. Bu nedenle 19 Ekim'de indirilen 29.338 satır güncel portalın tamamı gibi sunulmamalı. Portalın genel altbilgisinde bir lisans ifadesi bulunması, önceki boş veri lisansı alanlarını tek başına çözmüyor; indirilen veri dosyasının koşulu ayrıca netleştirilmeli. Birim/ambalaj uyumu ve geçmiş destek kapsaması ilk teslimat olmalı.

## İkincil kaynaklar ve neden önce gelmiyorlar?

- **FinRCA yeni, kilitli senaryolar:** zaten denenmiş kaynak. Çoklu eğitim tohumu, meşru istisna ve bütün kayıtları tarama için yararlı. Farklı şirketten gerçek veri yerine geçmez.
- **[DocILE](https://docile.rossum.ai/):** gerçek iş belgelerinde alan ve kalem çıkarımı için ayrı bir OCR/belge girişi deneyi. Resmî sayfa veri erişimi için form/token yönlendirmesi içeriyor. Anomali/hile etiketi sağlamaz; mevcut tablo modelinin doğrudan başarı testi değildir.
- **UCI Audit:** yerel incelemede hedef risk alanından deterministik çıkıyor; ana bağımsız anomali benchmark'ı için uygun değil.
- **FATURA2:** görüntü ve alan çıkarımı için yararlı, hile etiketi sağlamıyor.
- **Levee Revenue-Reconciliation:** aramada küçük sentetik benchmark açıklaması bulundu, fakat canlı kaynak adresi giriş sayfasına yönlendi. Bu tur erişilebilir dosya doğrulanmadı; hazır veri kısa listesine alınmadı.

## Önerilen uygulama sırası

1. **Ortak finans V2 için katkı ve kararlılık deneyi:** özellik gruplarını ve kabul ölçüsünü sabitle; CatBoost/HGB; en az üç eğitim tohumu; yeni kalibrasyon ve yeni test. Bütçe sınırlıysa önce geliştirme içinde hangi ablation'ın yeni testi hak ettiğine karar ver.
2. **İlk yeni etiketli gerçek veri deneyi:** akademik satın alma hattında Avrupa kartelleri; satış hattında DataCo. Başlangıç teslimatı kaynak filtreleri, etiket anlamı, ayrımlar ve basit/kuvvetli temel yöntemlerin tekrar üretimi olmalı.
3. **Fatura kapsamını derinleştirme:** FinRCA'da aday vakayı da sistemin bulduğu tam tarama ve doğru kanıt değerlendirmesi. Bağımsız gerçek fatura etiketleme paralel ilerleyebilir.
4. **İkinci aşama:** ilişki araştırması için Brezilya ağı; fiyat analizi için BPS. Bu görevlerin başarı ölçüleri hazır fraud sınıflandırması gibi adlandırılmamalı.

Önerilen kabul ölçüsü: aynı bilgiye ve önceden belirlenmiş hesap bütçesine erişen güçlü temel yönteme göre, önceden seçilmiş AP veya sabit inceleme bütçesindeki yakalamada iyileşme; uygun grup düzeyindeki belirsizlik aralığı ve yanlış alarm maliyetiyle birlikte. Sayısal hedef protokolde sonuçlar açılmadan yazılmalı. Kazanç çıkmazsa temel yöntem korunmalı.

## İnceleme izi

İki ücretsiz OpenCode DeepSeek okuma görevi tamamlandı: `81606ac96b13451bba1ff01c607f7748` ve `971c0cbdb30345fbbc4db2744b1675b4`. Görüşler ana ajan tarafından kaynak dosyalarıyla karşılaştırıldı. İşçi yanıtlarındaki veri kapsamını fazla genelleyen cümleler ve bağımsız yeni tohumların değersiz olduğu yorumu benimsenmedi. Yeni veri başarısı bu görüşlerden türetilmedi.

Ortak finans V2'nin yedi kod dosyası graphify ile yalnız yerel yapısal çıkarımla incelendi; model/API çağrılı semantik çıkarım yapılmadı. Sınırlı yapı çıktısı [graph.json](research/2026-10-20/joint_finance_v2_structure/graphify-out/graph.json) dosyasında. Bu çıktı tüm projenin eksiksiz mimari denetimi değildir.

Çevrimiçi bu tur açılan birincil kaynaklar: [CEU veri açıklaması](https://research.ceu.edu/en/datasets/public-procurement-cartels-a-large-sample-testing-of-screens-usin/), [kartel çalışmasının yayıncı sayfası](https://www.sciencedirect.com/science/article/pii/S0167718725000943), [DataCo V5](https://data.mendeley.com/datasets/8gx2fvg2k6/5), [BPS portalı](https://dadosabertos.saude.gov.br/dataset/bps), [DocILE](https://docile.rossum.ai/). Zenodo adresleri bu tarayıcı aracında açılamadı; Avrupa dosyalarının kullanılabilirliği yerel hash kontrolüne, Brezilya ayrıntıları önceki yerel arşiv denetimine dayanıyor. Önceki dosya kontrolleri [19 Ekim](../DATASET_RESEARCH_2026-10-19.md) ve [20 Ekim](../DATASET_RESEARCH_2026-10-20.md) araştırmalarında bulunuyor.
