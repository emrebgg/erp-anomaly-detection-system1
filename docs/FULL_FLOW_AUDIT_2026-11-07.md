# Başlık ve genel özet için yeniden uçtan uca denetim

7 Kasım 2026. Kullanıcı, uygulamanın bütün akışı karşıladığından emin olunana kadar geliştirmeyi sürdürmeyi istedi. 1.18.0 işlevsel kabulü yeni denetimin yerine geçmez. 1.18.1 geliştirme kodu üzerinde çalışma sürüyor; son Windows paketi henüz yenilenmedi.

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

Sıradaki kabul: dosyadaki bütün bulgularda açıklama kapsamı, aynı başlıklı bulguların ayırt edilebilmesi, yeniden incelemede geçmiş/kalibrasyon girdileri ve son sürümün temiz Windows paketi. Hedef aktif; yeni denetim tamamlandı sayılmaz.
