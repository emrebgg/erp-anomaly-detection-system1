# Ön çalışma yanıtı ve kanıt incelemesi

3 Kasım 2026. Bu not, önceki projelerin bileşenlerinden yararlanılacağı ifadesinin somut veri, işlem ve tamamlanmış deney sonucuyla desteklenmesi için hazırlanmıştır. Başvuru gönderimi değildir.

## Başvuruda kullanılacak son metin

Önceki çalışmalarımızda, satıcı faturası ve ödeme kayıtlarındaki mükerrerlik ve mutabakat sorunlarını inceleyen çalışan bir anomali tespiti ve LLM destekli inceleme prototipi geliştirilmiştir. 24 Ekim 2026 tarihli System 1 V3 deneyinde, sentetik SynB2B-Fraud kaynağında 500.000 farklı işlem ve FinRCA kaynağında 11.250 vaka ayrı değerlendirilmiştir. İşlem geçmişi ve ilişkili kayıtları kullanan seçilmiş CatBoost profili için SynB2B’de ortalama precision %92,39, recall %73,70; korunan FinRCA modeli için sırasıyla %92,26 ve %99,89 ölçülmüştür. Önceden belirlenen kabul koşullarının tamamı karşılanmamıştır.

LLM aşamasında, 28 Ekim 2026 tarihli kontrollü pilotta Qwen3.5 ve DeepSeek V4.1 Flash modelleri, daha önce incelenmiş sentetik dünyalardan seçilen 30 farklı kayıt üzerinde üç kanıt/istem koşulunda karşılaştırılmış; 180 kayıt–koşul değerlendirmesi tamamlanmıştır. İlişkili kayıtlar ve hesaplanmış olgularla desteklenen, güçlendirilmiş istemli DeepSeek–ML birleşimi, SynB2B’nin 15 kayıtlık alt grubunda temel modelin kaçırdığı 5 ek hedefi yeni yanlış alarm üretmeden bulmuştur. FinRCA’nın 15 kayıtlık alt grubunda ise 1 ek hedef bulunurken 3 yeni yanlış alarm oluşmuştur. Bu sonuçlar, kanıt kapsamının ve yanlış alarm yükünün birlikte değerlendirilmesi gerektiğini göstermiştir.

Bu bulgular belirtilen sentetik veriler ve pilot koşullarıyla sınırlıdır. Gerçek işletme başarısı ölçülmemiş; açıklamalar bağımsız insan değerlendirmesinden geçirilmemiştir. Projelerin birleştirilmesinde mevcut anomali tespiti, ilişkili kayıt getirme, kaynak atfı ve çıktı denetimi bileşenlerinden yararlanılması; ortak sistemin ayrıca değerlendirilmesi planlanmaktadır.

## Başvuru kapsamının seçimi

- Mevcut ortak başvuru taslağı `BASVURU_TASLAGI_2026.md`, satıcı faturası ve ödeme kayıtları için iki aşamalı tespit ve açıklamaya odaklanır. Yukarıdaki metin bu kapsamı destekler.
- Depodaki eski muhasebe fişi, satış, BPI süreç incelemesi ve daha yeni hastane satın alma çalışmaları ayrı deneylerdir. Tarihli belgelerdeki “güncel” ifadesi o belgenin dönemine aittir. Farklı görevlerin oranları tek başarı yüzdesine dönüştürülmemiştir.
- Diğer projenin kodu ve verisi bu incelemede sunulmadığı için projeler arası bütünleştirme tamamlanmış bir çalışma olarak anlatılmamıştır. Bu depodaki ML–LLM prototipi ile ileride yapılacak projeler arası bütünleştirme farklı kapsamlardır.
- Kanıtlar, vaka odaklı ve tek turlu LLM açıklama/karar desteğini gösterir. Genel amaçlı, çok turlu bir chatbotun başarısı ölçülmüş kabul edilmez.

## Doğrulanan çalışmalar

| Çalışma | Veri ve işlem | Kayıtlı sonuç | Yorum sınırı |
|---|---|---|---|
| System 1 V3 | Aynı 360.000 SynB2B eğitim satırı; CatBoost ve HistGradientBoosting ile 6 yeni eğitim, 12 korunan model; 5 SynB2B ve 5 FinRCA test ağı | SynB2B 500.000 işlem: seçilen `rhythm_catboost` P=%92,39, R=%73,70. FinRCA 11.250 vaka: korunan model P=%92,26, R=%99,89 | Rapor değerleri kaynak başına 5 test ağı ve 3 eğitim tohumu üzerinden ortalamadır. FinRCA ağırlıkları/eşiği değiştirilmedi. `acceptance_met=false`, `promoted=false`; gerçek şirket doğrulaması yok |
| En yeni mükerrerlik modeli deneyi, 2 Kasım | Aynı 360.000 satır / 264 girdiyle 6 yeni ikili model; 250.000 yeni sentetik test kaydı, 750 tekrar hedefi | İkili–çok sınıflı CatBoost AP farkı −0,70 yüzde puan; HGB +2,98 puan. Birincil kabul başarısız | Yalnız mükerrerlik/hedef dışı görevidir. Otomatik karar noktasının bulunamaması ve tanımsız precision saklanmıştır. Üretime terfi edilmedi |
| System 2 V2, 28 Ekim | Önceki pilotla çakışmayan 100 sentetik kayıt: 45 SynB2B, 55 FinRCA; yerel ve uzak model; ML hipotezi modele gösterildi | SynB2B’de uzak birleşim P=%80,00→%69,23, R=%60,00→%90,00; FinRCA’da yeni hedef bulunmadı, yanlış alarmlar arttı | Genel başarı artışı yok. Görülmüş sentetik dünyalarda ayrılmış kayıt deneyi; ML’den bağımsız kör LLM deneyi değil |
| Kontrollü System 2 pilotu, 28 Ekim | Önceki 100+100 pilot kayıtlarından ayrı 30 kayıt, 2 model, 3 koşul; toplam 180 kayıt–koşul sonucu | Güçlendirilmiş tam kanıt koşulunda uzak birleşim: SynB2B TP/FP/FN/TN=10/0/0/5; temel ML=5/0/5/5. FinRCA birleşim=6/3/0/6; temel ML=5/0/1/9 | Her kaynak 15 kayıt. Aynı üreticilerin daha önce incelenmiş sentetik dünyaları. Birleşim, ham LLM kararı ve kanıt kapısının ortak sonucudur; yalnız istem katkısı değildir |
| Yerel LLM çıktı sözleşmesi, 2 Kasım | 48 farklı sentetik girdi, 34 farklı olgu paketi; 36 aktif vaka/LLM kolu, toplam 72 gerçek çağrı | JSON kolunda 28/36; kesin kimlik şemasında 34/36 mekanik sözleşme geçişi | Anlamsal doğruluk, hukuki doğruluk ve insan okunabilirliği ölçülmedi. Geçen metinlerde de miktar/tutar ve eksik belge anlatımı sorunları görüldü |
| Tipli kanıt ve sunum seçimi, 2 Kasım | 60 yeni sentetik girdi, 10 ilişkili grup; 126 benzersiz gerçek çağrı ve 24 tekrar kullanım | Aynı serbest metin görevinde mevcut paket 43/46, ek alanlı paket 37/46. Daha dar sunum seçimi görevi 34/34 | Ek alanların bu sözleşme ölçüsünü iyileştirmediği sonucu korundu. 34/34 farklı bir görevdir; anlam/hukuk doğruluğu yüzdesi değildir |
| Satın alma kontrol verisi V2 | 1.016 tekil sentetik girdi, 244 bağlantılı grup, 1.152 ayrı kontrol sorusu; tekilleştirme ve ilişki gruplama | 1.116/1.152 geliştirici kontrol beklentisi, 1.152/1.152 izinli kaynak beklentisi eşleşmesi; 36 muhafazakâr uyuşmazlık saklandı | Etiketler geliştirme sırasında görüldü. Bağımsız kör test, model eğitimi sonucu veya hukuki doğruluk ölçümü değildir |
| Gerçek BPI 2019 süreç gösterimi | 251.734 satın alma kaleminin süreç kategorisine göre taranması | 16 gözlenen sıra sapması ve 663 inceleme sinyali. Ayrı 530 kontrollü örnekte TP=60, FP=0, FN=0, TN=470 | Gerçek kaynakta bağımsız uzman anomali/hile etiketi yok; gerçek precision/recall `null`. Kontrollü müdahale sonucu gerçek hile başarısı değildir |
| 3 Kasım ödeme ve sözleşme kontrolleri | Ödeme: 50 farklı girdi / 50 kontrol. Sözleşme: 46 farklı girdi / 47 kontrol | İki kayıtlı kontrol raporunda da `passed=true` | `legal_validation=false`, `independent_test=false`. Bunlar yazılım/kontrol örnekleridir; 280/213 yazılım testi vaka sayısı veya ML başarısı değildir |

## Bu incelemede yapılan doğrulamalar

1. `payables_model_v3.pipeline verify` başarıyla tamamlandı. Yayın raporu, metadata ve ilgili kod özetleri doğrulandı. Kayıtlı raporun `worlds` alanında 5×100.000 SynB2B işlemi ve 5×2.250 FinRCA vakası ayrıca sayıldı.
2. `repeat_specialist.pipeline verify` başarıyla tamamlandı: 250.000 farklı test satırı ve üretime terfi edilmediği doğrulandı. Model, kaynak ve kilitli tahmin dosyalarının mevcut doğrulama akışı çalıştırıldı.
3. `procurement_llm_study.pipeline verify` başarıyla tamamlandı: 144 ham kol/vaka kaydı, 72 gerçek çağrı, dosya bütünlükleri ve raporun yeniden hesabı doğrulandı.
4. `procurement_grounding.study verify` başarıyla tamamlandı: 126 benzersiz ham kayıt, dosya bütünlükleri ve raporun yeniden hesabı doğrulandı.
5. `research_tools.procurement_data_quality --verify` başarıyla tamamlandı: 7 dosya, 1.016 tekil girdi, 244 grup ve ilişkili gruplar arasında bölüm sızıntısı bulunmadığı doğrulandı. Bu, verinin bağımsız veya uzman etiketli olduğu anlamına gelmez.
6. Kontrollü 30 kayıtlık pilotun iki sağlayıcı için değerlendirme kilitleri, ham yanıt kilitleri ve yayımlanan raporların asıllarıyla eşleşmesi kontrol edildi. 180 kayıt–koşul sonucundan kaynak/koşul/yöntem bazında 36 ayrı TP/FP/FN/TN tablosu bağımsız olarak yeniden hesaplandı; kayıtlı raporlarla tamamı eşleşti.
7. Başvuruda kullanılan dört oran doğrudan `profiles.rhythm_catboost.target_precision/target_recall` ve `profiles.retained_v2.target_precision/target_recall` alanlarından kontrol edildi. LLM pilotundaki ek hedef ve yanlış alarm sayıları `v3_full` kolunun aynı kaynak/örneklemdeki `ml` ve `hybrid` tablolarından hesaplandı.
8. Belgelerde anılan `output/tests/procurement-data-v2.xml`, `output/tests/procurement-study.xml` ve `output/playwright/procurement-project/result.json` dosyalarının bu çalışma kopyasında bulunduğu kontrol edildi. Bu tur tüm yazılım testleri yeniden çalıştırılmadı; eski test sayılarına yeni test koşusu anlamı yüklenmedi.

Yeni model eğitimi, yeni LLM üretimi veya yeni deney sonucu oluşturulmadı. Mevcut raporlar ve ham sonuçlar değiştirilmedi. Bu inceleme bütün depo kodunun hatasız olduğuna dair bir yazılım denetimi veya bağımsız bilimsel/hukuki doğrulama değildir; başvuru ön çalışma iddialarının mevcut kanıtlarla eşleşmesini inceler.

## Metne tamamlanmış sonuç olarak eklenmeyen işler

- Başvuruda planlanan 600 yeni kayıtlık destek dönemi araştırması.
- 60 vaka için 180 açıklamanın bağımsız insan puanlaması; hazır değerlendirme formu, tamamlanmış puanlama değildir.
- Gerçek işletme/hastane verisi üzerinde doğrulanmış yanlış alarm ve yakalama oranı.
- Bütün mevzuatı kapsama veya somut işlemin hukuken kesin aykırılığı.
- Diğer projeyle yapılacak bütünleştirmenin tamamlandığı veya mevcut oranların yeni veriye aynen aktarılacağı iddiası.

## Temel kanıt dosyaları

- Başvuru: [güncel ortak taslak](BASVURU_TASLAGI_2026.md).
- ML: [System 1 V3 anlatımı](../PAYABLES_MODEL_V3.md), [kilitli V3 sonuçları](../benchmarks/payables_model_v3/report.json).
- Son model deneyi: [mükerrerlik sonuçları](../REPEAT_SPECIALIST_RESULTS.md), [rapor](../benchmarks/repeat_specialist_v1/report.json).
- LLM pilotu: [kontrollü pilot sonuçları](../system2_controlled/SONUCLAR_20261028.md), [yerel rapor](../benchmarks/payables_system2_controlled_v1/controlled-20261028-a-ollama.json), [uzak rapor](../benchmarks/payables_system2_controlled_v1/controlled-20261028-a-evren.json).
- Açıklama deneyleri: [48 vaka](../PROCUREMENT_LLM_RESULTS.md), [60 vaka](../PROCUREMENT_GROUNDING_RESULTS.md).
- Kontrol verisi: [V2 veri açıklaması](../PROCUREMENT_DATA_V2.md), [değerlendirme](../benchmarks/procurement_data_v2/evaluation.json).
- Gerçek süreç gösterimi: [anomali türleri ve sınırları](../../ANOMALY_RECOGNITION.md), [BPI raporu](../../outputs/bpi_recognition_v3/report.json).
- Güncel tez kapsamı: [yöntem ve değerlendirme](../THESIS_METHOD_AND_EVALUATION.md), [erişim koşulları](../THESIS_NO_EXPERT_ROUTE.md).
