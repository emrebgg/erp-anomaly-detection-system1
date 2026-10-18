# Alan içi karşılaştırma · kayıtlı protokol

Öğretim üyesinin üç hedefi: alan içi temel modeli aşmak, farklı kaynaklarda sınamak ve LLM olmadan işlem açıklaması sunmak. Bu deney ilk iki hedef içindir; satış açıklamaları ayrı kanıt paketidir.

## Önceden belirlenen deney

- **SynB2B-Fraud:** yayıncının 100.000 sentetik B2B kaydı. Makaledeki kronolojik %70/%30 ayrımı: 70.000 eğitim, 30.000 test, testte 888 pozitif. Bu test daha önceki proje çalışmalarının bir bölümünü içerir; yeni kör test değildir.
- **UCI Shill Bidding:** eBay kaynaklı 6.321 teklif veren/ihale gözlemi; davranış ve kümeleme temelli 675 pozitif etiket. İhale grupları ayrılır: 4.390 eğitim / 1.931 test (199 pozitif), 564 / 243 ayrı ihale. **609 teklif veren iki tarafta da bulunur.** Dokuz yayımlanmış özet özellik kullanılır; ham olay akışı olmadığı için canlı veya yeni teklif verene genelleme iddiası yoktur. Eğitim/test arasında aynı dokuz özellik vektörü yoktur.
- İki kaynakta **CatBoost 400 ağaç, derinlik6, öğrenme oranı0,05**, üç tohum11/22/33. Her kaynakta ağırlıklar yeniden öğrenilir; kaynaklar arası doğrudan aktarım denenmez. Veri şemaları farklıdır.
- SynB2B kontrolleri: makaledeki beş ham alanla Logistic Regression ve HistGradientBoosting; aynı kapasiteli ham CatBoost; aynı 74 geçmiş özelliği kullanan HistGradientBoosting. Böylece temsil ve model ailesi katkısı ayrılabilir. Etiket/topoloji/kimlik alanları girdi değildir; bağlam yalnız geçmiş olaylardan hesaplanır.
- Shill kontrolleri: aynı dokuz özellikte Logistic Regression ve HistGradientBoosting. Kaynağın önceden hesaplanmış özelliklerinin bütün veri kümesinden bilgi taşıma ihtimali açıkça korunur; tarafımızdan ham olaylardan yeniden kurulmuş nedensel özellikler değildir.
- Arama/seçim yok. **Bütün 24 model**, ilk yeni test skoru hesaplanmadan önce dondurulur. Precision/recall/F1 eşiği sabit0,5; testten eşik seçilmez. Ana ölçüt Average Precision (**AP**). Trapez PR-AUC, ROC-AUC, ROC üzerinde enterpole edilmiş %5 FPR recall ayrıca raporlanır. AP accuracy veya recall değildir.
- Birincil hipotez: SynB2B'de yeniden eğitilen ham HGB'ye göre ortalama AP farkı ≥1 yüzde puan ve eşlenmiş %95 tedarikçi bootstrap aralığının alt ucu >0. Diğer güçlü kontroller ve ikinci kaynaktaki başarısızlıklar da saklanır. 500 ortak grup çekilişi; üç tohum aynı testi kullanır, sayılar toplanmaz. Aralık sabit model/veri koşulludur; yeni şirket genellemesi değildir.

## Yayınla karşılaştırma sınırı

[SynB2B makalesi](https://doi.org/10.5281/zenodo.21670659) ham HGB için PR-AUC0,6063 / ROC-AUC0,8443, ham LR için PR-AUC0,2916 bildirir. Aynı kaynak, alanlar ve test büyüklüğü kurulmuştur. Ancak referansların bütün hiperparametreleri ve PR integral uygulaması verilmemiştir. Bu nedenle **yerel yeniden çalıştırma ile kıyas ana kanıttır**; yayımlanan sayılar referanstır. “Makaleyi birebir ürettik” veya “SOTA” denmez. Yüksek sentetik başarı gerçek şirkette aynı başarıyı kanıtlamaz.

[UCI veri kaydı](https://archive.ics.uci.edu/dataset/562/shill+bidding+dataset), DOI10.24432/C5Z611, CC BY4.0. [Etiketleme çalışması](https://arxiv.org/abs/1808.07288) davranış temelli hedeflerin kapsamını açıklar. Bu, satın alma faturası verisi değildir; ikinci ticari hile sınıflandırma görevidir. İki kaynağın skorları tek ortalamaya dönüştürülmez.

## Tekrar üretme

```powershell
.\.venv\Scripts\python.exe -m domain_benchmark.pipeline --phase prepare
# plan.json kod ve kaynak SHA256 değerleriyle Git'e kaydedilir; henüz eğitim yok.
.\.venv\Scripts\python.exe -m domain_benchmark.pipeline --phase fit
.\.venv\Scripts\python.exe -m domain_benchmark.pipeline --phase evaluate
.\.venv\Scripts\python.exe -m pytest tests/test_domain_benchmark.py -q
```

Yerel paket `outputs/domain_benchmark_v1` altındadır. Git yalnız toplu plan/fit/freeze/rapor/manifest JSON dosyalarını içerir; model, ham veri ve işlem bazlı tahminler paylaşılmaz. Kod, kaynak veya model değişirse mevcut paket doğrulamayı reddeder. Sonuçtan sonra protokol değiştirilmez; yeni deney yeni sürüm gerektirir.

## Dondurulmuş sonuçlar

Protokol eğitimden önce **cf82197** commitinde kaydedildi. Altı paket içinde bütün24 model eğitilip dondurulduktan sonra testler puanlandı. Aşağıdaki değerler aynı holdout üzerinde üç model tohumunun ortalamasıdır; test sayısı üçle çarpılmaz.

| Kaynak / yöntem | AP | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| SynB2B ham LR | %27,66 | %35,12 | %39,75 | %37,30 |
| SynB2B ham HGB | %59,90 | %99,73 | %40,88 | %57,99 |
| SynB2B ham CatBoost, aynı kapasite | %66,38 | %99,70 | %37,24 | %54,22 |
| SynB2B geçmiş bağlamı + HGB | %99,35 | %97,41 | %93,13 | %95,22 |
| **SynB2B System1, geçmiş + CatBoost** | **%99,57** | **%96,97** | **%93,84** | **%95,38** |
| Shill LR | %98,00 | %85,78 | %100 | %92,34 |
| Shill HGB | %99,9781 | %99,49 | %98,99 | %99,24 |
| **Shill System1 CatBoost** | **%99,9958** | **%99,33** | **%99,83** | **%99,58** |

Precision/recall/F1 sabit0,5 eşikte. AP eşikten bağımsız sıralama ölçütüdür. [Bütün sonuçlar](benchmarks/domain_benchmark_v1/report.json) ayrıca trapez PR-AUC, ROC, tekrarlar ve hata sayılarını içerir.

SynB2B ham HGB'ye AP farkı **+39,6659 yüzde puan**, koşullu%95 aralık **+36,0200…+43,6350**; kayıtlı yerel hedef sağlandı. Aynı kapasiteli ham CatBoost'a fark+33,1933 puan. Fakat **aynı geçmiş bilgisindeki HGB'ye yalnız+0,2239 puan**, aralık **−0,0022…+0,5085**: bu güçlü kontrolden üstünlük gösterilmedi. Ana bilimsel bulgu işlem geçmişi temsilinin katkısıdır; yeni öğrenme algoritması üstünlüğü değildir. Shill'de HGB'ye fark+0,0178 puan, aralık−0,0097…+0,0766: burada da kesin üstünlük yoktur.

Örnek SynB2B tohum11: **836TP /24FP /52FN /29088TN**. T2 yakın tekrarların yalnız59/94'ü bulundu; diğer tohumlarda63/94 ve60/94. Genel yüksek skor bu zayıflığı ortadan kaldırmaz. T3 veT5 üç tohumda da%100 recall verdi; sabit sentetik şablonların kolay öğrenilebilmesi gerçek dünya genellemesi değildir.

Sonraki deney için öncelik: yalnız eğitim/verifikasyon tarafında T2 tekrarlarını geçerli periyodik faturalardan ayıran özellikler ve kalibrasyon politikası geliştirmek; ardından önceden ayrılmış, mevcut sonuçlarla tasarlanmamış bir kaynak veya farklı üretim mekanizmasında sınamak. Bu V1 testine bakıp ayarlanan bir V2, bağımsız kör sonuç olarak sunulmaz.
