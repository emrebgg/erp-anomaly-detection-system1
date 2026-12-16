# ERP Satın Alma Süreçlerinde Mevzuat Destekli Anomali Analizi

Windows x64 · Tek bilgisayarda yerel kullanım · 1.20.6

## 16 Aralık 2026 · Sade arayüz: İnceleme ve Araştırma

- **İki bölüm:** Sol menü günlük işi ve tez ölçümlerini ayırır. **İnceleme** grubunda Satın alma, İhale süreci, Sözleşme uygulaması, Banka / ERP mutabakatı ve Yıllık alım sınırı bulunur. Model başarımı, Veri kütüphanesi, Canlı fatura analizi, Tam veri taraması, Veri seti ve bulgular, Fatura inceleme dosyaları, İnsan değerlendirmesi, Araştırmacı kontrolü ve Doğrulama ve sunum ekranları daraltılabilir **Araştırma** grubundadır. Bu ekranlardan birine girildiğinde grup kendiliğinden açılır.
- **Araştırma özeti (`/arastirma`, kısayol `g a`):** Araştırma ekranlarını cevapladıkları soruya göre gruplar ve yaklaşık 20 dakikalık danışman/jüri gösterimi için önerilen sırayı verir.
- **Başlangıç ekranı:** Tek ana eylem **Dosyamı incele**, yanında **Örnekle dene** ve **Boş Excel şablonu**. Son incelemeler durum sayılarıyla, beş inceleme türü tek listede gösterilir.
- **Görünüm:** Tek yazı ailesi, büyük harfli üst etiketler yerine sade başlıklar, açık temada açık renkli menü. Birincil düğmeler her iki temada pirinç rengindedir. Üst çubukta varsayılan olarak hızlı işlem simgeleri yoktur; isteyen **Tercihler → Üst çubuktaki kısayol butonları** bölümünden ekleyebilir.
- Bulgu ayrıntısındaki model bölümleri **Bulgunun yazılı açıklaması · yerel model** ve **Bu dayanağa özel gerekçe taslağı · yerel model** olarak adlandırıldı; düğme adları ve davranış değişmedi.

## 16 Aralık 2026 güncellemeleri

- **Veri Kütüphanesi (19 paket / 13 aile)**: İki gerçek etiketli ödeme kaynağı (`card_payments_real` ve `ieee_cis_real`) eklendi; araç çubuğuna tek tıkla **Etiketli kaynakları seç** ve **Gerçek kaynakları seç** düğmeleri konuldu.
- **Model Başarımı**: V5 7 kaynak GBDT + gerçek veri karşılaştırma tablosu canlı analiz beklemeden doğrudan görüntülenir.
- **Satın Alma İnceleme**: Bulgular listesinde tek tıkla **Tüm uygun bulguları açıkla (N)** toplu RAG/LLM düğmesi ve geçici Ollama `HTTP_500/503` yeniden deneme koruması eklendi.
- **Özel Veri Yükleme Geçişi**: Satın alma dosya yükleme kartı ile Canlı fatura analizi ekranı arasında doğrudan yönlendirme bağlantıları eklendi.

## 1.20.6 ile analize geri dönme

Yeni bir kütüphane analizi durdurulur veya hata verirse **Son tamamlanan analizi aç** ile önceki bulguları ve gerekçeleri tekrar açabilirsiniz. Kütüphane ve BPI ekranında başarısız model denemesi bildirilir ve önceki kabul edilen taslak görünür kalır. **Süreç ve ML** ekranında bulguya ait özgün olayları, modelin kullandığı mevzuat alıntılarını ve incelenecek belgeleri açabilirsiniz.

## 1.20.5 ile veri koruma

`Baslat.cmd` uygulamayı aynı bilgisayarda açar. Aynı veri klasörünü kullanan ikinci sunucu farklı portta da başlatılamaz. Başlatıcı sürüm değişikliğinde önce açık uygulamayı kapatmanızı ister.

Kaydın işlem geçmişi bozulmuş veya eksilmişse uygulama bütünlük hatası gösterir; sağlam dosyalar açılmaya devam eder. Yedek önizlemesi, aynı dosya kimliğinin farklı inceleme oturumuna ait olduğu durumu çakışma olarak gösterir. Geri yükleme mevcut kaydın üzerine yazmaz.

Yardım ekranındaki **Yedek indir**, Kayıtlı dosyalar bölümündeki satın alma dosyalarını, notlarını ve geçmişini kapsar. Fatura inceleme dosyaları ve veri kütüphanesi analizleri bu dosyaya dahil değildir. **Tüm çalışmaların yedeği için `Durdur.cmd` ile uygulamayı kapatın ve Yardım ekranında gösterilen veri klasörünün tamamını başka bir konuma kopyalayın.** Taşıma sırasında klasör içeriğini eksiltmeyin. Güncelleme için bu klasörü silmeyin.

Bu sürümün güncel doğrulaması ve açık kabul işleri: [14 Kasım kullanıcı hazırlığı](docs/USER_READINESS_2026-11-14.md).

## Yeni modeli gerçekten çalıştırma

**Araştırmacı kontrolü**: uzman olmadığında kullanılacak ayrı ekran.
40 sabit örneğin 40'ında gerçek yerel model gerekçesi hazırdır. 1.571 dosya
ve toplam 43 gerçek metin denetlendi; 17 sayı/gösterim işareti elle bakılmak
üzere gösterilir. Araştırmacı formu boştur; uzman onayı veya hukuk/anlam
doğruluğu yüzdesi üretilmez. [Gösterim ve sınırlar](docs/RESEARCHER_EVALUATION_V1.md).

Canlı sonucun ardından **Adayların inceleme dosyalarını hazırla** düğmesiyle
kanıt ve kapsam paketlerini saklayın. **Fatura inceleme dosyaları** ekranından
yerel modele tek kayıt veya sıra halinde gerekçe yazdırabilir, insan formunu
kaydedebilir ve yazdırılabilir rapor açabilirsiniz. Her aşamanın gerçek sayacı
ayrıdır. İlk 3 gerçek model yanıtına araştırmacı örneklerinin 40 yanıtı eklendi;
mevcut inceleme klasöründe toplam 43 yanıt saklıdır. İnsan incelemesi bekliyor.
Mevzuat kapsamı olmayan kontroller eksik
alanlarıyla gösterilir. [Uçtan uca gösterim](docs/INVOICE_WORKFLOW_V1.md).
Yazılı gerekçe için Ollama ve `gemma4:12b-it-q4_K_M` ayrıca gerekir; fatura
sınıflandırması, kanıt ve kapsam hesabı bu servise bağlı değildir.

**Canlı fatura analizi → 100 bin işlemi şimdi analiz et**. Donmuş çok ağlı
CatBoost modeli, araştırmada ölçülmüş ilk yeni sentetik ağın **tüm satırlarını
yeniden puanlar**. Hazır sonuç göstermez; yeni eğitim veya eşik seçimi yapmaz.
Ollama/CatBoost kurulumu gerekmez. Ekranda ilerleme, alarm isabeti, hedef yakalama,
F1, doğruluk ve dört hata grubu görünür. Hiç alarm vermeyen karşılaştırma da vardır.

Doğrulanan gösterim: **1.400 bulunan hedef, 151 yanlış alarm, 100 kaçırılan hedef**.
Alarm isabeti **%90,26**, yakalama **%93,33**, F1 **%91,77**. Bu sonuç aynı
üreticinin sentetik ağına aittir; bağımsız gerçek şirket başarısı değildir.
Yeni model B2B fatura akışındadır; diğer kaynakların kendi ölçümleri
**Model başarımı** ekranında bulunur.

**Kaçırılan hedefler / Yanlış alarmlar** filtresinden işlem seçin: kaynak kaydı,
74 model girdisi, gerçekten daha eski eş işlemler ve altı tek-girdi karşılaştırması
açılır. Karşılaştırma SHAP veya nedensellik değildir; hukuki hüküm üretmez.
**İşlem kanıtını indir**, model/girdi kimliklerini de içerir.

Kendi veriniz için **JSON şablonunu indir**, geçmişi doldurup dosyayı yükleyin,
**Yüklediğim veriyi analiz et** düğmesine basın. Etiketsiz veriye başarı yüzdesi
verilmez. Sonuç geçicidir; yeni analiz öncekini değiştirir. Kapatmadan **Tüm
sonuçları ve girdiyi indir** bağlantısını kullanın. Aynı açılışta sayfa yenilemek
adresteki çalışma kimliğiyle sonucu geri getirir.
[Canlı gösterim, veri biçimi ve doğrulama](docs/LIVE_INVOICES_V1.md).

## Modellerin başarımını görme

Ana sayfada **Model başarımını gör** veya sol menüde **Model başarımı**.
Tamamlanmış analizin etiketli değerlendirme sonuçları kaynak bazında karşılaştırılır:
genel/dengeli doğruluk, kesinlik, yakalama, F1, sıralama başarımı ve hata oranları.
Bir kaynak adına, ardından **Bulunan hedef / Kaçırılan hedef / Yanlış alarm /
Doğru ayrılan normal** kutusuna basın. **Kaydı aç** özgün kaydı ve gerekçesini açar;
kaçırılan kayıtlarda modelin işaretlemediği de açıkça görünür.

**Denenen modeller** tablosu model seçimi için kullanılan doğrulama bölümüdür;
ayrı değerlendirme sonucu gibi okunmaz. Etiketsiz taban aynı değerlendirme
kayıtlarında karşılaştırılır. Genel doğruluk, hiç alarm vermeyen karşılaştırmayla
birlikte gösterilir. Bütün kaynakların ölçülememe nedenleri, altı kapsam adımı,
gerçek LLM çağrıları ve JSON/CSV indirme bu ekrandadır. Anlam/hukuk doğruluğu
ölçülmüş sayılmaz. [Ölçüm yöntemi ve güncel kanıt](docs/MODEL_PERFORMANCE_2026-11-11.md).

**Yeni modelleri karşılaştır** düğmesi, beş kaynakta 70 aday/tarif
karşılaştırması yapılan ayrı geliştirme deneyini açar. Önceki/yeni kesinlik,
yakalama, F1 ve hatalar birlikte görünür. İki kaynakta F1 yükseldi,
ikisinde geriledi, birinde aynı kaldı; canlı model değiştirilmedi.
Deney kaydedilmiş kanıttır, ekranı açmak eğitim başlatmaz.
[Deney yöntemi ve sonuçlar](docs/LIBRARY_MODEL_TRIAL_V4.md).

## Çok veri setiyle gösterim

**Doğrulama ve sunum** menüsü dört bölümü birleştirir: kaynak bazında hata
analizi, üç yeni sentetik ağın değerlendirmesi, 19 kayıtlık gerekçe/uzman
inceleme paketi ve hoca gösterimi. Yeni ağlarda aynı kayıtlar üzerindeki
karşılaştırmada kesinlik %85,39 → %89,77; yakalama %79,36 → %93,44.
300.000 kayıt / 4.500 enjekte hedef; bağımsız gerçek şirket başarısı değildir.

Yeni bulunan ve yanlış işaretlenen birer örnekte 74 alanın model skoruna
katkısı ölçülür; önceki işlem referansları açılır. Katkı nedensellik veya
hukuk hükmü değildir. Uzman formu boş ve bekliyor başlar; girilen notlar
**Formu tarayıcıda sakla** ile bu tarayıcıda korunur, JSON indirilebilir.
Kişinin uzmanlığı uygulama tarafından doğrulanmaz ve doğruluk yüzdesi üretilmez.
Kanıt ekranı gerçek tamamlanmış çalışmaların arşividir; açmak yeni eğitim
veya üretim başlatmaz. Canlı veri kütüphanesi ve aktif sonuçlar ayrıca korunur.
[Gösterim akışı](docs/HOCA_GOSTERIM_V5.md) · [Yöntem ve sonuç](docs/RESEARCH_DESK_V5.md).

Ana sayfada **Veri setlerini analiz et** veya sol menüde **Veri kütüphanesi**.
17 paket / 11 kaynak ailesi görünür. Bu bilgisayarda 16 paket canlı analiz
edilir; BPI'nin bütün kaynağı **BPI tam taraması** bağlantısıyla ayrıca çalışır.
Lisansı belirsiz ERPsim ve Invoice Agent girdileri taşınabilir ZIP'e alınmaz;
bu iki kaynak katalogda nedenleriyle görünür. ZIP'te 14 paket hazırdır.

**Seçili kaynakları analiz et** ile başlayın. Öğrenme ve doğrulama grupları
ayrıdır. Etiketli kaynakta öğrenme etiketi hedef/normal referansı, doğrulama
etiketi model/eşik seçimi içindir; değerlendirme etiketi seçime katılmaz.
Kimlik/etiket özellik değildir. Etiketsiz taban karşılaştırması korunur.
Precision, recall, F1, yanlış pozitif ve gerçek destek birlikte görünür.
**Modelin işlem bağlamı** ile hesapların kaynaklarını açın.
[Güncel V3 ölçümleri ve sınırlar](docs/LIBRARY_REFERENCE_V3_2026-11-11.md).
Bitince aday / işaret yok /
kanıt yetersiz kartları ve kayıt listesi açılır. Veri setini değiştirin,
adayın sayısal karşılaştırmasını ve kaynak kimliklerini inceleyin. Kaynak
kaydı, alan değerleri ve tam girdi de açılabilir. **Bulguları aç** sizi sonuca
götürür; kaynak tablosunda diğer satırlar için kaydırın.

**Kayıtlı analizler** bölümünde, daha önce tamamlanan çalışmaları son kaydetme
zamanına göre bulabilir ve **Arşivi aç** ile kaynak kanıtlarını, saklanan model
gerekçelerini ve ham yanıtları inceleyebilirsiniz. Arşiv, açılırken kaynak
ve analiz bütünlüğü açısından doğrulanır. **Güncel analize dön** ile
güncel çalışmanın durumuna ve bulgularına dönersiniz.

Yeni OCEL kaynağında olay geçişleri, yeni NAO kaynağında gerçek tedarikçi
ödemeleri vardır. Türkiye kontrol girdilerinde mevcut mevzuat kapıları ve
ayrı geçmişli süreç modeli gösterilir. Yabancı veriye Türk kanunu uygulanmaz.
Her satırda veri / kural / ML / süreç / RAG / LLM durumu ayrı gösterilir.

**Yerel modelle açıkla**, seçili kayıtta gerçekten Ollama çağırır. Veri
kütüphanesinde model artık gözlemin önemini, alternatif açıklamayı, koşullu
mevzuat ilişkisini ve incelenecek belgeleri kendisi yazar. Hesaplanmış olgular
ayrıca korunur. Kaynak kimlikleri denetlenir; metnin anlam/hukuk doğruluğu
otomatik onaylanmaz. Ham istek ve yanıt indirilen kanıt dosyasındadır.
`gemma4:12b-it-q4_K_M` bu bilgisayarda kuruludur; Ollama servisinin açık olması
gerekir. İlk yükleme uzun sürebilir. Model pakete dahil değildir.

Tamamlanan çoklu analiz ve model yanıtları bu bilgisayarın veri klasöründe
otomatik saklanır. Uygulama kapanıp açılınca aynı sonuç ve yanıtlar geri
gelir; yeni hesap veya model çağrısı yapılmış gibi gösterilmez. Kaynak ya da
hesaplama sürümü değişmişse eski sonuç kullanılmaz ve yeni analiz istenir.
Saklama hatası ekranda belirtilir. Ayrıca **Bu analizi kanıtlarıyla indir**
ile JSON kopyasını alın. Genel yedek, kayıtlı inceleme dosyalarının ayrı
akışıdır; çoklu analizin JSON kopyasını ayrıca koruyun.

Avrupa ihale kaynağında **32.460 gerçek ilan olayı** ve ülkelere göre geçiş
özeti vardır. Üç ters ilan sırası, kaynak eşlemesi/belge kontrolü adayıdır.
Ayrı kalibrasyon grubu yetersiz olduğunda uzun bekleme eşiği uydurulmaz.
ML bulgularında, doğrulanan ülke/yıl güzergâhında resmî TFEU 101 metni
koşullu bağlam olarak getirilir. 2012 kaynak baskısı işlem tarihindeki hukuk
sürümü doğrulamasının yerine geçmez; anlaşma, ticaret etkisi ve muafiyetler
ayrıca incelenir. Yalnız tarih sırası bulgusuna rekabet hükmü bağlanmaz.
[Uçtan uca çalışma ve sınırlar](docs/LIBRARY_FLOW_V3_2026-11-10.md).
**Bu analizi kanıtlarıyla indir**, bütün kayıtları, ölçümleri ve gerçek
model istek/yanıtlarını korur. Açıklama sayfa yenilendiğinde ve uygulama yeniden
açıldığında aynı kaydedilmiş çalışmadan geri görünür. JSON ayrıca taşınabilir
kanıt kopyasıdır.

Yayıncı etiketli kaynakların precision/recall değerleri kendi içinde
gösterilir. Bazı keşif modelleri zayıftır; kaynak sayısı başarı oranı değildir.
Türkiye varyasyonları geliştirici kontrolüdür. Bağımsız hukuk/kurum doğruluğu
ölçümü değildir. [Gösterim ve bütün kanıtlar](docs/MULTI_DATASET_2026-11-10.md).

## BPI tam özgün kaynakla gösterim

**BPI tam taraması** veya **Tam veri taraması** menüsü, özgün BPI 2019
dosyasındaki **251.734 kalem / 1.595.923 olayı** baştan okur. Tam kaynak içeren
pakette internet, Python kurulumu ve Ollama gerekmez. İlerleme gerçek işlenen
kalem/olay sayısını gösterir; sayfa yenilense de çalışan taramaya dönülür.
Kaynak kimliği doğrulandıktan sonra **79 aday, 210.125 işaretsiz, 41.530 kapsam dışı**
sonucu görünür. Sonuç kartları ve altı kontrol tıklanabilir; her adayın bütün
olaylarını, sayısal gerekçesini ve beklenen/gözlenen süreci açar. **Tam taramayı
kanıtlarıyla indir**, bütün adayları ve tam geçmişlerini içeren JSON verir.
İşaretsiz/kapsam dışı kalemlerden yalnız ilk 12 örnek gösterilir; toplamlar bütün
kaynaktan hesaplanır. Tarama durdurulursa veya doğrulanamazsa kısmi sonuç kullanılmaz.
Tam kaynak bulunmayan eski paketlerde aşağıdaki hızlı gösterim kullanılabilir.

**Gerçek veriyle analiz** düğmesi veya **Veri seti ve bulgular** menüsüyle başlayın.
BPI 2019'un özgün kaynağından alınmış 87 kalem / 2.082 olaylık amaçlı örneklem
pakete dahildir. **Veri setini analiz et** altı süreç kontrolünü canlı hesaplar;
27 inceleme adayı, 48 işaretsiz ve 12 kapsam dışı kalem çıkar. Her bulguda
beklenen/gözlenen süreç, sayısal fark, doğrudan dayanak olayları ve tam geçmiş
birlikte gösterilir. Kaynak ve kanıtlı analiz indirilebilir; Ollama gerekmez.
Örneklem oranı tam veri setine genellenmez; adaylar doğrulanmış hile veya mevzuat
ihlali değildir. Bu ekrandaki gerekçeler olay/kural hesabından hazırlanır.

## İlk kullanım: açın, inceleyin, kaydedin

1. ZIP paketinin tamamını bir klasöre çıkarın ve **Baslat.cmd** dosyasını açın. Ekran tarayıcıda açılır. Kayıt ve süreç hesapları için Python, Node veya model kurulumu gerekmez.
2. Başlangıç ekranından **Boş Excel şablonunu indirin**. ERP sipariş, fatura, ödeme ve kabul kayıtlarını ilgili sayfalara aktarın. Kimlik bağlantılarını koruyun; bilinmeyen bilgileri tahmin etmeyin. Excel/JSON dosyası en fazla 1 MB olabilir.
3. **İnceleme → Satın alma → Dosya yükle → İncelemeyi başlat** yolunu izleyin. Kurum kapsamını ve gerçek işlem tarihlerini belirtin. Kural bulgularının kayıtlarını ve hesaplarını kontrol edin.
4. **Süreç ve ML incelemesi** bölümünde sıra, tekrar ve beklemeleri inceleyin. ML için ayrı geçmiş dosyası, kalibrasyon başlangıcı, en az 20 öğrenme ve 10 kalibrasyon süreci gerekir. Geçmiş yoksa ML çalıştırılmaz; süreç/kural incelemesi kullanılabilir.
5. Yazılı açıklama için **Yardım ve yedek → yerel model** bölümündeki bağlantıyı kontrol edin. Ollama ve `gemma4:12b-it-q4_K_M` ayrıca kurulmalıdır; ZIP'e dahil değildir. İlgili bulguda RAG/LLM açıklamasını isteyin. Model kullanılamıyorsa hesaplanan bulgularla çalışabilirsiniz.

Ollama varsayılan olarak `127.0.0.1:11434` üzerinden kullanılır. Ollama aynı bilgisayarda farklı bir portta çalışıyorsa uygulamayı başlatmadan önce `PROCUREMENT_LOCAL_OLLAMA_PORT` ortam değişkenine bu port numarasını verin.
6. İncelemeye ad verip **İncelemeyi kaydet** düğmesine basın. Kayıtlı dosyadan rapor alın; **Yardım ve yedek → Yedek indir** ile yedeğinizi saklayın. Kaydedilmemiş sonuçlar sayfa yenilenince veya uygulama kapanınca kaybolur; girdiğiniz kayıtlar bu tarayıcıda taslak olarak saklanır ve yeniden açıldığında **Taslağı geri yükle** ile geri getirilebilir. İşiniz bitince **Durdur.cmd** dosyasını veya **Yardım ve yedek → Uygulamayı durdur** düğmesini kullanın.

**Mevzuat kapsamını kontrol edin:** Yalnız seçili hükümlerin doğrulanmış kurum/işlem/tarih aralıkları kullanılır. Kaynak ekranındaki son doğrulama tarihi, belgenin indirilme tarihinden farklıdır. Bu pakette hükme göre 1–3 Kasım 2026 son sınırları korunur; daha sonraki işlemler için güncel hukuk varsayılmaz. Gerçek işlem tarihini değiştirmeyin. Dayanak eksikse bu durum sonuçta belirtilir; süreç açıklaması yalnız olgusal olabilir. Anomali kesin ihlal, model metni hukuk onayı değildir. Gerçek kurum başarımı ve bağımsız hukuk yeterliliği henüz ölçülmedi.

**1.20.2:** Başlangıç ekranı bütün inceleme adımlarını ve mevzuat sınırlarını gösterir. RAG açıklamasının düşük bellek seçimi aynı incelemedeki sonraki bulgular için korunur; süreç hesabı değişince süreç seçimi sıfırlanır. Eski incelemelerin kendi hesaplama ve Türkçe arama bileşenleriyle açılmasını koruyan son uyumluluk düzeltmesi pakete alındı. Önceki ZIP'ler değiştirilmez; yeni sürüme geçmeden çalışan uygulamayı kendi Durdur dosyasıyla kapatın. Kayıtlar uygulama klasöründen ayrı tutulur; sürüm değiştirmeden önce yedek indirin.

**1.20.3:** Yıllık alım ekranında hatalı dosya, erişilemeyen/yanlış türde kayıtlı dosya ve iptal edilen değiştirme mevcut çalışmayı silmez. Yeni dosya veya örnek doğrulandıktan sonra kaydedilmemiş çalışmayı değiştirmeden önce onay istenir. Doğrulama sürerken önceki kayıtlar kendi adlarıyla görünür; düzenleme ve üretim işlemleri geçici olarak bekletilir. Yeni kayıtlara geçiş onaylanırsa yeniden inceleme gerekir. Mevzuat tarih/kapsam kapıları aynı kalır.

## Arayüz 2.0 · Cerno

Uygulamanın yeni adı **Cerno** (Latince “ayırt ediyorum, görüyorum”). Arayüz baştan tasarlandı; inceleme kuralları, mevzuat kapıları ve kayıt biçimi değişmedi. Eski kayıtlar ve yedekler aynen açılır.

- **Komut paleti (Ctrl K):** Her ekrana, işleme ve kayıtlı incelemeye yazarak ulaşın. Palette mevzuat araması da başlatılabilir.
- **Kısayollar:** Ctrl Enter incelemeyi başlatır, Ctrl S kaydeder, Ctrl O dosya seçtirir, Ctrl E dışa aktarma penceresini açar. J/K bulgular arasında gezer, E kanıt kayıtlarını açar. Tam liste için **?** tuşuna basın.
- **Hızlı işlem çubuğu:** Varsayılan olarak kapalıdır. **Tercihler** ekranından Örnekle dene, Dışa aktar, Yedek indir gibi butonları üst çubuğa ekleyip sıralayabilirsiniz. Yedek 7 günden eskiyse **Yedek al** uyarısı her durumda görünür.
- **PDF, Word ve Excel:** İnceleme sonucunun altındaki çubuktan veya kayıtlı dosyadaki **Dışa aktar** menüsünden tam rapor, yönetici özeti, **eksik belge talep yazısı** (düzenlenebilir Word), bulgu kartları ve Excel çalışma kitabı alınır. Belgeler bu bilgisayarda üretilir, hiçbir yere gönderilmez. Kurum adı, birim, hazırlayan ve logo **Tercihler → Rapor kimliği** bölümünden girilir. Sunucunun yazdırılabilir raporu **Yazdır / PDF kaydet** ile açılmaya devam eder.
- **Kayıt tablolarında Excel’den yapıştırma:** Excel’de satırları başlıklarıyla kopyalayıp tabloda Ctrl V ile yapıştırın; başlıklar alanlarla eşleştirilir. Hatalı hücreler gönderilmeden kırmızıyla işaretlenir. Geri al / yinele, satır çoğaltma ve aşağı doldurma desteklenir.
- **Yeniden incelemede fark:** Verileri düzenleyip yeniden incelediğinizde yeni ve değişen bulgular rozetle, kaybolanlar ayrıca gösterilir.
- **Kayıtlı dosyalar:** Tablo veya **Pano** görünümü (durum sütunları arasında sürükle-bırak), toplu durum değiştirme, kayıtlı görünümler ve Excel/PDF **Takip çizelgesi**. Silme 6 saniye içinde geri alınabilir. Kayıt ayrıntısında **Belge iste**, **İncelemeye al** ve **Kapat** hızlı butonları durumu ve notu birlikte günceller; notlar otomatik kaydedilir.
- **Uzun model işlemleri:** Geçen süre gösterilir ve ekrandaki bekleme iptal edilebilir. **Tercihler** bölümünden sekme arka plandayken bitiş bildirimi açılabilir.
- **Görünüm:** Açık, koyu veya sistem teması; rahat ya da sıkı yoğunluk; yazı boyutu, hareket azaltma ve yüksek kontrast seçenekleri.

## Önceki sürümlerde eklenen özellikler

**1.20.1:** Mevzuat araması Türkçe ek farklarını ve sınır/limit karşılığını dikkate alır. Özgün hüküm metni değiştirilmez. İndirilen arama kaydında kullanılan Türkçe bileşenin bütünlük bilgisi de saklanır; doğrulanamadığında kaynak araması durur. Kayıtların hesaplanan bulguları kullanılabilir. Yeni kaynaklı kayıt açıklamaları ayrı v2 makbuzu taşır; eski dosyalar kendi sürümleriyle korunur. Belgenin yeniden indirilmesi, hükmün doğrulanmış işlem tarihi aralığını otomatik genişletmez. Son doğrulama tarihi dışındaki işlemlerde uygun mevzuat bulunamadığı açıkça belirtilir.

**1.19.0:** İnsan değerlendirmesi ekranındaki **İki görüşü karşılaştır** bağlantısı, aynı kayıtlı incelemenin aynı görünümünü değerlendiren iki kişinin indirdiği dosyaları yan yana açar. Önce iki görüşü ayrı toplayın. Her dosyada ad, görev/uzmanlık ve tarih bulunmalıdır. Farklı vaka, sonuç sürümü, görünüm veya aynı incelemeci adı karşılaştırılmaz. İşlem işareti, mevzuat ilişkisi, otomatik gerekçe, model seçimi ve modelin yazdığı taslak ayrı sayılır. Yalnız iki net puan uyum paydasına girer; boş, belirsiz, kapsam dışı ve değerlendirilmedi cevapları normal veya uyumlu sayılmaz. Dosyanın geneli bulgu metriklerine eklenmez. Ayrışan puanları, eksik görüşleri ve farklı dayanak seçimlerini filtreleyebilirsiniz. **Karşılaştırmayı indir**, iki görüşü ve özgün dosyaların içerik özetlerini saklar. Dosyalar sunucuya yazılmaz, model çağrılmaz ve mevcut görüş taslağı değiştirilmez. Uyum, doğruluk veya uzlaşma kararı değildir; adlar kimlik/bağımsızlık doğrulaması yapmaz. Bu sayfadan ayrılınca dosyaları yeniden seçin. Her giriş ve karşılaştırma çıktısı en fazla 8 MiB'dir.

**1.18.1:** İnceleme ve rapor, hangi adımların çalıştığını ve kaç bulguda kabul edilmiş yazılı model açıklaması bulunduğunu gösterir. Model durumu bölümünden Ollama bağlantısını yenileyebilirsiniz; modelin bulunması açıklamanın doğruluğunu onaylamaz. “Güncel kaynaklarla yeniden incele”, ayrı geçmiş dosyasını, kalibrasyon tarihini ve bildirilen iş akışını korur; hesapları yeniden çalıştırmanız gerekir. Eski model açıklamaları yeni sonuca kopyalanmaz. “Yeni inceleme” boş başlar; yeni ERP dosyası yüklenince önceki geçmiş temizlenir. Aynı başlıklı açıklama seçenekleri kayıt/sipariş kimliğiyle ayrılır. Tam insan değerlendirmesi dosyası, açıklama denemeleriyle birlikte en fazla 8 MiB olabilir; dosya sınırı aşılırsa açık uyarı verilir.

**1.18.0:** Satın alma incelemesinin ardından **Süreç ve ML incelemesi** bölümünü kullanın. Açıkça bağlı sipariş, onay, fatura, kabul ve ödeme kayıtları gün bazında gösterilir. Aynı gün içindeki sıra bilinmez. İş akışı kutuları kurumun bildirdiği beklentilerdir; mevzuat hükmü değildir. İsteğe bağlı geçmiş JSON/XLSX dosyası ekleyip kalibrasyon başlangıcını belirtin. Aynı alıcı/yöntem/para biriminde en az 20 öğrenme ve 10 ayrı kalibrasyon süreci gerekir. Geçmiş süreçlerin tamamı incelenen dönemden önce bitmiş olmalıdır. Eksik veya karmaşık geçmiş normal kabul edilmez. Model puanı olasılık, geçmiş bekleme eşiği hukuki süre değildir. Örneği denemek için “Sentetik süreç ve geçmiş örneği”ni seçin, incelemeyi başlatın ve “Bu örneğin geçmişini kullan”a basın.

**Süreç bulgusunun LLM açıklaması** bölümünde ML, bekleme veya süreç kuralı bulgusunu seçin. Yerel model kayıtları ve hesapları açıklar. RAG ile getirilen hüküm, bulgu türü/kurum/bütün olay tarihleri için uygun değilse **hukuki dayanak tamamlanmadı** denir; yalnız olgusal açıklama üretilir. Genel ML ve bekleme işareti otomatik bir kanun maddesine bağlanmaz. Kabul–kesin ödeme sırası için seçili giderin gerçekleştirilmesi hükmü yalnız koşullu belge incelemesinde kullanılabilir. Modelin açıklaması nedenin veya ihlalin kanıtı değildir. Bütün doğrulama soruları gösterilir. Bu isteğe bağlı özellik yerel Ollama ve `gemma4:12b-it-q4_K_M` gerektirir; model kurulumu ZIP paketine dahil değildir. Açıklama çalışmasa da hesaplanan inceleme kullanılabilir. İstek, ham yanıt, kaynaklar ve model bağı indirilir; dosyada tutmak için incelemeyi kaydedin. Süreci değiştirmek önceki açıklamayı yeni hesaba taşımaz; kayıtlı eski dosya korunur.

Ana kayıt bulgularında **RAG ile kaynaklı LLM açıklaması**, hesaplanan olgulardan ilgili seçili mevzuat metinlerini getirir. Kurum, işlem türü ve bütün işlem tarihleri kontrol edilir. Yeterli doğrulanmış kaynak bulunmazsa mevzuat açıklaması üretilmez. Kayıt/rapor/yedek ve tam insan değerlendirmesi dosyası bu çıktıları taşır. Yalnız kayıtlar dışa aktarımında model sonuçları gizlenir; eklenen geçmiş kayıtlar görünür. İnsan değerlendirmesinde süreç bulguları ve yazılan model taslakları ayrı puanlanabilir. Bu akışlar bağımsız hukuki doğruluk onayı değildir.

**1.15.0:** Kayıt ayrıntılarında alım yöntemi açıkça seçilir: açık ihale, belli istekliler arasında ihale, pazarlık usulü, doğrudan temin 22/d–22/f, diğer veya bilinmiyor. Yöntem değişince diğer belge alanları korunur; yalnız ilgili kontroller çalışır. Pazarlık seçimi tek başına 21/f beyanı değildir. Excel Siparisler sayfasında aynı seçenekler bulunur. Önceki kayıtlar kendi motorlarıyla açılır.

**1.14.0:** Kayıt ayrıntılarında her teslim/kabul kaydı için “Muayene ve kabul komisyonu” bölümü eklendi. Aktif üye sayısı, başkan, işin uzmanı, yedek üyeler, ara denetim personeli ayrımı ve tek muayenedeki fiilî katılım ayrı bildirilir. Komisyon kaydını etkinleştirmek isteğe bağlıdır; kapatmak bu alanları temizler. Boş sayı bilinmiyor, sıfır açık yokluk beyanıdır. İmza veya kabul onayı katılımın kanıtı sayılmaz. Excel şablonunun Kabuller ek sütunları ve JSON aynı bilgileri taşır.

Otomatik komisyon kontrolü açık ihale, belli istekliler arasında ihale veya pazarlık usulü sonucunda teslim edilen mallar içindir. Doğrudan temin 22/d–22/f, diğer/bilinmeyen usuller, hizmet ve yapım işleri bu eşlemeyle karara bağlanmaz. Usulün kullanılmasının hukuki koşulları bu kontrolle değerlendirilmez. Kuruluşta ilan/yazılı duyuru ve görevlendirme tarihleri ile belge referansları gerekir; 22.07.2005 öncesi duyurulan işin eski kuruluş kuralı değerlendirilmez. Fiilî katılımda muayene tarihi ve dayanağı ayrıca gerekir. Seçili güncel hükümler için son metin gözlemi 01.11.2026'dır; daha sonraki olaya güncel hukuk varsayılmaz. Referanslar, kişi yetkileri ve asıl belge içeriği otomatik doğrulanmaz. Sonuç inceleme adayıdır; ceza, kamu zararı veya kesin aykırılık kararı değildir. 1.13.0 kayıtları kendi özgün motoruyla korunur.

**1.13.0:** 22/f alımında “Stoklama ve aciliyet koşullarını ayrı bildir” seçeneği eklendi. İlaç, aşı, serum, antiserum, kan ve kan ürünü grubunda iki koşul birbirinden bağımsız kaydedilir: ürün özelliği/kullanım süresi nedeniyle stoklamanın ekonomik olmaması ve acil durumda kullanım. “Karşılanmadığı bildirilmiş” ile “Bilinmiyor” ayrıdır; eski tek seçili gerekçe diğer koşulun yanlış olduğunu göstermez. Bildirilen iki koşul da olumsuzsa asıl belge/alternatif bent incelemesi için aday oluşur; bu kesin aykırılık değildir. Belge referansı tek başına belgenin gerçekliğini doğrulamaz. Diğer hasta-özgü/test sarfı kolları bu karşılaştırmayla karara bağlanmaz.

Yeni alanlar kayıt ayrıntılarında, JSON aktarımında ve Excel şablonunun Siparisler ek sütunlarında bulunur. Ayrı kayıt kapalıyken bu alanlar boş kalmalıdır; ekrandaki seçeneği kapatmak ayrı koşulları temizler. Yeni koşullar kullanılmadığında önceki tekil gerekçe akışı sürer. 1.12.1 ve önceki dosyalar özgün hesaplarıyla açılır; güncel değerlendirme için yeni inceleme hazırlayın.

**1.12.1:** Tıbbi gözlemde uyumsuzluğun “uyum” diye aktarılması ve iş artışındaki asıl işten ayrılamama koşulunun “idareye külfet oluşturmaması” şartına çevrilmesi için gözlenen dar ifade denetimleri eklendi. Yeni taslak V4; eski V3 kayıtları özgün motoruyla korunur. Bu denetimler genel anlam veya hukuk doğruluğu garantisi değildir.

**1.12.0:** Yerel model Gemma 4 12B Q4 olarak güncellendi. Yarım cümle, yüzde anlatımı ve gözlenen bazı koşul/ödenek hataları reddedilir; model taslağı yerine kaynaklı inceleme korunur. Önceki sonuçlar özgün motorlarıyla açılır. Yerel model için Ollama 0.40.14 ve `gemma4:12b-it-q4_K_M` ayrıca kurulmalıdır. Biçim ve kaynak bağlantısı denetimi hukuki yeterlilik onayı değildir.

**1.11.0:** Yazılı LLM taslağı her çağrıda seçili tek kanun/madde dayanağına bağlanır. Aynı bulgunun farklı dayanakları ayrı seçenek ve ayrı metin olarak tutulur. Her metnin üstünde o dayanağın kaynaklı koşul açıklaması görünür; dayanak adı ve madde numarası modelin serbest metni yerine doğrulanmış uygulama kaydından doldurulur. İlk çıktılarda görülen avans/mahsup koşulunun ters kurulması, üst veriden kesin tıbbi kapsam dışlaması ve bozuk madde atfı örüntüleri ayrıca reddedilir. Bu sınırlı denetimler bütün anlam hatalarını yakalama veya hukuk doğruluğu garantisi değildir. 1.10.0 kayıtları kendi özgün motoruyla korunur; yeni madde bazlı metin için kayıtları yeniden inceleyin.

**1.10.0:** İnceleme sonucunda **LLM ile bulguya özel gerekçe → Kaynaklı gerekçe taslağı yaz** seçeneği eklendi. Satın alma, ihale, sözleşme ve yıllık alım alanlarında tarih/kurum kapsamı doğrulanmış dayanak varsa yerel model; olgunun açıklamasını, hükmün koşullu uygulanmasını ve eksik/alternatif açıklamayı yazar. Kullanılan olgular ve resmî metinler taslağın altında açılır. Model başarısızsa mevcut değerlendirme ve önceki kabul edilmiş taslak korunur; başarısız deneme de saklanır. Yeni taslağı korumak için incelemeyi kaydedin. Rapor, yedek ve tam değerlendirme dosyası bu kaydı taşır; yalnız kayıtlar paketi model metnini gizler. Uzman ekranında yazılı taslağın ayrı puan alanı vardır. Bu özellik yerel Ollama ve uygulamanın desteklediği modeli gerektirir; model olmadan hesaplanan inceleme kullanılabilir. Metnin anlamı ve hukuki yeterliliği otomatik olarak doğrulanmış sayılmaz. Banka mutabakatında modelin rolü belge önceliğiyle sınırlıdır.

**1.9.4:** Özel hastane/şirket olarak bildirilen kurumda kamu ihale kapsamı “dahil” seçilmesi tek başına mevzuat uygulamak için yeterli sayılmaz. Kurum statüsü, kamu kontrolü ve işlem rejimi açıklığa kavuşana kadar ilgili dayanak “kapsam doğrulanmadı” olarak gösterilir ve LLM'ye uygulanabilir hüküm diye gönderilmez. Fatura/ödeme anomalileri incelenmeye devam eder. Ekran ve rapor bu belirsizliğin nedenini gösterir; özel kurum etiketi tek başına bütün işlemler için hukuki istisna kararı değildir. Eski kayıtların sonuçları korunur; güncel değerlendirme için kayıtları yeniden inceleyin.

**1.9.3:** Ortak banka referansında hem kapsam içi hem bekleyen/ters/diğer kapsam dışı hareket varsa, mutabakat mesajı yalnız değerlendirilen hareketleri kapsar. Kapsam dışında kalan hareketler mutabık ilan edilmez. Referans tekrarı tek başına mükerrer ödeme sayılmaz; eksik banka dayanağı ilgili kontrollerde ayrıca görünür. Eski kayıtlar kendi sonuçlarıyla açılır; güncel mesaj için yeniden inceleme yapın.

**1.9.2:** Aktarım ve inceleme girişlerinde fatura, ödeme, sipariş, banka hareketi ve iş artışı durumlarını; fatura kalemi türünü ve teslim/iade olayını açıkça belirtin. Eksik durum onaylı, tamamlanmış, aktif veya taslak kabul edilmez; ilgili satır düzeltilmeden inceleme başlamaz. Önceki sürümlerde doldurulmuş olabilecek durumların kökeni eski kayıttan belirlenemez; yeniden incelemeden önce asıl dosyayla karşılaştırın. Eski sonuçlar değiştirilmez.

**1.9.1:** Yıllık 22/d hesabında genel temsil/ağırlama etiketi tek başına istisna sağlamaz. Konaklama, seyahat veya iaşe türünü ve bu faaliyet kapsamını destekleyen belge referansını ayrıca belirtin. Diğer temsil giderleri parasal hesaba girer; tür veya dayanak belirsizse sonuç çekimser kalır. 21/f için bu istisna uygulanmaz. Önceki kaydedilmiş sonuçlar kendi motoruyla korunur; yeni değerlendirme için kayıtları yeniden inceleyin.

**1.7.1:** Başka bir kurumun aynı banka referansını kullanması, sizin kurumunuzun kalem kabul incelemesini değiştirmez. Aynı kurumda tekrarlanan referans ve kurumu belirlenemeyen kayıtlar için belge mutabakatı gerekir. Önceki motorla kaydedilmiş incelemeler eski hesaplarıyla açılır; güncel sonuç için yeniden inceleme yapın.

**1.7.0:** Çok bulgulu dosyada yerel model dayanak/belge seçimini küçük gruplar halinde yapar. Bir grup başarısız olursa diğer doğrulanmış seçimler korunur. Her bulguda seçimin modelden mi yoksa hesaplanan olgu/kaynaklardan mı geldiği belirtilir; rapor ve yedek bu ayrımı korur. Bulgular listesinde ilgili kayıt kimlikleri gösterilir. Önceki mevzuat hesapları ve eski kayıtlar korunur.

## Açılış

1. Windows x64 ZIP paketini normal bir klasöre tamamen çıkarın. ZIP'in içinden çalıştırmayın.
2. **Baslat.cmd** dosyasını açın. Uygulama tarayıcıda `http://127.0.0.1:8780` adresinde açılır.
3. Python, Node veya yapay zekâ modeli kurmanız gerekmez. Paket kendi çalışma ortamını içerir. Windows x64 ve güncel bir Edge/Chrome tarayıcısı gerekir; başka işletim sistemleri denenmedi.

Tekrar Baslat dosyasına tıklamak aynı kurulumu açar. Tarayıcıyı kapatmak uygulamayı durdurmaz. İşiniz bitince **Durdur.cmd** dosyasını açın. Sürüm değiştirmeden önce çalışan uygulamayı kendi Durdur dosyasıyla kapatın.

## İlk inceleme

1. **Yardım ve yedek → Boş Excel şablonu** seçeneğini kullanın. Doldurulmuş örnek yalnız öğrenmek içindir ve gerçek kurum verisi değildir.
2. Sipariş, fatura, ödeme ve kabul kayıtlarını uygun sayfalara ekleyin. Kimlikleri ve kayıtlar arasındaki bağlantıları koruyun. Formülleri sabit değer olarak aktarın. Dosya en fazla 1 MB; her ana tablo 200, kalem tablosu 400 kayıt olabilir.
3. **İnceleme → Satın alma → Dosya yükle** ile Excel veya JSON dosyanızı seçin. Aktarım özetini kontrol edin. Kurum türü, kapsam ve inceleme tarihini gerçek işleme göre belirtin. Bilinmeyen alanları tahmin etmeyin.
4. **İncelemeyi başlat** seçeneğini kullanın. Her bulguda hesaplanan olguları, ilgili kayıtları, mevzuat bağlantısını ve eksik dayanakları inceleyin.
5. Bir ad verip **İncelemeyi kaydet** seçeneğini kullanın. Kaydedilmeyen çalışma yalnız geçici bellektedir; sayfayı yenilemek veya uygulamayı kapatmak bu çalışmayı kaybettirir. Menü içinde gidip gelmek taslağı korur.

İlk açılışta örnek seçilmez. **Örnekle dene** ayrı bir öğrenme seçeneğidir. Örnek veriler kaydedilirse dosyada sentetik veri olduğu belirtilir.

## İhale bildirimleri ve sözleşme aralığı

**İhale süreci** menüsü, fatura/ödeme incelemesine ek iki dar kontrol sunar: ihale sonucu bildiriminin onaydan önceye tarihlenmesi ve bildirim–imza aralığının 4734 m.41/3 için açıkça kısa kalması. İlan süreleri, teklif değerlendirmesi ve bütün sözleşme şartları denetlenmez.

- Formu kendi kayıtlarınızla doldurun veya **İhale JSON dosyası yükle** seçeneğini kullanın. En fazla 40 ihale, toplam 400 bildirim ve 1 MB JSON desteklenir. Dosyanın biçimini **Örnek JSON indir** ile görebilirsiniz.
- **İhale örneğiyle dene** sentetik bir dosyadır. Kendi kayıtlarınıza geçmek için **Yeni ihale incelemesi** seçeneği boş form açar.
- Kurum, 4734 kapsamı ve dayanağını; ihale usulü, onay/imza belgelerini ve bütün isteklilere gerçek tebliğ kayıtlarını belirtin. İstekli sayısı, bildirim referansları ve tamlık beyanı birlikte kontrol edilir. Bilinmeyen alanlar tahmin edilmez.
- 21/b ve 21/c için beş, diğer desteklenen ihale usulleri için on günlük **takvim alt sınırı** incelenir. Tam sınır gününde otomatik aykırılık kararı verilmez. Son yasal imza günü, tatiller, tebliğ saatleri, davet, ön mali kontrol ve şikâyet süreleri ayrıca değerlendirilmelidir. Aralığın uzun olması bütün imza koşullarının sağlandığı anlamına gelmez.
- Doğrudan temin, desteklenmeyen özel rejim ve bu modülün dışındaki kurumlar aynı kurala zorla sokulmaz. Kaynak aralığı 04.01.2009–01.11.2026 ile sınırlıdır; bu aralığın dışı güncel olarak onaylanmaz.
- Sonucu kaydedebilir, not/durum ekleyebilir, raporlayabilir ve yedekleyebilirsiniz. **Güncel kaynaklarla yeniden incele** ihale formunu geri açar; eski kaydı değiştirmez. Yerel model seçeneği yalnız izinli dayanak/belge önceliği içindir.

## Sözleşme uygulaması: iş artışı ve devir

**Sözleşme uygulaması** menüsü, birim fiyatlı mal ve hizmet sözleşmelerinde 4735 m.24 iş artışı toplamını/dayanak koşullarını ve m.16 devir koşullarını inceler. Formu doldurun veya **Sözleşme JSON dosyası yükle** seçeneğini kullanın. **Sözleşme örneğiyle dene** sentetik bir öğrenme örneğidir. 40 sözleşme ve toplam 400 artış/devir kaydı, 1 MB JSON sınırı desteklenir.

İlk sözleşme bedelini ve her artışın ayrı tutarını, sözleşme fiyatlarıyla KDV ve fiyat farkı hariç aynı esasta girin. Artıştan iş eksilişi düşmeyin. Yalnız onaylı pozitif artışlar biriktirilir; örneğin %12 ve %10 birlikte %22 eder. Tam %20 aşım sayılmaz. Oran içinde kalmak, artışın zorunluluk/proje/ayrılamama/aynı yüklenici koşullarını kendiliğinden sağlamaz.

Kurumun ve sözleşmenin kapsamını, özel/geçici rejim durumunu, karar ve koşulların belge referanslarını gerçek dosyaya göre belirtin. Devirde yazılı izin, zorunlu hal ve devralanın ilk ihale şartları ayrıca sorulur. Aynı gün izin/devir sırası bilinmiyorsa kanıt eksik kalır. Üç yıllık geçmiş ve yaptırımlar bu modülde hesaplanmaz. Doğrudan temin, yapım, götürü/karma bedel ve özel rejimler bu dar karşılaştırmanın dışındadır. Kaynak aralığı 15.08.2003–03.11.2026'dır.

**Sözleşmeyi incele** sonrasında bulguları, olguları ve kaynakları kontrol edin; isterseniz kaydedin. Yeniden inceleme ilgili sözleşme formunu açar; eski dosyayı değiştirmez. Model seçeneği dayanak/belge önceliği içindir. Ayrıntılı kapsam ve doğrulama: [uygulamanın kapsam açıklaması](http://127.0.0.1:8780/yardim#kapsam).

## Banka ve ERP ödeme mutabakatı

**Banka / ERP mutabakatı** menüsünde fatura, ERP ödeme dağıtımı, banka hareketi ve bağlantı tablolarını birlikte inceleyebilirsiniz. **Tutar farkı örneği** ve **Belgeli toplu ödeme örneği** sentetik öğrenme örnekleridir. Kendi kayıtlarınıza geçmek için **Yeni ödeme mutabakatı** seçeneğini kullanın.

Mutabakat JSON veya mevcut standart satın alma Excel/JSON dosyası yüklenebilir. Standart dosyada banka hareketi ve dağıtım bağlantıları bulunmaz; formdan veya mutabakat JSON dosyasından ayrıca ekleyin. Dosya en fazla 1 MB, normalize aktarım 400 KB; her ana tablo 200, dağıtım bağlantıları 400 kayıt olabilir. Sipariş/kabul/kalem kontrolleri İnceleme menüsünde yapılır.

ERP ödeme tutarı, ilgili faturaya dağıtılan tutardır. Bir banka transferinin tamamını her fatura satırına tekrar yazmayın. Örneğin 1.000 TRY transfer 600 ve 400 TRY olarak iki faturaya dağıtılabilir. Bir banka hareketine birden çok ERP ödeme satırı bağlanabilir; aynı ERP ödeme satırı iki banka hareketine bağlanamaz. Hesap kodu, bankanın gerçek hareket anahtarı ve referans ayrı alanlardır. Taraf kodlarını aynı tüzel kişiye bağlayan belge dayanağını belirtin; gerçek hesap numarası yerine kurum içi kod kullanabilirsiniz.

**Ödeme mutabakatını incele** tutar, taraf, fatura toplamı ve eksik bağlantıları gösterir. Referans tekrarı tek başına mükerrer ödeme sayılmaz. Tamlık beyanı ve referans bilgisi, belgenin gerçekliğinin doğrulaması değildir. 5018 m.33/1 dayanağı ana İnceleme ekranında kullanılabilir; yerel model bu mutabakat ekranında yalnız istenecek belgeleri önceliklendirir, mevzuat hükmü seçmez. Sonucu kaydedebilir, raporlayabilir, yeniden açabilir ve yedekleyebilirsiniz.

## Yıllık alım sınırı ve Kurul görüşü

**Yıllık alım sınırı** menüsünde kendi Excel/JSON dosyanızı yükleyin. Bu ekranın **Boş Excel şablonu** ve **Doldurulmuş Excel örneği** seçenekleri ayrıdır. Örnek sentetiktir. Dosya yükleme yalnız önizleme yapar; modeli çalıştırmaz ve kayıt saklamaz. İnceleme için ayrıca **İncelemeyi başlat**, kalıcı saklama için **İncelemeyi kaydet** kullanılır.

4734 m.62/ı kapsamında 21/f ve 22/d giderleri; gerçek bütçe sahibi, takvim yılı ve mal/hizmet/yapım türü bazında ayrı değerlendirilir. Hastanenin harcama birimi olması bağımsız bütçe sahibi olduğunu kanıtlamaz. Bağımsız döner sermaye bütçelerini birleştirmeyin. Bütün ilgili birimlerin yılbaşından tam giderlerini, ödenek geçmişini ve görüşlerini belgeyle kontrol edin. Eksik geçmiş, bilinmeyen kapsam ve özel rejimde sonuç çekimserdir.

Ödenek satırına artış farkını değil o tarihte onaylı **toplam ödeneği** yazın. Giderler TRY ve KDV hariç olmalı; gerçek ERP gider anahtarı her hareketi tekil tanımlamalıdır. Kur, KDV, iade veya mahsup dönüşümü yapılmaz. Her giderin kendi tarihindeki yöntem limiti ayrıca kontrol edilir. 22/d temsil/ağırlama istisnası, 21/f giderlerine otomatik uygulanmaz.

Yüzde 10 yanında Tebliğ m.4/5–6 düşük ödenek koşulları uygulanır. Kurul görüşünde ilgili idare/yıl/alım türü, belge kapsamı ve izin verilen karşılaştırılabilir yıllık toplam gerekir. Görüş tutarı giderden düşülmez. Aynı gün karar/ödenek sırası sonucu değiştiriyorsa belgeyle doğrulanmış sıra gerekir. Sonraki ödenek veya karar önceki tarih kesitindeki adayı silmez.

Sonuç sayıları **tarih kesitlerini** gösterir; aynı yıllık durum farklı tarihlerde görünebilir. Bunları bağımsız anomali sayısı veya hukuk doğruluğu oranı olarak kullanmayın. Yerel model yalnız uygun kesitlerde izinli dayanak/belge önceliğini seçer; modelin kullanıldığı kapsam ayrıca gösterilir. Kayıt, rapor, yeniden inceleme ve yedek akışı desteklenir.

Şablon sayfaları: Baglam, Butceler, Odenekler, Harcamalar, KurulGorusleri; alan kodları ve seçenekler Aciklama sayfasındadır. 40 grup, grupta 100 ödenek / 1.000 gider / 100 görüş; 1 MiB dosya ve 256 KiB normalize inceleme sınırı vardır. Büyük dosyaları tam yıllık grupları bozmadan ayırın. Formül ve dış bağlantı kabul edilmez.

Yıllık alım incelemesi içeren yedekleri 1.8.0 veya bu biçimi destekleyen sonraki sürümde açın. Önceki sürüm incelemeleri kendi sabitlenmiş hesaplama ve kaynaklarıyla korunur; yeniden inceleme eski kaydı değiştirmez.

Seçili Tebliğ hükümleri 01.01.2021–04.11.2026 aralığında, standart parasal limitler 01.02.2025'ten itibaren desteklenir. Daha eski giderler için limit tahmin edilmez. Resmî belgeler **Mevzuat kaynakları** bölümündedir; bu kontrol bütün bütçe mevzuatına uygunluk kararı değildir.

## Takip ve rapor

**Kayıtlı dosyalar** bölümünde arama yapabilir, durum süzebilir, not ekleyebilir ve değişiklik geçmişini görebilirsiniz. “Kapatıldı” yalnız takip durumudur; uygunluk kararı değildir. Aynı dosya başka pencerede değişmişse mevcut notların üzerine yazılmaz; önce güncel kayıt yüklenir.

**Yazdır / PDF kaydet** raporu açar. Rapordaki düğmeden tarayıcının yazdırma penceresine geçip PDF olarak kaydetmeyi seçin. Kaydedilmiş rapor o inceleme anındaki kayıtları ve kaynak durumunu gösterir. Güncel kaynaklarla tekrar çalışmak için **Güncel kaynaklarla yeniden incele** seçeneğini kullanın; bu işlem eski sonucu değiştirmez, yeni inceleme oluşturur.

## İnsan değerlendirmesi

Kaydedilmiş dosyayı açıp **İnsan değerlendirmesi için dosya hazırla** bölümünden iki ayrı içerik indirebilirsiniz:

- **Yalnız kayıtlar ve kaynaklar:** otomatik bulgu, hesaplanan olgu, gerekçe ve model seçimi eklenmez. İncelemeci dosyanın geneli için kendi işlem/mevzuat görüşünü yazabilir; alarm üretilmeyen veya kaçırılmış olabilecek durumlar da değerlendirilebilir.
- **Otomatik sonuç dahil:** özgün sonuç, mevzuat gerekçesi, model seçimi ve kısmi model kullanım bilgileri korunur. Satın alma, ihale bildirimi, sözleşme, banka mutabakatı ve yıllık alım incelemeleri desteklenir.

**Bu sonucu değerlendir** mevcut dosya için boş formu açar. Başka bir incelemecinin indirilmiş dosyayı açması için menüdeki **İnsan değerlendirmesi** kullanılır. Ad, görev, tarih, işlem işareti, mevzuat ilişkisi, gerekçe ve gerçek model seçimi ayrı alanlardır. İnsan görüşleri otomatik sonuçtan doldurulmaz. Kaynak havuzunda olmayan mevzuat veya belge dayanağı ayrıca yazılabilir; bu beyanlar doğrulanmış kaynaklara otomatik eklenmez. Banka mutabakatında model yalnız belge önceliği seçmişse bu görev açıkça belirtilir. Modelin kullanılmadığı veya kaynaklı gerekçeye dönülen bölüm, model seçimi olarak puanlanamaz.

Görüşleri **Görüş dosyasını indir** ile saklayın; eksik form taslak olarak indirilebilir. Sayfalar arasında aynı pencerede geçiş notları korur. Tarayıcıyı kapatmak indirilmemiş notları kaybettirir. Dosya açma, görüş yazma ve indirme modeli çağırmaz veya görüşleri sunucuya kaydetmez. Silinen kayıtla ilişkili bu penceredeki değerlendirme taslağı da temizlenir; indirilmiş dosyalar silinmez.

Özgün kayıttan açılan oturum, yüklenen paketin kaynak ve sonucunu o kayıtla karşılaştırır. Yalnız dosya özetini yeniden hesaplamak değiştirilmiş paketi kabul ettirmez. Ayrı dosya açma oturumu ise yalnız dosyanın kendi iç tutarlılığını denetler; kaynak veya incelemeci kimliğini doğrulamaz. Bağımsız değerlendirme için incelemecinin otomatik sonuçlara ve diğer kişinin görüşlerine erişimi ayrıca düzenlenmelidir.

Yerel değerlendirme dosyası sınırı 8 MiB JSON'dur; yinelenen alanlar, aşırı iç içe yapı, geçersiz tarih ve bilinmeyen atıflar reddedilir. Hatalı dosya açık taslağın üzerine yazmaz. Araştırma ekranındaki eski uzman paketi biçiminin 2 MiB sınırı korunur. Kaynak uygulama sürümü pakette gösterilir.

Formun dolması uzman doğrulaması, kesin hukuki karar veya gerçek başarı oranı oluşturmaz. Bu akış bağımsız insan görüşü toplamaya hazırlıktır; henüz gerçek kurum verisi veya uzman görüşü toplanmadı.

## Saklama ve yedek

**Dışa aktar → Yalnız kayıtlar** seçeneği, PDF/Word/Excel/CSV/Markdown/JSON dosyasına yalnız kaynak girdisini koyar. Otomatik bulgular, hesaplanan sonuçlar, model metinleri ve takip notları bu dosyaya eklenmez. Tam rapor için bu seçeneği kapatın. CSV'de formül gibi başlayan metinler, Excel'in bunları çalıştırmasını önleyecek biçimde yazılır; özgün girdi JSON dosyasında aynen korunur.

Not kaydı sürerken yazmaya devam edebilirsiniz; en yeni metin önceki kaydın yanıtıyla silinmez. Eski yazım sürümündeki gerçek model yanıtları geçmiş kanıt olarak korunur ve ekranda belirtilir. Güncel denetimlerle yeni taslak için model açıklamasını yeniden yazın.

**Tam veri analizi** ekranında özgün BPI kaynağı bütünüyle taranır. Bir inceleme adayı seçip **Model açıklaması yaz** düğmesine basın. Gerçek yerel model olay dayanaklarıyla inceleme gerekçesi, hukuk kapsamı ve eksik belgeleri yazar. Kurum/uygulanacak hukuk bilinmediğinde madde atanmaz. Bu tarama deterministik süreç kontrolleridir; öğrenilmiş modelin sonuçları ayrıca **Veri kütüphanesi** ekranındadır.

Tam BPI taraması ve gerçek model yanıtları aynı kayıt klasöründe saklanıp kaynak/sürüm doğrulamasıyla yeniden açılır. Tarama raporu ile **Model yanıtlarını indir** dosyası ayrı kanıtlardır; analiz kimliği birbirlerine bağlar. Genel inceleme yedeği bu araştırma önbelleğini içermez. Kalıcı kayıt uyarısı görülürse kapatmadan iki kanıtı da indirin.

Kayıtlar varsayılan olarak Windows kullanıcı klasörünüzdeki `%USERPROFILE%\SatinalmaInceleme` klasöründe tutulur. Gerçek klasör **Yardım ve yedek** bölümünde gösterilir. Uygulama ZIP klasörünü değiştirmek kayıtları silmez.

**Yedek indir** kayıtlı dosyaları, notları ve geçmişi içerir. Yedeği düzenli olarak güvenli bir yerde saklayın. Dosya şifrelenmez; bilgisayarı ve yedekleri Windows erişim izinleriyle koruyun. Sadece güvendiğiniz yedekleri yükleyin. Bütünlük denetimi, yedeğin kimin tarafından üretildiğini doğrulayan bir imza değildir.

**Yedek dosyası seç** önce bir önizleme sunar. Ekleme düğmesine basmadan kayıtlar değişmez. Geri yükleme yalnız yeni dosyaları ekler; mevcut incelemelerin ve notların üzerine yazmaz. Silinen bir dosya eski yedekten geri gelebilir. İndirilmiş yedekler, uygulamadaki silme işleminden etkilenmez.

## Model ve mevzuat

Standart inceleme internet veya yerel model gerektirmez. Açıklama hesaplanan kanıtlardan hazırlanır. İsteğe bağlı yerel model; işlem tarihine ve kapsama göre izinli mevzuat dayanaklarını, istenecek belge sorularını ve alternatif açıklamaları önceliklendirir. Yeni hüküm, tutar veya kesin hukuki karar ekleyemez. Gerekçe metni hesaplanan olgular ve kayıtlı koşullardan oluşturulur; bu, modelin bağımsız hukuki doğruluğunun kanıtı değildir. Bu seçenek için Ollama 0.40.14 üzerinde `gemma4:12b-it-q4_K_M` modeli ayrıca kurulu olmalıdır; bu paket modeli içermez. Model kullanılamazsa veya seçimi denetimi geçmezse kanıta bağlı gerekçe devam eder. İlk model yüklemesi daha uzun sürebilir. Resmî mevzuat bağlantılarını açmak internet kullanır.

**Mevzuat** sekmesinde “Hükmün koşulu”, “Bu bulguyla neden ilgili?”, “Koşullu uygulama ve sınır” ile eksik unsurlar birlikte gösterilir. “Koşullu aykırılık şüphesi” kesin ihlal değildir. “Yalnız bağlam sağlayan hüküm” bir ihlal dayanağı değildir. Tarih/kapsam veya belgeler tamamlanmamışsa “Hukuki dayanak tamamlanmadı” gösterilir. Belirli bir hüküm bulunamayan fiyat/miktar farkına zorla kanun maddesi atanmaz. Aynı bilgiler kayıt kimlikleriyle birlikte rapora da taşınır.

Önceki sürümde kaydedilmiş dosyalar açılabilir. Yeni mevzuat gerekçesini oluşturmak için **Güncel kaynaklarla yeniden incele** seçeneğini kullanın; eski inceleme ve notları değiştirilmez.

**Yardım ve yedek → Bu sürüm neyi inceler?** bölümünde desteklenen satın alma kontrolleri ve otomatik denetim kapsamına alınmayan aşamalar açıklanır. İlan/teklif değerlendirmesi, teknik şartname ve bütün sözleşme yaptırımları bu sürümde otomatik denetlenmez.

Program hukuki görüş veya kesin aykırılık kararı vermez. Kayıtların tamlığı, kurum kapsamı, işlem tarihi ve kaynakların yürürlük durumu önemlidir. Kaynak ekranında tarih/kapsam sorunları ayrıca gösterilir. 5018 m.33 birinci fıkra 01.01.2006–03.11.2026; m.71 birinci fıkra ve ikinci fıkra (a),(b) 04.05.2007–03.11.2026 aralığı için doğrulandı; diğer fıkralar ve bütün 5018 kapsamı bu doğrulamaya dahil değildir. Diğer hükümlerin doğrulama son tarihleri ayrı tutulur.

Bu sürüm tek bilgisayar içindir; ağ üzerinden ortak kullanım, hesapla giriş ve kurumlar arası yetkilendirme içermez. Notlarda kullanılan ad kullanıcı beyanıdır. Uzman değerlendirmesi ve gerçek kurum verisiyle başarı ölçümü yapılmadı; bunların yapılmış olduğu ileri sürülmez.

## Sorun olursa

- Açılış tamamlanmıyorsa ZIP'in tamamını çıkardığınızı kontrol edin. Hata kayıtları kayıt klasöründeki `logs` altındadır; bu kayıtlar yüklenen dosya içeriğini yazmaz.
- Bağlantı başka kurulum tarafından kullanılıyorsa açık kurulumun Durdur dosyasını çalıştırın. Başlatıcı ilgisiz programları kapatmaz.
- Aktarım hatasında bildirilen sayfa, satır ve alanı düzeltin. Büyük dosyayı ilişkili kayıtları aynı grupta tutarak bölün.
- Depolama hatasında diskte boş alanı ve kayıt klasörüne yazma iznini kontrol edin. Veritabanı dosyasını uygulama açıkken elle düzenlemeyin.

## Çok bulgulu dosyada yerel model

Dosyanın tamamı 12 bulgu sınırı yüzünden model olmadan hazırlanmaz. Uygun bulgular, bir istekte en fazla 12 bulgu ve belirli metin boyutuyla işlenir. Bir grubun seçimi doğrulanamazsa yalnız o grubun gerekçesi hesaplanan olgu ve kaynaklarla hazırlanır. Modelin kaç uygun bulguda seçim yaptığı sonuç ekranında ve raporda gösterilir; geri kalan bulguların nedeni sonuç ekranında açılabilir. Bu sayılar hukuki doğruluk oranı değildir.

Yerel model için bir incelemede 64 POST denemesi ve 180 saniyelik çalışma bütçesi vardır. Yeni grup başlamadan kalan süre denetlenir; her HTTP isteğinin süre sınırı kalan bütçeyle kısıtlanır. İstek sınırı, süre, modelin kullanılamaması veya model sürümü değişmesi durumunda henüz işlenmemiş bulgular kaynaklı gerekçeyle tamamlanır. Bütün hesaplanan olgular, eksik unsurlar ve karşı açıklamalar korunur. Banka/ERP ekranında model yalnız belge önceliği seçmeye devam eder.

Eski yedekler 1.7.0'da açılır. Yeni grup bilgisi içeren yedekleri 1.7.0 veya bu biçimi destekleyen sonraki sürümle açın. Geri yükleme önizlemesi mevcut dosyaların üzerine yazmaz.
