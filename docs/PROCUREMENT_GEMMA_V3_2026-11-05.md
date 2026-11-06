# 1.12.0: Gemma ile uygulamada kaynaklı gerekçe

5 Kasım 2026. Çalışan uygulama **1.12.0**, yerel model **`gemma4:12b-it-q4_K_M`** oldu. Önceki donanım karşılaştırmasında seçilen aday artık satın alma, ihale, sözleşme ve yıllık alım akışlarında kullanılıyor. [Uygulama](http://127.0.0.1:8780), [Windows paketi](../output/releases/2026-11-05/gemma-package/satinalma-inceleme-windows-x64-1.12.0.zip).

Model değişikliği bir bağımsız hukuk doğruluğu onayı değildir. Anomali hesapları, mevzuat metinleri ve kapsam/tarih kuralları bu sürümde değiştirilmedi. Yeni yazılı taslaklar V3 biçiminde saklanır; her metin tek dayanağa, hesaplanan olgulara ve kaynaklı koşullara bağlı kalır.

## Düzeltilen davranış

Önceki gerçek üretimlerde JSON tamamlanmış olsa da “artışın s” diye biten metin, bozuk yüzde anlatımı, kaynakta bulunmayan “ortalama ödenek” ve tıbbi bentte koşulun ters kurulması görülmüştü. Yeni istem ve dize sonu kısıtı ile dar yanıt denetimleri bu gözlenen örüntüleri reddeder. Başarısız yanıt ve ham üretim kaydı korunur; hesaplanan bulgu ve kaynaklı açıklama gösterilmeye devam eder.

Noktalama denetimi dilbilgisi veya bütün anlamın tamamlandığını kanıtlamaz. Tıbbi koşul denetimi de bütün Türkçe ifadeleri anlayan bir hukuk doğrulayıcısı değildir. Gözlenen olumlu alım sonucu ifadesi daraltılarak yakalanır; “alımın uygunluk durumu değişebilir” gibi belirsizlik cümlesinin yanlış reddi karşı örnekle giderildi. Yüzde simgesi ve “yüzde” sözcüğünün reddi bütün yazıyla sayı biçimlerini kapsamaz.

## Gerçek uygulama denemeleri

Son sabit ayarla altı sentetik akışta gerçek Gemma dayanak seçimi ve yazılı taslak üretimi tamamlandı: fazla ödeme, hastane 22/f incelemesi, ihale bekleme süresi, sözleşme artışı, yıllık alım sınırı ve yalnız kimlik bağlamı. Altı taslak ortak denetimleri geçti; altı dosya kaydedildi, yeniden açıldı, raporlandı ve yedekten aynı içerikle geri geldi. Bu örnekler geliştirme sırasında görüldü; bağımsız tespit veya hukuk başarımı ölçümü değiller.

Temiz Windows paketinde gerçek Edge ekranından ayrıca bir hastane incelemesi yapıldı. Dayanak seçimi ve yazılı taslak çalıştı; **tek yazılı gerekçe isteği 3,245 saniyede** döndü. Analiz özeti değişmedi; V3 metni kaydedilen dosyada ve raporda korundu. Bu tek yüklü model çağrısının süresidir; bütün inceleme veya her bilgisayardaki süre garantisi değildir.

Düşük bellek seçeneğinin ayrı tıbbi örnekteki gerçek üretimi de tamamlandı: **139 çıktı tokeni**, kayıt/yeniden açma/rapor dahil yaklaşık **31,2 saniye**. İstek `num_gpu=16` ve `keep_alive=0` seçeneklerini korudu. İlk düşük bellek denemesinde test aracı boş kayıt oturum kimliği verdiği için kayıt adımı başarısızdı; o denemenin ham yanıtı korunamadı ve başarılı üretim sayılmadı. İkinci, farklı vakadaki yanıt kayıt işleminden önce diske alındı; ilk hata ayrı tutuldu.

Metin kalitesi halen sınırlı. Gerçek tıbbi örnekte “arasındaki uyum kayıt tutarsızlığına işaret etmektedir” gibi zayıf/çelişkili anlatım görüldü. Kaynaklı gözlem ve koşul ayrıca gösterilir; serbest metin uzman denetimine ihtiyaç duyar. Model adı gizlenmiş altı metin için bağlı Gemini taraması çekince bildirmedi; bu sonuç ana ajanın gördüğü dil sorununu veya bağımsız hukuk değerlendirmesi ihtiyacını ortadan kaldırmaz.

## Eski sonuçlar ve kullanıcı kaydı

1.11.1'in doğrulanmış paketinden 162 dosyalık kaynak motoru donduruldu. Arşiv SHA-256: `47f5f326883e4339e9b6fa5eb1eb5917ed9344d7781a52caf44311752e3a0cdc`; motor: `c2e3a7a4c9f43a63ac783cccea1dceaacd5ba3aa67493d973f13432c1838f0b0`.

V1 ve önceki V2 taslaklar kendi özgün denetimleriyle açılır. Eski motorun kabul ettiği yarım cümleli V2 test kaydı da özgün haliyle korunur; yeni V3 kabulü gibi gösterilmez. Arayüzde önceki sürüm uyarısı görünür. Kayıt, rapor ve karışık yedek yolları sınandı. Önceki model karşılaştırmasının 42 üretim kaydı da mühürlü eski politika ile aynı toplu sonuçları yeniden verdi; yeni politika eski deneylere uygulanmadı.

Çalışan sürüm değiştirilmeden hemen önce kullanıcı yedeği ve tutarlı SQLite kopyası alındı. Yükseltme sonrasında **bir mevcut dosya**, içindeki notlar ve bütün `cases`/`events` satırları aynı kaldı. Eski rapor açıldı; 30/30 yerel kaynak hazır. Kullanıcı klasörüne test kaydı eklenmedi. Testler ayrı klasörlerde yürüdü.

## Yazılım ve paket kanıtı

- **1.065 ilgili Python testi** geçti: `pytest tests/test_procurement*.py -q`.
- **201 arayüz sözleşme kontrolü**, dört alandaki 17 güncel/V1/V2 örneğinde geçti. Sahte yanıtlar model başarısı sayılmadı.
- Derleme ve statik denetim geçti; önceki üç hızlı yenileme uyarısı sürüyor.
- Gerçek tarayıcıda altı yeni ve bir gerçek eski V2 dosyası, bağlı dayanak adı, kaynak koşulları ve 390 px görünüm geçti. Dosyaları açarken yeni model çağrısı yapılmadı; tarayıcı hatası yoktu.
- Windows ZIP'i temiz klasöre açılarak **4.803 dosya** doğrulandı; kullanıcı veritabanı ve model ağırlıkları içermez. Çalışma alanı ile paketin 243 uygulama/korpus/arayüz dosyası aynı bulundu.

ZIP SHA-256: `be06c2c0648a1fc66dbfaa9eb4001cd22c062c49425418ca31219fc5a97405c5`. Güncel motor: `65f5fa96005ad973a8eced4a0b7763df3bd823469e98981c34cdb86f671ac0b8`. Güncel taslak politikası: `12d54e78dcb5566e2af7c4036b5465cc62014bc259a163e288dab24876ffb656`.

Ollama, [resmî 0.40.14 Windows sürümüne](https://github.com/ollama/ollama/releases/tag/v0.40.14) yükseltildi. Kurulum dosyasının yayıncı özeti ve Ollama Inc. imzası doğrulandı. Diğer yerel modeller korundu. Model ağırlıkları paketten ayrıdır; kurulum bilgisi [kullanım rehberinde](../KULLANIM.md).

İlk test koşularındaki iki hata kodu önceliği ve testte yanlış kayıt kimliği düzeltildi. Kaynak dosyası değiştirilirken yürüyen ilk canlı deneyin son geri yükleme/rapor kontrolü geçersiz kaldı; o deney ayrı tutuldu ve nihai kabul sayılmadı. İlk paketleme çağrısı pip bulunmayan araştırma ortamında başarısızdı; paket pip bulunan Python ile yeniden, ayrı klasörde oluşturuldu. Bağlı kod inceleyicisi süre aşımı verdi; ikinci dar inceleme boş yanıtla başarısızdı. İkisi de tamamlanmış inceleme sayılmadı; ücretli modele geçilmedi.

Yerel ayrıntılı kanıtlar `output/goal-gemma-v1120/` altında; önceki başarısız canlı deney `output/goal-gemma-v1120-precedence-race/` içindedir. [Kişisel veri içermeyen kabul özeti](benchmarks/procurement_gemma_v3_20261105.json).

Gerçek kurum dosyasında anomali başarımı ve bağımsız hukukçu değerlendirmesi halen yok. Bu nedenle projenin bütün başlığının gerçek kullanımda doğrulandığı ilan edilmez. [Hedefin kalan gereksinimleri](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md).
