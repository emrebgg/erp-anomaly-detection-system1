# Güncel satın alma sonucunun insan tarafından değerlendirilmesi · 1.9.0

4 Kasım 2026. Kullanıcı gerçek kurum verisine ve uzmana henüz erişemediğini tekrar bildirdi. Bu sürüm bağımsız değerlendirme yapıldığını ileri sürmez; mevcut teknik bir eksikliği giderir: eski araştırma paketi güncel `legal_reasoning` ve dört alan incelemesini dışa aktarmıyor, yerel kullanıcı ekranı ise bu paketi sunmuyordu. Böylece gerçek modelin mevzuat/belge seçimi değerlendirme dışında kalabiliyordu.

Yeni yerel akış, özgün sonuçları ve model katkısını eksiksiz aktarır; insan alanlarını boş başlatır. Anomali tespiti, kaynak havuzu ve hesaplama motoru değişmedi. [İnsan değerlendirmesi ekranı](http://127.0.0.1:8780/degerlendirme), [kullanım](../KULLANIM.md).

## Kullanım ve değerlendirme ayrımı

Kaydedilmiş dosyada **İnsan değerlendirmesi için dosya hazırla** açılır. Yalnız kayıtlar/kaynaklar veya otomatik sonuç dahil dosya indirilebilir. **Bu sonucu değerlendir** aynı kayıtla eşleşen boş formu açar. Ayrı incelemeci, yeni bir pencerede menüdeki İnsan değerlendirmesi ekranından dosya açabilir.

| İçerik | Taşınan bilgi | Gösterilmeyen / doğrulanmayan |
|---|---|---|
| Yalnız kayıtlar | Özgün normalize girdiler, kurum/kapsam, bütün alanların kayıtları, seçili mevzuat kaynakları, özgün inceleme kimliği | Otomatik bulgu, hesaplanan olgu, açıklama, model seçimi ve gruplama çıktıları yok. Vaka seçiminin bağımsız olduğu veya kaynağın gerçekliği kanıtlanmaz. |
| Otomatik sonuç dahil | Özgün sonucun tamamı; ana mevzuat gerekçesi, ihale/sözleşme/banka/yıllık inceleme, model ve geri dönüş kapsamı | Kesin hukuki aykırılık veya bağımsız uzman onayı oluşturulmaz. |
| İnsan görüşü | İşlem işareti, mevzuat ilişkisi, otomatik gerekçe ve gerçek model seçimi ayrı alanlar; kayıt/kaynak atıfları, harici dayanak, eksik belge ve gerekçe | Otomatik sonuçtan cevap kopyalanmaz; başarı oranı veya doğrulanmış etiket üretilmez. |

Banka mutabakatındaki model görevi **yalnız belge isteme önceliği** olarak kalır. Her bulgu kendi gerçek model kökenine göre değerlendirilir. Şablon, çağrısız veya geri dönüş yapılan bölümlere model seçimi için doğru/yanlış puanı girilemez. Önceki sunum seçimi de mevzuat seçimiyle aynı görev gibi gösterilmez.

Alarm üretilmeyen dosyalarda genel vaka görüşü vardır; kaçırılmış olabilecek işaretler yazılabilir. İncelemeci kaynak havuzunda olmayan belge veya mevzuat dayanağını ayrıca belirtebilir. Bu metinler doğrulanmış kaynak havuzuna eklenmez ve otomatik açılmaz. Mevcut kaynak havuzu bütün mevzuat değildir.

Görüşler indirilebilir ve yeniden açılabilir. Sayfa/bölüm geçişi aynı penceredeki taslağı korur; tarayıcı kapatılmadan indirmek gerekir. Eşleşen kayıt silinince o pencerenin değerlendirme taslağı temizlenir. Form alanlarının doluluk sayısı hukuk doğruluğu veya uzman onayı değildir. Görüşler sunucuya kaydedilmez; model çağrısı yapılmaz. Önceki araştırma uzman paketi V1 değiştirilmedi; yeni yerel biçim ondan ayrıdır.

## Bütünlük ve özgün kayıt eşleştirmesi

`procurement_local_review_packet_v1`, SHA-256 / ECMAScript JSON.stringify UTF-8 kullanır. Girdi, kaynaklar ve isteğe bağlı tam sonuç korunan bölümdedir; insan görüşü ayrı düzenlenir. Tam sonuç için ayrıca içerik özeti ve bulgu düzeyinde görev/köken listesi vardır. Alan/table sıra kimlikleri farklı modüllerin aynı ERP numarasını çakıştırmaz.

Özgün kayıttan açılan oturum dosyanın korunan bölümünü o kayıttan yeniden hazırlanan içerikle karşılaştırır. Kaynağı veya model seçimini değiştirip özetini yeniden hesaplamak yeterli değildir. Ayrı dosya açma oturumunda özgün kayıt bulunmayabilir; burada yalnız dosya içi tutarlılık denetlenir. Bu denetim kaynağın, incelemecinin veya verilen görüşün gerçekliğini doğrulamaz.

2 MiB gerçek UTF-8 boyut sınırı, yinelenen/Unicode kaçışlı aynı alan adları, 48 seviye/100.000 değer sınırı, sonlu sayılar, geçerli ve gelecekte olmayan değerlendirme tarihi, bilinen kayıt/kaynak/bölüm kimlikleri ve kapalı değerlendirme seçenekleri denetlenir. Dışa aktarma da okuyucunun aynı sınırlarına uyar. Hatalı dosya açık taslağı değiştirmez. Serbest insan metinleri HTML veya talimat olarak çalıştırılmaz.

`expert_validated`, `reviewer_identity_verified`, `selection_is_independent`, `source_authenticated` daima false; `legal_accuracy`, `real_precision`, `real_recall` boş kalır. Dosya bütünlüğü imza değildir. Gerçek bağımsız inceleme için vaka seçimi, yetkin kişiler, otomatik sonuçlardan ve birbirlerinin görüşlerinden ayrılmış inceleme koşulları ayrıca sağlanmalıdır.

## Doğrulama kanıtları

| Denetim | Sonuç |
|---|---|
| Yeni paket sözleşmesi | **106 kontrol**, önceki izole depolardaki **16 özgün test kaydı**, beş inceleme türü. Yeni yapay model metaverisi oluşturulmadı; kayıtlı gerçek kısmi model sonuçları kullanıldı. |
| Önceki araştırma uzman paketi | **61 kontrol** geçti; eski dosya biçimi ve değerlendirmesi değişmedi. |
| Python kayıt/yedek/sürüm/rapor | **61 ilgili test** geçti, 160,29 saniye. Önceki 835 testlik kayıt kendi kapsamıyla korunur; bu sürümde 835 tekrar çalıştırıldı denmez. |
| Hesaplama sürekliliği | Paketlenen 79 Python dosyası karşılaştırıldı. Tek Python değişikliği kullanıcı sürüm numarasıdır; motor, alan hesaplamaları, kaynak ve model politikası aynı baytlardadır. |
| Gerçek Edge, son paket | Kör içerik dosyası, tam sonuç, boş alanlar, not/harici atıf, bölüm/sayfa geçişi, indirme/geri yükleme, yeniden özetlenmiş sahte dosyayı reddetme, kısmi model ve banka görevi ayrımı geçti. Sayfa hatası yok; değerlendirme işlemlerinden API değişiklik isteği/model çağrısı yok. |
| Gerçek yeni model sonucu | 1.9.0 izole depoda bir POST, **21,838 saniye**, aynı sentetik yıllık durumun **2/2 tarih kesiti**. Yeni kayıt son pakette değerlendirme dosyasına aktarıldı; tam sonuç ve model seçimi birebir korundu. Rapor kapsamı korudu. |
| Mobil ve kaynak görünümü | 390 px açık/koyu görünümde yatay taşma yok. Kayıtlar ve otomatik sonuç kullanıcıya okunur mevcut bileşenlerle gösterilir; ana akış ham JSON düzenleme gerektirmez. |
| Mevcut yıllık inceleme | Son pakette Excel/JSON, yedi karşı örnek, kaynak, kaydetme/rapor/yeniden inceleme ve mobil akış yeniden geçti. |
| Derleme / lint | Derleme geçti. Yeni uyarı yok; üç ortak UI dosyasındaki önceki Fast Refresh uyarıları sürer. Değerlendirme sayfası ve paket oluşturma gerektiğinde yüklenir. |
| Son ZIP | **4.791 dosya**, tamamı manifestle temiz klasöre doğrulandı; 234 uygulama/kaynak/ekran dosyası çalışma alanıyla eşleşti. Kullanıcı veritabanı veya araştırma veri kümesi yok. |
| Ana kullanıcı kopyası | 8780'de **1.9.0**, kaynaklar **30/30**. Mevcut bir kaydın bütün saklanan alanları, notları, geçmişi, sonuç özeti ve revision=1 korundu. Kullanıcı deposuna test kaydı eklenmedi. |

İlk tarayıcı kontrolü seçim alanının erişilebilir adındaki sorunu yakaladı; alanlar düzeltildi. Yeni sayfaya eski kaydın altından geçişte kaydırma konumu da sıfırlanır. Başarısız ilk kontrol ayrı saklandı. İlk paket adayından sonra yalnız kullanım dosyasındaki paketlenmeyen proje belgesine bağlantı uygulama yardımına yönlendirildi; son paketin Python ve ekran baytları test edilen adayla aynı.

Ücretsiz DeepSeek görevi `cb63b638860f49cb9527ddafd76730eb` dosyayı okudu, ancak 120 saniyede değerlendirme çıktısı vermeden zaman aşımına uğradı. Köprü süreç ağacını durdurdu; tamamlanmış kod/hukuk incelemesi sayılmadı. Ücretli modele geçilmedi.

## Dağıtım ve kalan açık

[Son Windows 1.9.0 paketi](../output/releases/2026-11-04/final/satinalma-inceleme-windows-x64-1.9.0.zip), 108.710.912 bayt; ZIP SHA-256 `6b07de03f79681376cf1a70afb0cbd53037de3f50747a210477a843c64c157ea`.

Kurulum özeti `1fbfdedc8fcce8b09fe90c7805de8574fd1f744185e9f4eb0261e75addfcef62`. Motor değişmedi: `67c9521cba8478b8b5eb3f9f1b2e50eb2a0bfc24095e42e32571d59e8cd213f5`. Çalışan klasör `output/goal-review-acceptance/verified final 1.9.0/satinalma-inceleme-windows-x64-1.9.0`; kullanıcı deposu `C:/Users/EMRE/SatinalmaInceleme`. Aynı günkü ilk aday son dağıtım değildir.

Kanıtlar `output/goal-review-acceptance/evidence-index.json` içindedir. Yeni model örneği, görüş metinleri ve önceki 16 kayıt sentetik uygulama testleridir; gerçek uzman değerlendirmesi veya bağımsız mevzuat başarısı sayılmaz. Model `qwen3.5:9b-q8_0`, özet `441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77`.

Hedef tamamlanmış değildir. Gerçek kurum verisiyle aktarım/tamlık kabulü, bağımsız anomali etiketleri, bağımsız gerekçe/mevzuat değerlendirmesi ve kurum personeliyle görev gözlemi yapılmadı. Yeni arayüz bu kanıtların yerine geçmez. [Gereksinim matrisi](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md).
