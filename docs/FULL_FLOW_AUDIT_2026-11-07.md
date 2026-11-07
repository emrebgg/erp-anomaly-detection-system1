# Başlık ve genel özet için yeniden uçtan uca denetim

7 Kasım 2026. **1.18.1 işlevsel kabulü tamamlandı.** Kullanıcının son genel özetindeki bütün zincir, temiz Windows paketinde gerçek dosya yükleme ve gerçek yerel LLM ile çalıştırıldı. Gerçek kurum veya bağımsız hukuki doğruluk başarımı ölçülmedi. Aşağıdaki ilk bölümler ara denetimi kaydeder; son kabul bu belgenin sonundadır.

## Yeni aktarım sınaması

`research_tools/full_flow_fixtures.py`, önceki hazır uygulama örneklerini kullanmadan kurgusal satın alma dosyaları üretir. `user_supplied` alanı gerçek yükleme yolunu sınamak içindir; kayıtlar bütünüyle sentetiktir, gerçek kurum başarısı sayılmaz. Alıcı, tedarikçi ve bütün belge kimlikleri TEST/UPLOAD adlarını taşır.

Üç güncel sipariş, yedi fatura, on üç ödeme ve yedi kabul kaydı vardır. Bir faturada 100 tutara karşı 200 ödeme; bir süreçte kabul–fatura arasında 20 gün; bir süreçte ödemeden sonra kabul kaydı bulunur. Ayrı geçmiş dosyası 30 öğrenme ve 20 kalibrasyon sürecidir. Beklenen temel sayılar model çıktısından türetilmez.

Gerçek Edge akışında:

- Eksik ödeme durumu bulunan JSON reddedildi.
- Geçerli JSON ve tarih/tutar hücreleri gerçek Excel türünde olan XLSX ayrı yüklendi. Aynı kontrol durumları üretildi.
- Geçmiş JSON ve XLSX ayrı yüklendi; aynı özellik/ML puanları alındı. Hazır örneğe özel geçmiş düğmesi kullanılmadı.
- Kayıt kuralı, ML, süreç madenciliği ve süreç kuralı için birer gerçek Gemma taslağı üretildi. İki mevzuat bağlantılı, iki yalnız olgusal açıklama aynı incelemede saklandı.
- İki RAG paketi birlikte kaydedildi ve yeniden açıldı. Rapor, tam/kör insan paketi, mobil görünüm ve boş ayrı depoya UI üzerinden yedek yükleme geçti; snapshot aynı kaldı.

İlk koşu Ollama kapalıyken `provider_unavailable`, sıfır model isteği ve boş taslakla durdu; başarı sayılmadı. Hizmet erişilebilir olduğunda dört gerçek üretimli koşu geçti. Kullanıcı ayrıca Ollama'yı açtığını bildirdi. Model hizmeti kullanıcı tarafından kullanılıyor; bu çalışma hizmeti kapatmaz.

## Düzeltilen açıklık sorunları

Model hizmeti kapalıyken kullanıcıya izlenecek yol yeterince görünür değildi. Yeni salt okunur model durum kontrolü, hizmet kapalı / model eksik / doğrulanamadı / kurulu ayrımını yapar. Yalnız yerel model etiketini kontrol eder; açıklama üretmez ve doğruluk onayı vermez. İnceleme ekranı ile yardım bölümü Ollama'yı açma ve durumu yenileme adımını gösterir.

İnceleme ekranı, kayıtlı dosya ve rapor artık çalışmış adımları ve yazılı taslak kapsamını açıkça gösterir. Süreç henüz çalıştırılmamışsa veya geçmiş eklenmemişse ML tamamlanmış sayılmaz. Dört taslak bulunan yedi bulgulu dosya 4/7 diye gösterilir. Kaynaklı ve yalnız olgusal taslak ayrılır. Kaydetmek yalnız mevcut adımları korur.

## Doğrulama durumu

- Model durumunun altı testi geçti; kurulum kontrolü üretim veya kayıt oluşturmadı.
- Süreç RAG ile beraber 25 odak test geçti. Yerel uygulama/model durumu koşusunda 23 test ayrıca geçti; ortak altı test iki kez sayılmaz.
- İki biçimli model paketi ve istemci/sunucu kapsam eşlemesi dahil 28 arayüz sözleşmesi geçti.
- Derleme ve lint geçti; önceki üç Fast Refresh uyarısı sürer.
- Yeni arayüzde kapalı-hizmet mesajı, gerçek erişilebilir model bilgisi, çalıştırılmamış süreç, geçmişsiz ML ve kaydedilmiş 4/7 kapsamı tarayıcıda geçti. Rapor aynı kapsamı gösterdi; bu ek kontrol LLM üretmedi.

Ücretsiz işçi incelemesinin boş başlangıç iddiası doğrulanmadı: yerel API gerçekten `local-empty` öğesini sağlıyor; yeni tarayıcı kontrolü sıfır kayıtla başlat düğmesinin kapalı olduğunu doğruladı. Ayrı geçmiş gereksinimi veri sızıntısını önler; incelenen kayıtlar kendilerinin eğitim verisi yapılmaz. İkinci işçi bağlantı başlatma hatası verdi; inceleme başarısı sayılmadı.

## Son kabul ve düzeltmeler

Son kodda 46 yerel uygulama/süreç/model durumu ve ayrı 114 hazırlama/tespit/RAG testi geçti: **160 farklı Python testi**. Eski uzman paketi 61, süreç 18 ve süreç RAG 28 kontrolü geçti: **107 arayüz sözleşmesi**. Derleme/lint başarılı; önceki üç Fast Refresh uyarısı sürüyor.

| Gereksinim | Temiz 1.18.1 paketindeki son kanıt |
|---|---|
| Kayıt hazırlama | Eksik durumlu JSON reddedildi; güncel JSON/XLSX ayrı yüklendi ve aynı kontrol durumları üretildi. |
| ML ve süreç | Geçmiş JSON/XLSX aynı puanları üretti; 30 öğrenme / 20 ayrı kalibrasyon. Kayıt kuralı, ML, bekleme ve süreç kuralı kökenleri ortak listede ayrıldı. |
| RAG ve LLM | Üç kayıt ve dört süreç bulgusunun yedisinde yedi gerçek Gemma çağrısı kabul edildi. Beş koşullu kaynaklı, iki yalnız olgusal taslak; 7/7 kapsam ekran ve raporda görüldü. |
| Saklama | İki RAG paketi birlikte saklandı; yeniden açma, rapor, tam/kör insan dosyası, mobil görünüm ve boş ayrı depoya UI yedek geri yükleme geçti. Snapshot birebir aynı kaldı. |
| Yeniden inceleme | Geçmiş, kalibrasyon ve bildirilen iş akışı korundu; açık yeniden hesaplama aynı süreç sonucunu üretti. Eski LLM metni taşınmadı, eski snapshot değişmedi. Yeni inceleme boş başladı; yeni dosya eski geçmişi temizledi. |
| Büyük insan dosyası | 2.198.793 baytlık dosya gerçek paket arayüzünde açıldı, yedi bulgu gösterildi; sentetik görüş indirilirken özgün sonuç/kanıt/özet değişmedi. Sunucuya yazma veya model isteği yapılmadı. |

“Kayıtları yeniden incele” geçmiş girdilerini düşürüyordu; bu düzeltildi. Yeni dosyaya önceki geçici geçmişin sızması da engellendi. Aynı başlıklı açıklama seçenekleri kayıt/sipariş kimliğiyle ayrıldı.

Yedi açıklamaya bir başarısız yeniden deneme eklenmesi, tam insan dosyasını eski 2 MiB sınırının üstüne çıkardı. Yerel biçimin sınırı 8 MiB oldu; eski araştırma biçimi 2 MiB kalır. Yinelenen alan, sonlu sayı, derinlik ve alan sayısı kontrolleri korunur. Büyük dosya sınamasındaki ek hizmet yokluğu taklittir; sıfır yeni model çağrısıyla yedi gerçek kabul metni korunur. Sentetik form doldurma uzman görüşü sayılmaz.

Önceki yedi taslaklı koşu, son yedek sayımı beklentisinde durdu: test metadata çatışmasını toplamdan dışlamıştı. Ürün eski dosyayı koruyordu. Toplam yeni + mevcut + çatışma olarak düzeltildi; son temiz paket koşusu bütün zinciri geçti. Başarısızlık özeti korunur. Son ücretsiz işçi incelemesi de 180 saniyede zaman aşımına uğradı; bağımsız inceleme başarısı sayılmadı. Ücretli işçi kullanılmadı.

Son arşiv: `output/local-build/releases/Satinalma-1.18.1-20261107-ready.zip`. **377.146.156 bayt, 7.801 doğrulanmış dosya**. SHA-256: `57cc421eabb6d9a8c24d582998102f9c1fc12ffe358831c0de3a17836644c88e`. Kullanıcı veritabanı veya manifest dışı dosya yoktur. Kendi Python 3.14.10 ortamında yeni hesap, son yedek ve eski 1.17 snapshot uyumu geçti. İlk paket denemesinde kullanım belgesinin sonraki bölümünde eski 2 MiB ifadesi bulundu; belge düzeltildi ve `ready` adıyla yeni arşiv oluşturuldu. Dağıtım için doğrulanan arşiv yukarıdakidir; önceki arşivler değiştirilmedi.

Test depoları `output/tests` altındadır. Kurulu kullanıcı uygulaması/deposu yükseltilmedi veya değiştirilmedi; kullanıcının Ollama hizmeti kapatılmadı. Model kurulumu ZIP'e dahil değildir. Seçili resmî mevzuat havuzu bütün hükümleri kapsamaz. Gerçek kurum precision/recall, bağımsız getirim başarımı ve uzman gerekçe yeterliliği ölçülmedi. Mekanik kabul anlam/hukuk doğruluğu veya nedenin kanıtı değildir; yeterli dayanak yoksa eksik bilgi açık kalır ve anomali ihlal sayılmaz. İş analisti onayından yazılım önerisi üretimi son özette yer almadığından kabul şartı değildir.

[Dondurulmuş dosyalar, ham model makbuzları ve tekrar doğrulama](benchmarks/procurement_full_flow_v1/README.md).
