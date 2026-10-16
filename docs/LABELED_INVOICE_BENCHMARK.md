# Etiketli fatura deneyi: araştırma, sonuçlar ve hoca demosu

Bu belge iki ayrı deneyi ve bunların neyi ölçmediğini açıklar. İlk deney, yayıncı etiketli sentetik B2B işlem akışında zaman sıralı bir anomali modelidir. İkinci deney, `invoice-agent` projesinin 50 sentetik faturasındaki beklenen iş kuralı kararlarına uyumu ölçer. İkisi de gerçek şirketlerde doğrulanmış hile başarısı ölçümü değildir.

## Araştırma kapsamı ve kaynak seçimi

**SynB2B-Fraud.** Abhishek Sharma (2026), SynB2B-Fraud v1.0, [Zenodo kaydı ve DOI](https://doi.org/10.5281/zenodo.21668281), CC BY 4.0. SHA-256 ile sabitlenen kaynak dosya 100.000 sentetik işlem ve 1.500 yayıncı tarafından enjekte edilmiş pozitif etiketten oluşur. Etiket `fraud_injected`, tür bilgisi `fraud_topology` alanıdır; bunlar üreticinin senaryo etiketleridir, gerçek bir şirket soruşturması veya doğrulanmış zarar sonucu değildir. Yerel kaynak sabiti `00d63a34e5658d989671c2603990fb76644fce70aae9e735296173108823509b` değeridir. Kaynak değişmeden kullanılır; bu projedeki özellikler, modeller ve değerlendirme raporu ayrıca üretilmiştir.

**invoice-agent örnekleri.** [Sabitlenmiş GitHub sürümü](https://github.com/superintelligenceco/invoice-agent/tree/a26a9e8faf88d026ee601208cda48e9062a4de25), beş sentetik fatura görünümünde 50 örnek, satın alma siparişi ve mal kabul verisiyle yapılandırılmış beklenen kararları sağlar. Yayıncı bu örnekleri çıkarım ve eşleştirme değerlendirmesi için sunar; bu rapordaki kontrol karşılaştırması özellikle **oracle JSON alanları** üzerinde yapılır. İlgili kaynak lisansı Apache 2.0 olarak kayıtlıdır. Yayımlayıcı açıklamaları ve yerel manifest, bu paketin sentetik ve kural uygunluğu amaçlı olduğunu gösterir.

Bu iki kaynak bir fabrikanın etiketli satış departmanı verisi değildir. Özellikle invoice-agent, alıcı işletmenin **satıcı faturası / satın alma siparişi / mal kabul** eşleştirmesidir. Aritmetik ve mükerrerlik kontrolleri satış faturalarına da uygulanabilir; satış siparişi, sevkiyat ve müşteri tahsilatı eşleştirmesi bu deneyde ölçülmez. Gerçek satış tarafı UCI pilotunda ayrıca tutulur ve onun etiket yokluğu bu deneylerin oranlarıyla giderilmiş sayılmaz.

**Gerçek fatura hilesi için kanıt sınırı.** İncelenen bu iki kaynaktan hiçbiri gerçek şirket faturalarında bağımsız uzmanlarca doğrulanmış hile etiketleri sağlamaz. Kamuya açık fatura görüntüsü veya çıkarım doğruluğu örnekleri, tek başına gerçek hile etiketi değildir. Bu nedenle burada gerçek fatura hilesi precision/recall değeri ileri sürülmez. Bu, kamuya açık dünyada hiçbir yerde böyle veri bulunmadığına dair kapsamlı bir yokluk kanıtı değil; bu çalışma için doğrulanabilir ve uygun bir etiket kaynağı bulunamadığının sınırıdır. Gerçek ölçüm için yeni kurum verisi, bağımsız uzman kararı ve belirsiz/itirazlı etiketlerin yönetildiği protokol gerekir.

Araştırmada ayrıca incelenen, bu anomali ölçümüne eklenmeyen kaynaklar:

| Kaynak | Etiketin anlamı / erişim | Bu deneyde neden kullanılmadı? |
|---|---|---|
| [Salesforce INV-CDIP](https://github.com/salesforce/inv-cdip) | 350 faturada yedi belge alanı etiketli; ayrıca büyük etiketsiz bölüm | Alan çıkarımı etiketi, anomali/hile etiketi değildir; ileride çıkarım değerlendirmesine yarayabilir. |
| [ICDAR SROIE katılımcı deposu](https://github.com/zzzDavid/ICDAR-2019-SROIE) | Fişlerde OCR ve şirket/adres/tarih/toplam alanları | Depoda bildirilen precision/recall çıkarım görevine aittir; bizim anomali tespit oranımız olarak kullanılamaz. |
| [Alerterra TBML](https://huggingface.co/datasets/alerterra/tbml_documents) | Sentetik ticaret belgeleri; 100 örnek için kişisel bilgi paylaşımı ve özel ticari lisans koşulları | Erişim koşulları kabul edilmedi, veri indirilmedi; açık ve sabitlenebilir iki kaynak tercih edildi. |

## Deney A — SynB2B zaman sıralı model

### Protokol

Kaynak olaylar zamanlarına göre sıralandı ve kronolojik olarak eğitim, kalibrasyon ve test bölümlerine ayrıldı. Her bölümdeki pozitif sayısı ve tarih aralığı aşağıdadır. Tarih kesim noktalarında aynı zaman damgasının bölümleri karıştırmasına izin verilmedi.

| Bölüm | İşlem | Yayıncı pozitif etiketi | Tarih aralığı (UTC) |
|---|---:|---:|---|
| Eğitim | 60.000 | 495 | 1 Ocak 2024 – 23 Ekim 2024 |
| Kalibrasyon | 20.000 | 240 | 23 Ekim 2024 – 6 Ocak 2025 |
| Test | 20.000 | 765 | 6 Ocak 2025 – 15 Temmuz 2025 |

Özellik üretimi her olayı puanlamadan önce yalnızca **kesin olarak daha eski** ham olayların geçmişini kullanır; eşit zaman damgalı olaylar birbirlerinin geçmişine girmez. Etiket, olay kimliği, topoloji etiketi ve ham `supplier_age_days` öngörücü olarak kullanılmaz. Model girdisi 52 izinli alandan oluşur: 50 sayısal ve iki kategorik alan. Bunlar işlem tutarı/vadesi, eksik alan göstergeleri ve alıcı, satıcı, alıcı-satıcı ilişkisi ile banka hesabına ait geçmiş bağlamı kapsar. Bölüm geçişinde daha önceki etiketsiz olaylar geçmişi güncelleyebilir; model yeniden eğitilmez.

Beş aday model yalnızca eğitim bölümünde öğrenildi. Her modelin eşiği ve ana model seçimi yalnızca kalibrasyon bölümünde yapıldı; dondurma kaydı yazıldıktan sonra test puanlandı. Test sonuçları seçim veya eşik ayarlama için kullanılmadı. Seçilen model `history_catboost_d6`, eşiği `0,45454` olan sabit CatBoost modelidir. Kalibrasyonda 182 TP, 20 FP, 58 FN ve 19.740 TN verdi: precision **%90,10**, recall **%75,83**.

### Dondurulmuş test sonucu

| Model | Precision | Recall | F1 | AP | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `history_catboost_d6` (seçilen) | %98,59 | %91,24 | 0,9477 | 0,9956 | 698 | 10 | 67 | 19.225 |

Diğer adaylar da dondurulmuş eşikleriyle raporlanır; aşağıdaki test sonuçlarına bakılarak ana model değiştirilmemiştir:

| Aday | Test precision | Test recall | TP | FP | FN | Kalibrasyon precision / recall |
|---|---:|---:|---:|---:|---:|---|
| Yalnız satır alanları · CatBoost | %100 | %29,28 | 224 | 0 | 541 | %93,75 / %18,75 |
| Geçmiş · CatBoost depth 4 | %98,43 | %90,07 | 689 | 11 | 76 | %90,26 / %73,33 |
| Geçmiş · CatBoost depth 6 (seçilen) | %98,59 | %91,24 | 698 | 10 | 67 | %90,10 / %75,83 |
| Geçmiş · dengeli CatBoost | %99,27 | %89,28 | 683 | 5 | 82 | %90,63 / %72,50 |
| Geçmiş · ExtraTrees | %99,07 | %83,79 | 641 | 6 | 124 | %90,71 / %69,17 |

Sonuç, **bu sentetik üreticinin zaman-sonrası test bölümündeki enjekte edilmiş etiketleri** yakalama başarısıdır. Yüksek test ölçüleri gerçek işletmelere, başka üreticilere veya gerçek hilelere genelleme kanıtı değildir. Skor kalibre edilmiş hile olasılığı değildir.

Topoloji ayrımı, ortalama metriğin sakladığı önemli farkı gösterir:

| Enjekte edilen senaryo | Pozitif | TP | FN | Recall |
|---|---:|---:|---:|---:|
| T1 — satıcı enjeksiyonu | 127 | 116 | 11 | %91,34 |
| T2 — fatura döngüleme | 62 | 19 | 43 | **%30,65** |
| T3 — ödeme vadesi manipülasyonu | 224 | 224 | 0 | %100 |
| T4 — paravan satıcı halkası | 128 | 115 | 13 | %89,84 |
| T5 — banka havalesi yönlendirme | 224 | 224 | 0 | %100 |

T2 sonucu belirgin biçimde zayıftır. Testte pozitif tür bileşimi de eğitim/kalibrasyondan farklıdır: testte T3 ve T5 sayıları artarken T2 daha azdır. Bu topoloji kayması ortalama precision/recall değerlerinin başka karışımlarda aynı kalacağını varsaymayı engeller. Özellikle 1 günlük ödeme vadesi veya banka hesabı değişimi gibi üreteç tarafından açıkça belirgin kılınan imzalar, görevi gerçek vakalara göre kolaylaştırabilir.

Rapor, seçilen sabit model için 2.740 satıcı grubu üzerinde 1.000 tekrarlı küme bootstrap aralıklarını verir: precision %95 aralığı **%97,64–%99,37**, recall **%89,34–%93,18**. Bu aralıklar yalnız satıcı örnekleme değişkenliğini özetler; alıcılar arası bağımlılığı, başka şirketleri ve model seçimi belirsizliğini kapsamaz. Aynı sentetik ağın tarafları dönemler arasında tekrar edebilir; test yeni şirket veya tamamen yeni satıcı testi değildir.

## Deney B — 50 sentetik örnekte iş kuralı uygunluğu

Bu deney fraud sınıflandırıcısı değildir. Etiket, örneğin beklenen kararı `auto_approve` dışında mı diye tanımlanır; `needs_review` ya da `reject` bir istisna işaretidir, doğrulanmış hile değildir. Fatura alanları, satın alma siparişleri, mal kabulleri ve beklenen kararlar yayıncının fixture paketinden gelir. PDF çıkarımı/OCR bu deneyde çalıştırılmaz. Girdiler doğru yapılandırılmış oracle JSON'dur.

| Sürüm | TP | FP | FN | TN | Precision | Recall | F1 | Doğru karar |
|---|---:|---:|---:|---:|---:|---:|---:|
| V1 — başlangıç kuralları | 17 | 5 | 3 | 25 | %77,27 | %85,00 | 0,8095 | 41/50 |
| V2 — geliştirilmiş kurallar | 19 | 0 | 1 | 30 | %100 | %95,00 | 0,9744 | 49/50 |

V2'de genel şirket adı kısaltmaları normalleştirilir; numarası eksik satın alma siparişi için tek aday çıkarılsa bile **insan incelemesi istenir**. Gerçek satıcı-sipariş uyuşmazlığı reddedilir ve yanlış miktar geçmişi oluşturmaz. V2, V1'deki aynı 50 örneğin hataları görüldükten sonra geliştirildi ve yine bu 50 örnek üzerinde ölçüldü. Bu nedenle 19/0/1 sonucu **iyileştirilmiş örnek uygunluğudur; bağımsız test, kör doğrulama, makine öğrenmesi genellemesi veya gerçek fraud metriği değildir**. Ayrıca metin katmanı bulunmayan taranmış PDF örneği, yalnız yapılandırılmış alanlardan saptanamaz; bu örnek v2'de kaçırılan tek pozitif olarak kalır. OCR değerlendirmesi ayrı bir sonraki iştir.

Kontrollerin kapsamı aritmetik tutarlılık, mükerrer gönderim, sipariş/satıcı/para birimi uyumu, satır eşleme, fiyat ve miktar sınırları ile mal kabul miktarını içerir. `review` sonucu otomatik ödeme yapılması gerektiğini söylemez; insan incelemesine yönlendirir. V2'nin bu fixture'larda bir reddetme üretmesi de yasal veya hileli davranış hakkında nihai hüküm değildir.

## Hoca demosu akışı

Canlı gösterim eklendi: `/etiketli-faturalar#canli-fatura-kontrolu` üzerindeki form, yeni yapılandırılmış fatura alanlarını POST `/api/invoice-controls/analyze` ile işler. `invoice_only` toplam/kalem aritmetiği ve sağlanan geçmişte mükerrerliği sınar; `purchase_matching` ayrıca satın alma siparişi/mal kabul uyumunu sınar. Pozitif fatura akışıdır; kredi/iade belgeleri ayrı politika gerektirir. Sayısal değerler ondalık metindir; tarihler ve inceleme tarihi açıkça sağlanır. Geçmiş, kullanıcının bildirdiği önceki gönderim sırasıdır; geçmiş/inceleme tarihi alanları belge gerçekliğini kanıtlamaz. Negatif parasal alan ve ara toplamı aşan iskonto ayrıca incelemeye yönlendirilir.

İstekler en fazla 256 KiB, 20 güncel kalem, 5 geçmiş fatura ve sınırlı sipariş/mal kabul bağlamıyla işlenir; etikete veya beklenen karara ait ilave alanlar reddedilir. Girdi ve sonuç diske yazılmaz. Kural ve uyarlama kodu ile girdi özetleri yanıtta döner. Hazır altı örnek bu proje için yazılmış öğretici girdilerdir; 50 kaynak fixture'ına veya SynB2B testine eklenmez. Canlı kontrol hiçbir eğitim/eşik/model işlemi yapmaz ve başarı metriği hesaplamaz. [Güncel 5–7 dakikalık sunum rehberi](HOCA_FATURA_DEMO.md).

1. Donmuş çıktı dizinleri hazırsa, proje kökünden `.\run_web.ps1` ile web uygulamasını başlatın ve tarayıcıda `http://127.0.0.1:8000/etiketli-faturalar` adresini açın. `run_web.ps1` modeli eğitmez; API mevcut dondurulmuş raporları okur. Çıktılar yoksa önce aşağıdaki hazırlama komutlarını çalıştırın.
2. Önce **Temel iş kuralı uygunluğu** bölümünde 50 örneğin oracle JSON ile ölçüldüğünü, V1 ve V2 karışıklık matrislerini ve metin katmanı olmayan tarama örneğini gösterin. V2'nin aynı örneklerden sonra geliştirildiğini özellikle söyleyin.
3. Ardından **Zaman sıralı anomali deneyi** bölümünde 60k/20k/20k bölünmesini, test TP/FP/FN/TN sayılarını ve eşik seçiminin testten önce kalibrasyonda dondurulduğunu gösterin.
4. **Topoloji bazında test recall** tablosunda T2'nin 19/62 TP ve 43 FN ile zayıf kaldığını vurgulayın. T3/T5'in %100 olması diğer türlerde aynı başarıyı garanti etmez.
5. Birkaç FP/FN vakasını inceleyin. Ekrandaki etiket ve skor, sentetik yayıncı etiketi ve model çıktısıdır; özellik değerleri nedensel açıklama değildir. Son olarak sınırlamalar bölümünü ve gerçek uzman etiketi ihtiyacını gösterin.

Önerilen açılış cümlesi: “Bu ekran iki ayrı kanıtı yan yana getiriyor: sentetik bir olay ağında zamana göre ayrılmış model testi ve 50 sentetik faturada iş kurallarının beklenen karara uyumu. İkisi de gerçek şirketlerde hile başarısını ölçmüyor; bu nedenle özellikle T2 kaçırmalarını ve V2'nin aynı örneklerde geliştirildiğini birlikte inceliyoruz.”

## Hazırlama ve tekrar üretme

Kaynak ve donmuş çıktılar mevcutsa demo ekranı bunları okur; sırf sunum için model eğitimini yeniden çalıştırmanız gerekmez. Çıktılar yoksa veya temiz ortamda ilk kez hazırlanıyorsa proje kökünden şu PowerShell komutlarını çalıştırın:

```powershell
.\.venv\Scripts\python.exe -m invoice_benchmark.pipeline --task-type GPU
.\.venv\Scripts\python.exe -m invoice_benchmark.controls_pipeline
.\.venv\Scripts\python.exe -m invoice_benchmark.controls_pipeline_v2
.\run_web.ps1 -Rebuild
```

Model deneyi için `--task-type CPU` seçeneği de vardır. Çıktı dizinleri sırasıyla `outputs/synb2b_v1`, `outputs/invoice_controls_v1` ve `outputs/invoice_controls_v2` olur. Tamamlanmış manifest bulunduğunda ilgili çalıştırıcı yeniden hesaplamak yerine bütünlük doğrulaması yapar. Kaynak indirme gerekiyorsa SynB2B dosyası sabit boyut ve SHA-256 ile, kontrol kaynağının 53 JSON dosyası pinned commit ve dosya kümesi özetiyle doğrulanır. Modellerin tekrar eğitimi donmuş model dosyalarını değiştireceğinden bunu yalnız yeniden üretim amacıyla ve uygun çıktı yönetimiyle yapın.

## Sınırlamalar ve sonraki adımlar

- SynB2B bütünüyle sentetiktir; 1.500 pozitif etiket üretici tarafından enjekte edilmiştir. Gerçek şirket veya gerçek hile precision/recall değeri yoktur.
- SynB2B'de aynı ağın alıcı ve satıcıları dönemler arasında bulunabilir. Test bağımsız şirket testi değildir; T2 sonucu zayıftır ve test tür dağılımı değişmiştir.
- Özellikler kaynakta bulunmayan toplam/kalem miktarı, vergi, iskonto onayı ve sevkiyat kontrollerini değerlendirmez. Model skoru olasılık veya nedensel açıklama değildir.
- Kontrol korpusu 50 sentetik fixture'dır; oracle yapılandırılmış alan kullanır, PDF metin çıkarımı ve OCR başarısını ölçmez. V2 örnekleri daha önce gördüğü için bağımsızlığı yoktur.
- Bir sonraki güvenilir adım, yeni kurum/tedarikçi faturalarından izinli ve anonimleştirilmiş bir örneklem kurmak; alan çıkarımını kural değerlendirmesinden ayırmak; en az iki uzman ve gerektiğinde hakemle olay/istisna etiketlerini bağımsız vermek; anlaşmazlık ve belirsizliği saklamak; sonra önceden sabitlenmiş zaman veya kurum ayrımında bir kez değerlendirmektir. Gerçek fraud iddiası ancak belge ve soruşturma kanıtıyla doğrulanmış uzman etiketlerine dayanmalıdır.

## İzlenebilirlik

Ana deney için kaynak, protokol, 52 öznitelik, beş sabit model, kalibrasyon eşikleri, test sonuçları ve sınırlamalar `outputs/synb2b_v1/plan.json`, `freeze.json` ve `report.json` dosyalarında; model, özellik, olay ve tahmin kanıtı aynı dizindeki manifestte kayıtlıdır. Kontrol v1 ve v2 raporları `outputs/invoice_controls_v1/report.json` ve `outputs/invoice_controls_v2/report.json` dosyalarındadır; v2 freeze kaydı önceki analiz kimliğini ve aynı örneklerin daha önce görüldüğünü belirtir. Uygulama ekranı `/etiketli-faturalar` yolundadır.

GitHub'a yalnız kaynak kodu ve `docs/benchmarks/` altındaki toplu rapor, protokol ve hash kayıtları eklenir. Ham kaynak faturalar, işlem satırları, tahmin tabloları ve model ağırlıkları dağıtılmaz. CI bu toplu kanıtların kendi kimliğini, ilgili kodun byte hashlerini, sabit kaynak özetini ve kapsam bayraklarını denetler. Yerel `test_invoice_benchmark_artifacts.py` ve `test_invoice_controls_v2_artifacts.py` testleri ise gerçek kaynak/çıktılar varsa model skorlarını, tüm test özelliklerini, kontrol kararlarını ve metrikleri yeniden hesaplar; temiz CI ortamında bu veri bağımlı testler atlanır.

```powershell
$invoiceTests = Get-ChildItem tests/test_invoice*.py | ForEach-Object { $_.FullName }
.\.venv\Scripts\python.exe -X utf8 -m pytest @invoiceTests -q
cd web
npm run build
node e2e/smoke-labeled-invoices.cjs http://127.0.0.1:8000 --screenshots
```
