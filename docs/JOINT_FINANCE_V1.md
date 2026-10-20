# İlişkilerle ortak finans modeli V1 · yeni test sonuçları

20 Ekim 2026. **Yeni FinRCA testlerinde ortalama precision %96,37 / recall %98,42:** 6.750 vakada **4.429 TP / 167 FP / 71 FN / 2.083 TN**. Önceki tek kaynaklı fatura modeli bu vakalarda yalnız165 pozitif tespit etmişti. Yeni model bütün15 etiketli hata ailesine skor verebiliyor. **SynB2B recall'ı %82,89 olduğundan altı grupta birlikte %90 hedefi sağlanmadı; mevcut V3 korunuyor.** Aynı girdili güçlü HGB'ye karşı dünya ortalaması AP farkı **−0,56 puan**; üstünlük hedefi de geçilmedi.

Bu sürüm, fatura–sipariş–ödeme–onay–muhasebe–banka ilişkilerini kullanarak **iki sentetik kaynaktan birlikte öğrenen tek CatBoost adayıdır**. Kaynağa göre farklı model seçilmez. İki kaynaklı eğitim, önceki sıfır hedef eğitimi deneyinden farklıdır; yeni şirkete sıfırdan aktarım başarısı iddia edilmez. Güçlü karşılaştırma modeli aynı girdilerle tek HistGradientBoosting'dir. Bu bir araştırma adayıdır, üretim terfisi yoktur.

[Eğitim öncesi sabit plan](benchmarks/joint_finance_v1/plan.json). Bu yerel Git kaydıdır, bağımsız dış ön kayıt değildir.

- Ortak model girdisi: **159 sayısal alan** = 41 geçmiş göstergesi + 117 operasyonel ilişki göstergesi + ilişki tablolarının gözlendiğini belirten tek alan. 13 operasyonel tablo kullanılır; özellik çıkarıcı `audit_log` dosyasını açmaz. Açıklamalar, etiketler, mutasyon kayıtları, temiz dünya, nedensellik grafı ve yayıncının vaka için seçtiği kanıt paketleri model girdisi değildir.
- Kaynak SynB2B: 360.000 eğitim, 200.000 kalibrasyon işlemi. Önceki geliştirme verileri yeniden kullanılır. FinRCA: önceki deneyde görülmüş üç dünya, artık açıkça eğitim rolünde; 6.750 vaka. İki yeni FinRCA kalibrasyon dünyası, toplam 4.500 vaka. Her kaynağa eğitim ağırlığının yarısı verilir; kaynak içinde dünyalar eşit ağırlıklıdır.
- CatBoost: 1.000 ağaç/derinlik6, seed42, CPU4. HistGradientBoosting: 300 iterasyon/31 yaprak. Her yöntem bir kez eğitilir, parametre araması yoktur. Kapasiteler/CPU süreleri eşit değildir; aynı girdiler, kayıtlar, ağırlıklar ve kalibrasyon politikası kullanılır.
- Her yönteme bütün kaynaklarda geçerli **tek eşik**. Dört kalibrasyon dünyasının her birinde P≥%90 ve en az10 TP şartıyla dünya ortalaması recall en yükseklenir. Şart mümkün değilse dünya ortalaması F1 en yükseklenir. Bağ çözme sırası planda sabittir. Testten kaynak veya vaka türü bazlı eşik seçilmez.
- Modeller ve eşikler sabitlendikten sonra üç yeni SynB2B ağı (`2026102091`–`2026102093`, toplam300.000 işlem) ve üç yeni FinRCA dünyası (`2026102081`–`2026102083`, toplam6.750 vaka) üretilir. İki yöntem ve önceki sabit41-göstergeli referansın **altı gruptaki bütün tahminleri** kilitlenmeden test etiketleri değerlendirilmez. Her etiket dosyası okunmadan önce kaynak özeti tekrar doğrulanır.
- Ana hedef: adayın altı dünyanın **her birinde** precision ve recall en az%90; vaka atılmamalı. Ek karşılaştırma hedefi: aynı girdili HGB'ye karşı eşit dünya ağırlıklı AP farkı en az+1 puan. Bu hedefler birbirinden ayrı raporlanır; testte iyi çıkan yöntem sonradan ana aday yapılmaz. Mevcut SynB2B V3 korunur.

Bu görev, **sentetik ve son durumdan yapılan koşullu vaka tespitidir**. SynB2B'nin hile topolojisi ile FinRCA'nın mutabakat hatası “herhangi bir anomali” başlığında birlikte öğrenilir; bunlar aynı etiket mekanizması değildir. FinRCA başlangıç kaydını verir; bütün defterden bilinmeyen vakaları keşfetme precision/recall'u ölçülmez. Tarihler geçmiş bilginin gerçekten o anda mevcut olduğunu kanıtlamaz. Gerçek şirket başarısı, yeni kaynaklara sıfırdan aktarım, erken uyarı veya nedensel kök neden başarısı iddia edilmez.

SynB2B'de ilişkisel tablolar gözlenmediği için bütün ilişki değerleri eksik (`NaN`) bırakılır; “kayıp ödeme”, “sipariş yok” gibi sahte bulgular üretilmez. FinRCA'da gözlenmiş tabloda bulunmayan ilişki ile hiç sunulmayan tablo ayrıdır. Kaynak adı ve ham kimlik model girdisi değildir; eksiklik örüntüleri kaynağı dolaylı tanıtabilir. Ham parasal göstergeler kendi para birimlerindedir; kur dönüşümü ve genel para birimi değişmezliği iddia edilmez.

Çalıştırma sırası: `python -m joint_finance.pipeline prepare`, `calibration-data`, `train`, `generate`, `predict`, `evaluate`, `verify`. Mevcut plan/çıktı üzerine yazılmaz. Kaynaklar ve eski dondurulmuş deney yerelde önceden hazırlanmış olmalıdır. Ham veriler, ağırlıklar ve satır tahminleri Git dışındadır.

Kaynaklar: [SynB2B](https://zenodo.org/records/21668281), [FinRCA](https://github.com/PratikGhawate/FinRCA-AI-Bench), sabit FinRCA commit `76c93ec32536e29826e2ab9e68b58e0351410bc7`. FinRCA'nın MIT lisanslı sayısal operasyonel özellik çıkarıcısı sabit kaynak özetleriyle kullanılır; bu bir özellik çıkarma altyapısıdır, modelinin ağırlıkları aktarılmaz.

## Sabit modeller ve yeni testler

Plan ve hesap kodu, eğitimden ve yeni kalibrasyon/test dünyalarının üretiminden önce **`9dd17f1`** commitinde kaydedildi. Her yöntemin ağırlıkları ve tek eşiği test üretiminden önce donduruldu. Sonuç görüldükten sonra farklı model/eşik ana aday yapılmadı.

| Yöntem | Model SHA-256 | Bütün kaynaklardaki tek eşik |
|---|---|---:|
| Önceden seçilmiş ortak CatBoost | `bdd1b4c056de30467a5f1b4f820d092372ae26c054ad59fb1a9ef2962bc5ff12` | 0.3950435676578512 |
| Aynı girdili HGB kontrolü | `f439e58ebf1f9159f4c432ac00a1eb0b19d64d5be4ac55509ba0fb74041f22ef` | 0.4330893711181691 |

| Yeni grup | Bütün vakalar | Ortak CatBoost P / R | HGB P / R | Önceki dar referans: bütün pozitiflerde tespit |
|---|---:|---:|---:|---:|
| SynB2B / 2026102091 | 100.000 | %91,19 / %83,53 | %89,71 / %85,47 | %86,53 |
| SynB2B / 2026102092 | 100.000 | %91,34 / %85,07 | %90,11 / %86,87 | %87,60 |
| SynB2B / 2026102093 | 100.000 | %90,98 / %80,07 | %90,89 / %82,47 | %84,27 |
| FinRCA / 2026102081 | 2.250 | %96,11 / %98,80 | %96,15 / %98,33 | %3,07 |
| FinRCA / 2026102082 | 2.250 | %96,15 / %98,33 | %96,00 / %97,53 | %4,33 |
| FinRCA / 2026102083 | 2.250 | %96,84 / %98,13 | %96,78 / %98,07 | %3,60 |

Her SynB2B grubunda1.500, her FinRCA grubunda1.500 pozitif vardır. Yeni iki yöntem **bütün vakaları skorladı**; karar verilmeyen vaka0. Önceki dar referans FinRCA'da toplam3.937 vakaya, bunların2.700'ü pozitif olmak üzere, karar veremedi. Referansın kapsam dışı pozitifleri tespit paydasında tutulur; normal sayılmaz.

| Kaynak | Ortak CatBoost ortalama P / R / AP | HGB ortalama P / R / AP |
|---|---|---|
| SynB2B | %91,17 / %82,89 / %94,30 | %90,24 / %84,93 / %95,43 |
| FinRCA | %96,37 / %98,42 / %99,80 | %96,31 / %97,98 / %99,78 |

Bu ortalamalar kaynak içindeki üç dünyanın eşit ağırlıklı ortalamasıdır; bütün kaynakların tek precision/recall sayısında toplanması yapılmaz. Karşılaştırma için önceden tanımlanmış eşit dünya ağırlıklı AP farkı **−0,5576 puan**dır. FinRCA'daki AP farkı yalnız **+0,0174 puan**; güçlü kontrole kesin veya genel üstünlük kanıtı değildir. Tek eğitim tohumu kullanıldı; eğitim rastlantısının belirsizliği ölçülmedi.

## Hangi hatalar bulunuyor?

FinRCA'nın üç yeni dünyasında, aile başına toplam300 pozitifin tespiti:

| Yayıncı hata etiketi | Doğru tespit / pozitif | Recall |
|---|---:|---:|
| F01 · mükerrer fatura | 300 / 300 | %100 |
| F02 · sipariş–fatura tutar farkı | 285 / 300 | %95 |
| F03 · miktar farkı | 300 / 300 | %100 |
| F04 · yanlış satıcı bağlantısı | 300 / 300 | %100 |
| F05 · geçerli faturası olmayan ödeme | 300 / 300 | %100 |
| F06 · iki kez ödeme | 300 / 300 | %100 |
| F07 · kısmi ödeme / kalan bakiye | 300 / 300 | %100 |
| F08 · onay akışı hatası | 283 / 300 | %94,33 |
| F09 · muhasebe tutar farkı | 280 / 300 | %93,33 |
| F10 · muhasebe dönem hatası | 299 / 300 | %99,67 |
| F11 · satıcı hesabı değişim uyuşmazlığı | 298 / 300 | %99,33 |
| F12 · bankada görünmeyen ERP ödemesi | 295 / 300 | %98,33 |
| F13 · ERP'de görünmeyen banka işlemi | 300 / 300 | %100 |
| F14 · banka–ERP tutar farkı | 293 / 300 | %97,67 |
| F15 · yanlış ödeme eşleşmesi | 296 / 300 | %98,67 |

**Bu tür adları yayıncının değerlendirme etiketidir. Model hata türünü veya kök nedeni tahmin etmez; yalnız alarm skoru verir.** Satırın anomali diye işaretlenmesi bu aile ölçümüne katkıdır. Normal/geçerli istisnalardaki167 alarm yanlış alarmdır; ihlal diye sunulmaz. 2.250 normal/geçerli istisnada yanlış alarm oranı %7,42.

Önceki dar referansla aynı yeni vakalarda eşleştirilmiş tanısal karşılaştırma: FinRCA'da **4.264 ek doğru tespit,165 ek yanlış alarm,99 kaldırılan yanlış alarm**, kaybedilen eski doğru tespit0. Eski referansın karar veremediği pozitifler bu ek tespitlerin içindedir. **Bu, aynı bilgide algoritma ablasyonu değildir:** yeni modele FinRCA eğitimi ve ilişkisel girdiler de eklendi. Yeni girdinin, eğitimin ve kapasitenin etkileri ayrı ayrı kanıtlanmış değildir.

SynB2B'de ise eski dar referansa göre50 yeni doğru tespit,196 kaybedilen doğru tespit;86 yeni ve123 kaldırılan yanlış alarm vardır. Ortak modelin SynB2B yakın fatura döngüsü ailesindeki recall'ı586/900 = %65,11; paravan satıcı ağında686/900 = %76,22. Kaynak içi bu kayıplar sonraki geliştirme hedefidir; yalnız FinRCA'nın güçlü sonucunu bütün sistemin başarısı saymıyoruz.

## Hocaya üç dakikalık gösterim

1. [Karşılaştırmalar](http://127.0.0.1:8000/karsilastirmalar) ekranında **Ortak finans modeli · sipariş, fatura ve ödeme ilişkileri** bölümünü açın. “İki kaynakta aynı model ve eşik var. Test verileri model sabitlendikten sonra üretildi. FinRCA'da güçlü sonuç aldık; SynB2B recall açığı duruyor” deyin.
2. **FinRCA81** seçiliyken yayıncı etiketi filtresinden **Sipariş–fatura tutar farkı** seçin. Bu filtre yalnız testte bilinen etiketi gösterir; modele verilmez. Alarmın **İncele** düğmesini açın.
3. **Kaynak kaydı ve para birimi**, **Verideki gözlemler**, **Model skorunu artıranlar** bölümlerini gösterin. Sipariş–fatura farkının değeri ile gerçek model katkısını ayırın. Sonraki bölümde159 katkının toplamının ham skoru yeniden kurduğunu gösterin. LLM yoktur; bu bir nedensellik kanıtı değildir.
4. Etiket filtresini **Normal / geçerli istisna**, sonuç filtresini **Yanlış alarmlar** yapın. Modelin hata yaptığı bir vakayı da gösterin. Sonra SynB2B gruplarındaki düşük recall'u ve güçlü HGB karşılaştırmasını saklamadan anlatın.

## API ve tekrar üretim

- `GET /api/research/joint-finance`: doğrulanmış rapor, bütün yöntem/grup sonuçları, eşikler ve sınırlamalar.
- `GET /api/research/joint-finance/cases?cohort=finrca_2026102081&outcome=flagged&label=F02_PO_INVOICE_AMOUNT_MISMATCH`: etiket yalnız değerlendirme filtresidir. `outcome`: `all`, `flagged`, `fp`, `fn`, `new_tp`, `new_fp`; sayfalama10 varsayılan, en fazla100.
- `GET /api/research/joint-finance/explanation/{cohort}/{case_id}`: kaynak başlangıç kaydı,159 gerçek TreeSHAP katkısı ve sadece operasyonel girdilerden hesaplanan gözlemler. Bütün katkılar + başlangıç değeri = ham skor; sigmoid sonucu dondurulmuş tahminle tolerans `1e-7` içinde eşleşir.
- `POST /api/research/joint-finance/score-invoices`: önceki ortak pozitif fatura sözleşmesiyle1–2.000 ham olayın durumsuz çıkarımı. Aynı ortak CatBoost dosyası/eşik kullanılır; ilişki girdileri bilinmiyor kalır. Yeniden eğitim ve kalıcı geçmiş yazımı yoktur. Etiket, hata türü ve kullanıcı eşiği reddedilir. Bu uç nokta13 tabloyu yükleyen yeni üretim akışı değildir; ilişkisel vakalar bu deneyin hazırlanmış tam tablolarından incelenir.

Hazır yerel paket için `python -m joint_finance.pipeline verify` kullanın. Yeni boş deney dizininde CLI sırası yukarıdaki plandadır. Kaynak/model bulunmayan API isteği eğitim başlatmaz,503 döner. Model, özellik, kaynak etiket veya tahmin özeti bozulursa sonuç gösterilmez. [Yayımlanmış kayıtlar](benchmarks/joint_finance_v1/publication.json) planı, donmuş modellerin özetini, kalibrasyon/test üretim kayıtlarını ve tahmin/rapor zincirini bağlar. Ham veri, ağırlık ve vaka tahminleri Git'e konulmaz.

Planın “audit_log never opened” ifadesi **özellik çıkarıcının kanıt erişimi** anlamındadır: özellik çıkarıcı bu tabloyu yüklemez, ayrıştırmaz veya göstergede kullanmaz. Bütünlük doğrulaması ise audit dosyasının da byte özetini okur. Bu ayrım sonradan açıklandı; donmuş plan/hesap kodu değiştirilmedi. Yayıncı özellik kataloğundaki medyan imputasyon açıklamaları yayıncının ML işlem hattına aittir; bu iki ortak öğrenicide eksikler doğal `NaN` işlenir, eğitim medyanıyla doldurulmaz.

Yerel testler ortak şema, gözlenmeyen ilişki ayrımı, geçmiş güvenliği, eşit kaynak ağırlığı, tek eşik politikasının bütün olası eşiklere karşı kontrolü, kaynak özeti bozulması, yasak kanıt erişimi, kaynak kaydı, LLM'siz gözlemler, tek model kimliği ve yeniden eğitimsiz çıkarımı kapsar. Gerçek Edge denemesi altı grubu, bütün filtreleri, etiket filtresini,159 katkıyı,15 hata ailesini, mobil taşmayı ve yanlış model kimliğinde sonuç göstermeme davranışını sınar. CI'da ham veri/model gerektiren testler atlanır; yayımlanmış kayıtların bağları ayrıca kontrol edilir.

## Sonraki geliştirme

Bu altı yeni test grubu artık görülmüştür; üzerinde ayar yapıp yeniden kör sonuç diye sunmamalıyız. Öncelik SynB2B'nin yakın fatura ve satıcı ağı kayıpları: geliştirme bölümünde kaynaktan gerçekten gözlenebilen banka değişimi, kategori ve daha zengin ilişki geçmişi göstergeleri kontrollü ablasyonla sınanmalı. FinRCA'ya bu alanlar uydurulmamalı. Sonra tek ortak model ve tek eşik yeniden sabitlenip başka yeni dünyalarda ölçülmeli. Güçlü aynı girdili HGB kontrolü ve bütün yanlış alarm paydaları korunmalı.

Gerçek şirkette başarı için benzer karar zamanına ve doğrulanmış etiketlere sahip başka kaynak gerekir. Bu sentetik sonuçla bağımsız şirket başarısı, tüm ERP kapsamı, mevzuat uygunluğu veya diğer yayımlanmış modelleri genel olarak geçme iddiası kurulmaz. System2/LLM bu eksik doğrulamayı tamamlamaz; mevcut girdileri açıklayan sonraki katman olarak kalır.
