# Bağlı ERP kayıtlarında süreç ve yerel ML incelemesi

6 Kasım 2026 · geliştirme sürümü 1.17.0. Kaynak commit: `c4b1216`.

Satın alma incelemesine isteğe bağlı süreç analizi eklendi. Kayıt kuralları, bildirilen iş akışı kuralları, ML ve süreç madenciliği bulguları aynı listede, ayrı yöntem etiketleriyle görünür. Her bulgu kaynak olayları, özgün kayıtları ve hesabıyla saklanır. Bu sürüm yeni süreç bulgularını henüz RAG–LLM açıklamasına bağlamaz; mevcut kayıt bulgularının RAG akışı korunur.

## Süreç ve sıra

Süreç kimliği, mevcut şemadaki benzersiz sipariş kimliğidir. Fatura yalnız açık sipariş bağı ve eşleşen alıcı/tedarikçiyle; ödeme bağlı fatura üzerinden; kabul açık sipariş bağıyla eklenir. Bilinmeyen bağlantılar tahmin edilmez, ayrı listelenir. Siparişin varsa onay ve fiyat araştırması tarihleri de olaydır.

Takvim günü hassasiyeti korunur. Aynı gün olayları tek gruptur; dosya satırı veya kimlik sırası, işlem sırası sayılmaz. Komşu gün grupları arasındaki beklemeler hesaplanır; aynı gündeki bütün olayların birbirine belge düzeyinde bağlı olduğu iddia edilmez. Tekrar sayıları betimseldir; taksit ve kısmi kabul tek başına hata sayılmaz.

Kullanıcı üç ilk-aşama beklentisini bildirebilir: sipariş–fatura, kabul–kesin ödeme ve fatura–kesin ödeme. Bunlar mevzuat kuralı değildir. Aynı gün sıra belirsiz; eksik geçmişte aşama yokluğu kanıt eksiktir. Birden fazla kabul veya ödeme varsa ilk kabulün ilk ödemeden önce olması bütün belge eşleştirmelerini doğrulamaz. Avans, iptal, ters veya karmaşık izde kesin sıra değerlendirmesi yapılmaz.

## Geçmişten öğrenme

Mevcut araştırma/BPI ağırlıkları kullanıcı kayıtlarına aktarılmaz. İsteğe bağlı JSON/XLSX geçmiş dosyası, mevcut satın alma aktarım doğrulamasından geçer. Kurum türü, ülke ve veri kökeni incelemeyle aynı olmalıdır. Bütün geçmiş süreçler en erken inceleme sürecinden önce tamamlanmış olmalıdır; aynı alıcı/sipariş kimliği iki dosyada kullanılamaz.

Kullanıcının belirttiği kalibrasyon başlangıcından önce tamamlanan süreçler öğrenmeye, bu tarihte veya sonra başlayanlar kalibrasyona girer. Sınırı aşan süreçler çıkarılır. Aynı alıcı, alım yöntemi ve para birimi için en az 20 öğrenme ve 10 kalibrasyon süreci gerekir. Bu sayılar doğruluk garantisi değildir. Aynı fiziksel fatura ailesinin farklı süreç veya dönemlere dağıtılması bağımsız örnek sayısını artırmaz; ilgili süreçler kıyastan çıkarılır. Kimlik, alıcı/tedarikçi/tam fatura numarası/yıldan oluşur; eksik veya değişmiş gerçek kimlik bağımsız doğrulanmış değildir.

Model, 64 ağaçlı Isolation Forest'tır; sabit tohum 2209, tek iş parçacığı. Süre, aşamalar arası gün farkları, aşama sayıları, tekrarlar, kabul varlığı ve aynı güne düşme sayısı kullanılır. İş akışı kutuları özellik değildir. İncelenen kayıtlar eğitime veya kalibrasyona katılmaz. Ayrı kalibrasyon puanlarının yüzde 95 üst niceliği inceleme eşiğidir; eşik kesinlikle aşılırsa aday oluşur. Negatif `score_samples` kullanılır; büyük puan daha sıra dışı demektir. Puan olasılık, hata etiketi veya ihlal kararı değildir.

Her bekleme kenarı için kalibrasyon döneminde süreç başına en büyük gözlem alınır; en az 10 ayrı süreç varsa yüzde 95 eşiği hesaplanır. Bu hesap ML kütüphanesinden ve öğrenme örneği sayısından bağımsızdır. Eşik, hukuki süre değildir. Aynı süreçte ML ve bekleme işareti çıkması iki bağımsız doğrulama sayılmaz.

Tamlığı bildirilmemiş, kapanmamış, avanslı/ters/iptalli, para birimi karışık veya fatura kimliği eksik iz ML kıyasına girmez. Modelin çalışmaması normal sonuç üretmez. Kütüphane yokken kaydedilen başarısız durum, sonradan kütüphane kurulunca başarılı gibi yeniden yorumlanmaz. Önceki geçmişin hatasız olduğu veya etiketli olduğu varsayılmaz.

## Kanıt ve doğrulama

Ek modül kendi politika özetiyle ana analize bağlanır. Kaynak olaylar, geçmiş girdi, öğrenme/kalibrasyon kimlikleri, özellikler, puanlar, nicelik, ağaç ve matris özetleri, tam kütüphane sürümleri kaydedilir. Kaydetmede görüntülenen ek modül özeti eşleşmelidir. Yeniden açma, rapor ve yedek aktarımında hesap tekrar yapılır; yalnız zarf özetini yenilemek değiştirilmiş puanı geçerli yapmaz. Aynı sonuç için aynı kütüphane sürümleri gereklidir; gelecekte algoritma değişirse eski politika ayrıca korunmalıdır.

- 23 süreç/bütünleşme testi geçti. Son örnek-biçimi düzeltmesinden sonra üç API testi ayrıca geçti.
- Yerel uygulama, RAG ve model seçimi için 101 mevcut test geçti. Bu koşu süreç modülünün birim testlerinden ayrıdır.
- Gerçek API ve yerel estimator kullanan 18 arayüz sözleşme kontrolü geçti. Bütün örneklerin arayüz girdi sözleşmesi de denetlenir.
- Derleme ve lint geçti; önceden bulunan üç Fast Refresh uyarısı sürer.
- Edge üzerinde gerçek hesap, ortak bulgu listesi, kaynak bağlantısı, indirme, kaydetme/yeniden açma, rapor ve 390 piksel görünümü geçti. Aynı sentetik örneğin tekrarları bağımsız başarı örnekleri değildir.
- Ücretsiz DeepSeek incelemesi toplandı; son saklama/oturum incelemesinde doğrulanmış ek hata bildirilmedi. İşçi incelemesi uzman veya hukuki doğrulama değildir.
- Önceki RAG yayınının 67 dosyası, 18 pilot makbuzu ve son tarayıcı makbuzu yeniden doğrulandı; yeni LLM çağrısı yapılmadı.

Tarayıcı ilk koşusu yeni örnekteki boş isteğe bağlı alanın arayüz sözleşmesiyle uyuşmadığını yakaladı; örnekler aynı normalleştirmeye alındı. İlk ortak liste koşusu eski derlenmiş ekranı kullandı; güncel kaynaklar yeniden derlenerek son koşu yapıldı. Başarısız kontroller başarı sayılmadı.

[Saklanmış sentetik kanıtlar](benchmarks/procurement_process_v1/README.md). Bütün çalışma ayrı test deposunda yapıldı. Kurulu kullanıcı sürümü yükseltilmedi; yeni Windows paketi bu adımda üretilmedi.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_procurement_process.py tests/test_procurement_process_api.py -q
.\.venv\Scripts\python.exe -m research_tools.verify_procurement_process_receipt docs/benchmarks/procurement_process_v1
cd web
npm run test:process-review
npm run build
npm run smoke:process-review -- http://127.0.0.1:8794
```

Son komut yalnız ayrı test deposunda açılmış yerel hizmette çalıştırılır. LLM çağırmaz. Gerçek kurumda yanlış alarm/kaçırma oranları, bağımsız uzman gerekçe değerlendirmesi ve yeni süreç bulgularının kapsamlı RAG–LLM bağlantısı açık kalır. Hedef tamamlanmış sayılmaz.
