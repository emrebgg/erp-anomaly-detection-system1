# Satış faturaları v3 — fiyat bağlamı ve uzman doğrulaması

15 Ekim 2026. Amaç, v2'nin kaçırdığı daha küçük fiyat değişikliklerini, inceleme yükünü sınırsız artırmadan araştırmaktır. **Birincil %1 bütçede eski iki kat fiyat ailesi yine 0/80 kaldı. V3 kanıtlanmış bir recall artışı değildir; varsayılan uygulama v2 olarak korunur.** [Deneysel v3 ekranı](http://127.0.0.1:8000/satis-faturalari?version=v3), [v2 ekranı](http://127.0.0.1:8000/satis-faturalari?version=v2).

## Gerçek kaynak ve deney sınırı

Kaynak, [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), CC BY 4.0, DOI 10.24432/C5CG6D: Birleşik Krallık'ta çevrimiçi satış yapan tek şirketin 2009–2011 kayıtları. Kanonik 1.044.848 satır ve 53.628 belge; model değerlendirme birimi faturadır. Fatura görseli, vergi, iskonto yetkisi, tahsilat ve sevkiyat alanları yoktur. İptal/iade, sahtecilik etiketi değildir. Gerçek anomali etiketleri bulunmadığından gerçek precision/recall hesaplanamaz.

V1/v2 kaynak, model ve sonuç dosyaları değiştirilmedi. V3, doğrulanmış v2 çıktısına bağımlı ayrı ve hash ile bağlanmış araştırmadır. Önceki çalışmalarda son dönem görüldü; **bağımsız kör test değildir**.

## Önceden sabitlenen yöntem

İki aday yalnız eğitim döneminden öğrenir:

1. **Tekrarlanan fiyat seviyeleri — birincil aday.** Ürün × miktar bandında en az 20 farklı fatura; bir fiyat seviyesi için en az 3 farklı fatura. Bant `floor(log2(miktar))`, 0–16 aralığıdır. Bant desteği yetersizse ürün geneli kullanılır. Hiç tekrarlanan seviye yoksa fatura bazında medyan açıkça işaretlenir. Her fatura bağlama en fazla bir medyan gözlem sağlar; yinelenen satırlar desteği şişirmez. Skor, en yakın desteklenen seviyeye mutlak log fiyat uzaklığıdır. Alt/üst değerler aynı nokta referansıdır; tahmin aralığı değildir.
2. **CatBoost koşullu fiyat aralığı — karşılaştırma adayı.** Alt %5 ve üst %95 için iki Quantile modeli; 350 iterasyon, derinlik 6, öğrenme hızı 0,06, seed 42. Girdiler ürün, müşteri, ülke, log miktar ve aylık sin/cos özellikleridir. Hedef log birim fiyattır. Belge kimliği ve toplam tutar hedefe sızdırılmaz. Skor, tahmin aralığı dışındaki log uzaklıktır; kesişen quantile sınırları sıralanır. [CatBoost Quantile/GPU desteği](https://catboost.ai/docs/en/concepts/loss-functions-regression), [kategorik özellikler](https://catboost.ai/docs/en/features/categorical-features).

Pozitif miktar/fiyatlı olağan ürün satırları kullanılır. C/A belgeleri, servis kodları, sıfır/negatif fiyat ve yeni/yetersiz geçmişli ürünler bu fiyat modellerinde desteklenmez; mevcut v2 kontrolleri ayrı çalışır. Eğitimde destek, son dönem satırlarının **%66,10**'unu kapsar. Bu kapsam, doğruluk ölçümü değildir.

Eşikler yalnız kalibrasyondaki v2 kuyruğuna girmemiş, desteklenen fiyatı bulunan faturalardan seçilir. Fatura skoru maksimum satır skorudur. Desteklenen satır sayısı 1, 2–5, 6–20, 21+ olarak ayrılır; kalibrasyonda 200 faturadan küçük grup havuz eşiğini kullanır. En küçük log etki `log(1,15)`; eşik karşılaştırması sıkı `>` olduğu için eşit skorlar bütçeyi doldurmayabilir. Birincil **%1 ek inceleme bütçesi** ve fiyat seviyesi adayı sonuçlar görülmeden sabitlenmiştir. %0,5, %2 ve %5 yalnız duyarlılık karşılaştırmasıdır. Bu bütçe FPR veya conformal kapsama garantisi değildir; zaman kaymasıyla inceleme oranı değişebilir.

## Sonuçlar: aynı fiyat bağlamında ek aday yükü

Her aday için 10.383 uygun kalibrasyon faturası, son dönemde 6.974 desteklenen fatura bulunur. Son dönem toplamı 9.441 faturadır.

| Model | Kalibrasyon bütçesi | Kalibrasyonda ek aday | Son dönemde v2'ye ek aday | Eski iki kat fiyat: yeni hedef bulgusu |
|---|---:|---:|---:|---:|
| Fiyat seviyeleri | %0,5 | 17 | 21 | 0/80 |
| **Fiyat seviyeleri — birincil** | **%1** | **92** | **132** | **0/80** |
| Fiyat seviyeleri | %2 | 185 | 221 | 0/80 |
| Fiyat seviyeleri | %5 | 509 | 644 | 7/80 |
| CatBoost aralığı | %0,5 | 50 | 47 | 0/80 |
| CatBoost aralığı | %1 | 102 | 124 | 0/80 |
| CatBoost aralığı | %2 | 206 | 240 | 0/80 |
| CatBoost aralığı | %5 | 517 | 673 | 4/80 |

V3 birincil birleşik kuyruk **1.206** adaydır: v2'nin 1.074 adayı korunur, 132 doğrulanmamış aday eklenir. 321 fatura yeni fiyat kanalında sinyal alır; bunların 189'u zaten v2 kuyruğundadır. **Aday sayısının yükselmesi başarı veya yanlış alarm sayısı değildir.** Aynı 10 kontrollü ailede birleşik sonuç **720/800** olarak kaldı. Rapordaki `shared_v1_scenarios`, v2'den devralınan tarihsel özettir; v3'ün güncel aile sonuçları `scenarios`, karşılaştırma tabanı `inherited_v2_scenarios` içindedir.

## Eşleştirilmiş fiyat değişimi deneyi

Kaynak uygunluğu ve sabit seed ile, skorlara bakmadan 80 farklı son dönem faturası seçildi. Her faturanın aynı hedef satırına 0,2; 1/3; 0,5; 2/3; 0,8; 1,25; 1,5; 2; 3; 5 çarpanları uygulandı. 800 kopya **80 kaynak fatura kümesidir**, 800 bağımsız gerçek anomali değildir. Değiştirilmiş kayıtlar gerçek inceleme kuyruğuna karışmaz.

Birincil %1 bütçede yalnız yeni fiyat kanalının bazı sonuçları:

| Kaynak fiyat çarpanı | Fiyat seviyeleri: yeni hedef bulgusu | CatBoost: yeni hedef bulgusu |
|---|---:|---:|
| 0,2 | 73/80 | 26/80 |
| 0,5 | 7/80 | 2/80 |
| 2 | 0/80 | 0/80 |
| 3 | 6/80 | 0/80 |
| 5 | 33/80 | 14/80 |

Bu tablo bütün v2+v3 sisteminin recall'ı değildir; ek fiyat kanalının etkisini ayırır. Yalnız değiştirilen hedef satırda yeni oluşan bulgu sayılır; özgün satırdaki önceden mevcut uyarı başarı sayılmaz. Kaynak fiyat iki katına çıktığında başka bir geçerli toptan/perakende seviyesine denk gelebilir. Modelde görülen ticari fiyat çeşitliliği, fiyat hatasını etiket olmadan kesinleştirmeyi engeller. Kaynak sırası/kimliği değişirken tüm skor ve referans alanlarının aynı kaldığı ayrıca doğrulanmıştır; bunlar ticari normal etiketi değil yazılım tutarlılık kontrolleridir.

## Çalıştırma

Proje bağımlılıkları ve ilk iki sürüm hazırlandıktan sonra:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m sales_invoices.pipeline
.\.venv\Scripts\python.exe -X utf8 -m sales_invoices.pipeline_v2
.\.venv\Scripts\python.exe -X utf8 -m sales_invoices.pipeline_v3 --task-type GPU
.\run_web.ps1 -Rebuild
```

GPU bulunmazsa `--task-type CPU` kullanılır. GPU eğitimi bit düzeyinde deterministik olmayabilir; saklanan modelden skor üretimi doğrulanır. Model/kalibrasyon dosyası ve kod hash'leri son dönem skorlamasından önce dondurulur. Tamamlanmış deney üzerine yazılmaz; tekrar doğrulanır. Yeni deney için ayrı `--output` dizini gerekir. Yerel ham veri, model ve satır kanıtı Git'e yüklenmez; `docs/benchmarks/sales_invoices_v3` yalnız kaynak/kod/artifact hash'leri ve toplu sonuçları taşır.

## Gerçek ölçüm için hazır uzman akışı

Uygulamadan bağımsız, puan ve adaylık bilgisi içermeyen kaynak paketi üretilebilir. Paket her faturanın **tüm** ham satırlarını ayrı CSV, fatura/dosya eşlemesini, içerik hash'lerini, Türkçe etiket kılavuzunu ve boş etiket şablonunu içerir. Mevcut dosyanın üzerine yazmaz. Varsayılan pilot v2 için:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m sales_invoices.review_packet `
  --version v2 --output outputs/sales_review_v2_meeting.zip
```

V3 için sürüm ve çıktı adı birlikte değiştirilir. Öğretim üyesine paylaşılacak ana paket v2'nin 120 faturası / 4.869 kaynak satırıdır. V3 araştırma paketi farklı 120 fatura / 3.437 satır içerir; iki sürümün etiketleri karıştırılmaz. İncelemecilere `outputs` dizinindeki model/rapor dosyalarını vermeyin. Paket, tek başına yeterli bağlamı olmayan kayıtlar için `unassessable` kullanımını açıkça tanımlar.

Ekran her sürüme ait 60 kuyruk adayı + 60 kuyruk dışı gerçek faturayı puansız sunar. **İki uzman aynı 120 faturayı birbirinden ve model puanından bağımsız incelemelidir.** Diğer ekranlar skor gösterdiğinden tam kör çalışma için ayrı kaynak dosyaları/oturum kullanılmalıdır. Kod, uzmanların bağımsızlığını veya körlüğünü kanıtlayamaz. Etiketler `anomaly`, `normal`, `uncertain`, `unassessable`; anlamları kaynak kayıtta uzman değerlendirmesidir, doğrulanmış hile veya hukuki ihlal değildir.

`/api/sales-invoices/review-template.csv?version=v3` şablonunu iki uzmana ayrı verin. Sürüm/analiz kimliği korunmalı; örneklem tabakası ve skor paylaşılmamalı. Her uzman kendi `reviewer_id` değerini ve etiketlerini doldurur. Anlaşmazlıkların tamamını üçüncü uzman aynı şemada ayrı CSV ile karara bağlar. Anlaşılmış satırların üzerine karar yazılamaz.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m sales_invoices.review_evaluation `
  --version v3 --reviewer-a outputs/reviewer_a.csv --reviewer-b outputs/reviewer_b.csv `
  --adjudications outputs/adjudications.csv --output outputs/sales_expert_evaluation.json
```

Hiç anlaşmazlık yoksa `--adjudications` atlanır. Araç analiz kimliğini, tam örneklemi, çift/kayıp/bilinmeyen satırları, uzman kimliklerini ve üçüncü hakemi doğrular. Her tabaka nüfus/örneklem ağırlığıyla değerlendirilir; 60/60 dengeli örneklem gerçek aday oranıymış gibi kullanılamaz. Herhangi bir kayıt belirsiz/değerlendirilemez kalırsa nüfus geneli precision/recall verilmez; yalnız değerlendirilebilir alt küme sonuçları ve kapsama gösterilir. Tam etiket olsa da bunlar örneklemden tahmindir; güven aralığı eklenmemiştir, küçük örneklemden yüksek kesinlik iddiası kurulamaz. Kaynak örneklem ve okunan etiket dosyalarının hash'leri çıktıya bağlanır; ham uzman notları rapora taşınmaz. **Henüz gerçek uzman etiketi toplanmadı.**

## Toplantıda gösterim

Önce v2'de `581483` belgesinin 80.995 adetlik gerçek kaynak bulgusunu ve olası iptal karşılığını açın. Sonra v3 karşılaştırmasında düşük/yüksek bütçe farkını, aynı 0/80 fiyat açığını ve ayrı kontrollü değişimleri gösterin. Son adım iki uzmanlık puansız örneklem olsun. Bir sonraki model seçimini, daha çok aday üretmesine göre değil bu etiketlerin sağladığı hata analizi ve bağımsız sonraki dönemle yapın.

V3 analiz kimliği: `b8797ccc49b6fa07794bb37c1f7ce51fca0201a8ae255bb9449f0b6cd34b69fe`.
