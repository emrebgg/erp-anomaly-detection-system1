# System 1 V2 · kaynak modelleri ve fatura tekrarı

21 Ekim 2026. **Geliştirmede seçilen profil: Kaynak CatBoost (600 ağaç).** 21 sabit model, üç eğitim tohumu, ayrı 306.750 kalibrasyon ve **511.250 farklı yeni test kaydı**. Kullanıcı isteğine göre mobil çalışma yapılmadı; kapsam muhasebe/finansta satıcı faturası ve ödeme mutabakatı olarak korundu.

**Önceden tanımlanan V2 kabul koşulları birlikte karşılanmadı.** Önceki sürüm ve güçlü kontroller aynı yeni kayıtlarda ölçüldü. Bütün kollar raporlanır. Gerçek şirket, uzman veya hukuki doğrulama iddiası kurulmaz. System 2/LLM sonraki aşamadır.

## Yöntem ve seçim

V1 ile aynı 366.750 eğitim kaydı ve 248 girdi kullanıldı. Ortak model, kaynak modelleri ve kaynak modelinde nadir sınıf ağırlığı ayrı kollar olarak karşılaştırıldı. CatBoost bütçesi 600 ağaç; kaynak HGB 200 iterasyon. Kaynak modellerinde her kaydın yalnız ilgili kaynağın modeliyle skorlanması bilinen adaptör bilgisine dayanır. Kimlikler, senaryo adları ve yayıncı cevapları model girdisi değildir. Normal ve kapsam dışı sınıflar ayrıdır.

Profil, V1'in artık bilinen kalibrasyon ağlarında kaynaklar eşit ağırlıkla desteklenen aile AP'si üzerinden seçildi. Bütün 21 fit tamamlanmadan seçim yapılmadı. Daha sonra kaynak başına üç başka kalibrasyon ağı oluşturuldu; her model/kaynak eşiği her üç ağda precision≥%92 ve en az 10 TP koşuluyla recall'u en yükseğe çıkardı, mümkün değilse kayıtlı F1 yedeğini kullandı. Bu bir olasılık kalibrasyonu değildir.

Seçim, model ağırlıkları ve eşikler dondurulduktan sonra kaynak başına beş yeni test ağı oluşturuldu. Bütün V2 profilleri ve sabit V1 kontrollerinin test olasılıkları kilitlendikten sonra etiketler değerlendirildi. Eski testler yeni test diye sunulmadı. Üç eğitim tohumu aynı kayıtları kullanır; örnek sayısı üçle çarpılmaz. Bu dış kurum körlemesi değil, hash kayıtlarıyla yerel süreç disiplinidir.

[Önceden yazılmış plan ve onarım kaydı](PAYABLES_MODEL_V2_PLAN.md) · [makine planı](benchmarks/payables_model_v2/plan.json) · [geliştirmede seçim](benchmarks/payables_model_v2/selection.json) · [model/eşik dondurma](benchmarks/payables_model_v2/freeze.json) · [tahmin kilidi](benchmarks/payables_model_v2/prediction_lock.json) · [bütün sonuçlar](benchmarks/payables_model_v2/report.json).

## Kaynak bazında yeni testler

Her hücre beş test ağı × üç eğitim tohumu ortalamasıdır. Precision hem normal yanlış alarmları hem kapsam dışı hedef alarmlarını sayar. Tür macro F1, kaynakta bulunan normal ve kapsam dışı sınıfları da içerir: SynB2B'de dört, FinRCA'da altı sınıf.

| Kaynak | Profil | Hedef precision | Hedef recall | AP | Tür macro F1 |
|---|---|---:|---:|---:|---:|
| synb2b | Ortak CatBoost (600 ağaç) | %92,87 | %64,26 | %92,40 | %83,04 |
| synb2b | Kaynak CatBoost (600 ağaç) **(seçilen)** | %92,11 | %75,70 | %94,20 | %89,72 |
| synb2b | Sınıf ağırlıklı kaynak CatBoost | %92,37 | %73,73 | %93,99 | %88,27 |
| synb2b | Kaynak HGB (200 iterasyon) | %91,95 | %64,81 | %86,89 | %84,55 |
| synb2b | Sabit V1 CatBoost | %90,87 | %65,91 | %90,07 | %80,78 |
| synb2b | Sabit V1 HGB | %90,23 | %77,58 | %93,99 | %90,11 |
| finrca | Ortak CatBoost (600 ağaç) | %93,67 | %99,81 | %99,89 | %97,17 |
| finrca | Kaynak CatBoost (600 ağaç) **(seçilen)** | %93,20 | %99,85 | %99,91 | %97,04 |
| finrca | Sınıf ağırlıklı kaynak CatBoost | %93,28 | %99,85 | %99,90 | %97,04 |
| finrca | Kaynak HGB (200 iterasyon) | %93,80 | %99,89 | %99,90 | %97,25 |
| finrca | Sabit V1 CatBoost | %97,00 | %98,36 | %99,87 | %97,41 |
| finrca | Sabit V1 HGB | %98,64 | %97,22 | %99,90 | %97,71 |

Büyük kapasiteye geçişin toplam etkisi V1/V2 farkıdır. Kaynaklara ayırmanın etkisi V2 içindeki aynı 600 ağaçlı CatBoost kollarından okunur; HGB ve CatBoost için eşit çalışma süresi veya model kapasitesi iddia edilmez.

Ortak CatBoost toplam 600, iki uzman birlikte toplam 1.200 ağaç saklar; kayıt başına kullanılan ağaç sayısı 600'dür. Bu nedenle kaynaklara ayırma ve ek toplam kapasite stratejisi birlikte değerlendirilir; yalnız kaynak ayrımına bağımsız nedensel etki atfedilmez. Sabit V1 HGB, SynB2B'de **%77,58 recall ve %55,16 doğru fatura tekrarı recall** ile seçilen V2'nin üzerinde kalır; V2'nin precision ve AP'si daha yüksektir. Genel öğrenici üstünlüğü sağlandığı iddia edilmez.

## Doğru aileyle yakalama

| Kaynak | Aile | Sabit V1 tür recall | Seçilen tür recall | Seçilen tür precision | Seçilen aile AP |
|---|---|---:|---:|---:|---:|
| synb2b | Fatura tekrarı | %31,98 | %51,40 | %79,80 | %76,46 |
| synb2b | Ödeme geçerliliği / tekrarı | Ölçülmedi | Ölçülmedi | Ölçülmedi | Ölçülmedi |
| synb2b | Fatura–ödeme bakiyesi | Ölçülmedi | Ölçülmedi | Ölçülmedi | Ölçülmedi |
| synb2b | Satıcı hesabı / banka eşleşmesi | %99,80 | %100,00 | %100,00 | %100,00 |
| finrca | Fatura tekrarı | %100,00 | %100,00 | %99,93 | %100,00 |
| finrca | Ödeme geçerliliği / tekrarı | %99,87 | %100,00 | %98,24 | %100,00 |
| finrca | Fatura–ödeme bakiyesi | %100,00 | %100,00 | %98,76 | %100,00 |
| finrca | Satıcı hesabı / banka eşleşmesi | %96,27 | %99,64 | %86,67 | %99,55 |

SynB2B ödeme geçerliliği/bakiye ailelerini desteklemez. Desteklenmeyen bir sınıf ortak modelin en olası çıktısı olursa yetersiz kanıt verilir; normal yapılmaz. FinRCA'daki etiketler yayıncının kurduğu sentetik hata ve meşru istisnalardır. Tam görünen aile sonuçları gerçek süreçlerde tam başarı anlamına gelmez.

## Eşleşmiş ağ farkları ve belirsizlik

Önce her test ağındaki üç eğitim tohumu ortalanır. Aynı beş ağdaki seçilen V2 − sabit V1 CatBoost farkı 10.000 bootstrap tekrarıyla özetlenir. Aşağıdaki aralıklar yalnız sabit sentetik üreticiye koşulludur ve beş ağla sınırlıdır; gerçek şirket güven aralığı değildir.

| Kaynak | Ölçüm | Ortalama fark (puan) | %95 bootstrap aralığı (puan) |
|---|---|---:|---|
| synb2b | Hedef precision | +1,24 | [+0,36; +2,08] |
| synb2b | Hedef recall | +9,79 | [+9,27; +10,22] |
| synb2b | Hedef AP | +4,13 | [+3,94; +4,30] |
| synb2b | Doğru fatura tekrarı recall | +19,42 | [+18,47; +20,24] |
| finrca | Hedef precision | -3,80 | [-4,17; -3,43] |
| finrca | Hedef recall | +1,49 | [+1,06; +1,91] |
| finrca | Hedef AP | +0,03 | [+0,01; +0,06] |
| finrca | Doğru fatura tekrarı recall | +0,00 | [+0,00; +0,00] |

## Kabul hedefi ve alarm yükü

Kabul koşulları: kaynak başına ortalama hedef P/R≥%90; SynB2B doğru fatura tekrarı recall≥%80; iki kaynakta hedef AP'nin V1 CatBoost'tan düşük olmaması; SynB2B doğru fatura tekrarı artışının eşleşmiş ağ bootstrap alt sınırının sıfırdan büyük olması. Sonuç yukarıda açıklandı; test sonrasında seçim/eşik değiştirilmedi. Otomatik üretim terfisi yapılmadı.

| Kaynak | Ağ başına normal yanlış alarm | Ağ başına kapsam dışı hedef alarmı | %1 kapasitede hedef yakalama | %5 kapasitede hedef yakalama |
|---|---:|---:|---:|---:|
| synb2b | 38.47 | 0.47 | %98,28 | %100,00 |
| finrca | 36.33 | 14.67 | %3,29 | %16,14 |

Kapasite bütün kayıtların skorla sıralanmasına dayanır; sabit alarm eşiğinden bağımsızdır. FinRCA ağ başına 2.250 vakada 700 hedef içerir: %1 kapasite 23, %5 kapasite 113 vakadır; en fazla %3,29 ve %16,14 hedef yakalanabilir. FinRCA başlangıç kaydı verilmiş geriye dönük vaka görevidir; bütün defterde keşif veya işletme iş yükü ölçümü değildir. SynB2B ağ başına 100.000 işlem, 600 hedef, 900 kapsam dışı ve 98.500 normal kayıt içerir.

## Masaüstü inceleme ve System 2 paketi

Ana ekranda model seçimi, kaynak sonuçları, aile metrikleri ve eşleşmiş farklar görünür. Kayıt kuyruğu gösterim için önceden belirlenmiş eğitim tohumu 11'i kullanır. Yeni yakalanan/kaybedilen ve türü düzeltilen/bozulan kayıtlar ayrı filtrelenir. Önceki model tahmini ve yayıncı değerlendirme etiketi ayrı sütunlardadır. Mobil değişiklik veya mobil test yapılmadı.

Paket yalnız model hipotezi, skor/eşik, operasyonel kayıtlar, gözlenen göstergeler ve gerçek modelin sayısal katkılarını içerir. Yayıncı doğru cevabı, beklenen çözüm, neden grafı ve mutasyon günlüğü ayrıdır. CatBoost katkıları yerel TreeSHAP'tir. HGB seçilirse eğitim medyanından sabit özellik sırasıyla yol katkısı kullanılır; bu yöntem sıraya bağlıdır ve SHAP değildir. Ham sınıf skoru farkı ve olasılıklar yerel modelle yeniden doğrulanır. Katkılar nedensel veya hukuki açıklama sayılmaz.

Sınırlı kayıt getirme gerekli bütün kanıtın tamam olduğunu garanti etmez; paket bunu açıkça işaretler. System 2/LLM anlamlandırması ve resmi mevzuat gerekçelendirmesi çalıştırılmadı. Gerçek veri/uzman erişimi bu sentetik çalışmanın önkoşulu değildir; başka bir LLM'nin onayı uzman doğrulaması olarak adlandırılmaz. [Aktarım sözleşmesi](SYSTEM1_SYSTEM2_CONTRACT.md).

## Tez için şekiller ve doğrulama

[Kalan hata grupları](PAYABLES_MODEL_V2_ERRORS.md): gösterim tohumu 11'de 729 kaçırılan fatura tekrarının 594'ü, yani %81,48'i, geçmiş benzer kayıtla **3–7 gün** aralığında bulunuyor. Bu grupta doğru türle yakalama 228/822, %27,74; 1–3 günde 395/490, %80,61. Bu açıklayıcı bulgu sonraki geliştirmeyi vade/alışılmış işlem aralığı ve tekrar ayrımına yöneltir; nedensel veya uzman doğrulaması değildir. Üç eğitim tohumu ortalamasıyla karıştırılmaz.

[Tespit karşılaştırması · SVG](figures/payables_model_v2/detection_comparison.svg) · [PNG](figures/payables_model_v2/detection_comparison.png) · [Aile recall · SVG](figures/payables_model_v2/family_recall.svg) · [PNG](figures/payables_model_v2/family_recall.png). Şekiller aynı dondurulmuş rapordan üretilir.

[Doğrulama kaydı](benchmarks/payables_model_v2_20261021_validation.json) · [Tezin deney omurgası](TEZ_DENEY_OMURGASI.md).

29 ilgili Python testi, TypeScript/üretim derlemesi ve gerçek masaüstü Edge kontrolü geçti. Aile filtresi, arayüzde türü düzeltilenler, API'de kazanım/kayıp yönleri, kaynak değişimi, yerel model katkılarının yeniden oluşturulması, cevapsız System 2 paketi ve geçersiz raporun gizlenmesi doğrulandı. 85 yerel yayın çıktısı, 16 kalibrasyon/test ağının kaynak dosyaları ve değişmeden kalan V1 doğrulandı. Şekiller görsel kontrolden geçirildi; güçlü sabit V1 HGB şekillere de dahil edildi. Mobil test yapılmadı.

```powershell
.\.venv\Scripts\python.exe -m payables_model_v2.pipeline verify
.\.venv\Scripts\python.exe -m payables_model_v2.figures
.\.venv\Scripts\python.exe -m payables_model_v2.reporting
cd web
npm run build
node e2e/smoke-payables-model-v2.cjs http://127.0.0.1:8768
```

Yeni boş çalışma için sıra `prepare → train (veya üç worker-seed, sonra select) → calibration → calibrate → test → predict → evaluate → verify` olur. Kayıtlı model ve sonuçların üzerine yazılmaz. İlk girişimde HGB'nin tamamen boş sütunları ve ağırlık aktarımıyla ilgili onarım, arşivler ve değişmeden taşınan beş CatBoost'un hash bağları deney planında kayıtlıdır.
