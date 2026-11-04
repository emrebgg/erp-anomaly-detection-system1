# Mükerrer fatura uzman modeli - gerçek eğitim ve yeni değerlendirme sonucu

2 Kasım 2026. Deney: `repeat_specialist_v1`. Önceden belirlenen kabul koşulları **birlikte karşılanmadı**. Üretime otomatik terfi yapılmadı. Karşılaştırma yalnız mükerrerlik/hedef dışı görevidir; genel satın alma anomali veya hukuki doğruluk ölçümü değildir.

Altı yeni model, önceki V3'ün aynen korunmuş 360.000 satırı ve 264 sayısal girdisiyle gerçekten eğitildi. Dokuz eski model yeniden kullanıldı. Üç yeni kalibrasyon ağından sonra model/eşikler donduruldu. Beş yeni değerlendirme ağındaki **250.000 farklı kayıt ve 750 mükerrerlik hedefi** puanlandı. Bütün 75 skor vektörü etiketler değerlendirmeye açılmadan kilitlendi. Üç eğitim tohumu kayıt sayısını üçe katlamaz.

## Aynı yeni ağlarda ölçümler

| Yöntem | Mükerrerlik precision | Recall | AP | 1.000 normalde yanlış alarm |
|---|---:|---:|---:|---:|
| İkili CatBoost | Tanımsız / karar yok | %0,00 | %77,44 | 0.000 |
| Çok sınıflı CatBoost | Tanımsız / karar yok | %9,73 | %78,14 | 0.028 |
| İkili HGB | Tanımsız / karar yok | %0,00 | %68,75 | 0.000 |
| Çok sınıflı HGB | Tanımsız / karar yok | %0,00 | %65,77 | 0.000 |
| V1 HGB referansı | Tanımsız / karar yok | %3,73 | %76,00 | 0.011 |

Değerler beş ağ ve üç eğitim tohumu ortalamasıdır. Diğer anomali aileleri ve kapsam dışı örnekler mükerrerlik precision paydasında negatif kalır. Precision tanımsız olduğunda sıfır veya başarılı sonuç diye yazılmaz. Karar noktası bulunmayan koşular atılmaz. Çok sınıflı modellerin tekrar olasılığı aynı ikili eşik kuralıyla değerlendirilir; önceki raporun çok sınıflı tür kararıyla aynı ölçüm değildir.

## Eşleşmiş görev farkı

| Eşleşmiş karşılaştırma | AP farkı ve %95 aralık (puan) | Recall farkı ve %95 aralık (puan) |
|---|---:|---:|
| catboost ikili - çok sınıflı | -0,70 [-1,10; -0,30] | -9,73 [-11,38; -8,58] |
| hgb ikili - çok sınıflı | +2,98 [+0,95; +5,42] | +0,00 [+0,00; +0,00] |

Önce her ağda üç eğitim tohumu ortalanır; sonra beş ağın eşleşmiş farkları 10.000 bootstrap örneklemiyle değerlendirilir. Bu aralıklar aynı sentetik üreticiye koşulludur; gerçek şirket, bağımsız hastane veya yeni üretici belirsizliği değildir. Birincil karşılaştırma CatBoost AP farkıdır; HGB ve diğer ölçüler ikincildir, çoklu karşılaştırma düzeltmesi yapılmadı.

![Aynı girdili görev karşılaştırması](figures/repeat_specialist_v1/objective_comparison.png)

![Eşleşmiş görev farkları](figures/repeat_specialist_v1/paired_differences.png)

## Sınırlı inceleme kapasitesi

| Yöntem | %1 kapasitede yakalama | %1 kapasitede precision | %5 kapasitede yakalama | %5 kapasitede precision |
|---|---:|---:|---:|---:|
| İkili CatBoost | %99,91 | %29,97 | %100,00 | %6,00 |
| Çok sınıflı CatBoost | %99,73 | %29,92 | %100,00 | %6,00 |
| İkili HGB | %98,53 | %29,56 | %99,47 | %5,97 |
| Çok sınıflı HGB | %96,93 | %29,08 | %98,18 | %5,89 |
| V1 HGB referansı | %100,00 | %30,00 | %100,00 | %6,00 |

İnceleme payları ve yakalama ölçüsü planlandı; bu tabloya eklenen precision dökümü kilitli sonuçlardan sonradan türetilen betimsel iş yüküdür, yeni bir doğrulayıcı hipotez testi değildir. Her 50.000 satırlık ağda %1 kapasite 500, %5 kapasite 2.500 kayıt seçer. Hedef oranı %0,3 olduğu için çok yüksek kapsama, otomatik karar için yüksek precision anlamına gelmez. Bu işlem gerçek uzman verimi değildir; eşik başarılarıyla aynı çalışma noktası gibi sunulmaz.

## Kabul ve yorum sınırı

Birincil CatBoost karşılaştırması görev ayrıştırması hipotezini desteklemedi: AP farkı -0,70 puandır. HGB'de fark +2,98 puandır; bu ikincil bulgu, yöntemin öğreniciden bağımsız genel bir kazanç sağladığını göstermez. Hiçbir ikili model kalibrasyon ağlarının tamamında gerekli precision ve doğru aday sayısını birlikte sağlayamadı. Bu nedenle sıralama ölçüsü AP hesaplanmaya devam etse de otomatik karar eşiğinde alarm üretilmedi.

Bu ayrım uygulama açısından önemlidir: sıralama, sınırlı insan inceleme kapasitesinde aday bulmak için yararlı olabilir; aynı skorla yüksek kesinlikli otomatik karar verilebildiği sonucu çıkmaz. Modelin veya LLM'nin hukuki değerlendirmeyi üstlenmesi de bu deneyle desteklenmez. Sonuçlar tek sentetik üreticiye ve burada sabitlenmiş bütçeye koşulludur; farklı bir model aramasının sonucu önceden bilinmez.

```json
{
  "checks": {
    "primary_ap_lower_positive": false,
    "primary_each_world_mean_precision_at_least_90": false,
    "primary_mean_recall_at_least_80": false,
    "primary_recall_lower_positive": false
  },
  "met": false,
  "production_promoted": false
}
```

İkili hedef fonksiyonu, çok sınıflı hedefle aynı ağaç/iterasyon bütçesinde karşılaştırıldı; kayıp fonksiyonlarının hesap yükü ve kapasitesi eşit varsayılmadı. V1 HGB farklı girdiler/eğitim kapsamıyla güçlü bir referanstır, saf amaç karşılaştırmasının kolu değildir. Sonuçlara göre eşik, model veya kabul koşulu değiştirilmedi.

Yeni ağlar 50.000 satırlıdır; eski V3 ağları 100.000 satırlıydı. Önceki raporlardaki yüzdelerle doğrudan sürüm sıralaması yapılmaz. Ham kurum kimlikleri ve değerlendirme cevapları model girdisi değildir; üretici aynı olduğu için gerçek kurum aktarımı iddia edilmez. Yeni satın alma kontrol V2 seti bu ML eğitimine karıştırılmadı.

Kalibrasyon sırasında eski V1 referans kaydında sınıf listesi bulunmaması teknik kesinti oluşturdu. İlk deneme ve kaynak kopyası korundu. Yalnız referansın yerel altı sınıf sırası açıkça doğrulandı; modeller, ham kalibrasyon kayıtları ve matrisler değişmeden taşındı. İlk kalibrasyon sonuçlarının bu uyumluluk düzeltmesinden önce görülmüş olduğu kayıtta açıkça belirtilir. Parametre/eşik kuralı değiştirilmedi; değerlendirme verisi henüz üretilmemişti. Ayrıntı önceden yazılan plana eklenen uygulama kaydındadır.

Mevcut mevzuat ve LLM zinciri korunur. Bu deney, bir model alarmının hukuka aykırılık olduğunu veya LLM gerekçesinin doğru olduğunu göstermez. Resmî metin, işlem tarihi, kurum kapsamı ve bağımsız uzman değerlendirmesi ayrı gerekliliklerdir.

## Tekrarlama ve kanıt

Önceden yazılan plan: [deney planı](REPEAT_SPECIALIST_PLAN.md). Dosyalar: `docs/benchmarks/repeat_specialist_v1/`. Kod, kaynak veri, model, eşik ve tahmin özetleri ayrı ayrı saklandı. `python -m repeat_specialist.pipeline verify` hem yayın hem yerel model/veri dosyalarını doğrular. Grafikler PNG ve SVG biçimindedir. Model dosyaları ve ham yeni değerlendirme kayıtları `outputs/repeat_specialist_v1/` altında korunur.

Yöntem dayanakları: [CatBoost amaç fonksiyonları](https://catboost.ai/docs/en/concepts/loss-functions-classification), [ayrı veride eşik seçimi](https://scikit-learn.org/1.9/modules/classification_threshold.html). Hazır öğreniciler kullanılmıştır; katkı iddiası yeni bir boosting algoritması değildir.
