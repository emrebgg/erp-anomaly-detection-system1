# ERP Satın Alma Süreçlerinde Mevzuat Destekli Anomali Analizi

**Kullanıcı paketi: Cerno 1.20.6 (16 Aralık 2026 arayüzü) · Windows x64 · Tek bilgisayarda yerel kullanım**

[Windows ZIP paketini açın](output/local-build/releases/Cerno-1.20.6-20261216-ui.zip). ZIP'in tamamını normal bir klasöre çıkarın. Açık eski sürüm varsa kendi **Durdur.cmd** dosyasıyla kapatın; yeni klasörde **Baslat.cmd** dosyasını açın. Python veya Node kurmanız gerekmez.

## İlk inceleme

1. Başlangıç ekranından **Boş Excel şablonunu indirin**. Sipariş, fatura, ödeme ve kabul kayıtlarını ilgili sayfalara aktarın; kimlik bağlantılarını koruyun. Dosya en fazla 1 MB olabilir.
2. Sol menüde **İnceleme → Satın alma → Dosya yükle → İncelemeyi başlat** yolunu izleyin. Kurum kapsamını ve gerçek işlem tarihlerini belirtin. Eksik bilgileri tahmin etmeyin.
3. **Süreç ve ML incelemesi** bölümünde sıra, tekrar ve beklemeleri inceleyin. ML için ayrı geçmiş dosyası, kalibrasyon başlangıcı ve yeterli öğrenme/kalibrasyon kaydı gerekir. Geçmiş yoksa kayıt ve süreç kuralları kullanılabilir; ML çalıştırılmış sayılmaz.
4. Yazılı açıklama için Ollama ve `gemma4:12b-it-q4_K_M` ayrıca kurulmalıdır. **Yardım ve yedek → yerel model** bölümünden bağlantıyı kontrol edin. Bu bilgisayarda yedi gerçek açıklama **düşük bellek seçeneğiyle** doğrulandı. Standart üretim tamamlanmazsa bu seçeneği kullanın. Model olmadan kayıt/süreç hesaplarıyla çalışabilirsiniz.
5. İncelemeye ad verip **İncelemeyi kaydet** düğmesine basın. Kayıtlı dosyadan rapor alın; **Yardım ve yedek → Yedek indir** ile yedeğinizi saklayın. Kaydedilmemiş çalışma sayfa yenilenince kaybolur. İş bitince **Durdur.cmd** dosyasını açın.

Örnek dosyalar öğrenmek içindir ve sentetiktir. Kendi dosyanızı yüklemeden önce şablondaki alan açıklamalarını inceleyin. Ayrıntılar, ZIP'in içindeki **KULLANIM.md** dosyasındadır.

Sol menüde iki bölüm vardır: **İnceleme** günlük denetim içindir; **Araştırma** (varsayılan olarak kapalı) tez ölçümlerini, veri kütüphanesini ve sunum ekranlarını toplar. Araştırma özetine menüden veya `g a` kısayoluyla ulaşabilirsiniz.

Yıllık alım ekranında hatalı dosya veya yanlış kayıt bağlantısı mevcut çalışmayı silmez. Geçerli yeni kayıtlar doğrulandıktan sonra kaydedilmemiş çalışmanın değiştirilmesi için onay istenir. İptal ederseniz önceki çalışma korunur.

## Sonuçları nasıl kullanmalısınız?

Uygulama inceleme adaylarını, kaynak kayıtları, hesapları ve eksik dayanakları gösterir. Anomali kesin mevzuat ihlali değildir; model metni hukuk onayı sayılmaz. Bulguları asıl belgelerle karşılaştırın.

Mevzuat yalnız doğrulanmış seçili kurum/işlem/tarih aralıklarıyla kullanılır. Bu pakette hükme göre 1 veya 3 Kasım 2026 son sınırları korunur. Daha sonraki işlemler için güncel hukuk varsayılmaz; gerçek işlem tarihini değiştirmeyin. Dayanak eksikse uygulama bunu belirtir; süreç açıklaması yalnız olgusal olabilir.

Kullanıcının son talimatına göre erişilemeyen güncel resmî yayın zinciri ile mevcut olmayan gerçek kurum/bağımsız uzman ölçümleri bu teslimde ertelendi. Bu işler doğrulanmış gibi gösterilmedi; uygulamanın tarih/kapsam ve kanıt kontrolleri korunuyor. [Teslim kabulü ve ertelenen işler](docs/DELIVERY_ACCEPTANCE_2026-11-07.md).

Paket boyutu: 515.361.982 bayt. SHA-256: `501e9a23c95c97c0a1853971b3bc3f77f549883246495bdb826b3fb60cc53cc9`.
