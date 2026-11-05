# Kaynaklı LLM taslağı: çalıştırma düzeltmesi

Bu çalışma, satın alma bulgusunun seçili mevzuat dayanağıyla açıklanmasını gerçek yerel üretim üzerinde sınar. Test kayıtları sentetiktir; kullanıcı klasörüne eklenmez. Geliştirici gözlemleri bağımsız hukuk değerlendirmesi değildir.

## Saptanan sorun

GPU belleği başka uygulamalarla doluyken yerel üretimler süre sınırını aştı. Aynı modelin kısmen ana bellekte çalıştırılması ilk yanıtı mümkün kıldı; fakat bu tek başına tam ve geçerli bir gerekçe sağlamadı. Boş GPU belleğiyle yapılan sonraki denemede de model JSON sonrasına notlar ve tekrarlar ekleyerek çıktı sınırına ulaştı. Bellek baskısı tek neden olarak sunulmaz.

Önceki metin örüntüsü rakam ve açı parantezlerini dışlarken JSON dizesinin kapanış tırnağını, ters eğik çizgiyi ve denetim karakterlerini kabul ediyordu. Bu, yerel örüntüden dilbilgisine dönüşümde dize sınırlarının aşılmasına elverişliydi. Basit sabit yanıt şeması uygulanırken tam gerekçe şemasında tekrar görülmesi, sorunun tüm biçim desteğinin yokluğu olmadığını gösterdi.

Yeni üretim örüntüsü bu karakterleri dışlar; uzunluk sınırını örüntünün içinde taşır. Olgu özeti ve belirsizlik üç yüz, hükme uygulama altı yüz karakterle sınırlandırılır. JSON açıldıktan sonraki kaynak, sayı, koşul, ham yanıt ve bütünlük denetimleri korunur. Geçerli biçim hâlâ doğru hukuki anlamı kanıtlamaz.

Üst akışın [şema dönüştürücü kaynağı](https://github.com/ggml-org/llama.cpp/blob/master/common/json-schema-to-grammar.cpp) örüntüyü uzunluk dalından önce işler. [Bildirilen uzunluk sorunu](https://github.com/ggml-org/llama.cpp/issues/30749) da bu ayrımı açıklar. Bunlar yerel kurulumun her iç bileşenine ait sürüm kanıtı değildir; yerel düzeltmenin dayanağı saklanan gerçek istek/yanıt karşılaştırmasıdır.

## Çalıştırma seçimi

Arayüz standart çalışmayla başlar. İsteğe bağlı **Düşük bellekle çalıştır** seçeneği aynı modelin daha az katmanını GPU'da çalıştırır ve istek bitince model belleğinin bırakılmasını ister. Standart isteğin süre sınırı doksan, düşük bellek isteğinin sınırı iki yüz kırk saniyedir. İstek kaydı seçilen seçenekleri taşır; başka model veya ücretli sağlayıcıya otomatik geçiş yapılmaz.

## Korunan eski sonuç

1.11.0'ın doğrulanmış paketindeki yüz altmış iki kaynak dosyası değişmeden donduruldu. Arşiv SHA-256: `8137e37aa90520183cc86feb82c90d65f1980fec38158dbd7f311d5da060bd64`. Motor: `6af5843860c914c7dac473734dfbb08fb565b1d6cd98d5255a21f9b55990aefe`.

Eski V2 istekleri yeni örüntüyle yeniden yazılmaz. Kendi arşiv motoruyla doğrulanır; kayıt, rapor ve karma yedek yolu özgün sonucu korur. 1.10.0 V1 uyumu da sürer.

## Deney kaydı

Yerel kanıt klasörü: `output/goal-inference-diagnosis-20261105`. İlk düşük bellek süre aşımları, tamamlanmamış akış, ilk biçim düzeltmesi, muhakeme ve örnekleme karşılaştırmaları ayrı tutulur. Başarısız denemeler başarılı model üretimi sayılmaz. Bir ücretsiz OpenCode incelemesi dört dakikalık sınırda sonuç veremedi; tamamlanmış kod incelemesi olarak sayılmaz.

İlk düzeltilmiş dokuz milyarlık model üretimleri geçerli üç alan döndürse de geliştirici incelemesinde tıbbi koşulun ters kurulması, bozuk yüzde anlatımı ve ödenek kavramına ekleme görüldü. Muhakeme açık üç deneme, çıktı bütçesinde gerekçe tamamlayamadı. Kısaltılmış yönerge ve farklı örnekleme bazı metinleri düzeltirken başka anlam hataları üretti. Bunlar hukuki doğruluk başarısı olarak sunulmaz.

[Qwen model kartı](https://huggingface.co/Qwen/Qwen3.5-9B) çalışma biçimine göre farklı örnekleme ayarları önerir; tekrar azaltma ayarlarının dil karışması ve performans kaybı yaratabileceğini de belirtir. Buradaki karşılaştırma model kartını bir hukuk yeterlilik belgesi olarak kullanmaz.

## Model kararı

Kullanıcının izniyle `qwen3.5:27b-q4_K_M` indirildi ve aynı beş örnekte denendi. Model kimliği: `64ae5b1d651fb2709d5928ccb8dcfb4bb2cc9c2c8001ac34497e36a6cf905b59`. Yerel yükleme on altı GB ekran kartında kısmen ana belleğe taşındı; Ollama yaklaşık dörtte bir CPU ve dörtte üç GPU bildirdi. İlk beş deneme yaklaşık otuz sekiz–altmış üç saniye sürdü. Tıbbi koşula kaynakta bulunmayan genelleme ve ihale süresinde kesinleşme anlatımı görüldü. Kısaltılmış yönergeyle de yüzde simgesi ve koşul dışı ekleme tamamen ortadan kalkmadı.

Bu küçük geliştirici karşılaştırması model üstünlüğü ölçümü değildir. Daha büyük model güvenilir bir iyileşme sağlamadığından uygulamanın modeli değiştirilmedi. İndirilen aday ayrı olarak kurulu kalır; uygulama kendiliğinden onu çağırmaz. Muhakeme açık ve farklı örnekleme denemeleri de uygulama ayarına aktarılmadı.

## Son teknik kontroller

- Yetmiş iki ilgili sunucu testi geçti. İlk koşuda yeni arşiv testinin eski kayıt kimliğini kullanması nedeniyle rapor kontrolü başarısızdı; testin kaydedilen kimliği kullanması düzeltildi. Önceki başarısız koşu başarılı olarak sayılmaz.
- Gerçek TypeScript kitaplıklarıyla yüz kırk beş sözleşme kontrolü, dört alandaki on üç güncel/V1/V2 arşiv örneğinde geçti.
- Derleme ve statik denetim geçti; daha önceki üç hızlı yenileme uyarısı sürüyor.
- Son kontrollü Edge akışında iki çalışma seçeneği, seçimin yeni sonuçta korunması, kayıt yarışı, özgün sonucun korunması, kaydetme/açma/rapor, ham üretim kaydı, değerlendirme dışa aktarımı ve dar ekran kontrolü geçti. Üç sahte sağlayıcı isteği gerçek LLM üretimi sayılmaz; tarayıcı hatası yoktu.
- Son üretim ayarıyla mevcut dokuz milyarlık model, beş gerçek çağrıda üç alanlı tam yanıtı yaklaşık sekiz–on saniyede döndürdü. Her biri ayrı test klasöründe kaydedildi, açıldı ve raporlandı. Bu tamamlanma gözlemi metinlerin hukuki doğruluğu oranı değildir; yukarıdaki anlam sınırlamaları geçerlidir.
- Aynı son çıktı biçimiyle gerçek düşük bellek çağrısı da tamamlandı: iki yüz on altı çıktı tokeni, yaklaşık yetmiş beş saniye; kayıt/açma/rapor geçti. Kaynak ve atıf denetimi hukuki anlamı bağımsız doğrulanmış hale getirmez.

Yeni mevzuat veya tarih aralığı açılmadı. Gerçek kurum verisi ve bağımsız gerekçe yeterliliği ölçümü eksikliği sürer.

## Windows paketi

[1.11.1 Windows paketi](../output/releases/2026-11-05/runtime-final/satinalma-inceleme-windows-x64-1.11.1.zip) temiz klasöre çıkarılarak dört bin sekiz yüz iki dosya için doğrulandı; kullanıcı verisi içermez. ZIP SHA-256: `9cd6d46ddbf5414216b5251040962e7f4f15ba2df53cf159100864dc95f17e55`. Motor: `c2e3a7a4c9f43a63ac783cccea1dceaacd5ba3aa67493d973f13432c1838f0b0`; derleme: `01a78c49e052458bd4842a45b89c5771b26d643b260c005ebf41437c738ee7f6`. İki yüz kırk iki uygulama/korpus/arayüz dosyasının mühürlü paketle çalışma alanı eşitliği denetlendi.

Paketin kendi Python çalışma ortamında dört V1, dört özgün V2 ve bir güncel gerçek model denemesi karma yedekten geri yüklendi. Dokuz sonuç değişmeden açıldı; dokuz rapor hazırlandı. Bu denetim modeli yeniden çağırmadı.

Son paket arayüzünde eski V1/V2 metinleri ve güncel kaynak etiketi açıldı; dar ekran taşması ve tarayıcı hatası yoktu. Kullanıcının mevcut tek kaydı için yükseltme öncesi ve sonrası yedek alındı. Çalışan sürüm 1.11.1, kaynak durumu otuz/otuz; cases ve events tabloları ile özgün sonuç değişmedi, mevcut rapor açıldı. Test kayıtları kullanıcı klasörüne eklenmedi. Son kabul kaydı ve seçili kanıt özetleri: `output/goal-inference-diagnosis-20261105/acceptance-final.json` ve `evidence-index-final.json`.
