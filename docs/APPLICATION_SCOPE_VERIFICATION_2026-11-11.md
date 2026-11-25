# Güncel uygulama kapsamının yeniden doğrulanması

11 Kasım 2026. Esas alınan gereksinimler [PROJECT_SCOPE.md](PROJECT_SCOPE.md)
içindeki son genel özet ve yedi kabul satırıdır. Kapsam küçültülmedi;
mevcut dış kaynak/kurum/uzman ertelemesi başarıya çevrilmedi. Kusursuzluk,
bağımsız hukuk doğruluğu veya gerçek kurum başarımı ilan edilmez.

| Gereksinim | Bu çalışma sırasında incelenen doğrudan kanıt | Durum |
|---|---|---|
| Kayıt hazırlama | Gerçek Excel/JSON aktarımı; 19 örneğin özgün ve arayüzden yeniden kurulan girdileri aynı; bozuk aktarım, gecikmiş yanıt ve yükleme sırasında düzenleme denemeleri | İşlevsel akış geçti |
| ML ve kural | Gerçek uygulamada üç kalem bulgusu; ayrı geçmişte 30 öğrenme/20 kalibrasyon süreci; olağan süreç eşik altında, uzun/tekrarlı süreç eşik üzerinde. V3 kütüphane ölçüm kodunun aynı kaldığı dosya özetleriyle doğrulandı | İşlevsel akış geçti; gerçek kurum doğruluğu değil |
| Süreç sırası, tekrar, bekleme | Aynı süreç kimliğinde kural, bekleme ve Isolation Forest bulguları; üçünde gerçek yerel model açıklaması; iki dayanaksız sinyal yalnız olgusal | İşlevsel akış geçti |
| Kanıt saklama | Beş modülde kaydet/özgün girdiyi aç/yeniden incele; yeni sonuç girdisi aynı. Kayıt/not/yedek; altı yalnız-kayıt çıktısı; otomatik metin ve kör insan paketi ayrımı | İşlevsel akış geçti |
| RAG | Ana bulguda sorgudan hüküm getirme ve gerçek kabul edilmiş RAG açıklaması; süreç kuralında bir dayanak, bekleme/ML'de sıfır dayanak; kapsam/tarih ve değiştirilmiş kaynak denetimleri geniş taramada geçti | İşlevsel akış ve sınır denetimleri geçti |
| LLM | Ana akışta gerçek seçim, kaynaklı taslak ve RAG taslağı; süreçte üç gerçek açıklama. Ham yanıt özetleri ve metin özetleri saklandı; bulgular değişmedi | Altı gerçek üretim; bağımsız anlam/hukuk değerlendirmesi değil |
| Sonuç sınırı | Kaynaksız sinyale hüküm eklenmedi; bozuk dosya ve başarısız örnek otomatik inceleme başlatmadı; yalnız kayıt çıktısı otomatik sonuç taşımıyor | İşlevsel akış geçti |

Kanıtlar [scope_verification_v4](benchmarks/scope_verification_v4/README.md)
altında tutulur. Geniş 107 modüllük Python taraması **1.685 testle geçti**;
hata veya atlanan test yok. Süre 52 dakika 21 saniye. Önceki 1.672 test
bu çalışmanın sonucu diye yeniden sayılmaz. Güncel 65 arayüz testi,
lint ve derleme de geçti. 21 bütçe testi geniş kümeye dahildir; toplam
başarılı test sayısına tekrar eklenmez.

Son paket kontrolü: V9 ZIP'inin 8.224 dosyası doğrulandı; kullanıcı
veritabanı içermez. Kaynak sürümle 193 çalışma/arayüz dosyası aynı.
Temiz kurulumda da gecikmiş örnek/dosya/kayıt yanıtı, beş modülde yeniden
inceleme ve gerçek seçim/taslak/RAG akışı geçti. Kaynakta dokuz, pakette
sekiz kaydın bütün alanları gerçek kapat/aç sonrasında aynı kaldı;
yeniden açmak için yeni model çağrısı yapılmadı.

Son kabul aracı, toplama listesindeki 1.685 tekil test kimliğini XML
sonucuyla eşleştirdi. Yedi başlık gereksinimi, ham model yanıtları,
paket/kaynak dosyaları ve canlı kullanıcı deposu **224 kontrolde geçti**.
[Tam kabul raporu](benchmarks/scope_verification_v4/completion-audit.json)
işlevsel kabulü doğrular; bağımsız anlam/hukuk yeterliliği veya gelecekte
hiç hata olmayacağı garantisi vermez. Önceden ertelenmiş kurum/uzman
doğrulaması tamamlanmış sayılmadı.

[V9 Windows paketi](../output/local-build/releases/Cerno-20261111-scope-v9.zip):
478.243.011 bayt; SHA-256
`329da304a4de6cf596a91c8baf54a180d35917b0b99fdfaa814e8e8ecf5c1149`.
Paket içindeki belge üretim anını; bu dış kabul ise üretimden sonra
tamamlanan geniş taramayı gösterir.

## Giderilen somut sorunlar

1. Kaydedilmiş yıllık bütçenin `/input` yanıtında `budget_input` yoktu.
   Kayıt/rapor/yedek testi `KeyError: 'budget_input'` ile bozuldu.
   Bütçe girdisi diğer modüller gibi eklendi; ilgili 21 test geçti.
2. Geciken örnek yanıtı daha sonra seçilmiş örneğin verisini eziyordu.
   Gerçek sunucu yanıtı geciktirilerek yeniden üretildi. Örnek/dosya/
   kayıt yüklemeleri aynı seçim sırasına bağlandı. Kullanıcı arada girdiyi
   değiştirirse yeni çalışma korunur; eski hata/başarı bildirimi gösterilmez.
3. Başarısız örnek yüklemesi hata yakalandığı için başarılı sanılıyor,
   eski veya boş girdide otomatik inceleme başlayabiliyordu. Yalnız başarılı
   ve hâlâ güncel yüklemeden sonra otomatik inceleme başlar.
4. Kaydedilmiş modül girdisi için ayrıca bütün sonuç dosyası isteniyordu.
   Doğrudan özgün girdi yanıtı kullanılır; eski sunucu biçimi için uyum
   geri dönüşü korunur. Beş modülün girdisi aynı kaldı; gecikmiş kayıt
   yanıtı daha yeni seçimi değiştirmedi.

Kod karşılaştırmasında V8 paketine ait 119 Python dosyasından yalnız
`procurement_desktop/app.py` değişti. Tespit, özellik, kaynak getirme ve
model yazım modülleri aynı. Önceki 16 paket/306.884 girdinin ölçümleri
bu değişiklikle yeni başarı oranı diye tekrar sunulmaz. SynB2B ve AB'nin
V3 sınırları [ayrı ölçüm raporunda](LIBRARY_REFERENCE_V3_2026-11-11.md)
korunur.
