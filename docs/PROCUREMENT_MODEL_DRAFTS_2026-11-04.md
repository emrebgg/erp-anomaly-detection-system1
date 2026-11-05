# LLM ile bulguya özel yazılı gerekçe — 1.10.0

Satın alma, ihale bildirimi, sözleşme uygulaması ve yıllık alım sınırı sonucuna isteğe bağlı yazılı model taslağı eklendi. Model, hesaplanan bulgunun olgularını ve yalnız tarih/kurum kapsamı doğrulanmış resmî hüküm parçalarını alır. Olgu açıklaması, hükmün koşullu uygulanması ve eksikler/alternatif açıklama şeklinde üç metin üretir. Sayılar, tarih ve madde numaraları model tarafından yeniden yazılmaz; uygulama özgün değerleri ve mevzuat adını kaynak kartlarında gösterir.

Modelin yazdığı metin; mevcut hesaplanan bulgudan, kaynaklı gerekçe zincirinden ve dayanak/belge seçiminden ayrı tutulur. Kaynak kimlikleri uygulamanın sağladığı paketten bağlanır; model yeni atıf listesi üretemez. Biçim, sayısal karakter, belirli kesin hüküm ifadeleri ve koşullu başlangıç denetlenir. Bu denetimler metnin anlamını, bütün iddialarını veya hukuki doğruluğunu kanıtlamaz. Mevcut kanun adlarını sözle uydurmanın bütün biçimleri mekanik olarak yakalanmaz. İzinli dayanakların listelenmesi, modelin her birini doğru yorumladığını göstermez.

Her denemede modele verilen tam istek, olgu/hüküm bağlamı, ham yanıt (boyut sınırı aşılırsa kesilmiş örnek ve tam yanıt özeti), model kimliği, zaman ve içerik özetleri saklanır. İçerik özetleri bütünlük kontrolüdür; modeli veya kaynak kaydının gerçekliğini imzayla doğrulamaz. Başarısız denemeler de saklanır. Sonraki deneme başarısızsa önceki kabul edilmiş taslak görünür kalır. Bir incelemede en fazla altmış dört deneme yapılabilir; her çağrı yerel model kilidini ve zaman sınırını kullanır.

Yeni taslak yeni geçici inceleme kimliği oluşturur. Önceki kayıt ve geçici inceleme değişmez; kaydetme isteği görüntülenen taslak özetini de taşır. Kullanıcı kaydetmezse yeni taslak kalıcı değildir. Kayıt, rapor ve yedek taslağı korur. Tam insan değerlendirme dosyası ham üretim kaydını içerir; yalnız kayıtlar seçeneği model metnini ve sonuçları gizler. Model metni için ayrı boş değerlendirme alanı vardır; uzman görüşü kendiliğinden doldurulmaz. Önceki 1.9.4 hesapları, o sürümün sabit kaynak arşiviyle korunur.

Yerel model Ollama üzerindeki `qwen3.5:9b-q8_0` modelidir. Model kurulu değilse deneme başarısız olarak kaydedilir; hesaplanan inceleme çalışmaya devam eder. Banka/ERP mutabakatı bu metin üretimine dahil edilmedi; oradaki model belge önceliği seçer.

Geliştirme sırasında ilk iki gerçek model denemesi sırasıyla rakam içeren metin ve tamamlanmayan yanıt nedeniyle kabul edilmedi. Ham kayıtlar ve o çağrılara ait politika kopyaları `output/goal-llm-rationale-v1` altında korunur. Daha sonra modelden yalnız üç metin istemek ve atıfları uygulamada bağlamakla gerçek bir taslak alındı. Bunlar bağımsız hukuk değerlendirmesi veya gerçek kurum başarısı değildir. Son paket testleri ve sürüm kanıtı aynı klasördeki kabul kaydında tutulur.

Gerçek kurum dosyası ve bağımsız anomali/hukuk etiketleri bu geliştirmede sağlanmadı. Bütün satın alma mevzuatı için otomatik karar veya tez hedefinin tamamlandığı iddia edilmez.

## 5 Kasım son doğrulama

- `test_procurement*.py` kümesi: 997 test geçti; yeni üretim/saklama ve özgün 1.9.4 arşiv testleri bu sayıya dahildir. Dar test tekrarları toplama eklenmedi.
- Tarayıcının gerçek TypeScript doğrulayıcılarında dört alan için 44 sözleşme kontrolü geçti. Bu test kendi geçici API örneklerini üretir; yok sayılan yerel çıktı dosyasına bağımlı değildir. Önceki 16 kayıt için 106 değerlendirme paketi ve eski uzman paketi için 61 kontrol ayrıca geçti; bunlar Python test sayısına eklenmez.
- Aynı arka uç motoruyla beş gerçek yerel model taslağı üretildi: hastane 22/f, genel satın alma, ihale, sözleşme ve yıllık alım. Her biri kaydedildi, tekrar okundu ve raporlandı. Son arayüz düzeltmesi arka uç motorunu/istemi değiştirmedi; son paket kopyasında gerçek hastane taslağı özgün kaynak kartlarıyla açıldı.
- Edge üzerinde kontrollü test sağlayıcısıyla geciktirilen eski kayıt yanıtının yeni taslağı kaydedilmiş göstermemesi, yazılan adın korunması, kayıt/rapor, ham üretim kaydı, gizli/tam dışa aktarım ve ayrı insan puanı geçti. Kontrollü sağlayıcı gerçek LLM çağrısı olarak sayılmaz. 390 px görüntüde yatay taşma ve tarayıcı hatası yoktu. İnsan puanı test girdisidir, uzman görüşü değildir.
- Model kapalıyken beş deneme başarısız olarak saklandı. Son gerçek ekran denemelerinde iki çağrı zaman sınırını aştı; ham üretim kayıtları da korundu. Aynı oturumda yoğun GPU yükü gözlendi; kesintisiz üretim garantisi yoktur. Ek ücretsiz OpenCode kod incelemesi zaman aşımıyla sonuçlandı ve başarılı inceleme sayılmadı.
- Üretim derlemesi geçti. Denetimde yalnız mevcut üç UI bileşeninin hızlı yenileme uyarıları kaldı. Son ZIP 4.800 dosyayla temiz klasöre açılıp bütünlük kontrolünden geçti; kaynak/ağ varlıklarından 244 dosya çalışma alanıyla aynıydı. Paket kullanıcı veritabanı içermez.
- Çalışan uygulama 1.10.0; 30/30 mevzuat dosyası okunuyor. Yükseltme öncesi yedek alındı. Kullanıcının bir kaydının bütün tabloları, özgün sonucu, notu ve geçmişi değişmeden kaldı; eski rapor açıldı. Test kayıtları kullanıcı klasörüne eklenmedi.

[Windows 1.10.0 paketi](../output/releases/2026-11-05/final/satinalma-inceleme-windows-x64-1.10.0.zip). ZIP SHA-256: `5a9ebb3c391e9c7588f1424b51c94709146d9c27a7e909e39f6847315678e8b6`. Motor: `c48403e0388503b690a56d00e8e1b963613a3c76b8c01152c1b69c46b5dc5b30`. Son derleme: `1f91791213e9f753109621c741f4a06e9200de67af53f7eba819dea66ed07b4b`.

Kanıt dizini: `output/goal-llm-rationale-v1/acceptance-final.json`. Geliştirici kontrolleri, gerçek kurumda yanlış alarm/kaçırma veya bağımsız hukuk doğruluğu ölçümü değildir.
