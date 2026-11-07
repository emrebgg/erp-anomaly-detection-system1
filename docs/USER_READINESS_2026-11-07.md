# Başlık, kapsam ve kullanıcı paketi · 1.20.2

Bu belge 1.20.2'nin özgün kabulünü kaydeder. Güncel kullanıcı teslimi, yıllık alım taslağı korumasını ekleyen [1.20.3 kabul kaydıdır](DELIVERY_ACCEPTANCE_2026-11-07.md). Aşağıdaki paket kimliği ve deneyler kendi sürümlerine aittir.

7 Kasım 2026. Projenin başlığı **ERP Satın Alma Süreçlerinde Mevzuat Destekli Anomali Analizi** olarak korunur. Başlık, [son genel özetteki](PROJECT_SCOPE.md) işlevleri karşılar. Önceki muhasebe, kart ve satış deneyleri araştırma arşividir; onların başarı sayıları bu kullanıcı paketinin başarısı değildir.

| Başlığın gerektirdiği iş | Kullanıcının izleyeceği yol | Doğrulama sınırı |
|---|---|---|
| ERP kayıtlarını hazırlama | Boş Excel şablonu veya JSON → dosya önizleme → kurum, kapsam ve gerçek işlem tarihleri | Genel aktarım şeması; belirli bir kurumun canlı ERP bağlantısı veya kayıt tamlığı doğrulanmadı |
| Anomali analizi | Kayıt kuralları → ayrı geçmiş ve kalibrasyonla ML | Bulgu, inceleme adayıdır; gerçek kurum yanlış alarm/kaçırma oranı ölçülmedi |
| Satın alma süreçlerini inceleme | Bağlı olaylarda sıra, tekrar, bekleme ve bildirilen iş akışı | Aynı gün sıra belirsizliği korunur; istatistiksel eşik hukuki süre değildir |
| Mevzuat desteği | Bulgu sorgusundan özgün hüküm parçaları → kurum/işlem/bütün tarihler için uygunluk kapıları | Yalnız seçili hükümler; doğrulanmış aralık dışına güncel hukuk varsayılmaz |
| Kanıta dayalı açıklama | Yerel Ollama/Gemma ile kaynaklı veya yalnız olgusal açıklama | Model ayrıca kurulur; başarısız deneme saklanır, anlam/hukuk doğruluğu otomatik onaylanmaz |
| Tekrar incelenebilir sonuç | Kaydet → not/durum → rapor → tam/kör değerlendirme dosyası → yedek ve geri dönüş | Tek bilgisayarda kullanım; not adı kimlik doğrulaması değildir |

Yeni kullanıcı, Başlangıç ekranından doğrudan boş şablonu indirebilir; süreç/ML ve yerel model gereksinimlerini, kaydetme/yedekleme adımlarını ve mevzuat sınırlarını görebilir. [Kullanım kılavuzu](../KULLANIM.md) artık sürüm geçmişinden önce bu adımlarla başlar. Kapsam belgesindeki eski “güncel” sürüm ifadeleri tarihsel olarak işaretlendi.

Gerçek denemede bulunan kusur: RAG paneli her yeni oturum kimliğinde yeniden kurulunca düşük bellek seçimi sıfırlanıyordu. Tercihler artık inceleme çalışma alanında korunur. Panelin oturum kimliğine bağlı yeniden kurulması ve eski istek iptali sürer; yeni inceleme/aktarımda tercihler, değişen süreç hesabında süreç tercihi sıfırlanır. Yedi kontrollü yanıtla seçim ve yeni incelemede sıfırlama tarayıcıdan sınandı. Bu regresyon sunucusu açıkça sahte model yanıtları kullanır; gerçek model veya hukuki doğruluk başarısı sayılmaz.

Eski hesaplama/Türkçe arama bağımlılığı arşivi ve dış hızlandırıcıdan yalıtılmış tarihsel okuyucu bu dağıtıma alındı. Hesaplama, korpus ve RAG politikaları önceki kabul paketiyle aynıdır; 33 bağımlılık paketi sürüm ve tekerlek özetiyle eşleşir. Son ZIP'in 7.854 üyesi doğrulanıp temiz klasöre çıkarıldı; 308 kaynak/arşiv/ekran dosyası çalışma ağacıyla karşılaştırıldı. Kullanıcı veritabanı pakette yoktur.

Paket: [Windows x64 ZIP](../output/local-build/releases/Satinalma-1.20.2-20261107-user.zip), 423.793.235 bayt; SHA-256 `a4f951bf374261176a20b021fec1c3ae99755b641844c0455908086c4ea0532b`.

Son ZIP'in kendi Başlat dosyası, boş deneme deposu ve Edge ile şablon, Excel aktarımı, açık kaydetme, not, rapor, yedek birleştirme, bozuk yedek ve mobil akışları geçti. Önceki yedi gerçek açıklamalı kayıt/yedek ve 1.17 dosyası, paket Python ortamında özgün içerikle açıldı; bu tekrar yeni model çağrısı yapmadı. Kanıtlar ve son koşu sonuçları [kabul kaydındadır](benchmarks/procurement_user_readiness_v1/README.md).

Son pakette ayrıca JSON/XLSX → ayrı geçmiş/ML/süreç → **yedi gerçek yerel LLM açıklaması** → kayıt/rapor/tam-kör değerlendirme dosyası/yedekten dönüş geçti. Bu bilgisayarda kabul **düşük bellek seçeneğiyle** yapıldı ve tercih sonraki bulgularda korundu. Önceki standart profil hataları ve doğrudan zaman aşımı kaydı saklandı; başarılı yedi açıklamanın beşi kaynaklı, ikisi yalnız olgusaldır. Bu adımda toplam 11 gerçek deneme, 8 kabul ve 3 başarısızlık vardır; önceki kayıtların tekrarı ve sahte sağlayıcı kontrolü bu sayılara eklenmez.

**Son kullanıcı talimatıyla teslim:** Önceki yönergede kaynak engeli nedeniyle genel hedef tamamlanmamıştı. Kullanıcı artık engellenmiş işlerde durmak yerine ilerlemeyi istedi. [Güncel 1.20.3 teslim kabulünde](DELIVERY_ACCEPTANCE_2026-11-07.md) erişilemeyen yayın zinciri ve mevcut olmayan bağımsız veri/uzman ölçümleri açıkça ertelendi. Bu işler doğrulanmış sayılmaz. Kaynak tarihleri genişletilmez; hükme göre 1–3 Kasım son sınırları ve aralık dışında çekimserlik korunur. Önceki donmuş kabul/engel kayıtları kendi tarih ve talimat bağlamında aynen saklanır.
