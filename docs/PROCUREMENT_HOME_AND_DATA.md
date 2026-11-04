# Ana ekran, önceki model sonuçları ve tam kayıt erişimi

1 Kasım 2026. [Ana ekran](http://127.0.0.1:8775/) artık veri kaynaklarını ve doğrulanmış V1/V2/V3 sonuçlarını gösterir. [Satın alma incelemesi](http://127.0.0.1:8775/satin-alma-inceleme) ayrı, iki adımlı akış olarak korunur. Menü: Genel bakış, İnceleme, Veri aktarımı, Mevzuat. Diğer deneyler Çalışmalar üzerinden ve ana ekrandaki araştırma bağlantısından açılır.

## Görünür ve erişilebilir veri kapsamı

İnceleme ekranındaki 12 çalışma örneği toplam veri sayısı değildir. Bu turdaki artış, mevcut büyük test gruplarına ana akıştan erişilebilmesidir:

| Kaynak | Mevcut kapsam | Kayıt niteliği |
| --- | ---: | --- |
| SynB2B · V3 test | 500.000 fatura, 5 test grubu | Sentetik fatura işlemleri |
| FinRCA · V3 test | 11.250 vaka, 5 test grubu | Birincil kaydı verilen sentetik finans vakaları |
| BPI Challenge 2019 | 76.349 sipariş, 251.734 kalem, 1.595.923 olay | Gerçek açık satın alma süreci; CC BY 4.0 |

Fatura, vaka ve süreç olayları farklı birimlerdir; birleştirilmiş kayıt toplamı veya ortak başarı oranı hesaplanmaz. V1/V2/V3 kayıt sayıları da sürümler arasında toplanmaz. Eğitim, kalibrasyon ve test görevleri birbirine karıştırılmaz. BPI ham dosyasının önceden sabitlenmiş tam özeti doğrulanır; FinRCA bütün bir şirket defterini sıfırdan tarama görevi sayılmaz. Hiçbir kaynak Türk hastane mevzuatı ihlal etiketi taşıyor gibi gösterilmez.

Ana ekrandaki model sayıları kilitli V3 test raporundandır. Tahmin dosyaları açılırken yayınlanan tahmin kilidi, dosya özeti, kayıt sayısı, kimlikler ve olasılıklar ayrıca denetlenir. Dosya yoksa kayıt açma bağlantısı verilmez; metaveri bozuksa sayılar ve ölçümler korunmuş gibi gösterilmez.

## Önceki sonuçlar

Değerler kodda sabit yüzdeler olarak yazılmadı; her deneyin kendi doğrulayıcısından ve yayınlanmış raporundan okunur. Aşağıdaki precision/recall değerleri test grupları ve üç eğitim tohumu ortalamasıdır. Sayılar yuvarlanmıştır.

| Deney | Kaynak | Test kaydı | Precision | Recall |
| --- | --- | ---: | ---: | ---: |
| V1 | SynB2B | 200.000 | %90,68 | %66,50 |
| V1 | FinRCA | 4.500 | %96,48 | %98,31 |
| V2 | SynB2B | 500.000 | %92,11 | %75,70 |
| V2 | FinRCA | 11.250 | %93,20 | %99,85 |
| V3 | SynB2B | 500.000 | %92,39 | %73,70 |
| V3 | FinRCA | 11.250 | %92,26 | %99,89 |

Kaynaklar: [V1 raporu](benchmarks/payables_model_v1/report.json), [V2 raporu](benchmarks/payables_model_v2/report.json), [V3 raporu](benchmarks/payables_model_v3/report.json). V3 finans satırı, korunan V2 finans modelinin **yeni V3 test gruplarındaki** sonucudur. Model kuyruğu görüntülenen eğitim tohumu 11'in kilitli tahminlerini kullanır; tabloda üç tohum ortalaması gösterilir.

Sürümler farklı test gruplarında ölçüldü. Bu tablo eşleştirilmiş gelişim/üstünlük testi değildir. Adayların `promoted=false` durumu korunur. Gerçek hastane, gerçek kurum genellemesi veya hukuki gerekçe doğruluğu ölçülmüş sayılmaz. Önceki modellerin ağırlıkları, eşikleri ve yayınlanmış ölçümleri değiştirilmedi.

## Giderilen erişim ve arayüz sorunları

- Eski veri sayfası sentetik veri için sayı göstermiyordu. Ana ekran ve veri sayfası artık SynB2B ve FinRCA hacmini ayrı gösterir; doğrulama gerçek rapor durumuna bağlıdır.
- Kayıt listesi yalnız alarm görünümüyle açılıyordu. **Tüm kayıtlar, alarm verenler, alarm vermeyenler**, modelin önerdiği sınıf, test grubu ve kimlik araması kullanılabilir. Kimlik araması düz metindir; düzenli ifade çalıştırılmaz. Değerlendiricinin doğru/yanlış alarm ve gerçek sınıf filtreleri operasyonel listeye taşınmaz.
- Önceki 10.000 sayfa sınırı, 20 kayıtlık sayfalarda 500.000 faturanın sonuna ulaşmayı engelliyordu. Sayfa boyutu 10/20/50, sayfaya gitme ve tam kapsama uygun sınır eklendi. Geçersiz son sayfa sessizce boş gösterilmez; ilk sayfaya dönüş sunulur.
- Kaynak, filtre, sayfa ve boyut URL'de tutulur. Kaynak/filtre değişince sayfa sıfırlanır. Yanıtın kaynak, filtre, sayfa, satır sayısı ve kayıt kimlikleri istekle uyuşmuyorsa liste gösterilmez. Cevap etiketi taşıyan satır da reddedilir.
- Operasyonel liste, sadece kilitli tahmin kolonlarını okur; yayıncı cevap dosyalarını okumaz. Filtreleme değerlendirme etiketlerine bağlı değildir. Ana ekranın toplu metrikleri ayrı değerlendirme raporlarından gelir ve LLM girdisi yapılmaz.
- Büyük tahmin dosyaları ilk kullanımda doğrulanıp çözülür; sonraki sayfalarda aynı dizin kullanılır. Dosya izi veya kilit değişince eski önbellek kullanılmaz. Metaveri ve kod doğrulaması önbellek isabetinde de sürer. Yerel tek süreç ölçümünde SynB2B ilk açılışı 1,87 saniye, sonraki erişim 0,03 saniyeydi; bunlar donanım/önbellek koşullarına bağlı gözlemlerdir, servis garantisi değildir.
- Genel hata metni, her 503 yanıtını dosya yokluğu olarak tanımlamıyor. Kullanıcıya anlaşılır yeniden deneme ve filtre sıfırlama yolları veriliyor.

## Doğrulama

- **332 Python testi geçti.** Yeni 29 test; tam tahmin listesi, arama, sayfalama, önbellek bozulması, cevap etiketi sınırı, eski raporların kapsamı ve ana ekran API'sini kapsar. Kayıt: `output/tests/procurement-home.xml`.
- Mevcut 67 sentetik satın alma senaryosunda **136 kontrol ve 18 kaynak/tarih/kapsam beklentisi** tekrar karşılandı; girdiler ve etiketler değişmedi. Yeni kodla eşleşen rapor özeti ayrıca sabitlendi.
- Web üretim derlemesi ve lint geçti. Üç eski ortak bileşen uyarısı sürer; yeni uyarı yok.
- Gerçek Edge ve gerçek API ile ana ekranın altı sonuç satırı, 500.000/11.250 kaynak sayıları, SynB2B 25.000'inci sayfa, kaynak değiştirme, boş arama, 50 satır, modele bağlı kayıt aktarımı ve inceleme akışı geçti. Yanlış kaynak/sayfa/cevap etiketi ile bozuk hukuki köken veya tutarsız ana ekran sayıları reddedildi.
- Mevcut satın alma tarayıcı akışı da geçti. 390 pikselde ana ekran ve kayıt taramasında sayfa dışına yatay taşma ve tarayıcı hatası yok; sonuç tablosu kendi alanında kaydırılır.
- Normal/alarm vermeyen SynB2B ve FinRCA kayıtları da canlı API'de belge incelemesine aktarıldı; özgün alarm durumu ve bilinmeyen ülke kapsamı korundu.

Tekrar çalıştırma: `cd web`, `npm run build`, `npm run lint`, `npm run smoke:procurement-home -- http://127.0.0.1:8775`, `npm run smoke:procurement -- http://127.0.0.1:8775`.

Ücretsiz OpenCode incelemesi erişim sorunlarını belirlemede, ayrı bir çalışan 13 tarama testini hazırlamada kullanıldı; sonuçlar ana oturumda kontrol edildi. İlk envanter çalışanı başlatılamadı, başarılı iş sayılmadı; rapor ve sayılar ana oturumda doğrudan doğrulandı. Ücretli modele geçilmedi.

## Kalan veri açığı

Asıl eksik, daha fazla sentetik satırdan ziyade **gerçek kurumun satın alma belgeleri ve bağımsız uzman tarafından verilmiş hukuki değerlendirme etiketleridir**. Kimlikten arındırılmış kurum kayıtları, asıl belge referansları ve geliştirmeden ayrı uzman değerlendirme grubu gerçek pilotun sonraki adımıdır. 5018 m.33'ün 2026 güncel değişiklik zinciri ve LLM gerekçelerinin anlamsal/hukuki uzman doğrulaması açık kalır. Yeni ana ekran bu eksikleri başarı ölçülmüş gibi göstermiyor.
