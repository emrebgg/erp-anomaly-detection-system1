# Satın alma V5: 5018 m.33/1 ve sürüm geçişi

3 Kasım 2026. Kullanıcı sürümü 1.5.0; motor `procurement_legal_v5`.

## Kaynak ve kapsam

Seçili hüküm **5018 m.33 birinci fıkra** ile sınırlıdır. [Adalet Bakanlığı UYAP metni](https://mevzuat.adalet.gov.tr/mevzuat/102938), TBMM özgün 5018 metni ve resmî kurumda yayımlanan 5436 sayılı Kanun birlikte karşılaştırıldı. Özgün ilk cümle ve 5436 m.10(a)/9 değişikliği güncel ilk fıkrayı oluşturuyor. 5436 m.18(f) bu değişiklik için 01.01.2006 başlangıcını destekliyor. UYAP son değişiklik cetveli 2026 tarihli 7592 sayılı Kanunu da içeriyor.

Sicilde bu fıkranın aralığı **01.01.2006–03.11.2026**. 5018'in bütün hükümleri veya her tarihsel sürümü denetlenmedi. Fatura tutarını aşan ödeme tek başına kesin aykırılık/kamu zararı değildir; gerçek banka hareketi, aynı borç, hak sahibi, avans, mahsup ve diğer yükümlülüklere dağıtım delilleri gerekçede aranır.

UYAP HTML meta alanı Windows-1254 dese de asıl baytlar UTF-8. İçerik UTF-8 ile hatasız çözülüp Türkçe fıkra karşılaştırıldı. Bozuk karakterli keşif çıktısı kaynak olarak alınmadı. 5436 değişiklik ve yürürlük sayfaları ile UYAP ilk fıkrası görsel olarak incelendi. Doğrudan mevzuat.gov.tr PDF erişim hatası korunur; erişilebilen diğer resmî kaynaklar kullanıldı.

Yeni `corpus_v5`: **20 belge / 31 alıntı**. Sicil SHA-256: `d7b45d290616d219bd10a042320d58ff4231bfa2b0d76ac78738ab650fbf941c`. Özgün korpus ve 2 Kasım kaynak boşluğu incelemesi değiştirilmedi. Diğer hükümlerin doğrulama tarihi ayrı tutulur; 5018 güncellemesi bunları otomatik uzatmaz.

## Ödeme ve kayıt davranışı

Ana incelemede farklı faturalardaki ortak banka referansı mükerrer ödeme kanıtı sayılmaz; gerçek hareket ve dağıtım bağlantıları istenir. Belgeli toplu ödemenin birden çok faturaya dağıtılması meşru karşı örnektir. Ayrı referanslı ters kayıt da net ödeme mutabakatını gerektirir. Banka / ERP modülünde model hâlâ belge önceliği seçer; yeni 5018 koşullu gerekçesi ana İnceleme ekranındadır.

1.4.3 kayıtları, özeti sabitlenmiş eski kod/kaynak arşiviyle yeniden hesaplanır. Arşiv kullanıcı verisi içermez. Kimlikleri değiştirmek doğrulama yerine geçmez. Eski rapor arşiv incelemesi olarak işaretlenir; güncel hüküm geçmiş rapora eklenmez. Yeniden inceleme yeni V5 sonucu üretir. Yedekte bozuk tek kayıt varsa hiçbir kayıt geri yüklenmez.

V4 senaryoları, 720 vakalı kaynak çalışması, grounding ve LLM deneyleri kendi sabit motorlarıyla yeniden doğrulandı. Eski etiketler/raporlar değiştirilmedi. Yeni 5018 izni eski kaynak-yok beklentilerinden ayrılır; arşiv ölçümleri V5 başarısı değildir. Arayüz bu ayrımı gösterir.

## Kanıtlar

`output/goal-continuation` altındaki dosyalar:

- `budget-corpus-preparation.json`, `historical-source-recheck.json`: resmî kaynaklar, özetler ve hüküm zinciri.
- `official-5018-33p1.png`, `5436-amendment.png`, `5436-commencement.png`: görsel kontrol.
- `budget-live-*.json`: gerçek Ollama istek/yanıtları; iki izinli seçim, üç çağrısız kapsam/tarih sınırı.
- `historical-studies.json`: dört yayımlanmış eski deneyin yeniden doğrulanması.
- `v5-release-regression.log`: ilk tam koşu 675 başarılı / 3 eski beklenti hatası. Başarısız koşu korunur.
- `v5-regression-corrections.log`: eski beklentilerin düzeltildiği 54 kontrol; diğer sonuçlar ayrı günlüklerdedir.
- `v5-archive-hardening.log`, `budget-browser-*`: kayıt/yedek bütünlüğü ve gerçek model içeren tarayıcı akışları. İlk başarısız denemeler korunur.

Bu kontroller yazılım davranışını ve seçili resmî metne bağlılığı sınar. Gerçek hastanede bağımsız başarı veya bağımsız hukuk doğruluğu ölçümü değildir. Bütün satın alma süreci için ana hedef açık kalır.

## Son paket doğrulaması

Tam güncel regresyon **685/685 geçti** (`v5-complete-regression.log`). Son paket üzerinde ana inceleme, ihale, sözleşme ve banka/ERP akışlarının her biri gerçek yerel model seçimiyle geçti; rapor, kayıt, kapsam/sınır karşı örnekleri, hatalı dosyada girişlerin korunması ve dar ekran denetlendi. Bu dört akış dört ayrı yeni ERP dünyası veya hukuk doğruluğu ölçümü değildir.

ZIP SHA-256: `10f4f9091f7c6b54d54b95e43649d7cb7eca7f59ba6790e3ba2291f89bffd4de`. **4.744 dosya** manifestle karşılaştırılıp boşluk içeren yeni klasöre çıkarıldı; kullanıcı veritabanı bulunmadı. Paket kendi Python ortamıyla 22/22 kaynak belgesi bütünlüğünü geçti; hukuk doğruluğu onayı verilmedi. Paket ve çalışma alanının 65 kod/kaynak/arayüz dosyası birebir eşleşti.

Kullanıcı hizmeti `http://127.0.0.1:8780` üzerinde 1.5.0'a geçirildi. Önce yedek alındı; mevcut bir kaydın görüntü özeti ve revizyonu değişmedi, eski raporu arşiv olarak açıldı. Eski kaydın uygulama sürümü 1.2.0 olsa da motor/korpus kimliği sabitlenmiş eski hesaplamayla eşleşiyor. Kanıt: `release-1.5.0-verification.json`, `packaged-current-identity.json`, `active-1.5.0-verification.json`.

Kullanıcının tercihiyle belirli ERP/HBYS üreticisi beklenmeden genel Excel/JSON akışında devam ediliyor. [Güncel gereksinim matrisi](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md).

Son pakette ayrıca genel Excel akışı geçti: boş açılış, gerçek Excel aktarımı, açık kaydetme, taslağa dönüş, kalıcı not, rapor, yedek önizleme/geri yükleme ve bozuk yedeğin reddi. Bu model çağrısız beşinci tarayıcı akışıdır (`packaged-excel/result.json`).

Kaynak yeniden indirme aracı, UYAP'ın kamuya açık uygulama sayfası yerine sabitlenmiş resmî belge servisinin POST isteğini kullanacak şekilde düzeltildi. Ham yanıt ve base64'ten sıkı UTF-8 ile çözülen belge ayrı saklanır; karşılaştırma asıl belge baytları ve sürümü üzerindendir. Ham servis zarfının özeti değişse de asıl belge aynı kalabilir. **20/20 resmî kaynak yeniden indirildi ve aynı bulundu** (`source-recheck-final/report.json`). Bu kontrol korpusu veya hükümlerin son doğrulama tarihlerini otomatik değiştirmedi. Ek **9 kaynak aktarım testi** geçti (`source-recheck-tests.log`); 685'lik uygulama testinden ayrı çalışmadır.
