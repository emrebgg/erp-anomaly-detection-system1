# Ortak banka referansında açıklama kapsamı · 1.9.3

4 Kasım 2026. Önceki turda veri girişinde açık durum zorunluluğu doğrulandı. Bu tur, kontrol açıklamasının gerçekten değerlendirilen kayıtlara sadakatini inceler. Gerçek kurum verisi veya bağımsız hukuk uzmanı değerlendirmesi yapılmış sayılmaz.

Somut karşı örnek: aynı kurum ve banka referansını kullanan iki faturaya ait ERP ödemeleri tamamlanmış olarak bildirilmiş; birinci banka hareketi gerçekleşmiş, ikincisi beklemede. İlk hareketin tutar/taraf dağıtımı mutabık olduğu için ortak referans kontrolü “işaret yok” veriyordu. Bu, referans tekrarını tek başına mükerrer nakit çıkışı saymayan bilinçli politikayla uyumludur. Ancak açıklama, bekleyen hareket de dahil bütün banka hareketlerini mutabık ilan ediyordu. O hareket bu kontrolde değerlendirilmemişti.

Bu hata bütün dosyanın mutabık gösterildiği anlamına gelmiyordu: bekleyen harekete bağlı faturanın banka destekli ödeme toplamı zaten “kanıt eksik” gösteriliyordu. Düzeltme bu ayrımı korur. Yeni açıklama, yalnız kapsam içinde değerlendirilen hareketlerin mutabakatını bildirir; kontrol dışında bırakılan hareketlerin sayısını ayrıca gösterir ve onlar için mutabakat sonucu verilmediğini söyler. Mükerrer ödeme veya mevzuat ihlali üretilmez.

Sayılar, grubun açık dağıtım bağlantılarıyla bağlandığı **farklı banka hareketleridir**. Tek transferin birden çok faturaya dağıtılması ikinci nakit çıkışı sayılmaz. Bağlantısız bekleyen hareket veya başka kurumun aynı referansı bu grubun açıklamasını değiştirmez. Bütün hareketler kapsam içindeyse önceki mutabakat mesajı korunur; bütün hareketler kapsam dışındaysa başarı iddiası kurulmaz.

Bekleyen, ters çevrilmiş, alacak yönlü, satın alma dışı ve çok alıcılı parti hareketleri için karşı örnekler vardır. İşlem tutarları ve kontrol durumları değiştirilmedi. Özgün 1.9.2 sonucuyla yeni incelemenin bulgu listesi ve yerel modele gönderilen kanıt paketi birebir karşılaştırılır; metin değişen ortak referans kontrolü yeni bir model bulgusu üretmez. Bu teknik eşitlik bir hukuk doğruluğu ölçümü değildir.

1.9.2 kaynak paketi, kendi son Windows ZIP manifesti doğrulandıktan sonra arşivlendi: `465a9e25f581dc5324703af58fd7ba4753fdfac292f127612befbb5855a2734c`. Yeni arşiv 159 dosyadır ve önceki giriş denetleyicisini de içerir. Eski sonuç özgün mesajıyla açılır; kullanıcı açıkça yeniden inceleme yaptığında yeni açıklama elde edilir. Eski sonuç sessizce değiştirilmez. Arşiv raporundaki otomatik doldurulmuş durum açıklaması da yalnız 1.9.2 öncesi sürümlere uygulanır; 1.9.2 zaten açık durumları zorunlu tutuyordu.

Ücretsiz DeepSeek çalışanı sınırlı kod incelemesini tamamladı ve aynı yerel açıklama sorununu doğruladı. Diğer fatura kontrolünün eksikliği zaten gösterdiğini ayrıca belirtti. Bu çalışma bağımsız satın alma/mevzuat uzmanı onayı sayılmadı; ücretli modele geçilmedi.

Kanıtlar [çalışma klasöründe](../output/goal-linkage-audit/) saklanır; son paket ve kabul sonucu `acceptance.json` içinde kaydedilir. İlk başarısız karşı test, önceki mesajı gösteren API çıktısı ve özgün eski motor kaydı ayrı korunur. Bu turda uygulamanın yerel modeline yeni istek yapılmadı; değişmeyen kanıt paketi ve model kuralları yeni bağımsız hukuk başarısı olarak sunulmaz.

Doğrulama: **214 ilgili Python testi geçti** (359,19 saniye); 19 yeni karşı test bu sayının içindedir. İlk 110 testlik örtüşen koşu toplamın üzerine eklenmedi. 106 güncel değerlendirme paketi ve 61 önceki uzman paketi kontrolü geçti. Son pakette kapsam içi/karma hareketler, kayıt/rapor, tam değerlendirme dosyası, mobil taşma ve eski dosyanın açık yeniden incelemesi doğrulandı. Eski yedi motorun 20 özgün kaydı, bunların içindeki üç gerçek model bütçe sonucu dahil, kendi kurallarıyla açıldı. Önceki sürümlerin 465/881 test sayıları bu sürümde yeniden çalıştırılmış gibi sunulmaz.

Son paket üzerinde özgün 1.9.2 örneğiyle karşılaştırma: bütün kontrol durumları ve bütün model bulguları eşit; yalnız `shared_reference` kontrolünün açıklaması farklı. Her iki kanıt paketinin SHA-256 özeti `703592ee438db7463ebfbc546f86a83996ad88560629065e79e0e030a5880373`. Bu, bu karşı örnekte model girdisinin korunmasının teknik kanıtıdır; genellenebilir anomali veya hukuk doğruluğu değildir.

ZIP 4.795 dosya, 161.187.206 bayt; SHA-256 `136eeba7c1c6ffac5bab7f3c5d2c1faa9213e6eb05119deec063e8110d8c266c`. 80 üretim Python dosyasından yalnız ödeme kontrolü, sürüm, tarihsel yönlendirme ve arşiv raporu değişti. Mevzuat/korpusun 77 dosyası, arayüzün 69 dosyası ve model çalışma kuralları birebir aynı. Yeni motor `035a42075c559cc4f2ed9088869f5678bee486c9aaf827c991c58479e17ad66b`; paket kimliği `cf93f8e0d4ff51fdf1bb22dd7ec46874a6fb582ca7a5dd4ddbf25a7f57783467`.

1.9.3 `http://127.0.0.1:8780` üzerinde çalışıyor. Kaynaklar 30/30 hazır. Geçiş öncesi yedek alındı; kullanıcının bir kaydının bütün API alanları, notları, olay geçmişi ve snapshot özeti aynı kaldı. Test dosyaları kullanıcı deposuna eklenmedi; iki geçici test sunucusu kapatıldı. [Windows paketi](../output/releases/2026-11-04/final/satinalma-inceleme-windows-x64-1.9.3.zip).

Hedef aktiftir. Gerçek kurum verisinde bağımsız başarı, uzman hukuk değerlendirmesi ve her kaynak yükünde model süre güvenilirliği kanıtlanmadı. Bu turdaki teknik açıklama düzeltmesi bunların yerine geçmez.
