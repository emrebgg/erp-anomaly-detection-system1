# Satıcı faturası ve ödeme kontrolü · yeni System 1 modeli

**Önceki V1 sürümü:** güncel masaüstü gösterimi [System 1 V2](PAYABLES_MODEL_V2.md) sonuçlarını açar. Aşağıdaki sayılar V1'in kendi testlerine aittir; V1/V2'nin aynı yeni kayıtlardaki karşılaştırması V2 raporundadır.

21 Ekim 2026. Muhasebe/finans bölümünde satıcı faturası ve ilgili ödemelerle sınırlı deney tamamlandı. **System 1 artık hata ailesini de tahmin ediyor.** Önceki dar kapsam ekranında aileler yalnız yayıncı etiketlerinden geliyordu. Normal işlemler, dört hedef aile ve kapsam dışı anomaliler altı ayrı sınıf olarak öğrenildi.

**Kabul hedefi geçilmedi.** İlişkili kayıtlar tek kayıt modelinden güçlü; ancak SynB2B fatura tekrarları zayıf kaldı ve aynı girdili HGB daha yüksek AP verdi. Yeni deney araştırma profili olarak gösterilir; önceki model ağırlıkları ve deneyler korunur. Gerçek veri veya uzman erişimi bu sentetik araştırmanın önkoşulu değildir. Gerçek şirket başarısı, gerçek kök neden veya hukuki doğruluk ölçüldüğü iddia edilmez.

## Deney ve verinin rolü

- Eğitim: aynı 366.750 kayıt ve kaynak/ağ dengeli örnek ağırlıkları. Dokuz sabit fit: tek kayıt CatBoost, ilişkili kayıt CatBoost, aynı girdili HGB; her biri 11/22/33 eğitim tohumu.
- Tek kayıt modeli 16 yerel sayısal alan alır. İlişkili modeller bu alanlara ek olarak 232 geçmiş/ilişki göstergesi alır: toplam 248. Ham kimlik, etiket, beklenen cevap veya senaryo adı model girdisi değildir.
- CatBoost 180 ağaç, HGB 90 iterasyon. Aynı girdili karşılaştırmada satır ve bilgi eşittir; çalışma süresi veya model kapasitesi eşitliği iddiası yoktur. Ana aday bağlamlı CatBoost testten önce sabitlendi.
- Kalibrasyon için iki SynB2B ve iki FinRCA ağı: 204.500 farklı kayıt. Bütün model/eşikler dondurulduktan sonra başka dört test ağı: **204.500 farklı kayıt**. Üç eğitim tohumu aynı testleri kullanır; test örnek sayısı üçle çarpılmaz.
- Her modelin tek eşiği yalnız kalibrasyondan gelir. Her dört kalibrasyon ağında P≥%90 ve en az 5 TP koşuluyla ortalama recall en yükseğe çıkarılır; mümkün değilse önceden belirlenmiş F1 yedeği uygulanır. Tek kayıt modelleri kalibrasyon precision koşulunu geçemedi.
- Bütün test olasılıkları kaydedilip kilitlenmeden test etiketleri değerlendirilmedi. Körleme dış kurum/işletim sistemi garantisi değil, yerel süreç disiplinidir. Eski testler geliştirmede görülmüştür.

SynB2B test ağı başına 100.000 işlem: 98.500 normal, 600 hedef ve 900 kapsam dışı anomali. İki hedef aile için kullanılabilir: fatura tekrarı ve satıcı hesabı yönlendirmesi. Ödeme dağıtımı/bakiye ailesi desteklenmez; model desteklenmeyen sınıfı en olası seçerse **yetersiz kanıt** verir, normal demez. Bu testlerde bütün yöntemlerin karar kapsamı %100 oldu; çekimserlik mekanizması bu veride devreye girmedi.

FinRCA test ağı başına 2.250 vaka: 750 geçerli/normal istisna, 700 hedef ve 800 kapsam dışı anomali. **Başlangıç kaydı verilmiş, geriye dönük vaka sınıflandırmasıdır.** Tam şirket defterinde sıfırdan anomali keşfi değildir. Eğitim ve yeni testler aynı iki sentetik üreticidendir; farklı gerçek şirkete aktarım gösterilmez. Yayıncının [sabit README'si](https://github.com/PratikGhawate/FinRCA-AI-Bench/blob/76c93ec32536e29826e2ab9e68b58e0351410bc7/README.md) sentetik kapsamı ve etiket/cevap dosyalarının çıkarımdan ayrılmasını açıklar.

[Deney planı](PAYABLES_MODEL_PLAN_2026-10-21.md), [dondurulmuş plan](benchmarks/payables_model_v1/plan.json), [dokuz model ve eşik](benchmarks/payables_model_v1/freeze.json), [test tahmin kilidi](benchmarks/payables_model_v1/prediction_lock.json), [bütün sonuçlar](benchmarks/payables_model_v1/report.json).

## Yeni test sonuçları

Her hücre ilgili kaynağın iki test ağı × üç eğitim tohumu ortalamasıdır. Hedef precision, normal yanlış alarmlarla birlikte **kapsam dışı vakalara verilen hedef alarmlarını da** sayar. Kapsam dışı sınıf normalleştirilmez veya ölçümden çıkarılmaz. Hedef recall yalnız anomaliye alarm verilmesini; aile metrikleri doğru türün söylenmesini ölçer. Tür macro F1 kaynakta bulunan normal ve kapsam dışı sınıfları da içerir; SynB2B'de dört, FinRCA'da altı sınıf üzerinden hesaplanır.

| Kaynak | Yöntem | Hedef precision | Hedef recall | AP | Tür macro F1 |
|---|---|---:|---:|---:|---:|
| SynB2B | Tek kayıt CatBoost | Tanımsız, alarm yok | %0,00 | %0,96 | %33,96 |
| SynB2B | İlişkili kayıt CatBoost | %90,68 | %66,50 | %90,75 | %81,20 |
| SynB2B | Aynı girdili HGB | %89,74 | %76,64 | %93,59 | %89,62 |
| FinRCA | Tek kayıt CatBoost | %35,96 | %96,14 | %40,01 | %26,29 |
| FinRCA | İlişkili kayıt CatBoost | %96,48 | %98,31 | %99,88 | %97,33 |
| FinRCA | Aynı girdili HGB | %98,79 | %97,05 | %99,90 | %97,71 |

Tek kayıt FinRCA modelinin yüksek recall'u çok düşük precision ile birlikte okunmalıdır. İlişkili CatBoost'ta ağ başına ortalama normal yanlış alarm / kapsam dışı hedef alarmı SynB2B'de **39,50 / 1,83**, FinRCA'da **19,33 / 6,17** oldu.

Adayın altı test-ağ/tohum çiftinde SynB2B precision aralığı **%86,75–93,95**, recall **%63,33–69,33**; FinRCA precision **%93,67–98,83**, recall **%96,43–99,43**. Bunlar gözlenen koşu aralıklarıdır, güven aralığı değildir. Yalnız iki yeni ağ/kaynak bulunduğundan bağımsız şirket düzeyinde istatistiksel genelleme yapılmaz.

Önceden belirlenen kabul koşulu adayın her ağ/tohumda P/R≥%90 olması ve aynı girdili HGB'ye karşı eşit ağ ağırlıklı AP farkının olumlu olmasıydı. **İki koşul da sağlanmadı.** AP farkı **−1,43 yüzde puan**. Teste bakarak eşik, sınıf eşlemesi veya ana öğrenici değiştirilmedi; HGB de test sonucu üzerinden terfi ettirilmedi.

## Aileyi doğru tahmin etme

İlişkili CatBoost için, iki ağ/üç eğitim tohumu ortalaması:

| Kaynak | Hedef aile | Tür precision | Tür recall |
|---|---|---:|---:|
| SynB2B | Fatura tekrarı | %71,95 | **%33,22** |
| SynB2B | Satıcı hesabı / ödeme eşleşmesi | %99,40 | %99,78 |
| SynB2B | Ödeme geçerliliği ve bakiye | Ölçülmedi | Ölçülmedi |
| FinRCA | Fatura tekrarı | %100,00 | %100,00 |
| FinRCA | Ödeme geçerliliği / tekrarı | %99,09 | %100,00 |
| FinRCA | Fatura–ödeme bakiyesi | %99,83 | %100,00 |
| FinRCA | Satıcı hesabı / ödeme eşleşmesi | %92,71 | %96,06 |

En belirgin açık SynB2B fatura tekrarıdır. Aynı girdili HGB'nin bu ailede tür recall'u %53,28'dir; o da eksiksiz çözüm sağlamaz. FinRCA'daki tam yakalanan aileler üreticinin kurduğu senaryolar için geçerlidir; gerçek finans süreçlerinde %100 başarı olarak yorumlanmaz.

## İnceleme kapasitesi ve eski model referansı

Kapasite hesabı sabit alarm eşiğinden bağımsızdır: bütün kayıtlar hedef skoruyla sıralanır, ilk %1/%5 seçilir. Kapsam dışı vakalar önceden çıkarılmaz. Eşit skorlar kayıt kimliğiyle kararlı sıralanır; yetersiz kanıtlı kayıtlar evrende kalır.

| Kaynak | Aday: %1 kapasitede hedef yakalama | Aday: %5 kapasitede hedef yakalama |
|---|---:|---:|
| SynB2B | %95,61 | %100,00 |
| FinRCA | %3,29 | %16,14 |

FinRCA'da %1 kapasite 23, %5 kapasite 113 vakadır. 700 hedef bulunduğundan mümkün olan üst sınırlar sırasıyla %3,29 ve %16,14'tür. Bu testte aday üst sınırlara ulaşır; rakamlar bütün işletme defterinin iş yükü değildir. SynB2B sıralamasının iyi olması, dondurulmuş eşikteki düşük recall'u ortadan kaldırmaz.

Önceki geniş anomali hedefiyle eğitilmiş sabit ikili model aynı yeni kayıtlar üzerinde de çalıştırıldı. Kapsam dışı alarmlar dahil hedef precision/recall SynB2B **%35,27/%88,50**, FinRCA **%45,37/%99,29** oldu. Bu model hata ailesini tahmin etmez ve kapsam dışı özgün anomalileri de alarm hedefi sayarak eğitilmiştir. Yeni hedefe uyarlanmanın etkisi algoritma üstünlüğü diye sunulmaz. Önceki [V1 tanısal rapor](PAYABLES_PILOT_V1.md) kapsam dışı pozitifleri koşullu precision hesabından çıkardığından yüzdeleri bu tabloyla doğrudan karşılaştırılmaz.

## System 2 için hazır çıktı

Ana ekranda kaynak, **modelin tahmin ettiği aile**, yanlış alarm, kapsam dışı hedef alarmı, kaçırılan anomali ve yanlış tür filtreleri vardır. Vaka listesi gösterim için deneyden önce belirlenmiş eğitim tohumu 11'i kullanır; tablolar üç tohum ortalamasıdır. Yayıncı etiketi yalnız değerlendirme sütununda ayrıca gösterilir.

Her kaydın indirilebilir System 2 paketi şunları içerir: System 1 sınıf skorları ve karar eşiği; operasyonel birincil kayıt ve sınırlı bağlantılı kayıtlar; gözlenen ilişki sinyalleri; gerçek çok sınıflı modelden TreeSHAP katkıları. Altı sınıfın ham skorları ve olasılıkları yerel modelle yeniden doğrulanır. Katkılar seçilen sınıf ile en güçlü alternatifin **ham skor farkını** açıklar; toplam hedef skorunun veya gerçek kök nedenin açıklaması değildir.

Paket, araştırma vaka numarası/ağ adı, yayıncı gerçek sınıfı, beklenen cevap, neden grafı ve mutasyon günlüğünü içermez. Operasyonel kayıt kimlikleri izlenebilirlik için korunur. Kanıtlar etiketlerden seçilmez; ilişki anahtarları ve aynı satıcı adaylarından getirilir. Tablo başına 30 kayıt sınırı ve kesilen kayıt bilgisi bulunur. **Gerekli kanıtın tamamının getirildiği henüz doğrulanmadı**; bu durum pakette açıkça işaretlidir.

LLM ve mevzuat gerekçelendirmesi çalıştırılmadı. İkinci aşama [aktarım sözleşmesini](SYSTEM1_SYSTEM2_CONTRACT.md) kullanabilir. Uzman olmadan sentetik neden/aile uyumu, kaynak kimliği doğruluğu, desteklenmeyen iddia ve eksik kanıtta çekimserlik ölçülebilir. Başka bir LLM'nin değerlendirmesi uzman doğrulaması sayılmaz. VUK/KDV/MASAK için tarih/sürüm ve resmi kaynaklarla desteklenen gerekçeler ayrıca kurulacaktır.

## Doğrulama ve tekrar üretim

26 ilgili Python testi geçti; çok sınıflı gerçek model katkıları, etiketsiz paket, ayrı kapsam dışı sınıfı, desteklenmeyen sınıfta çekimserlik, bütün kayıt evreninde kapasite ve salt okunur API kontrol edildi. TypeScript/üretim derlemesi başarılı. Gerçek Edge ile masaüstü ve 390 piksel mobil görünüm, kaynak/aile/kaçırma filtreleri, paket, mevzuat kapsamı ve geçersiz raporda sonuçların gizlenmesi doğrulandı. [Doğrulama kaydı](benchmarks/payables_model_20261021_validation.json).

Uygulama: [Fatura ve ödeme kontrolü](http://127.0.0.1:8768/). API uçları salt okunurdur: `/api/payables-model/report`, `/cases`, `/system2-packet/{cohort}/{identity}`. API isteği eğitim veya LLM çağrısı başlatmaz.

```powershell
.\.venv\Scripts\python.exe -m payables_model.pipeline verify
.\.venv\Scripts\python.exe -m pytest -q tests/test_payables_model.py tests/test_payables_model_service.py tests/test_payables_pilot.py tests/test_review_mode.py --basetemp=output/tests/payables-model-regression
cd web
npm run build
node e2e/smoke-payables-model.cjs http://127.0.0.1:8768
```

Yeni boş deney için sıra `prepare → calibration → train → test → predict → evaluate → verify` olur. Mevcut sürüm dosyaları üzerine yazılmaz; modelde/eşikte iyileştirme yapılırsa yeni sürüm, kalibrasyon ve test gerekir. İlk başarısız ön kontrolün kaydı deney planında korunur. Bu rapor görüldükten sonra mevcut testler yeni kör test olarak tekrar kullanılmaz.
