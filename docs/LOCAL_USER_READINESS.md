# Yerel son kullanıcı sürümü — 2 Kasım 2026

**Sonraki geliştirme: 1.1.0.** LLM'nin dayanak/belge seçimi, koşullu mevzuat gerekçesi ve ayrıntılı başlık denetimi eklendi. Güncel kaynak: [tez başlığı karşılama denetimi](PROCUREMENT_TOPIC_COVERAGE_AUDIT.md). Aşağıdaki uygulama ve test notları ilk yerel sürümün kaydıdır; modelin yalnız sunum seçtiğine ilişkin ifadeler o aşamaya aittir.

Hedef: tek Windows bilgisayarında satın alma ön incelemesi. Kullanıcı tercihi doğrultusunda araştırma ekranlarından ayrı, kayıt yükleme → inceleme → kaydetme → takip → rapor akışı tamamlandı. Bu sürüm gerçek kullanıcıyla denenebilen yerel bir pilottur. Kurumsal yaygın kullanım veya hukuki doğruluk onayı olarak sunulmaz.

## Tamamlanan kullanım akışı

| İhtiyaç | Uygulanan davranış |
|---|---|
| Kolay açılış | Kendi Python ortamını içeren Windows x64 paketi; Baslat.cmd / Durdur.cmd; başka kurulum veya ilgisiz süreç durdurulmaz. |
| Temiz başlangıç | Gerçek dosya beklenir; örnek seçimi ayrıdır. Eğitim verileri ve model ağırlıkları yerel pakete alınmaz. |
| Aktarım | Mevcut doğrulanmış Excel/JSON aktarımı, boş/dolu şablon, satır/alan hataları ve boyut sınırları. |
| İnceleme | Hesaplanan olgular, kayıt ilişkileri, kaynak/kapsam/tarih durumu ve kanıttan hazırlanan açıklama. |
| Açık kayıt kararı | Kullanıcı kaydetmeden veritabanına inceleme yazılmaz. Kaydedilmeyen çalışma geçici bellektedir; menü geçişlerinde korunur. Yenileme/kapanış için tarayıcı uyarısı vardır. |
| Kalıcı dosya | SQLite, değişmeyen inceleme görüntüsü ve içerik özeti; yeniden açılabilen dosya. |
| Takip | Açık / İnceleniyor / Belge bekleniyor / Kapatıldı; ad, not, değişiklik geçmişi, sürüm denetimi. Aynı dosyanın eski sekmesinden üzerine yazma engellenir. |
| Rapor | Kaydedilmiş incelemeden yazdırılabilir rapor, tarayıcıyla PDF kaydetme. Kullanıcı metinleri HTML olarak çalışmaz. Yedekten gelen rapor ayrıca işaretlenir. |
| Yedek | Tutarlı okuma anından sıkıştırılmış yedek; önce önizleme, sonra yalnız yeni dosyaları ekleme. Mevcut dosyalar korunur. Bozuk, aşırı büyük ve eksik yapıdaki yedekler reddedilir. |
| Bilgisayar sınırı | 127.0.0.1, izinli sunucu adları, farklı kaynaktan yazma isteğinin engellenmesi, tek hizmet süreci. |
| Model isteğe bağlı | Model olmadan tam inceleme; Ollama yalnız izinli sunum seçimi için kullanılır. Ortamın dış bağlantı aracısı ayarları yerel model istemcisine uygulanmaz. |
| Hata durumları | Geçersiz alan, süresi dolmuş geçici oturum, kayıt çakışması, bozuk kayıt, depolama ve kaynak hataları kullanıcıya açıklanır. |

## Doğrulama kayıtları

- Geniş kontrol: `output/local-validation/regression-tests.log` — 108 test geçti. Birlikte ilk çalıştırmada web derlemesinin dosyayı yenilediği sırada oluşan başlangıç kimliği okuma yarışı düzeltildi; sonraki geniş çalıştırma geçti.
- Son ilgili kontroller: `output/local-validation/final-backend-tests.log` — 20 test geçti; yerel kayıt, yedek, bozuk veri, süreç durdurma, dış sağlayıcı/proxy engeli, farklı açılış ortamlarında aynı kayıt klasörü ve araştırma ekranı ayrımı dahil.
- Gerçek paket + Edge: `web/e2e/smoke-local-application.cjs` — boş açılış, gerçek Excel şablonu yükleme, model çağrısız inceleme, açık kaydetme, menüde taslak koruma, yeniden açılan not, rapor/yazdırma görünümü, yedek önizleme, silinen dosyayı geri getirme, bozuk yedek hatası, 390 px ekran ve koyu tema. Sonuç: `output/playwright/local-application/result.json`.
- Bulgulu dosya: `web/e2e/smoke-local-findings.cjs` geçti — beş bulgu ve kanıta bağlı açıklama, kayıtlı dosyada mevzuat sekmesi, olgu tablolarını içeren rapor, eski dosyayı değiştirmeyen yeni inceleme oturumu.
- Önceki gerçek API akışları: `smoke-procurement-workspace.cjs`, `smoke-procurement-project.cjs`, `smoke-procurement-expert-review.cjs` geçti. Son testteki insan girişleri açıkça yapay arayüz testidir; uzman etiketi değildir.
- Web derlemesi geçti. Lint hata vermedi; button, badge ve tabs bileşenlerindeki mevcut üç geliştirme uyarısı sürüyor.
- Paket kendi Python ortamıyla açıldı. 17 kaynak dosyasının okunması ve model olmadan açıklama üretimi kontrol edildi. Paket içindeki dondurulmuş mevzuat motoru ve kanıta bağlı açıklama dosyaları çalışma alanıyla birebir eşleşti.
- Son ZIP'in 4.687 üyesi özetleriyle doğrulandı; kullanıcı veritabanı eklenmediği kontrol edildi. ZIP farklı ve boşluk içeren bir klasöre açıldı, kendi ortamıyla çalıştırıldı; önceki test kaydının durum ve notları yeniden açıldıktan sonra korundu. Test hizmetleri kapatıldı. Kayıtlar: `output/local-validation/archive-verification.json`, `fresh-copy-check.json`.

Tarayıcı testi dış HTTP kaynaklarını engelledi ve hiçbir dış kaynak isteği gözlenmedi. Bu, varsayılan model çağrısız kullanıcı akışının kontrolüdür; bütün Windows ortamları için ağ güvenliği sertifikası değildir.

## Dağıtım ve saklama

Son paket: `output/releases/2026-11-02/satinalma-inceleme-windows-x64-1.0.1.zip`. Uygulama adresi `http://127.0.0.1:8780`. Araştırma uygulaması ayrı olarak 8775 portunda kalır.

Kayıtlar paket klasörü dışında `%USERPROFILE%/SatinalmaInceleme` altında saklanır. Bazı masaüstü uygulamalarının hem LOCALAPPDATA ortamını hem AppData klasörünü yönlendirmesi nedeniyle Windows kullanıcı klasörü seçildi; gerçek kayıt yolu açılışta ayrıca kontrol edildi. Testler yalnız `output/local-validation` içindeki ayrı klasörleri kullandı. ZIP'e kullanıcı veritabanı, yüklenen dosya, test kaydı, eğitim verisi veya model ağırlığı eklenmez. `manifest.json` dosya özetlerini, `provenance.json` çalışma ortamı kaynağını ve bağımlılık özetlerini içerir. Bu özetler dijital yayıncı imzası değildir.

Python 3.14.10 Windows x64 gömülü paketinin SHA-256 değeri, [resmî sürüm sayfasındaki](https://www.python.org/downloads/release/python-31410/) değerle karşılaştırıldı. Gömülü dağıtım seçimi [Python Windows belgesindeki](https://docs.python.org/3.14/using/windows.html#the-embeddable-package) uygulamayla birlikte dağıtım yaklaşımına dayanır. Python ve Python paketlerinin lisansları çalışma ortamında, web bileşenlerinin lisansları `licenses/web` altında tutulur.

## Tez iddialarının sınırı

Bu çalışma akışının çalışması, gerçek kurumda anomali yakalama başarısını veya hukuki doğruluğu kanıtlamaz. Uzman/kurum erişimi olmadığı için böyle bir sonuç üretilmedi. Kaydedilmiş notlar uzman görüşü sayılmaz. Durumu kapatmak, mevzuata uygunluk anlamına gelmez.

Yerel sürüm dosya üzerinde deterministik satın alma kontrollerini ve kanıta bağlı açıklamayı sunar. Öğrenilmiş modeller ve karşılaştırmalı deneyler araştırma uygulamasındadır; değerlendirme başarısı yerel dosyalara aktarılmış gibi gösterilmez. Önceki deney, ayrım, olumsuz sonuç ve yayın görüntüleri korunur. Kaynak okuma/hash doğrulaması yürürlük doğrulaması değildir; 5018 m.33 güncel değişiklik zincirindeki açık kapatılmadığından güncel dayanak onayı verilmez.

## Bundan sonraki öncelikler

1. **İşlem tarihine bağlı mevzuat sürümleri:** Resmî değişiklik zincirini belgeleyip kaynak paketini ayrı sürümle yayımlamak; önceki incelemeleri geçmiş sürümleriyle saklamak. 5018 boşluğu, doğrulanmadan terfi ettirilmeyecek.
2. **Aktarım kolaylığı:** Kurumdan örnek şema elde edilirse sütun eşleme ve kayıt bağlantısı önerileri eklemek. Mevcut şablonlu aktarım kullanılabilir; canlı ERP entegrasyonu henüz yok.
3. **Kullanılabilirlik gözlemi:** Uzman erişimi gerektirmeyen görevlerle ilk kullanıcının dosya hazırlama, hata düzeltme, kanıt bulma ve yedekten dönme adımlarını gözlemek; sonuçları ancak gerçek gözlem yapıldıktan sonra raporlamak.
4. **Araştırma ölçümü:** Mevcut dondurulmuş veri ve deneyleri koruyarak yeni tarih/kapsam, belge eksikliği ve karşı örnek senaryolarını ayrı sürümde sınamak. Yapısal çıktı başarısını semantik/hukuki doğruluk adıyla sunmamak.
5. **Kurumsal genişleme ancak yeni kapsamda:** Çok kullanıcılı erişim, kimlik doğrulama, merkezi yetki, şifreleme anahtar yönetimi ve merkezi kayıt ihtiyaçları tek bilgisayar sürümünden ayrı tasarlanmalı. Bu özelliklerin var olduğu iddia edilmeyecek.

İlk kullanım için [KULLANIM.md](../KULLANIM.md) izlenir. Uzman veya kurum verisi beklemek, mevcut yerel akışın kullanımına teknik engel değildir; yapılabilecek bilimsel ve hukuki çıkarımları sınırlar.
