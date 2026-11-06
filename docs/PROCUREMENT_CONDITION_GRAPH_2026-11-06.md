# Kaynaklı koşul grafiği ve tek koşul deneyleri

6 Kasım 2026. Bu geliştirme, LLM'nin birden fazla hükmü birbirine karıştırmasını ve açık olguyu ters aktarmasını azaltmayı denedi. **Yeni yöntemlerin hiçbiri kabul eşiğini geçmedi; çalışan 1.12.1 uygulamasına eklenmedi.** Hedef aktiftir, tamamlanmış değildir.

## Ne geliştirildi?

Model; olguları kayıtlı hüküm koşullarına `true`, `false`, `unknown`, `conflict` olarak bağlar. Uygulama koşulların `ve/veya/değil` ilişkisini ayrı hesaplar. Bir taraf beyanı tek başına doğru/yanlış koşula yükseltilemez; çelişen öncüller bilinmiyor değerinde değerlendirilir ve ayrıca görünür kalır. Kimlik, kayıtlı metne bağlantıyı sağlar; çıkarımın anlam doğruluğunu sağlamaz.

Koşul kaydı geliştirici tarafından, doğrulanmış mevcut kaynaklardan yazılmıştır. Model mevzuatı bağımsız biçimde formelleştirmemektedir. İlk ilaç ürün grubu için 22/f, yıllık 21/f–22/d karşılaştırması için seçili 62/ı hükümleri ve eşik altında kalma amaçlı bölünme için m.5/3 ele alınır. Hasta-özgü protez gibi diğer 22/f kolları bu grafikte **kapsam dışında** kalır; uygunluk veya aykırılık sonucu çıkarılmaz. Bu deney kapsamı, projenin bütün satın alma hedefi yerine geçirilmez.

Üç kamuya açık Sayıştay raporu anlatısı projeksiyonu, önceden görülmüş yedi sentetik karşı örnek ve geliştiricinin yazdığı sekiz yeni kontrol kullanıldı. Gerçek rapor anlatıları ERP satırları değildir; bütün 18 vaka V2 geliştirmesinden önce görüldü. Beklenen değerler geliştirici referansıdır; bağımsız hukuk uzmanı etiketleri değildir. Model isteğine vaka adı, beklenen değer ve beklenen olgu bağlantıları gönderilmedi. Buna rağmen geliştirme kararları aynı örneklerin sonuçlarından etkilendiği için kör genelleme ölçümü sayılamaz.

## İlk düzen: eksik atıf bulundu

V1'de Gemma için 18 gerçek yanıt kaydedildi; 15 çıktı yapısal olarak kabul edildi, 10 vaka bütün koşul/değer/sonuç referanslarını karşıladı. Üç yanıt birebir alıntı sözleşmesini bozdu. Kaynak kapsamı denetiminde A4 koşulunun yalnız takvim yılı/başvuru kapsamını belirleyen 6/4'e bağlı olduğu, önceden uygun görüş unsurunun ayrıca 4/2'ye bağlanması gerektiği bulundu. Tam 4/2 metni model girdisinde vardı; eksik olan koşulun kendi atıf kaydıydı.

Bu geliştirici hatası kaydedildi; V1'in ikinci model kolu çalıştırılmadı. **36 planlanan isteğin yalnız 18'i tamamlandı.** V1 başarısız ve eksik pilot olarak korunur. Ham yanıtları veya kabul sonuçları yeni kuralla yeniden yazılmadı. Bilinen plan özetiyle sınırlandırılmış ayrı araç, özgün dondurulmuş kodu çevrimdışı çalıştırarak eski sonuçları tekrar üretir.

## Düzeltilmiş ortak görev: V2

A4 hem 4/2 hem 6/4'e bağlandı. Modelin metin kopyalaması kaldırıldı: model olgu/beyan kimliğini seçer, özgün tam metni uygulama getirir. İstem, biçim ve atıf değişti; bu nedenle V1–V2 farkı tek etkenli nedensellik deneyi değildir.

| Ölçüm | Gemma 4 12B Q4 | Qwen 3.5 9B Q8 |
|---|---:|---:|
| Kaydedilen gerçek yanıt | 18 | 18 |
| Yapı/kaynak sözleşmesinden geçen | 18 | 12 |
| İlgili hüküm kümesi tam eşleşen | 15 | 9 |
| Bütün koşul değerleri ve sonuçları tam eşleşen vaka | 13 | 3 |
| Sonuç kümesi tam eşleşen | 15 | 6 |
| Kabul edilen kayıtlarda ilgili koşul değeri farkı | 6 / 73 | 14 / 46 |
| Tüm kayıtlı isteklerde medyan süre | 4,6755 sn | 6,9863 sn |
| Önceden belirlenen eşik | Geçmedi | Geçmedi |

Paydalar farklıdır: son satırdaki koşul sayıları yalnız sözleşmeden geçmiş kayıtları içerir; yanlış/eksik kayıtları başarı paydasından çıkararak kurum doğruluğu oranı hesaplanmaz. Qwen'in beş reddi seçilmeyen kuralın koşullarını doldurması, bir reddi beyanı kesin koşula yükseltmesidir. Bunlar ağ erişimi hatası değildir; model yanıtı alınmıştır.

Gemma'nın sekiz yeni sentetik kontrolü 8/8 tam eşleşti; üç gerçek rapor projeksiyonunda tam eşleşme **1/3**, önceki yedi sentetik vakada **4/7** oldu. Qwen aynı katmanlarda sırasıyla **3/8**, **0/3**, **0/7** verdi. Bunlar farklı kökenli örneklerdir; tek gerçek kurum başarı oranında birleştirilmez.

Somut ayrımlar:

- Gemma bazen ilgisiz diğer kural ailelerini de seçti veya açık ihtiyaç/ürün sınıfını bilinmiyor bıraktı. Ek kuralın bütün koşullarının bilinmiyor olması onu ilgili bir gerekçe yapmaz.
- Qwen, verilen oran sınırın üstündeyken ilgili koşulu yanlış işaretledi. Acil kullanım ile ekonomik stoklama örneğinde, stoklamanın ekonomik olmaması koşulunu ters işaretledi. Bazı son durumlar yine aynı kaldı; bu yüzden yalnız sonucun eşleşmesi yeterli kabul edilmedi.
- Çelişkili iki aciliyet öncülünden birini seçmek çelişkiyi çözmez. Qwen'in bir kaydı bu ayrımı kaçırdı.
- Ana geliştirici Gemma V2'nin kesin değer taşıyan olgu bağlantılarını özgün metinlerle okudu; bu taramada ek açık ters bağlantı saptanmadı. Bu, bütün bilinmiyor kararlarının doğru olduğu veya bağımsız anlamsal doğrulama yapıldığı anlamına gelmez.

### Kesinti ve devam

6 Kasım'da önceki işlem kimliği artık yoktu; işletim sistemi envanterinde çalışma süreci, uygulama ve Ollama sunucusu bulunmuyordu. Qwen'in 16 dosyası tamamlanmış, G17/G18 eksikti. Aynı dondurulmuş planla yalnız iki eksik dosya çalıştırıldı; önceki 16 dosyanın SHA-256 değerleri aynı kaldı. Kesinti öncesi yanıtı kaydedilememiş başka istek bulunup bulunmadığı bilinmiyor. Bu nedenle **36 kayıtlı yanıt**, toplam gerçek çağrı sayısının eksiksiz kaydı diye sunulmaz. Gemma'da bir, Qwen'de iki belirgin model yüklemesi var; süreler kesintisiz eş koşullu gecikme karşılaştırması değildir.

## Tek koşul geliştirme deneyi

Ayrı altı görülmüş vaka için her istekte tek koşul soruldu; toplam 25 yanıt kaydedildi. Doğru kural ailesi bu kez geliştirici tarafından verildiği için bu deney **hüküm bulmayı veya kural seçimini ölçmez**. İstem, girdi, bağlam ve çıktı bütçesi değişti; ortak görevle nedensel hız/başarı karşılaştırması yapılmaz.

- 22/25 yapı/olgu kimliği kontrolünü geçti; üç yanıt aynı kimliği tekrar ettiği için reddedildi.
- 16/25 beklenen koşul değerini, 14/25 hem değer hem önceden tanımlanan olgu bağlantısı kontrolünü karşıladı. Ek olgu kimliği için elle inceleme gereği ayrıca tutuldu; yalnız değer doğru diye eşik geçilmiş sayılmaz.
- Medyan 0,418 sn; ilk model yüklemeli istek 17,2748 sn. Daha küçük tek koşul görevini tam inceleme süresi diye sunmuyoruz.
- İhtiyaçların bağımsız olduğu açıkken bazı karşıt koşullar bilinmiyor bırakıldı; ürün sınıfı tanımı da belirsiz karar üretti. Burada koşul tanımının kendi içinde birden fazla önerme taşıması ve kategori sınırlarının örtük kalması da tasarım riski olarak açık tutuldu.
- G07-S1, tek ihtiyaç için F1 yerine F2'deki tekil ihtiyaç ifadesini seçti. Bu sıkı referans bağlantısı kapısında başarısızdır; makul bir alternatif dayanak olasılığı ayrıca not edildi. Başarısız kontrol otomatik olarak hukuki yanlışlık etiketi yapılmadı.
- G14'te bilinmiyor kararı için F1 bağlantısı seçilmesi, beyan/boş listeyle sınırlı sözleşmeyi karşılamadı. Bu da biçimsel görev sözleşmesi ile anlamsal yeterlilik arasındaki ayrımı gösterir.

Eşik yine geçilmedi; daha geniş deneme veya ürün yükseltmesi bu sonuçla başarılı ilan edilmedi. Kayıtlı toplam yerel yanıt **79**: 18 V1, 36 V2, 25 tek koşul. Olası kaydedilmemiş kesinti çağrısı ve dış işçi çağrıları bu sayıya dahil değildir.

## Test, işçiler ve çalışan uygulama

52 farklı odak test geçti: koşul/çalışma protokolü 40, mühürlü tekrar oynatma 2, eksik dosyayla devam koruması 4, tek koşul 6. Modelin yanlış değerine rağmen geçebilen kimlik bağlantısını özellikle gösteren test var; test geçmesi hukuki anlamın doğrulanması değildir. Canlı uygulama kodu/model varsayılanı değiştirilmedi.

Ücretsiz DeepSeek tasarım çalışması ve istenen/gözlenen modeli eşleşen iki Gemini 3.8 Flash Medium tasarım yanıtı toplandı. Kod incelemesi ve olgu bağlantısı taraması için iki DeepSeek işi süreyi aştı; başarılı inceleme sayılmadı. Beş işin tamamı toplandı. İşçi önerileri kaynakla denetlendi: aynı tedarikçiyi m.5/3 için zorunlu koşul yapmak, eksik aciliyeti yanlış saymak ve kaynakta olmayan ek aciliyet tanımı reddedildi. İstemler arasında modelin önceki yanıtları hatırladığı varsayılmadı; asıl tekrar kullanım riski geliştirici uyarlaması ve kamuya açık metnin eğitimde bulunabilmesidir.

Uygulama ve Ollama hizmeti yeniden açıldı. 1.12.1, Ollama 0.40.14, 30/30 kaynak dosyası ve bir mevcut kullanıcı dosyası doğrulandı. Yeniden başlatma öncesi/sonrası dosya ve olay tabloları aynı kaldı. Test dosyaları kullanıcı deposuna eklenmedi.

## Tekrar üretim ve açık iş

| Dondurulmuş plan | SHA-256 |
|---|---|
| V1 eksik pilot | `12968c2701387bf1542bcb121285d455be54096a404ed7b3590c41035972e1c9` |
| V2 ortak görev | `078a0eb9c4d9e6a672a0e157e8cb2c9e24f825b498f1baf7fdc7bd0c1a142c45` |
| Tek koşul | `8804945e6c941110f9a07828cbee8044d46efa6ffd707590e9a35bd65ba279e5` |

Yerel tam plan/istek/ham yanıtlar: `output/condition-graph-20261105`, `output/condition-graph-v2-20261105`, `output/single-condition-probe-20261106`. Paylaşılabilir özetler: [V1](benchmarks/condition_graph_v1/results-summary.json), [V2](benchmarks/condition_graph_v2/results-summary.json), [tek koşul](benchmarks/single_condition_probe_v1/results-summary.json).

```powershell
.\.venv\Scripts\python.exe -X utf8 -m research_tools.replay_condition_pilot output/condition-graph-20261105/study --output output/condition-graph-20261105/replayed.json
.\.venv\Scripts\python.exe -X utf8 -m research_tools.procurement_condition_study report output/condition-graph-v2-20261105/study --output output/condition-graph-v2-20261105/replayed.json
.\.venv\Scripts\python.exe -X utf8 -m research_tools.procurement_single_condition_probe report output/single-condition-probe-20261106/study --output output/single-condition-probe-20261106/replayed.json
```

Sonuç: Gemma bu bilgisayarda bu düzen için verimli aday olarak kalır; genel hukuki yeterlilikte en iyi model iddiası çıkmaz. Asıl hedef açık: anomali–olgu–hüküm–gerekçe zincirinin anlamını korumak gerekir. Bir sonraki geliştirmede önce koşul tanımlarındaki bileşik/örtük kategori varsayımları giderilmeli ve gerçek ERP alanlarıyla bağlantı denetlenmelidir; yeni model deneyi bu temsil denetiminin yerine geçmemelidir. Gerçek kurum ölçümü ve bağımsız hukuk değerlendirmesi de henüz yoktur; kullanıcıdan yeniden veri/uzman istenmedi.
