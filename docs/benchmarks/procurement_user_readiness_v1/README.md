# Başlık kapsamı ve kullanıcı hazırlığı · 1.20.2

7 Kasım 2026. [Başlık–gereksinim tablosu](../../USER_READINESS_2026-11-07.md), son genel özeti kullanıcı ekranlarına ve kabul delillerine bağlar. Bu kayıt, yeni kaynak tarihi veya bağımsız hukuk/gerçek kurum doğruluğu onayı değildir. Bütün ERP girdileri ve insan puanları sentetiktir.

## Teslim edilen paket

`Satinalma-1.20.2-20261107-user.zip`: 423.793.235 bayt; SHA-256 `a4f951bf374261176a20b021fec1c3ae99755b641844c0455908086c4ea0532b`. `package-seal.json` ve `package-verification.json`, 7.854 arşiv üyesinin özet doğrulamasını ve yeni klasöre çıkarılmasını kaydeder. Kullanıcı veritabanı dağıtılmadı. `source-parity.json`, 308 kaynak/arşiv/ekran dosyasının son çalışma ağacıyla eşliğini ve önceki 1.20.1'in 33 bağımlılık paketinin aynı sürüm/tekerlek özetinde olduğunu doğrular. Hesaplama, korpus ve RAG politika dosyaları değişmedi. Python uygulama farkı yalnız sürüm/çalışma kimliği ve önceki adımda doğrulanan tarihsel okuyucudur.

Paketin kendi Başlat dosyası ve kendi Python ortamı kullanıldı. Dağıtım/tarayıcı deneme depoları `output/tests/user-ready-1202` altındadır; sözleşme testleri ayrıca ayrılmış geçici klasörler kullanır. Gerçek kullanıcı kurulumu/deposu değiştirilmedi; deneme işlemleri kullanıcının Ollama hizmetini kapatmadı. Önceki aday ZIP'ler yeniden yazılmadı; yalnız yukarıdaki `-user` arşivi teslim paketidir.

## Kullanıcı akışları

- `browser-first-use.json`, `home-desktop.png` ve `home-mobile.png`: son ZIP'te boş başlangıç, şablon indirme, kaynak/model yardım bağlantıları, gerçek Excel aktarımı, açık kaydetme, kalıcı notlar, yazdırma raporu, yedek önizleme/birleştirme, bozuk yedek, 390 piksel görünümü ve dış tarayıcı isteği olmaması geçti.
- `delivery-live-flow/summary.json`: son ZIP'te JSON/XLSX ve ayrı geçmiş JSON/XLSX, 30 öğrenme/20 kalibrasyon süreci, kural/ML/süreç bulguları, yedi **gerçek Ollama/Gemma** açıklaması, kaydetme/rapor, tam/kör değerlendirme dosyası ve ayrı depoya yedekten dönüş geçti. Yeni kayıt ve geri yüklenen snapshot aynıdır. `inputs/` kullanılan sentetik dosyaları korur.
- Son yedi üretim **düşük bellek profilindedir**. Üç ana kayıt, iki süreç kuralı, bir bekleme ve bir ML açıklaması var; beşi kaynaklı, ikisi yalnız olgusaldır. Yedi açıklama, yedi kesin anomali veya doğrulanmış ihlal demek değildir. Her isteğin/yanıtın ve kaynağın özgün makbuzu saklanır.
- `packaged-history-replay.json`: önceki yedi gerçek açıklamalı snapshot ve 1.17 dosyası, paket ortamında özgün içerikle açıldı; rapor ve yedek korundu. Yeni model çağrısı sıfırdır.
- `profile-regression-summary.json` ile `profile-receipt-index.json`: tercih koruması, yeni incelemede sıfırlama, kayıt/rapor/yedek ve mobil akışları ayrıca yedi **sahte sağlayıcı yanıtıyla** geçti. Bu koşu model başarısı sayılmaz; `new_real_model_calls=0`. `web/e2e/profile-regression-server.py` açıkça ayrı bir test sunucusudur ve ZIP'e alınmaz.

## Bulunan kusur ve başarısız denemeler

İlk adayda standart RAG isteği `provider_error` ile reddedildi (`full-flow/`). Aynı sentetik isteğin doğrudan yerel model denemesi 120 saniyede zaman aşımı verdi (`direct-model-timeout.json`). Düşük bellekle ilk yanıt kabul edildi; panel yeniden kurulunca seçim sıfırlandığından ikinci istek standart profilde hata verdi (`low-memory-flow/`). Bu kayıtlar korunur ve başarılı üretim sayılmaz. O sırada 16.303 MiB ekran kartı belleğinin 15.566 MiB'si kullanımdaydı; gözlem tek başına hata nedenini kanıtlamaz. Başka uygulamalar kapatılmadı, Ollama genel ayarı değiştirilmedi.

Düzeltme, tercihi üst inceleme çalışma alanına taşır. Yeni oturumda panelin yeniden kurulması ve eski isteğin iptali korunur. Yeni inceleme/aktarımda tercihler sıfırlanır; süreç tercihi süreç hesap kimliğine bağlıdır. Önce düşünülen panel anahtarını değiştirme yaklaşımı, salt okuma incelemesindeki eski istek/yanıt riskleri üzerine bırakıldı. Son kod `fb777ff`; yedi kontrollü yanıt ve son yedi gerçek düşük bellek yanıtı boyunca profil korundu.

`live-model-assessment.json`, bu adımın toplam **11 yeni gerçek denemesini: 8 kabul, 3 başarısızlık** olarak ayırır. Son paket akışı 7/7 kabul edildi; önceki başarısızlıklar ortalamadan çıkarılmaz. Sahte sağlayıcı koşuları ve önceki sürümün yedi açıklamasının tekrarı bu sayıya eklenmez. Bu örneklem hukuk doğruluğu veya gerçek kurum başarımı oranı değildir.

İlk hazırlama denemesinde geliştirme Python ortamında pip yoktu; sonraki çevrimiçi hazırlama ağ çözümlemesi hatası verdi. Son paket, doğrulanmış yerel tekerleklerden, `dependency-constraints.txt` ile önceki bağımlılık sürümleri korunarak çevrimdışı hazırlandı. İlk kısıtlı deneme ortamında yerel bağlantılı testler ilerlemedi; bu işler durdurulup normal yerel çalıştırmada tekrar edildi. Bu denemeler başarılı kabul sayılmadı. İlk büyük değerlendirme sözleşmesi çağrısında gerekli fikstür parametresi verilmemişti; doğru sentetik dosyayla ayrı koşu geçti.

## Teknik kontroller

Son TypeScript/üretim derlemesi geçti (`web-build.log`). Açıklama sözleşmesinde 14, süreç/modelde 18, süreç RAG'de 28 kontrol geçti; büyük insan dosyası 2.200.860 baytla açıldı, yedi özgün açıklama ve sonraki başarısız deneme korundu. İki görüşün ayrık boyutlarla karşılaştırma hesabı geçti. Bu kontrollerin kapsamları farklıdır; tek bir bağımsız örneklem veya hukuk başarısı sayısı olarak toplanmaz.

97 dosyalık geniş Python koşusunda **1.589 test geçti, bir test başarısız oldu** (`backend-regression.log`, 56 dakika 17 saniye). Başarısızlık aşağıdaki geçici klasör varsayımıdır; ürün hesaplaması değildir. Koşu, testin eski tanımını başlangıçta yüklemişti. Geniş koşu bittikten sonra son test dosyasının sekiz testi yeniden geçti (`source-boundary-tests-after-regression.log`). Sayılar 1.597 farklı test diye toplanmaz ve bu sonuç tek, son kodda tamamen yeşil bir geniş koşu diye sunulmaz. Çalıştırılan 97 dosya `test-suite-files.txt` içindedir; ayrıca yeni bir geniş koşu tekrarlanmadı.

Kaynak gözlem testinin geçici klasörün gerçek çalışma alanı dışında olduğunu varsaydığı görüldü. Bu koşuda `--basetemp` izinli `output/` içindeydi; çalışma zamanı klasör kapısı doğru şekilde izin verdi ve testin beklediği `ValueError` yerine mevcut klasör hatası oluştu. Test, açıkça ayrı bir sahte çalışma köküyle sınırı denetleyecek şekilde düzeltildi (`919b63b`). Son sekiz odak test geçti (`source-boundary-tests.log`); çalışma zamanı kaynak kapısı değiştirilmedi.

## Açık kaynak ve ölçüm sınırları

`source-access.json`: 3–6 Kasım statik resmî ana dizinler ve tarihli resmî fihrist yolları yine web zaman aşımı verdi. 2–7 Kasım ana/mükerrer yayınların tüm zinciri tamamlanmadı. Boş arama, değişiklik yokluğu delili sayılmadı. Korpus v7 ve hükme göre 1–3 Kasım son doğrulama sınırları korundu. Bu paket tarih genişleten bir kaynak kabulü değildir.

`review-observations.json`: ilk DeepSeek işi dosyaları okudu ancak anlamlı son bulgu vermedi; ikinci iş zaman aşımına uğradı. İkisi de başarılı inceleme sayılmadı. İki Antigravity işi istenen Gemini modeliyle tamamlandı; biri ilk kullanım metnini, diğeri önerilen panel anahtarı değişiminin risklerini inceledi. Son çözüm ikinci incelemedeki iptal davranışını korur. Ücretli modele yedek geçiş yapılmadı. Bu kod/metin incelemeleri bağımsız hukuk veya gerçek kurum kabulü değildir.

**Genel hedef açık kalır:** resmî yayın/değişiklik zinciri kabul edilmeli, yalnız kanıtlanan hükümlerin tarih aralığı ayrı korpus kimliğiyle genişletilmeli ve o değişiklikten sonra temiz paket kabulü yapılmalıdır. Gerçek kurum başarımı ve bağımsız hukuk yeterliliği mevcut olmayan etiket/uzman verisiyle doldurulmaz.
