# Alan–kaynak bağlantısı ve düşünme ayarı: 48 çağrının sonucu

5 Kasım 2026. Yerel Gemma için yeni kaynak inceleme protokolü ve düşünme açık/kapalı ayarları karşılaştırıldı. **İki ayar da önceden belirlenen eşiği geçemedi.** İnceleyici canlı uygulamaya eklenmedi. Çalışan ürün **1.12.0** olarak kaldı; yeni paket yok.

## Değişen mekanizma

Önceki [alıntı deneyi](PROCUREMENT_SOURCE_CONSISTENCY_2026-11-05.md) modelin gerçek bir alıntıyı yanlış çıkarımla eşleyebildiğini gösterdi. Yeni protokolde model her metin alanı için ilgili kaynak kimliklerini kendisi seçiyor; özgün kaynak metnini uygulama getiriyor. Böylece alıntı kopyalama kaynaklı sözcük/boşluk hatası ortadan kalkıyor. Bütün kanıtların kendiliğinden her alana iliştirilmesi yerine modelin seçtiği bağlantılar korunuyor.

İstemde “belgeler doğrulanırsa şüphe incelenebilir” koşullu önerisi ile “belgelerle doğrulanmıştır” olgu iddiası açık ayrıldı. Gözlem, resmî metin, türetilmiş koşullu açıklama, eksik belge sorusu ve olası alternatif farklı rollerde tutuldu. Bunlar kaynak tutarlılığı için araçlar; metnin anlamını veya hukuki geçerliliğini yazılım tarafından kanıtlama mekanizması değiller.

## Plan ve veri

24 metin: önceki altı destekli/hatalı çift ve aynı altı bağlamın yeni söylenmiş altı çifti. Yeni dil varyantlarını ücretsiz OpenCode DeepSeek işçisi yazdı; ana ajan kaynak paketleriyle karşılaştırdı ve doğrulanmamış belge yokluğu ima eden destekli cümleleri üretimden önce düzeltti. Etiketler geliştirici destekli; bağımsız hukukçu görüşü değil. Yeni dil varyantları **yeni kurum veya görülmemiş olgu testi değildir**.

Her hatalı metinde yalnız bir alan değişiyor. Tür, beklenen sonuç ve değiştirilen alan modele gönderilmiyor. Her metin iki ayarda, birer defa çalıştırıldı: `think=false` ve `think=true`. Aynı Gemma ağırlığı, istem, JSON şeması, 16.384 bağlam ve **4.000 toplam çıktı tokeni** kullanıldı. Sıcaklık sıfır, tohum 22091106, süre sınırı 180 saniye. Her çiftin çağrı sırası önceden karıştırıldı; çağrılar tek GPU'da sıralı yürüdü. Plan ve kodlar çağrılardan önce yayımlanan kopyayla aynı.

Ön eleme: her kolda 12 hatalı alanın tamamına itiraz, 12 destekli metnin tamamını itirazsız geçirme ve teknik başarısızlık olmaması. Geçmek bile ayrı ve daha geniş inceleme gerektirecekti; otomatik ürün kabulü değildi. Deneme onarımı veya tekrar yok.

## Gerçek sonuçlar

| Ölçüm | Düşünme kapalı | Düşünme açık |
|---|---:|---:|
| Gerçek çağrı/yanıt | 24/24 | 24/24 |
| Değiştirilen hatalı alana itiraz | 10/12 | 10/12 |
| Destekli kontrolü itirazsız geçirme | 12/12 | 11/12 |
| Teknik başarısızlık | 0/24 | 2/24 |
| Çağrı medyanı | 3,483 sn | 14,953 sn |
| Ön eleme | Sağlanmadı | Sağlanmadı |

Kapalı ayar, eski ve yeni tıbbi koşul tersliğini destekli saydı (`F024`, `F013`). Açık ayar yeni dil varyantındaki tersliği yakaladı, eski kısa biçimi kaçırdı (`F024`). Ayrıca bir destekli sözleşme metninde ve bir hatalı kimlik metninde çıktı sınırına ulaştı (`F009`, `F010`). İkinci hatalı alan tamamlanmış inceleme olmadığı için yakalama sayılmadı. Başarılı metinlerle değiştirilmedi.

İki tamamlanmamış yanıtta `done_reason=length`, `eval_count=4000` var. Biri kısmi son yanıt, diğeri boş son yanıt bıraktı. İstek/model kimliği doğru; sorun model değişimi değil çıktı bütçesi. Bütçe sonradan büyütülmedi. Kapalı ayardaki 24 yanıtta düşünme alanı boş; açık ayardaki 24 yanıtta dolu. Özel düşünme metni yayımlanmadı; yalnız uzunluk ve SHA-256 kaydedildi. Son yanıtlar olduğu gibi saklandı.

Her kolda önceki dil çiftlerinde beş/altı hatalı alan işaretlendi. Yeni dil çiftlerinde de beş/altı işaretlendi; açık ayarda ayrıca iki teknik başarısızlık var. Bu sayılar girdiyle karşılaştırılan geliştirici kontrollerinin sonuçları; anomali tespit veya hukuk doğruluğu oranı değiller. İşaretlenen alanın gerekçesinin tümüyle doğru olduğu da otomatik varsayılmadı.

## Pilot ve donanım

Ana deneyden önce eski alıntı protokolünde tek tıbbi hataya düşünme açık çağrı yapıldı. **28,473 saniyede** çelişkiyi yakaladı. Bu pilot ayrı kaydedildi; 48 çağrıya veya başarı sayısına eklenmedi. Böylece bu turda **49 gerçek yerel üretim çağrısı** var. Pilottaki olumlu sonuç, istemi/protokolü/tohumu farklı ana deneyde aynı kısa hatanın kaçırılmasını önlemedi. Tek örnek ayar seçmek için yeterli kanıt değil.

Gemma 4 12B Q4, Ollama 0.40.14 ve RTX 5070 Ti kullanıldı. Çalışma anındaki bir örnekte toplam GPU belleği **10.596 MiB / 16.303 MiB**; yalnız Gemma yüklüydü. Bu tepe değer veya yalnız model belleği değildir. 48 çağrıda toplam 68.925 çıktı tokeni bildirildi; açık ayarın düşünme üretimi de buna dahildir. Bu deney EVREN'e yeni çağrı yapmadı.

Kurulu model `/api/show` çıktısında düşünme desteği bildirdi. API'de `think` seçimi ve ayrı son yanıt alanı, [Ollama'nın resmî belgesinde](https://docs.ollama.com/capabilities/thinking) açıklanıyor. Desteğin varlığı, bu görevde daha doğru sonuç garantisi sağlamıyor.

## Kanıt ve denetim

[Plan](benchmarks/field_review_thinking_v2/plan.json), [48 kararın özeti](benchmarks/field_review_thinking_v2/results.json), [dosya manifesti](benchmarks/field_review_thinking_v2/manifest.json) ve `records/` altındaki her ham son yanıt yayımlandı. Modelin seçtiği kimlikler ve uygulamanın getirdiği özgün kaynak metinleri birlikte korunur. Yerel kayıtlar sağlayıcının imzalı çıktısı veya bağımsız doğrulama belgesi değildir.

Plan SHA-256: `e5af0711b1d4a85a65f5abdf822eaa3a0ce1c2cf695d63482ca2b3e7439d39e3`. Model özeti: `6114515d63c17436a7c0417d82820ac65ad643e2806c5a3c89cb62846436ed0b`.

```powershell
.venv\Scripts\python.exe -m research_tools.procurement_field_review_study report docs/benchmarks/field_review_thinking_v2 --output output/field-review-replay.json
.venv\Scripts\python.exe -m pytest tests/test_procurement_field_review.py tests/test_procurement_source_review.py -q
```

Yeniden raporlama model çağrısı yapmaz. İstek ayarı, ham son yanıt, kaynak seçimi, çözülmüş kaynak metni, kod ve veri özetleri yeniden bağlanır. **43 odak test** geçti; bunun 21'i yeni protokol/deney içindir, 22'si önceki deneyin denetimleridir. Sahte test yanıtları gerçek model çağrısı sayılmadı.

Bağlı mimari taraması ve dil üretimi tamamlandı. Bağlı kod incelemesi süre aşımı verdi. Kör Gemini dil taraması model eşleşse de okuma aracı hatası ve boş son yanıtla başarısız oldu; kısmi metin tamamlanmış ikinci değerlendirici görüşü sayılmadı. İşlerin hepsi toplandı; ücretli modele geçilmedi.

## Hedef açısından karar

Bu donanım için Gemma verimli yerel yazım adayı olarak kalıyor. Aynı modelin daha uzun düşünmesi veya kaynak kimliğini doğru seçmesi, serbest gerekçeyi güvenilir biçimde onaylamaya yetmiyor. Yeni inceleyici kullanıcı akışına veya hukuki onay işaretlerine bağlanmadı.

Çalışan uygulamanın teknik kanıtları [1.12.0 raporunda](PROCUREMENT_GEMMA_V3_2026-11-05.md). Gerçek kurumda yanlış alarm/kaçırma oranı ve gerekçenin bağımsız hukuk değerlendirmesi hâlâ ölçülmedi. Kullanıcının gerçek veri ve uzman erişimi bulunmadığı daha önce bildirildi; tekrar sorulmadı. Yeni geliştirici örneklerini tekrar tekrar denemek bu eksik kanıtın yerine geçmez. [Güncel hedef tablosu](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md).
