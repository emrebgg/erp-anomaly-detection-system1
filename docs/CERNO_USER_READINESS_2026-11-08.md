# Cerno 2.0 · Son kullanıcı kabulü · 8 Kasım 2026

Toplantı provası ve ek testler: [20 dakikalık gösterim rehberi](CERNO_TOPLANTI_20_DAKIKA.md), [ek kabul raporu](CERNO_MEETING_TESTS_2026-11-08.md). Aşağıdaki bölüm `03901fa` sürümünün kabul kaydıdır; sonraki görüş dosyası, kaynak konumu ve PDF düzeltmeleri ek raporda izlenir.

Başlangıç: `develop` dalındaki `544c1db` (`feat(ui): redesign local review workspace as Cerno`) çekildi. Aşağıdaki yerel düzeltmeler ve kabul testleri bu sürümün üzerine uygulandı. İnceleme motoru/yerel sunucu 1.20.3 olarak kaldı; mevzuat politikaları gevşetilmedi.

## Son kullanıcı paketi

- Klasör ve ZIP: `output/local-build/releases/Cerno-2.0.0-20261108-ready`.
- ZIP tamamen çıkarıldıktan sonra `Baslat.cmd` açılır; adres `http://127.0.0.1:8780/`.
- Kısa kullanım rehberi: pakette `Beni_Oku.txt`. Kapatma: `Durdur.cmd`.
- Python ve Node kurulumu gerekmez. Paket kendi Python çalışma ortamıyla ayrı 8784 adresinde test edildi. Ollama ve model ayrıca kurulur; modele ihtiyaç duymayan işlevler bağımsız çalışır.
- Gerçek kullanıcı kayıtlarında test yapılmadı. Test depoları `output/playwright/cerno-release-544c1db-20261108/` altında tutuldu; pakete kullanıcı/test veritabanı eklenmedi.

## Düzeltilen sorunlar

- Yapılandırılmış aktarım uyarıları ekranı kapatıyordu; konum ve ileti düz metin olarak gösteriliyor.
- İlk analizden önce girilen/yüklenen kayıtlar kaydedilmemiş çalışma kontrolüne alındı. Süreç girdileri taslakla korunuyor; yeni dosya önceki geçmişi sessizce kullanmıyor.
- Geciken analiz/model yanıtları değişmiş girdilere veya başka sonuç oturumuna uygulanmıyor. Modül değişiminde ekrana ait sekme ve açılma durumu sıfırlanıyor; çalışma verisi korunuyor.
- Ana sayfa grafiği, durum filtreleri, mevzuat filtresi ve yardım ekranındaki uzun metinlerin 320 pikselde taşmaları giderildi.
- Model gerekçesi ve RAG yanıtları gerçek alanlarıyla okunur Türkçe paragraflara dönüştürüldü. `[[DAYANAK]]` seçili hükmün adıyla gösteriliyor. Ham yanıt/ulaşım verisi gerekçe diye sunulmuyor.
- Sonraki başarısız deneme önceki kabul edilmiş açıklamayı görünümden kaldırmıyor. Deneme geçmişi sonuçta ve Excel'de korunuyor.
- Kayıtlı dosyalardaki model/RAG açıklamaları ve süreç sonuçları yeniden açılınca gösteriliyor. Kayıtlı süreç görünümü salt okunur.
- PDF/Word çıktılarında model ve süreç açıklamaları, Excel'de süreç bulguları ve tüm açıklama denemeleri yer alıyor. Sayfa sonunda tek kalan bulgu başlığı engellendi.
- ExcelJS'nin `uuid` bağımlılığı 11.1.1 olarak sınırlandı. `npm audit --omit=dev`: dağıtılan bağımlılıklarda 0 bulgu. Excel dışa aktarma yeniden doğrulandı.
- Kayıtlı ihale/sözleşme/banka/bütçe dosyalarında rapor girdisi artık ilgili modülün doğrulanmış girdisinden alınır. Excel'de ham tablolar, alt kayıtlar ve üst kayıt bağlantıları eksiksiz korunur; JSON raporu da aynı girdiyi kullanır.
- Büyük yedek önizlemesindeki doğrulama arka planda çalıştırılır; uzun hesaplama diğer ekranların isteklerini bekletmez. Eşzamanlı istek davranışı ayrıca regresyon testiyle korunur.
- Gecikmiş hata, taslak okuma ve açıklama yanıtlarının güncel çalışmaya uygulanması engellendi. Kaydetme yanıtı geldiğinde sonuç değişmişse yeni sonuç kayıtlı sayılmaz.
- Windows tarayıcı testleri kurulu Edge ile çalışıyor; kabul/sözleşme testleri açıkça belirtilen ayrı kayıt klasörünü doğrulamadan yazma işlemi yapmıyor.
- Tamamen temizlenen tablonun eski taslağı siliniyor; model tercihi ve süreç seçenekleri taslakla birlikte korunuyor.

## Geçen kontroller

| Kontrol | Sonuç |
|---|---|
| TypeScript ve üretim derlemesi | Başarılı |
| ESLint | Hata/uyarı yok |
| Arayüz birim testleri | 30 geçti |
| Yerel uygulama/saklama testleri | 18 geçti |
| Model taslağı, madde bağı, RAG, süreç RAG, yürütme ve ret denetimleri | 113 geçti |
| Sunucuya girdi dönüşümü | 19 örnekte aynı girdi özeti/anlamı; bütün alanlar karşılaştırıldı |
| Temel tarayıcı akışı | 5 inceleme alanı, komut paleti, kayıt/durum, PDF/Word/Excel ve bütün ana ekranlar geçti |
| Ayrıntılı kabul | Gerçek Excel, notların yeniden açılması, yedek/geri yükleme, bozuk yedek, aktarım uyarısı, gecikmiş yanıt, taslak kurtarma ve modül geçişi geçti |
| Yerleşim | 12 sayfa × 320/390/768/1440 piksel; taşma yok; mobil menü/Escape çalışıyor |
| Taşınabilir çalışma ortamı | Kendi Python'u ile başlatma ve gerçek API/tarayıcı akışı geçti |
| Çıktı içeriği | PDF metni, Word ZIP/XML ve Excel hücreleri açılıp incelendi; model/RAG/süreç metinleri korunuyor; ham JSON/yer tutucu gösterilmiyor |

## Gerçek Ollama üretimleri

Kullanıcı Ollama'yı açtıktan sonra `gemma4:12b-it-q4_K_M` kullanılabilir olarak doğrulandı. Model özeti: `6114515d63c17436a7c0417d82820ac65ad643e2806c5a3c89cb62846436ed0b`. Bunlar sahte yanıt değil, yerel servise gerçek üretim istekleridir.

- Satın alma, ihale, sözleşme, banka/ERP ve yıllık alım alanlarında beş seçim de `llm_selection` döndü; hesaplanan bulgular değişmedi.
- Satın alma, ihale ve sözleşme için seçili tek dayanağa bağlı yazılı taslaklar kabul edildi.
- Bütçe taslağı `draft_budget_basis` ile reddedildi. Hatalı metin kullanılmadı; kaynaklı gerekçe ve önceki bulgular korundu. Bu üretim başarılı taslak diye sayılmadı.
- Kayıt RAG ve süreç RAG açıklamaları kabul edildi; olgu/süreç hesapları değişmedi.
- Model/RAG içeren sonuç kaydedilip tekrar açıldı; hatalı inceleme özetiyle gönderilen istek 409 ile durduruldu.
- Arayüzden ayrıca iki gerçek üretim, kaydetme/yeniden açma ve altı PDF/Word/Excel çıktısı doğrulandı. Taklit edilen 503 hatasında önceki kabul edilmiş metin korundu. Kayıtlı süreç açıklaması salt okunur açıldı; mobil taşma ve sayfa hatası görülmedi.

Örnekler sentetiktir. Bu kontroller hukuki yeterlilik, bütün mevzuatın güncelliği veya gerçek kurumlarda model başarımı onayı değildir. Kaynak/tarih sınırları ve uygulamanın hukuki çekimserliği korunur.

## Büyük veri kabulü

24 farklı kimlik/olgu kümesiyle beş alana ait **120 bağımsız dosya, toplam 104.640 sentetik kayıt** incelendi. Bunlar tek dosyada 100 bin kayıt değildir. Isınma, tekrar ve model kontrolleriyle tamamlanan koşuda 143 API analizi / 115.726 kayıt işlendi. Tekrarlı çalıştırmalar bağımsız veri sayısına eklenmedi. Beş alanda en yoğun girdiler kaydedilip yeniden açıldı; tekrar analizinde sonuç özetleri değişmedi.

| Alan | Yoğun dosyadaki kayıt | 24 dosyada ortanca analiz süresi | En uzun analiz |
|---|---:|---:|---:|
| Satın alma | 2.000 | 0,887 sn | 1,093 sn |
| Banka/ERP | 800 | 0,767 sn | 0,841 sn |
| İhale | 40 ihale + 400 bildirim | 0,665 sn | 0,783 sn |
| Sözleşme | 40 sözleşme + 400 hareket | 0,724 sn | 0,839 sn |
| Yıllık alım | 1 grup + 1 ödenek + 678 harcama | 1,007 sn | 1,095 sn |

- Elle belirlenen sayısal beklentiler: 20 fatura miktarı aşımı, 20 ödenen/kabul edilen miktar aşımı, 20 kısa ihale aralığı, 20 sözleşme artış sınırı işareti ve iptal edilenler çıkarıldıktan sonra 63.800.000 TRY yıllık harcama doğrulandı. Bankada 20 tutar farkı bulundu, 180 dengeli hareket işaretlenmedi.
- Dört paralel çalışanla sekiz gerçek analiz başarılı; en uzun yanıt 2,785 sn. Gerçek Ollama, 24 bulguyu üç üretim isteğinde işledi ve hesaplanan bulguları değiştirmedi.
- Beş büyük girdi arayüzden tekrar aktarıldı/analiz edildi. Beş kayıtlı dosyadan 15 PDF/Word/Excel indirildi; belgeler açılıp içerikleri doğrulandı. Excel ham satır toplamları sırasıyla 2.000 / 800 / 440 / 440 / 680 ile eşleşti. PDF'ler 37 / 66 / 26 / 83 / 314 sayfa içerdi; yoğun yıllık dosyada kısa paylaşım için yönetici özeti seçilebilir.
- Saklama hacmi için **aynı doğrulanmış sentetik inceleme farklı kayıt/oturum kimlikleriyle 500 dosyaya çoğaltıldı**, gerçek yedek önizleme/geri yükleme API'sinden geçirildi. Bunlar 500 bağımsız anomali senaryosu sayılmadı. Mevcut test kayıtlarıyla 577 dosyada sayfalama, arama ve 13,37 MB yedek doğrulandı. Arayüzde 500+ eşleşmede 20'lik sayfalama, arama ve 390 piksel görünüm geçti.
- Büyük yedek doğrulaması bu bilgisayarda eşzamanlı arayüz kullanımıyla 145,757 sn sürdü. Arka planda doğrulama devam ederken 49 ayrı profil isteğinin tamamı başarılı; en uzun yanıt **0,115 sn**. Bu süre büyük arşiv doğrulamasının hızlı olduğu iddiası değildir; işlem sırasında uygulama yanıt vermeye devam eder.
- Gerçek model yanıtı kaydetme onayından önce geldiğinde, önceki kaydın onayı yeni açıklamayı kayıtlı saymadı. Bu senaryoda hem model üretimi hem saklama gerçek yerel servisten geldi; yanıtların teslim sırası testte geciktirildi.
- Kayıt adet sınırı, 401 ihale bildirimi, 512 KiB istek sınırı, 1 MiB dosya sınırı ve tekrar eden kimlikler kontrollü 413/422 yanıtlarıyla reddedildi. Satın alma içe aktarmada ayrıca 256 KiB normalleştirilmiş girdi sınırı vardır; bu veri biçiminde 980 kayıt içe aktarıldı. Arayüzde elle düzenlenen inceleme ile dosya içe aktarma sınırları aynı değildir. Tam yıllık bütçe grupları bölünerek eksik veri tam yıllıkmış gibi sunulmadı.

Bütün süreler bu bilgisayardaki sentetik kabul ölçümüdür; genel donanım/kurum başarımı garantisi değildir. Kanıtlar: `scale-final/summary.json`, `domain-oracles.json`, `backup-responsive.json`, `browser/summary.json`, `browser/document-validation.json`, `browser/store-volume.json` ve `save-race/result.json`.

## Kanıtlar

Yerel klasör: `output/playwright/cerno-release-544c1db-20261108/`. Temel kayıtlar: `acceptance/result.json`, `roundtrip.json`, `model-regression.log`, `audit-fixed.json`, `live-model/summary.json`, `live-ui/result.json`, `live-ui/export-validation.json`; ekranlar ve PDF sayfa görselleri aynı klasördedir. İlk inceleme/deneme hataları geçmiş olarak saklandı; başarısız çalıştırmalar kabul sonucu sayılmadı.
