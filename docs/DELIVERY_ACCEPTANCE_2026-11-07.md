# Kullanıcıya teslim kabulü · engelli dış adımlar ertelenerek

7 Kasım 2026. Kullanıcının son talimatı, engellenmiş işlerde durmak yerine ilerlemektir. Bu talimat, önceki kaynak erişim engelinin genel teslimi durdurması kararının önündedir. Projenin işlev kapsamı korunur; erişilemeyen kaynak ve mevcut olmayan bağımsız veri/uzman ölçümü açıkça ertelenir. Tarih, kurum, işlem ve kanıt kapıları atlanmaz; doğrulanmamış bir husus doğrulanmış sayılmaz.

Başlık **ERP Satın Alma Süreçlerinde Mevzuat Destekli Anomali Analizi** olarak kalır. [Genel özetteki](PROJECT_SCOPE.md) kayıt hazırlama, kural/ML, süreç, kanıt saklama, RAG ve LLM zincirini karşılar. Eski muhasebe, satış ve kart deneyleri araştırma arşividir; sonuçları kullanıcı paketinin başarısı değildir.

## Karşılanan teslim gereksinimleri

| Gereksinim | Yetkili kanıt | Kabulün anlamı |
|---|---|---|
| Excel/JSON kayıt hazırlama ve eksik veri davranışı | [Temiz paket ilk kullanım kaydı](benchmarks/procurement_user_readiness_v1/browser-first-use.json), [tam akış](benchmarks/procurement_user_readiness_v1/delivery-live-flow/summary.json) | Gerçek tarayıcıdan aktarım, yanlış durumun reddi ve doğru alan/kimlik bağlantıları |
| Kural ve ML ile inceleme adayı belirleme | [Saklanan sonuç](benchmarks/procurement_user_readiness_v1/delivery-live-flow/saved-case.json) | Ayrı yöntem kökenleri; 30 öğrenme/20 kalibrasyon geçmişi. Gerçek kurum doğruluk oranı iddiası yok |
| Süreç sırası, tekrar ve bekleme | Aynı sonucun süreç kayıtları, hesapları ve model girdileri | Bağlı süreç kimlikleri ve aynı gün belirsizliği korunur; istatistik eşiği hukuki süre sayılmaz |
| Kanıt, sürüm, kayıt, rapor ve yedek | [Geri yüklenen sonuç](benchmarks/procurement_user_readiness_v1/delivery-live-flow/restored-case.json), [rapor](benchmarks/procurement_user_readiness_v1/delivery-live-flow/report.html) | Snapshot değişmeden döndü; yedi özgün açıklama raporda bulundu |
| Kurum/işlem/tarih filtreli RAG ve çekimserlik | Özgün getirim/istek makbuzları; [24 sorguluk tanımlı deney](benchmarks/procurement_retrieval_challenge_v1/README.md) | Seçili hükümler ve doğrulanmış tarih aralıklarıyla çalışma; bağımsız hukuk etiketi iddiası yok |
| Gerçek LLM açıklaması ve açık başarısızlık | [1.20.2'nin gerçek model değerlendirmesi](benchmarks/procurement_user_readiness_v1/live-model-assessment.json); yeni pakette değişmeyen politika ve eski kayıt tekrarı | Yedi düşük bellek yanıtı: beş kaynaklı, iki yalnız olgusal. Önceki üç hata korundu; 1.20.3'te yeni model üretimi yapılmadı |
| Anomali/eksik kanıt/ihlal ayrımı | Sonuçta `confirmed_violation_count=null`, `legal_validation=false` ve kaynak sınırları | Kesin ihlal, uygunluk veya kamu zararı kararı üretilmez |
| Gerçek kullanıcıya açılabilir paket ve rehber | [1.20.3 kabul dosyaları](benchmarks/procurement_delivery_skip_blocked_v1/README.md), [kullanıcı açılış rehberi](../TESLIM.md) | Windows x64, kendi çalışma ortamı; şablon, kaydetme, not, rapor, yedek, eski kayıt, yıllık alım taslak koruması ve mobil akışları |

Teslim paketi **1.20.3**'tür. ZIP'in 7.854 üyesi temiz klasöre çıkarılarak denetlendi; 308 kaynak/arşiv/ekran dosyası son kodla aynı. 1.20.2'ye göre uygulama Python farkı yalnız sürüm/çalışma kimliğidir; hesaplama, korpus, RAG/LLM politikaları, tarihsel arşivler ve 33 bağımlılık paketi değişmedi. Eski kayıt ve yedek uyumu korundu.

Son salt okuma incelemesinin bulduğu, dış engel sayılmayan yıllık alım veri kaybı riski giderildi: yeni dosya/örnek doğrulanana ve kullanıcı geçişi onaylayana kadar önceki girdi, ad, sonuç ve taslak korunur. Bozuk, bulunamayan veya yanlış türde `saved` bağlantısı bellekteki çalışmayı silmez. Yükleme sırasında düzenleme/üretim bekletilir; geçerli yeni kayıtlar onaylanınca sonuç temizlenir ve yeniden inceleme gerekir. Kaynak kodda ve temiz pakette hatalı dosya, iptal/onay, yanlış kayıt bağlantıları, eski dosyanın değişmemesi ve mobil davranışı sınandı. Yıllık alım için 71 ilgili Python testi ve yedi hesaplama karşı örneği geçti.

Geniş Python koşusu 1.589 geçti / bir test varsayımı hatasıyla bitti; düzeltilen dosyanın sekiz testi son kodda geçti. Bu sonuç tek bir son, tamamen yeşil geniş koşu olarak sunulmaz. Üretim derlemesi, açıklama/süreç/değerlendirme sözleşmeleri ve gerçek paket tarayıcı kabulü ayrıdır. [Özgün sonuçlar ve tüm sınırlar](benchmarks/procurement_user_readiness_v1/README.md) korunur; bu teslimde gereksiz yeni model/geniş test koşusu yapılmaz.

## Kullanıcı talimatıyla ertelenen dış işler

| İş | Erteleme gerekçesi | Korunan kullanıcı davranışı | Yeniden ele alma koşulu |
|---|---|---|---|
| 2–7 Kasım 2026 ana/mükerrer resmî yayın zinciri ve tarih genişletme | Resmî erişim ve tam metin alınamadı; [üç adımlık engel kaydı](benchmarks/procurement_user_blocked_audit_v1/README.md) | Korpus v7 ve hükme göre 1/3 Kasım sınırları aynı; aralık dışında güncel hukuk varsayılmaz | Güvenilir resmî içerik/tarihçe erişildiğinde yeni korpus ve o değişikliğin paket kabulü |
| Gerçek kurumda yanlış alarm/kaçırma oranı | Uygun gerçek kayıt ve bağımsız etiket yok | Başarım oranı veya gerçek şirket başarısı üretilmez; bulgu inceleme adayıdır | Uygun veri ve önceden belirlenmiş bağımsız değerlendirme |
| Bağımsız hukuk/getirim/gerekçe yeterliliği | Bağımsız uzman/altın etiket yok | Model metni hukuk onayı sayılmaz; kaynaklar, koşullar ve sorular görünür | Ayrı uzman değerlendirmesi ve uygun protokol |

Bu ertelemeler yeni bir mevzuat onayı veya eksik ölçümün başarılı sayılması değildir. Önceki `blocked` denetimleri, kendi talimat/tarih bağlamında korunur. Son kullanıcı talimatı altında bunlar mevcut kullanıcı paketinin teslimini durduran işler değildir.

Teslim: [Windows x64 ZIP](../output/local-build/releases/Satinalma-1.20.3-20261107-delivery.zip) ve [açılış rehberi](../TESLIM.md). Boyut 423.856.375 bayt; SHA-256 `b0542afb53a9789ae4c8778831efeed4b977c285ed18f6c9d5ae332290c2b5cb`. Gerçek kullanıcı deposu ve kurulu sürüm değiştirilmedi; kullanıcının Ollama hizmeti açık bırakıldı.
