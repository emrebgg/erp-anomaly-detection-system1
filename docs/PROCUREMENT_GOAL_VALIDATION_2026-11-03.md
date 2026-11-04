# Satın alma başlığı ve çalışan sürüm denetimi — 3 Kasım 2026

İstenen başlık: ERP veya hastane sistemlerinin satın alma süreçlerinde anomali tespiti ve ilgili mevzuata göre LLM destekli gerekçelendirme.

**Sonuç:** Mevcut seçili kontrol kapsamı için kayıt → hesaplanan bulgu → tarih/kapsam bakımından uygun kaynak → koşullu gerekçe → yerel modelin dayanak/belge önceliği seçimi → kaydetme → rapor → yedek zinciri çalışıyor. Denetimde iki somut sorun giderildi. Her satın alma aşamasının denetlendiği, bütün anomalilerin kesin kanun ihlali olduğu veya bağımsız hukuki doğruluğun kanıtlandığı sonucu çıkarılmadı.

Kullanıcı sürümü **1.4.3**. [Windows ZIP](../output/releases/2026-11-03/satinalma-inceleme-windows-x64-1.4.3.zip), [kullanım kılavuzu](../KULLANIM.md), [ayrıntılı kapsam matrisi](PROCUREMENT_TOPIC_COVERAGE_AUDIT.md).

Doğrulanan paket [yerel uygulamada](http://127.0.0.1:8780) çalışır durumda bırakıldı; 19 kaynak dosyasının bütünlüğü geçti. 8781/8782 test hizmetleri kapatıldı. [Son çalışma durumu](../output/goal-validation/running-application.json). Kullanıcının kayıt klasörü korunur; tarayıcı denemeleri ayrı test klasörlerinde yapıldı.

## Giderilen iki sorun

1. **Kaynak durumu yanlış olumlu dönebiliyordu.** Ana korpusta bir belgenin bütünlüğü bozulduğunda durum ekranı `ready=true` döndü: 19 belgeden yalnız 18'i doğrulanmıştı. Artık bütün ana belgeler ve seçili metin parçaları kontrol ediliyor; ihale kaynak tanımı ile sözleşme kaynak denetimi de aynı sağlık kontrolüne bağlı. Eksik veya değişmiş kaynak durumunda ekran doğrulama sorunu bildirir. Bu, dosya bütünlüğü kontrolüdür; hükmün güncellik veya hukuk doğruluğu onayı değildir. Yedi pozitif/negatif test eklendi.

2. **Gerçek modelin seçim yanıtı güvenilir değildi.** İlk tarayıcı denemesi başarısız oldu. Aynı sentetik girdinin kayıtlı yeniden üretiminde model `{"p":[[[1],[1,1],[1],2]]}` döndürdü; yinelenen belge sorusu `compact_question_ids` hatasıyla reddedildi. Ayrıca bu biçimde farklı türdeki listeler ve hukuki tutum aynı konumsal dizide bulunuyordu. Yeni aktarım her bulguya ayrı, zorunlu `arguments`, `questions`, `counterpoints` alanları ve o bulguya özel izinli numaralar verir. Model hukuki tutum yazmaz; uygulama seçilen hükmün zaten doğrulanmış rolünü korur. Boş dayanak seçimi çekimser kalır. Yinelenen/yabancı numara, bool/float numara, fazladan alan, eksik bulgu ve rol ekleme reddedilir. Esas olgular ve önceki hukuki doğrulayıcı korunur. [Ollama'nın resmî yapılandırılmış çıktı belgesi](https://github.com/ollama/ollama/blob/main/docs/capabilities/structured-outputs.mdx) biçimi sınırlandırmanın temelidir; biçim denetimi hukuki/anlamsal doğruluk sağlamaz.

İlk başarısız model denemesi silinmedi: [tarayıcı hatası](../output/goal-validation/reasoning-browser.log), [ham model isteği/yanıtı ve gerekçe](../output/goal-validation/model-diagnostic.json). Düzeltme sonrası [ham model denemesi](../output/goal-validation/model-v2-diagnostic.json) ayrı tutuldu; başarısız deneme başarı sayılmadı. Eski deney ve kaynak dosyaları değiştirilmedi; önceki 1.4.1 paketindeki 33 motor/gerekçe/açıklama dosyasıyla bayt eşitliği [ayrı doğrulandı](../output/goal-validation/frozen-engine-verification.json).

## Doğrulama kanıtı

| Kontrol | Sonuç ve kanıt |
|---|---|
| Başlangıçtaki geniş satın alma testleri | **641 geçti**, [kayıt](../output/goal-baseline-tests.log). |
| Düzeltme sonrası ilgili regresyon | **214 geçti**, [kayıt](../output/goal-validation/final-regression.log). Yerel kayıt, bozulmuş/re-hash edilmiş görüntü ve yedek, model seçim sınırları, ihale, sözleşme ve ödeme modüllerini kapsar. Bu testler başlangıç kümesiyle örtüşür; toplam diye toplanmaz. |
| İlk kullanım tarayıcı akışı | Gerçek Excel yükleme, inceleme, açık kaydetme, taslakta menü geçişi, not, rapor, yedek önizleme/geri alma, bozuk yedek, mobil görünüm geçti. Dış HTTP isteği gözlenmedi. [Sonuç](../output/goal-validation/local-application/result.json). |
| Satın alma gerekçesi + gerçek LLM | Bir gerçek model POST'u ve kabul edilmiş seçim; bağlam/koşullu şüphe/eksik dayanak ayrımı, kayıtlı rapor ve mobil görünüm geçti. [Sonuç](../output/goal-validation/legal-reasoning-v2/result.json). |
| İhale + gerçek LLM | Erken imza örneği, sınır gününde çekimserlik, doğrudan teminin dışlanması, kayıt/rapor/yeniden açma, bozuk aktarım ve mobil görünüm geçti. [Sonuç](../output/goal-validation/tender-review/result.json). |
| Sözleşme + gerçek LLM | Birikimli artış, tam %20 sınırı, devir, desteklenmeyen rejimin dışlanması, kayıt/rapor/yeniden açma ve mobil görünüm geçti. [Sonuç](../output/goal-validation/contract-review/result.json). |
| Banka mutabakatı + gerçek LLM | Tutar/taraf farkı, belgeli toplu ödemenin alarm üretmemesi, kayıt/rapor/yeniden açma, bozuk aktarım ve mobil görünüm geçti. LLM burada yalnız belge önceliği seçer. [Sonuç](../output/goal-validation/payment-review/result.json). |
| Web derlemesi ve lint | Derleme geçti. Lint hata vermedi; daha önceden bulunan button/badge/tabs geliştirme uyarıları sürüyor. |
| Önceki kabul deneyleri | Satın alma başlığı, ihale, sözleşme ve ödeme denetimlerinin dondurulmuş sonuçları kendi doğrulama komutlarıyla yeniden kontrol edildi. Bu yeni bağımsız vaka sayısı değildir. |
| Windows paketi | **4.720 ZIP üyesi** içerik özetleriyle doğrulandı; kullanıcı veritabanı yok. ZIP özeti `656ad0f114870c8f42a4ce45605e8f0827a03c4cfb212fce440c4aad9b6b9218`. [Arşiv kontrolü](../output/goal-validation/archive-verification.json). Kendi Python ortamıyla başlangıç kontrolü geçti: [kayıt](../output/goal-validation/package-preflight.log). |
| ZIP'ten temiz kurulum | Boşluk içeren yeni klasöre çıkarılan paket kendi Python 3.14 ortamıyla açıldı. Excel aktarımı, kalıcı kayıt/not, rapor, yedek/geri alma ve mobil görünüm [gerçek tarayıcıda geçti](../output/goal-validation/fresh-package-browser/result.json). Aynı kopyada [gerçek yerel model gerekçesi](../output/goal-validation/fresh-package-legal/result.json) ayrıca geçti; bu önceki örneğin kurulum tekrarıdır. Paketteki 60 uygulama kaynak dosyası çalışma alanıyla [birebir eşleşti](../output/goal-validation/packaged-source-check.json). |

Dört başarılı tarayıcı model denemesi, aynı yerel `qwen3.5:9b-q8_0` modelinin içerik kimliğiyle kayıtlıdır. Bunlar dört kullanım akışının teknik kabulüdür; bağımsız hukuk test kümesi veya hastanede başarı ölçümü değildir. Sonradan tekrarlanan aynı örnekler bağımsız vaka sayısını artırmaz.

Ücretsiz DeepSeek çalışanlarına iki sınırlı salt okunur inceleme verildi. İlk iş adım sınırına ulaşıp yalnız doğrulanmamış adaylar verdi; ikinci iş nihai bulgu raporu döndürmedi. İkisi de tamamlanmış bağımsız denetim sayılmadı. [Durum kaydı](../output/goal-validation/worker-results.json). Ana inceleme, testler ve gerçek model denemeleri bu eksik raporlara dayanarak başarılı ilan edilmedi.

## Başlığın karşıladığı somut kapsam

| Aşama | Desteklenen kapsam |
|---|---|
| Dosya ve kurum bağlamı | Şablonlu Excel/JSON, kayıt bağlantıları, ülke/kurum/kapsam/tarih beyanı. |
| Fatura ve kabul | Tekrar fatura kimliği, ödeme/fatura farkı, kabul sırası, kalem fiyatı/miktarı, alacak notu ilişkisi. |
| Doğrudan temin | Tarihli standart 22/d sınırı, aynı ihtiyacın bölünmesi işareti, onay/araştırma belgeleri ve sırası, hastaneye özgü 22/f ürün/gerekçe üst verisi. |
| İhale sonucu | Onay–bildirim sırası ve desteklenen usuller için bildirim–imza takvim alt sınırı. |
| Sözleşme uygulaması | Birim fiyatlı mal/hizmet alımlarında m.24 artış toplamı/koşulları ve m.16 devir koşulları. |
| Banka/ERP | Gerçek hareket anahtarı, fatura dağıtımı, tutar/taraf mutabakatı, ortak referans ve eksik/ters bağlantılar. |
| Mevzuat ve LLM | İzinli hüküm parçası, işlem tarihi/kapsam kararı, ilgili olgu, koşullu uygulama, eksik unsur ve karşı açıklama. Yeni madde veya kesin ihlal metni üretimine izin verilmez. |
| Kullanıcı işi | Kalıcı kayıt, not/durum geçmişi, rapor, önizlemeli yedek ve geri yükleme. |

## Açık sınırlar

- **5018 m.33 güncel kaynak zinciri tamamlanmadı.** 3 Kasım'daki üç doğrudan resmî PDF erişimi `ConnectError` verdi; web üzerinden aynı adrese erişim de başarısız oldu. Sayıştay'ın resmî mevzuat sayfası yine bu adrese bağlantı verir; o dizinin erişilmesi güncel madde metnini edinmek değildir. [Erişim kaydı](../output/goal-validation/5018-access.json), [önceki ayrıntılı kaynak denetimi](5018_SOURCE_AUDIT.md), [Sayıştay resmî bağlantı sayfası](https://www.sayistay.gov.tr/pages/19-kamu-mali-yonetimi-ve-kontrol-kanunu). Bu kaynak LLM dayanağı olarak etkinleştirilmedi.
- **Canlı ERP/HBYS bağlantısı yok.** Dosya aktarımıyla çalışır. Yerel kullanıcı sürümü deterministik kontroller kullanır; öğrenilmiş modeller ayrı araştırma uygulamasındadır.
- **Bütün satın alma mevzuatı kapsanmıyor.** Teknik şartname, ilan/teklif değerlendirmesi, tüm yaptırımlar, özel rejimler ve tam yasal süre hesapları kapsam dışındadır. Kaynakların tarih aralığı dışındaki işlemler doğrulanmış gibi gösterilmez.
- **Gerçek kurum ve bağımsız uzman başarısı ölçülmedi.** Sentetik kontroller, yazılımın davranışı ve kanıt bağlarının korunması için kullanıldı. Bunlardan hukuk doğruluğu, gerçek precision/recall veya kurumda sorunsuzluk oranı üretilmedi.

Bu kanıtlarla savunulabilir başlık: **“ERP ve hastane satın alma kayıtlarında seçili anomali ailelerinin tespiti ve mevzuata dayalı LLM destekli koşullu gerekçelendirilmesi.”** “Bütün satın alma işlemlerinde kesin aykırılığı sorunsuz belirler” iddiası doğrulanmış değildir.
