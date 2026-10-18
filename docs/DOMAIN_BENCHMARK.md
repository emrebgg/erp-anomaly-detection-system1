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
