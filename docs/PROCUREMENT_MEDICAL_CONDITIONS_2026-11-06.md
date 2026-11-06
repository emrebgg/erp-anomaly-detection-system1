# 1.13.0 · 22/f için bağımsız koşul bildirimi

6 Kasım 2026. [Yerel uygulama](http://127.0.0.1:8780) 1.13.0'a geçirildi. Bu sürüm, hastane satın alma kaydındaki veri temsilini iyileştirir. Gerçek kurumda anomali başarımı veya LLM gerekçesinin bağımsız hukuki yeterliliği kanıtlanmış değildir. Hedef aktif; tamamlanmadı.

## Değişiklik ve sınır

Önceki `medical_22f_reason` alanı tek gerekçe seçiyordu. “Acil kullanım” seçimi, ekonomik stoklama koşulunun karşılanmadığını göstermez. Yeni akış, 22/f'nin ilk ilaç/aşı/serum/antiserum/kan/kan ürünü grubu için iki koşulu bağımsız kaydeder. Başarısız [koşul grafiği araştırması](PROCUREMENT_CONDITION_GRAPH_2026-11-06.md) uygulamaya alınmadı; modelin serbest metinden çıkardığı koşullar otomatik gerçek sayılmıyor.

- `medical_conditions_recorded`: açık bildirim seçeneği. Varsayılan `false`; eski akış korunur. Kapalıyken yeni alanlara bilinen değer/referans yazılması reddedilir. Arayüzde kapatma işlemi iki değeri `unknown`, iki referansı boş yapar; uyarısı görünür.
- `medical_stocking_condition`: ürün özelliği ve belli sürede kullanılma zorunluluğu nedeniyle stoklamanın ekonomik olmaması. `yes`, `no`, `unknown`.
- `medical_emergency_condition`: acil durumda kullanım. Aynı üç değer; ilk koşuldan bağımsız.
- `medical_stocking_reference`, `medical_emergency_reference`: ilgili bildirimin dayanak referansı. Alanlar içerik doğrulamaz; asıl belge yükleme/okuma veya klinik değerlendirme yapılmaz. LLM paketinde yalnız referansın varlığı/yokluğu gösterilir; serbest referans içeriği prompt'a taşınmaz.

Arayüz ve Excel seçenekleri “Karşılandığı bildirilmiş”, “Karşılanmadığı bildirilmiş”, “Bilinmiyor” adlarını taşır. Açma alanı Excel'de Evet/Hayır; JSON'da gerçek boolean kullanır. Referanslar kanunun ayrıca zorunlu tuttuğu yeni belge koşulu değildir; bu sistemin bildirimi izleyebilmesi için veri yeterliliği kapısıdır.

Uygulama önce mevcut kurum/kapsam/tarih kapılarını uygular. Desteklenen ilk ürün grubunda, bilinen her koşulun referansı mevcutsa:

| Stoklama koşulu | Acil kullanım | Kontrol durumu |
|---|---|---|
| Karşılanmadı | Karşılanmadı | Asıl belge ve alternatif bent incelemesi için aday |
| En az biri karşılandı | Diğeri karşılandı/karşılanmadı/bilinmiyor | Bu dar üst veri kontrolünde işaret yok |
| Karşılandı yok; en az biri bilinmiyor | Diğeri karşılanmadı/bilinmiyor | Kanıt eksik |

Eski seçili `emergency`/`non_stockable` gerekçesi kendi açık `no` bildirimiyle çelişirse, alternatif koşul olumlu olsa da uzlaştırma için kanıt eksikliği döner. Diğer eski gerekçe etiketleri, bu iki koşulun yanlışlığına dönüştürülmez. Farklı 22/f ürün kolları bu iki koşulla dışlanmaz; yeni seçenek açıkken desteklenen grup dışında çekimserlik korunur. “İşaret yok” bütün alımın hukuka uygunluğu değildir. İki olumsuz beyan da aykırılığı kesinleştirmez.

## Doğrulanan davranış

1. Toplam **1.242 farklı ilgili Python testi** son durumunda geçti. İlk tam koşu 1.237 geçti, 1 başarısız, 4 kurulum hatası verdi (1.607,34 sn). Dört eski sürüm testi güncel normalleştirilmiş örneği eski 1.9.3 şemasına gönderiyordu; örnek artık mühürlü eski uygulamanın kendi şemasıyla oluşturuluyor. Diğer test eski 12 örnek sayısını bekliyordu; yeni örnekle 13 ve alanları denetleniyor. Yalnız bu testler düzeltildi: ayrı koşularda 4/4 ve 1/1 geçti. Üretim kodu bu düzeltmeler için değiştirilmedi. Tek seferde temiz 1.242 koşusu iddia edilmez. Üç JUnit dosyası ve test kimliği bazlı birleştirme korunur.
2. Dokuz doğruluk birleşimi, kapsam/tarih, bağımsız referanslar, bilinmeyenler, kapalı seçenek, eski gerekçeyle çelişki, JSON/Excel aktarımı, metin gizliliği, rapor/yedek ve eski motor bütünlüğü sınandı. Yeni şablonun ilk dokuz sütunu ve kayıt sayısı korunur; sipariş sayfası 17 sütun olur. Şablon üretimi tekrarda aynı baytları verir.
3. Arayüz sözleşmesi **318 kontrol / 27 sürüm-alan örneği / dört alan** geçti. Derleme geçti; lint yalnız önceki üç bileşen yenileme uyarısını verdi.
4. Yedi sentetik bağlamda gerçek Gemma taslağı üretildi: ana satın alma, eski tıbbi uyumsuzluk, ihale, sözleşme, yıllık ödenek, yalnız kimlik hükmü ve yeni iki olumsuz koşul örneği. Yedisi `llm_draft` verdi; hesaplanan bulgular değişmedi, kayıt/yeniden açma/rapor ve yedekten dönüş geçti. Süreler inceleme+taslak+kaydetme içindir; saf model performansı sayılmaz. Model seçimi çağrıları da vardır; “yedi toplam model isteği” denmez.
5. Son Windows paketinde ekran üzerinden **bir ek gerçek taslak** üretildi, kaydedildi, raporu alındı. İstek 27,257 sn, 1.763 giriş / 144 çıkış tokenı; motor ve V4 politika kimliği değişmedi. Özet iki olumsuz bildirimi doğru yönde aktardı. Uygulama cümlesindeki “belirtilen koşulların tamamı ... doğrulanırsa” ifadesi bildirimler ile norm koşulları açısından genel/yoruma açıktır. Ayrı API örneğinde “alternatif bir ihale yöntemi” ifadesi de geniştir. Mekanik kabul, bu metinlerin bağımsız anlam veya hukuk onayı değildir.
6. Ekranda altı karşı örnek, model çağrısı olmadan sınandı: kapalı seçenek, iki olumsuz, bir olumlu+bilinmeyen, olumsuz+bilinmeyen, eksik referans ve farklı ürün kolu. Son pakette sekiz yeni ve beş özgün 1.12.1 kaydı açıldı; kaynak etiketleri çözüldü, eski kayıt uyarısı görüldü. 390 px genişlikte yatay taşma, JavaScript hatası veya istenmeyen model üretimi gözlenmedi.
7. Paket Python 3.14.10 ile 13 dosyalı karma yedeği ayrı depoya geri yükledi. Özgün sonuçlar, notlar ve önceki olaylar aynı kaldı; beklenen yeni “geri yüklendi” olayı eklendi. Bütün raporlar açıldı. Paketten indirilen iki Excel dosyasının özetleri doğrulandı; yeni beş alanla doldurulmuş Excel ön izlemesi doğru değerleri aldı, kayıt/model çağrısı yapmadı.
8. Kullanıcı uygulaması 8780'de 1.13.0'a geçirildi. Önce/sonra bir mevcut dosyanın liste, SQLite kayıt/olay tabloları ve yedekteki vaka içeriği birebir aynı; rapor erişimi açık. Kullanıcı deposuna test kaydı eklenmedi. 30/30 kaynak dosyası bütünlüğü doğrulandı; bu bütün mevzuatın güncelliği veya hukuki yeterlilik onayı değildir.

## Sürüm ve deney izi

Yerel model `gemma4:12b-it-q4_K_M`, Ollama 0.40.14. Ryzen 9 5900X / 31,9 GB RAM / RTX 5070 Ti 16 GB üzerinde önceki [karşılaştırmayla](PROCUREMENT_MODEL_SELECTION_2026-11-05.md) seçilmiş verimli aday. Bu sürümde model değişmedi; genel olarak en iyi hukuk modeli olduğu iddia edilmez. Bulut üretimi denenmedi; önceki EVREN hata sonuçları değiştirilmedi.

| Kimlik | SHA-256 |
|---|---|
| 1.12.1 mühürlü uygulama | `9daed9ea53ba88213f36c2dd70e7857c24c4ff4a6b4ada46db03cb08b4dd606c` |
| 1.13.0 motor | `0088ab43b3d62342d4bc7790d724c950435e52c029d8ae11125c5a9b93cf8e87` |
| Korunan V4 taslak politikası | `e668ddbc7750328dea3c1d099561cb0d5ff808a5b3e48f26c0f11b10d0983a62` |
| Windows ZIP | `1400a219e23bbed2467e8bfc356df1f565d5b77297be5397deb502690c8245c2` |

[Windows paketi](../output/releases/2026-11-06/medical-conditions/satinalma-inceleme-windows-x64-1.13.0.zip): 4.805 dosya, 283.714.044 bayt. Temiz çıkarma öncesi bütün üyeler bildirgeyle doğrulandı; sonradan 243 uygulama/korpus/arayüz dosyası ve kullanım belgesi test edilen kaynakla karşılaştırıldı. Model ağırlıkları ve kullanıcı veritabanı pakette bulunmaz. Paket model için mevcut Ollama kurulumunu kullanır.

Başarısız yordamlar saklandı: ilk şablon üretiminde oluşturulma zamanı değişiyordu; sabitlenip tekrar üretildi. Bir ilk Excel test isteğinde koşul alanlarına açma seçeneğinin “Hayır” etiketi yazıldığı için beklenen doğrulama reddi geldi; gerçek koşul seçenekleriyle geçti. İlk ekran yordamında desteklenmeyen `require` kullanımı hata verdi; gözlenen dosya kimlikleri kod içine konup tekrarlandı. İlk geri yükleme yordamı beklenen yeni geri yükleme olayını hesaba katmadı; özgün geçmiş+ek olay sözleşmesiyle yeni ayrı depoda tekrarlandı. Bu başarısız denemeler üretim hatası veya başarılı sonuç diye sayılmadı. Önceki iki odak testte `None` atlama ve açık kayıt durumu gereksinimini yanlış bekleyen test verileri de düzeltildi.

Altı dış işçi toplandı: iki ücretsiz DeepSeek işi ve iki doğru modelle tamamlanmış Gemini işi yararlı sonuç verdi. Gemini yazıcı dış dizindeki beceri dosyasını okuma izninde başarısız oldu; izinler genişletilmedi, DeepSeek dosya yazımı ana ajan tarafından incelendi. Son DeepSeek incelemesi süreyi aştı; başarı sayılmadı. Gemini kod incelemesi dosya okudu, test çalıştırmadı; “testleri doğruladı” ifadesi yürütme kanıtı sayılmadı. Pydantic dışındaki geçersiz sözlük anahtarlarına geri dönüş önerisi uygulanmadı; geçerli girişler şemayla sınırlı. Eski gerekçe etiketi ve iki referansın birlikte gösterimi açık tasarım sınırları olarak korundu; olumlu beyan belge doğrulaması diye adlandırılmadı. Tam işçi yanıtları ve ana ajan kararları saklandı. Bunlar bağımsız hukuk uzmanı değildir.

Kanıt dizini: `output/medical-conditions-v1130-20261106/`. Başlıca kayıtlar `test-results-reconciled.json`, üç JUnit, `real-summary.json`, `real-*.json`, `packaged-browser-audit.json`, `packaged-browser-all-audit.json`, `packaged-all-restore.json`, `package-source-identity.json`, `upgrade-final.json`, ekranlar ve işçi makbuzları. [Paylaşılabilir özet](benchmarks/procurement_medical_conditions_20261106.json) kullanıcı kaydı içermez.

Bu sürüm yanlış bir olgu çıkarımını veri girişi düzeyinde sınırlar; serbest metinden bütün mevzuat koşullarını güvenilir çıkarma problemini çözmez. Gerçek kurumda yanlış alarm/kaçırma oranları ve gerekçe yeterliliğinin bağımsız ölçümü hâlâ açık. Kullanıcının daha önce veri/uzmana erişemediği bilgisi geçerli; yeniden istenmedi.
