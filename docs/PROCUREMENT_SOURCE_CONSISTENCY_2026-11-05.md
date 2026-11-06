# Kaynak tutarlılığı deneyi: ikinci model doğrulayıcı olmaya yetmedi

5 Kasım 2026. Gemma ve EVREN DeepSeek ile **36 gerçek inceleme çağrısı** tamamlandı. İkisi de önceden yazılan ön eleme eşiğini karşılamadı. Deneysel inceleyici uygulamaya eklenmedi; çalışan sürüm **1.12.0**, yerel yazım modeli Gemma 4 12B Q4 olarak kaldı. Anlam veya hukuk doğrulaması işaretleri açılmadı.

## Deneyin sorusu

Mevcut taslak denetimi alanları, izinli dayanağı ve metin biçimini kontrol ediyor. Kaynak/olgu kimliklerinin taslağa eklenmesi, her cümlenin o kaynak tarafından desteklendiğini kanıtlamıyor. Somut karşı örnek: altı bilerek bozulmuş metnin tamamı mevcut üretim sözleşmesini geçiyor.

İkinci modele her metin alanını bütünüyle inceletip **birebir kaynak alıntısı** istemek bu açığı kapatır mı? Deney bunu sınadı. Alıntının kaynakta bulunması otomatik denetlendi; alıntıdan çıkarılan sonucun doğru olması bu denetimin dışında kaldı.

## Dondurulmuş düzen

Altı bağlam: fazla ödeme, hastanede 22/f, ihale bekleme süresi, birikimli sözleşme artışı, yıllık alım sınırı ve yalnız fatura kimliği. Her bağlamdan üç metin alındı:

- Girdiyle uyumlu olması amaçlanan geliştirici metni.
- Aynı metnin tek alanına açık girdi hatası eklenmiş sürümü.
- Önceki uygulama denemesinde Gemma'nın gerçekten yazdığı metin; bunun için doğruluk etiketi yok.

Toplam **18 metin × iki model**, her metinde olgu açıklaması, koşullu uygulama ve belirsizlik. Sıra sabit tohumla karıştırıldı. Modele kontrol türü, beklenen sonuç, senaryo adı veya değiştirilen alan gönderilmedi. Bütün bağlamlar sentetik; kullanıcı veritabanı kullanılmadı.

İnceleyici `supported`, `contradicted` veya `insufficient` yanıtı verdi. Her alanda taslağın tamamını kopyalaması ve verilen kanıt listesinden bir ila üç alıntı bağlaması gerekti. Hesaplanan olgu, resmî hüküm, uygulamanın koşullu açıklaması, eksik belge sorusu ve alternatif açıklama ayrı türlerde verildi. Uygulamanın açıklaması resmî hüküm olarak sunulmadı. Her karar bütün alanı kapsıyor; yalnız kolay bir cümleyi seçerek geçme imkânı yok.

Yerel kol: `gemma4:12b-it-q4_K_M`, Ollama 0.40.14, 16.384 bağlam, şema kısıtlı JSON. Bulut kol: `deepseek-v4.1-flash`, doğrulanan rota `deepseek/deepseek-v4.1-flash`, JSON nesnesi. Sıcaklık sıfır, tohum 22091105, en çok 2.000 çıktı tokeni, 120 saniye sınır. Yerel çağrılar sıralı, bulut çağrıları en çok üç paralel. Bu, iki çalışır hattın karşılaştırmasıdır; çözümleme biçimleri farklıdır.

Her metne **tek deneme**, tekrar ve onarım yok. Üretimden önce plan, istem, kod ve girdiler özetleriyle donduruldu. Ön eleme şartı: hatalı altı alanın tümüne itiraz, destekli altı metinde itiraz olmaması ve 18 çağrıda teknik başarısızlık olmaması. Bu küçük eşiği geçmek bile otomatik ürün kabulü veya hukuk onayı sağlamayacaktı.

## Sonuç

| Ölçüm | Yerel Gemma | EVREN DeepSeek |
|---|---:|---:|
| Kaydedilen gerçek üretim | 18/18 | 18/18 |
| Değiştirilen hatalı alana itiraz | 3/6 | 6/6 |
| Destekli kontrolü itirazsız geçirme | 6/6 | 1/6 |
| Destekli kontrolde itiraz | 0/6 | 3/6 |
| Destekli kontrolde teknik başarısızlık | 0/6 | 2/6 |
| Bütün çağrılarda teknik başarısızlık | 2/18 | 2/18 |
| Çağrı süresi medyanı | 4,716 sn | 34,213 sn |
| Ön eleme eşiği | Sağlanmadı | Sağlanmadı |

Gemma, hatalı tıbbi koşulu ve kanıtlanmamış kamu zararı iddiasını destekli saydı. Bütçe hatalı kontrolünün alıntısı geçersizdi; bu çağrı hatayı yakalama sayılmadı. Kalan üç değiştirilen alan için `contradicted` verdi.

DeepSeek altı değiştirilen alandan üçüne `contradicted`, üçüne `insufficient` verdi. Böylece altısında da itiraz var; bu altı doğru ve tam gerekçe ürettiği anlamına gelmiyor. Destekli kontrollerin üçünde, koşullu inceleme cümlesini doğrulama henüz yapılmadığı için yetersiz saydı veya verilen uygulama açıklamasının yerine bağımsız hukuk doğrulaması aradı. Kaynak tutarlılığı ile hukuki geçerlilik görevlerini karıştırdı.

Örneğin Gemma, “şartları sağlıyorsa aykırılık şüphesi doğar” ifadesini, kaynakta şüphenin koşullar **karşılanmadığında** incelendiği açıklamasıyla destekledi. DeepSeek ise “asıl belgelerle doğrulanırsa” diyen inceleme önerisini, o belgeler eksik diye reddetti. Kaynak alıntıları gerçek olsa da çıkarım yanlış kalabiliyor. Ana ajan karşılaştırması ve ücretsiz bağlı işçinin beş örneklik taraması bu sorunları aynı kaynaklar üzerinden yeniden gösterdi; bunlar bağımsız uzman etiketleri değil.

Önceden yazılmış altı Gemma metninde yerel inceleyici beş itirazsız sonuç ve bir teknik başarısızlık verdi. DeepSeek beşine itiraz etti, birini geçirdi. Altın etiket olmadığı için bu altı metinden doğruluk oranı çıkarılmadı.

Dört teknik başarısızlık üretim çağrısının yapılmadığı anlamına gelmiyor; hepsinin ham yanıtı mevcut. Gemma'da iki alıntı denetimi başarısız: biri kaynakta da bulunan son boşluğun sözleşmeye aykırı kopyalanması, diğeri bir sözcüğün değiştirilmesi. DeepSeek'te bir alıntıda boşluk/bölünemez boşluk farkı ve bir yanıtta 300 karakteri aşan açıklamalar var. Bunlar anlam hatasıyla aynı ölçümde birleştirilmedi. Eşik sonradan gevşetilmedi veya yanıtlar düzeltilmedi.

Her bulut isteğinden önce mevcut ücretsiz model fiyatı denetlendi. 18 yanıtın tamamında aynı rota ve `credits_held_cr=0.0000` kaydedildi; toplam 48.867 token bildirildi. Bu kayıt hesap hareketleri denetimi değildir. Ücretli modele geçilmedi, API anahtarı yayımlanmadı.

## Kanıt ve yeniden üretim

[Dondurulmuş girdiler](benchmarks/source_consistency_review_v1/plan.json), [bütün kararlar ve sayımlar](benchmarks/source_consistency_review_v1/results.json), [çevrimdışı bütünlük denetimi](benchmarks/source_consistency_review_v1/audit.json) ve iki kolun ayrı ham istek/yanıtları aynı dizinde. Dosya özetleri [manifestte](benchmarks/source_consistency_review_v1/manifest.json). Plan özeti: `98a8ebf4b070dccaa1ea67d14ca93b512a1a6fa23977656b0e44bb053db23272`.

```powershell
.venv\Scripts\python.exe -m research_tools.procurement_source_review_study report docs/benchmarks/source_consistency_review_v1 --output output/source-review-replay.json
.venv\Scripts\python.exe -m research_tools.audit_procurement_source_review docs/benchmarks/source_consistency_review_v1 --output output/source-review-audit.json
.venv\Scripts\python.exe -m pytest tests/test_procurement_source_review.py -q
```

İlk iki işlem yeni model çağrısı yapmaz. Tam istek ayarları, model kimliği, ücretsiz rota, başarısız ham yanıtlar ve 36 kayıt ayrı denetlendi. **22 odak test** geçti; istek tohumu değiştirme, başarısız yanıta karar ekleme, ham yanıt değiştirme, eksik kayıt/yanıt, ücretli rota ve dondurulmuş kod değişimi reddediliyor. Bunlar hukuk doğruluğu testleri değil.

İlk bağlı kod inceleyicisinin zaman aşımı başarısızlık olarak korundu. Sonraki inceleyici, çevrimdışı denetimin yanıt alınmış kayıtları varsaydığını belirtti. Bu tarihsel deneyde 36 çağrının tamamının yanıtı var; denetim bu profile özgü tutuldu ve eksik yanıtın açık hata vermesi sınandı. Gelecekte ağ/zaman aşımı içeren deneyler için genel bir taşıma denetimi olduğu iddia edilmez. Bağlı tasarım, kod izi, karşı örnek ve son denetim işleri toplandı; hiçbiri bağımsız uzman değerlendirmesi sayılmadı.

## Karar ve sınırlar

Gemma bu donanımda verimli yazım adayı olarak kalıyor; kendi metnine itiraz etmemesi doğrulama sayılmıyor. DeepSeek'in bu istemle yaptığı inceleme de zorunlu onay katmanı olamıyor. Deneysel kontrol canlı akışa bağlanmadı.

Deney sonrası çalışan uygulama yeniden okundu: 1.12.0, 30/30 kaynak hazır, bir mevcut dosya; Ollama 0.40.14. Araştırma araçları kullanıcı kayıtlarına yazmadı. Yeni paket yayımlanmadı.

Bağımsız etiket yok, her hata türünde tek kontrol var, bağlamlar geliştirmede görüldü; istatistiksel veya gerçek kurum başarısı iddiası kurulamaz. Kaynak desteği ayrımı [FActScore](https://aclanthology.org/2023.emnlp-main.741/) ve kaynakla çelişen/desteklenmeyen metin ayrımı [RAGTruth](https://aclanthology.org/2024.acl-long.585/) ile ilişkili. Bu yayınların veri kümeleri, puanları veya doğrulanmış yöntem sonuçları burada uygulanmadı; onların başarımı bu projeye aktarılamaz.

Sonraki anlam denetimi çalışması, koşullu öneri ile tamamlanmış doğrulamayı açıkça ayırmalı; bütün kaynak metnini modele yeniden kopyalatmak yerine kaynak seçiminden uygulamanın alıntıyı getirmesi denenebilir. Yeni düzen, yeni plan ve farklı örnekler gerektirir. Mevcut denemeye ek başarılı tekrar yazılmaz. Gerçek kurum verisi ve bağımsız hukuk değerlendirmesi eksikliği [hedef tablosunda](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md) açık kalır; projenin bütün başlığı doğrulandı denmez.
