# Madde bazında LLM gerekçesi — 1.11.0

Önceki sürümün gerçek fazla ödeme çıktısı, avans/mahsup alternatiflerinin **dışlanmamasını** aykırılık şüphesine bağlayabiliyordu. Kaynaklı uygulama açıklaması alternatiflerin dışlanmasını gerektiriyordu. Aynı metin iki dayanağa bağlıydı ve model madde numarasını yazamadığında bozuk atıf üretebiliyordu. Bu örnek geliştirici incelemesidir; bağımsız hukuk değerlendirmesi veya genel hata oranı değildir.

## Değişiklik

Her istek artık tek bulgu ve tek izinli mevzuat dayanağı taşır. İstek ve kayıt, seçili `argument_id` ile bağlanır. Aynı bulgunun iki dayanağı iki ayrı taslak olarak korunur; birindeki başarısız deneme diğerini silmez. Yabancı bulgu/dayanak kimliği model çağrılmadan reddedilir.

Modelin koşullu açıklaması, bütün belirtilen koşulların asıl belgelerle doğrulanmasına bağlı sabit bir başlangıç kullanır. Model sayısal madde atfı yerine tek `[[DAYANAK]]` etiketi üretir. Ekran ve rapor etiketi seçili resmî kaynak adı ve maddesiyle doldurur; ham yanıt etiketiyle birlikte aynen saklanır. Kaynak adı modelin serbest hukuk atfı değildir. Her taslağın üstünde uygulamanın o dayanağa ait kaynaklı koşul açıklaması ayrıca gösterilir. Model metni ile bu açıklamanın kökeni ayrıdır; başarısız üretimde kaynaklı koşullar modele yazdırılmış gibi sunulmaz.

Avans/mahsup koşulunu ters kuran belirli olumsuzlama örüntüleri, tıbbi ürün üst verisinden kesin kapsam dışlaması, bozuk madde atıfları ve etikete bağlanmayan bazı mevzuat adları ayrıca reddedilir. Metindeki “maddeler” ürün/malzeme anlamında kullanılabilir; “tebliğ” isteklinin bilgilendirilmesi anlamında kullanılabilir. Bu sözcükler tek başına hata sayılmaz.

Bu sınırlı denetimler bütün anlam hatalarını yakalamaz. Doğru etiket, doğru ilişkilendirme veya sayısal bilginin uygulamadan gelmesi, hukuki yeterlilik onayı değildir. Model metni hâlâ inceleme taslağıdır; kayıtta `legal_validation`, `semantic_validation` ve model kökeninin imzayla doğrulanması `false` kalır. Başka yazımla kurulmuş ters koşullar veya başka anlam hataları kalabilir.

## Eski kayıtlar

1.10.0'ın 162 dosyalık özgün uygulama kaynağı, doğrulanmış Windows paketinden donduruldu. Arşiv SHA-256: `19aedfbe691d9001f47b826559863b357557a156bedf724179f3d71d334c7289`; motor: `c48403e0388503b690a56d00e8e1b963613a3c76b8c01152c1b69c46b5dc5b30`.

Eski çok dayanaklı V1 metinleri değiştirilmez. Kendi motorlarıyla kayıt/rapor/yedek denetiminden geçer ve eski sürüm bildirimiyle açılır. Yeni madde bazlı metin için girdiler yeniden incelenir. Uyumluluk testlerinde, eski sözleşmenin kabul ettiği sentetik bir ters koşul da aynen korunur; bu bir hukuk etiketi veya yeni sürümün kabul ettiği metin değildir.

## Doğrulama ve sınırlar

İlk geliştirme denemelerinde bozuk kısaltma ve tıbbi kapsam anlatımı ayrıca görüldü. Etiketle bağlama öncesi üretilen çıktılar ve sonraki zaman aşımı kayıtları `output/goal-provision-drafts-v2` altında tutulur. Başarısız veya kabul edilmemiş deneme model başarısı sayılmaz. Küçük sağlayıcı tanı çağrısı tam gerekçe üretimi olarak sayılmaz. Geniş testin ilk koşusu yeni atıf biçimi düzeltmesi için kesildi ve başarılı test koşusu olarak sunulmaz.

Sunucu odak testleri ve gerçek TypeScript sözleşme denetimleri; tek madde bağı, iki taslağın ayrı kalması, ham yanıt/kaynak eşleşmesi, model etiketi ile görünen atfın bağı ve dört alanın eski V1 kayıtlarını kapsar. Kontrollü Edge sağlayıcısı gerçek LLM çağrısı olarak sayılmaz. Model açıklaması için insan görüşü alanları boş başlar; testte girilen puanlar sentetiktir.

Yeni mevzuat paketi veya hukuki tarih genişletmesi yapılmadı. [5 Kasım kaynak gözlemi](PROCUREMENT_SOURCE_OBSERVATION_2026-11-05.md) aynı dokuz resmî belgeyi buldu; eksik yayın geçmişini tamamlamış sayılmadı. Gerçek kurum verisi ve bağımsız gerekçe yeterliliği değerlendirmesi eksikliği sürer.

## Son teknik kabul

- Son geniş koşuda 1.036 satın alma testi geçti (1.399,76 saniye). Dar koşular bu toplama eklenmedi. Kesilmiş ilk koşu başarılı sayılmadı.
- Gerçek TypeScript kitaplıklarıyla 101 sözleşme kontrolü, dört alana ait dokuz alan/sürüm fikstüründe geçti. V1'in çok dayanaklı özgün metni ile V2'nin tek dayanaklı etiket bağlaması ayrı denetlendi. Eski sözleşme kontrolündeki sentetik ters koşul yeni sürümde üretilmiş doğru metin olarak sayılmadı.
- Kontrollü Edge akışında üç sahte sağlayıcı isteğiyle kayıt yarışı, eski görüntünün korunması, iki maddenin ayrı kalması, görünür koşullar, atfın kaynak kaydından doldurulması, ham üretim kaydı, rapor, gizli/tam dışa aktarım ve insan puanı geçti. 390 px görünümde yatay taşma ve tarayıcı hatası yoktu. Bu kontrol gerçek LLM üretimi değildir.
- Son Windows paketinde dört özgün V1 ve bir V2 sentetik dosya karma yedekten geri yüklendi. Beş özgün sonuç değişmedi; beş rapor açıldı. Paket arayüzünde eski metnin özgün gösterimi ile yeni etiketin doğru kaynaktan doldurulması ayrıca geçti.
- Yeni atıf biçimiyle gerçek yerel modelin iki geliştirme çağrısı zaman sınırını aştı; tamamlanmış yeni gerekçe üretimi doğrulanmış sayılmaz. Küçük JSON tanı çağrısı altı çıktı tokeniyle yanıt verdi; ölçülen üretim yaklaşık 0,71 token/s idi. Tek çıktı tokeniyle yapılan iki biçim tanısı da zaman aşımına uğradı. Bu gözlemler bir biçimin diğerinden hatalı olduğunu veya tek bir kök nedeni kanıtlamaz. Kaynak kullanımı değişebildiği için gerçek üretim tekrar doğrulaması açıktır.
- Derleme geçti; yalnız mevcut üç hızlı yenileme uyarısı kaldı. ZIP'in 4.801 dosyası temiz klasörde doğrulandı; 245 kaynak/arayüz dosyası çalışma alanıyla aynıydı. Paket kullanıcı verisi içermez.
- Çalışan sürüm 1.11.0, kaynak durumu 30/30. Kullanıcının bir kaydı için yükseltme öncesi yedek alındı; `cases` ve `events` tabloları, özgün sonuç, notlar ve geçmiş değişmedi. Eski rapor açıldı; test kayıtları kullanıcı klasörüne eklenmedi.

[Windows 1.11.0 paketi](../output/releases/2026-11-05/final/satinalma-inceleme-windows-x64-1.11.0.zip). ZIP SHA-256: `95baf86af7ae8c586986d73bedb7254159ee0baf4fb7149a81dfa27b5aea9228`. Motor: `6af5843860c914c7dac473734dfbb08fb565b1d6cd98d5255a21f9b55990aefe`. Derleme: `0c05172e517139a0b5aa6ea28a384a1baaa7ee9a15936ab34661174f6684f266`.

Kanıtlar: `output/goal-provision-drafts-v2/acceptance-final.json`. Bu teknik kabul, başlığın bütünüyle tamamlandığı veya yeni serbest metnin hukuki doğruluğunun ölçüldüğü anlamına gelmez.
