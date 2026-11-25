# 1.20.5 - yerel kullanıcı hazırlığı

14 Kasım 2026. Bu sürüm tek bilgisayarda kontrollü kullanıcı denemesi içindir.
İnternet üzerinden veya birden çok kullanıcıyla üretim dağıtımı kabulü değildir.
Çalışma başındaki `procurement_desktop/invoice_workflow.py` ve
`tests/test_invoice_workflow.py` değişiklikleri korunmuştur.

## Yapılan düzeltmeler

| Alan | Önceki sorun | Son davranış |
|---|---|---|
| Tarayıcı kaynağı | Hatalı Origin ayrıştırması sunucu hatasına dönüşebiliyor; aynı sunucunun farklı protokolü eşleşebiliyordu | Protokol, sunucu ve etkin port birlikte doğrulanır; bozuk/null/boş kaynak reddedilir |
| İstek kaynağı | Tarayıcının çapraz site isteği Origin olmadan denetimi geçebiliyordu | Yazma isteklerinde Fetch Metadata ve Origin birlikte kontrol edilir; normal yerel araçlar kullanılabilir |
| Ekran güvenliği | Ana uygulama başka sayfaya gömülebiliyordu; ana ekranda betik politikası yoktu | X-Frame-Options, frame-ancestors ve kendi kaynaklarıyla sınırlı CSP eklendi; raporların daha sıkı nonce politikası korunur |
| İstek sınırı | Parçalı veya yanlış boyut bildiren istek, uç noktaya ulaşabiliyordu | Gerçek gövde boyutu yönlendirmeden önce denetlenir; büyük yükler geçici dosyaya taşınır; sınır aşımında 413, eksik gövdede 400 döner |
| Dosya aktarımı | Bozuk, aşırı iç içe JSON sunucu hatasına dönüşebiliyor; Excel ayrıştırması diğer istekleri bekletebiliyordu | Aktarım doğrulaması ayrı iş parçacığında yapılır; aşırı iç içe veri 422 ile reddedilir |
| Yedek doğrulaması | Aşırı iç içe yedek ve saklı kayıt okunamıyordu | Bozuk yedek reddedilir, bozuk saklı kayıt anlaşılır bütünlük hatası verir; sağlam kayıt korunur |
| Kayıt geçmişi | Geçmişteki bozuk JSON sunucu hatasına dönüşüyor; eksik veya yanlış yapılı geçmiş fark edilmeyebiliyordu | JSON, geçmiş sırası/sayısı ve olay alanları denetlenir; bozuk kayıt anlaşılır bütünlük hatası verir, diğer kayıtlar açılır |
| Yedek önizlemesi | Oturum kimliği çakışmaları veya değişmiş başlık/aktör yanlış sayılabiliyordu | Önizleme geri yüklemeyle aynı iki benzersiz anahtarı kullanır; tüm depoda arar ve değişen üstveriyi çakışma sayar |
| Aynı dosya kimliğinde farklı oturum | Aynı kimlikteki farklı oturum eş kayıt sayılabiliyordu | 1.20.5 önizlemesi bunu çakışma sayar; mevcut kayıt geri yüklemede korunur |
| Dosya seçme yarışı | Eski önizleme geç döndüğünde yeni seçimi değiştirebiliyordu | Yalnız son dosyanın yanıtı uygulanır; yeni veya bozuk seçim eski geri yükleme onayını temizler; seçilen dosya adı görünür |
| Kalıcılık | Varsayılan `create_app()` açılışında bazı modüllere veri klasörü aktarılmıyordu | Satın alma, fatura dosyaları ve veri kütüphanesi aynı çözülmüş veri klasörüne bağlanır |
| Aynı depoda iki sunucu | Farklı portla açılan ikinci süreç iş durumlarını değiştirebiliyordu | Başlatıcı veri klasöründe işletim sistemi kilidi tutar; farklı portta ikinci sunucu da reddedilir; çıkışta kilit bırakılır |
| İndirme ve hata bildirimi | Bozuk yüzde kodlu dosya adı indirmeyi bozabiliyor; standart alan hataları görünmeyebiliyordu | Dosya içeriği korunarak güvenli ad kullanılır; doğrulama alanları gösterilir |
| Dağıtım | Paket hazırlama önbellek doluyken de ağ erişimi istiyordu | `--offline` yalnız doğrulanmış Python arşivi ve yerel bağımlılık paketlerini kullanır; CI arayüz testlerini de çalıştırır |

Bu değişiklikler hesaplanan anomali veya hukuk doğruluğu oranlarını artırılmış
saymaz. Hukuki kaynakların doğrulanmış tarih aralığı genişletilmemiştir.

## Doğrulama

| Kontrol | Sonuç |
|---|---|
| İlk 1.20.4 güvenlik / depolama / fatura odağı | 72 Python testi geçti |
| Son 1.20.5 kodunun seçili kullanıcı regresyonu | 14 modülde 216 Python testi geçti; önceki 72/211 testlik koşular bu kapsamla örtüşür, toplanmaz |
| Arayüz birim testleri | 75/75 geçti |
| ESLint ve üretim derlemesi | 1.20.4 koşusunda geçti; 1.20.5'te arayüz kaynakları ve derlenmiş varlıklar aynı |
| 1.20.5 tarayıcı iş akışı | Excel → inceleme → kaydet → notları yeniden aç → yedek indir/sil/geri yükle; bozuk dosya, eski yanıt ve modül geçişi kontrolleri geçti |
| 1.20.5 ekran düzeni | 12 ekran, 4 genişlik ve mobil klavye menüsü geçti; sayfa hatası ve dış istek yok |
| Yedek dosyası yarışı | 1.20.4 koşusunda eski yanıtın yanlış dosyayı geri yükleyememesi ve bozuk seçimin eski onayı temizlemesi geçti; ilgili arayüz kaynakları aynı |
| Dışa aktarma | 1.20.4 koşusunda yeni CSP altında PDF, Word ve Excel indirme dahil 19 tarayıcı duman kontrolü geçti; bu kabul belge sayfa düzeni denetimi değildir |
| Dağıtımın kendi ortamı | 1.20.5 / Python 3.14.10 ile şablon, inceleme, kayıt/not/rapor, yedek birleştirme, bozuk dosya ve gerçek paketli fatura ağırlıklarıyla dosya saklama/yeniden açma dahil on kabul kontrolü geçti |
| Paket bütünlüğü | Son 1.20.5 ZIP içindeki bütün dosyalar manifest özetleriyle eşleşti; kullanıcı veritabanı yok; paketlenen uygulama kodu, kılavuz ve arayüz dosyaları güncel kaynakla eşleşti |
| Gerçek LLM | Bu çalışmada yeni gerçek LLM çağrısı yapılmadı |
| Önceki sürümle uyum | 1.20.4 kaynak kurulumunda tarayıcıdan indirilen yedek, 1.20.5 paketinin kendi Python ortamında açıldı ve bir kayıt/geçmiş eksiksiz geri yüklendi |

216 testlik koşuda altı pandas kullanım ömrü uyarısı ve sayısal taşmada çekimserlik
testinin kasıtlı uç girdisinden bir taşma uyarısı oluştu; başarısız test yoktur.
İlk 1.20.4 paketinin 139 uygulama dosyasında dar sabit kimlik bilgisi taramasında aday
bulunmadı; bu, kapsamlı gizli bilgi taraması veya bağımlılık güvenlik taraması değildir.

Windows çalışma ortamında standart asyncio uyandırma soketi oluşturulamıyor.
Python testleri yalnız test sürecinde `threading.Event` kullanan bir seçiciyle
çalıştırıldı. İzole tarihsel okuyucu testlerine aynı uyandırma yöntemi uygulanır;
arşiv uygulaması içe alınmadan önce özgün `sys.path` geri konur. Ürün kodu ve
tarihsel hesaplayıcı arşivleri değiştirilmez. Test yöntemi gerçek TCP bağlantısı
açamaz; başarılı sonuçlar TCP sunucusu kabulü olarak yorumlanamaz.

Chromium tarayıcı kabulü, aynı uygulamanın gerçek ASGI yanıtlarını standart
girdi/çıktıyla taşıyan test köprüsü üzerinden yapıldı. İlk Edge başlatma denemesi
ortam hatası verdi. Tarayıcıda dosya yolundan yükleme köprüde dosya baytlarını
korumadığından kabulde aynı dosyanın baytları kullanıldı. Uygulama içindeki
doğrulama, kayıt ve yedek işlemleri değiştirilmedi.

Tüm araştırma arşivini içeren genel test koşusu tamamlanmış sayılmaz. Çalışma
ortamındaki soket ve izole alt süreç engelleri nedeniyle kesilen koşuların kısmi
çıktıları başarı toplamına eklenmez. Sonuçlar yalnız tamamlanan koşulara aittir.

1.20.5 ek düzeltmelerinden önce beş karşı örnek başarısız oldu: bozuk JSON,
nesne olmayan geçmiş, aşırı iç içe geçmiş, silinmiş olaylar ve aynı kimlikte
farklı oturum. Son 216 testlik koşu bu örneklerin tamamını kapsar.
Bozuk geçmiş değiştirilmeden hata bildirilir; bu denetim yapısal bütünlük
kontrolüdür, geçmişin kriptografik olarak imzalandığı anlamına gelmez.

Devam kontrolünde yerel TCP sunucusu dinlemeye başlayabildi; aynı süreçten
bağlanma `EACCES` ile engellendi. `npm audit --omit=dev` ise paket sunucusu
adresini çözemedi (`ENOTFOUND`). Bu denemeler TCP veya bağımlılık güvenliği
kabulü değildir; bu iki kontrol açık kalır.

## Kullanım ve veri koruma

Windows paketini bütünüyle bir klasöre çıkarın ve `Baslat.cmd` dosyasını çalıştırın.
Sürüm değiştirmeden önce `Durdur.cmd` ile açık uygulamayı kapatın.

**Yedek indir**, Kayıtlı dosyalar ekranındaki satın alma dosyalarını, notlarını ve
geçmişini kapsar. Fatura inceleme dosyaları ve veri kütüphanesi analizleri bu
gzip dosyasına dahil değildir. Tüm çalışmaların taşınması için uygulama kapalıyken
Yardım ekranında gösterilen veri klasörünün tamamını kopyalayın. Bu ayrım yardım
ekranı, ana sayfa ve kullanım kılavuzunda açıklanır.

## Açık kabul işleri

- Yönetilen çalışma ortamı dışında gerçek `Baslat.cmd` → TCP → tarayıcı → `Durdur.cmd` kabulü.
- Paket sunucusuna erişilemediği için tamamlanamayan güncel bağımlılık güvenlik taraması.
- Yeni gerçek Ollama çağrısı ve bağımsız uzman/kurum verisiyle hukuk ve model başarımı değerlendirmesi.

Bu maddeler kapanmadan “bütün açıklar kapandı” veya “genel üretime hazır” denmez.
Mevcut paket kontrollü yerel pilot olarak değerlendirilmelidir.

Teknik koşu makbuzları kaynak çalışma alanında `output/readiness-20261114/`
altındadır. Geçmiş sürümlerin kabul kayıtları kendi tarih ve kapsamlarıyla korunur.
