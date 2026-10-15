# Doğrulama kaydı · 15 Ekim 2026

İki ayrı System 1 deneyi tamamlandı. ERP simülasyonu ile gerçek kart işlemlerinin etiketleri, modelleri ve sonuçları birleştirilmedi. LLM kullanılmadı. Hiçbir deney birlikte %90 precision/recall hedefini karşılamadı.

| Deney | Değerlendirme | TP / FP / FN / TN | Precision | Recall |
|---|---|---|---:|---:|
| ERPsim V6 | 3 dış × 2 iç grup katı; 32.558 belge | 9 / 21 / 9 / 32.519 | %30 | %50 |
| ULB/Worldline kart V1 | Önceden sabitlenen zaman testi; 92.576 işlem | 81 / 10 / 34 / 92.451 | %89,01 | %70,43 |

## ERP gerçek paket kontrolleri

`pytest tests/test_erpsim_grouped_artifacts_v6.py`: **4 geçti** (150,67 saniye).

- 40 kaydedilmiş sınıflandırıcının parametreleri, kaynak/model/girdi hash'leri ve aşama skorları yeniden doğrulandı.
- İç seçimler, dış kararlar, metrikler ve son kullanım seçimi dosyalardan yeniden üretildi.
- Ham geliştirme kaynaklarından etiket ve 22.666 grup imzası yeniden kuruldu. İç/dış ayrımlarda grup kesişimi sıfır; 32.540 negatif korundu.
- Paketin kopyasında değiştirilmiş dosya reddedildi; asıl artifact değişmedi.

İlgili ERP V6 grup/ilişki/pipeline/devam/export/servis/API birim testleri ayrıca **54 geçti** (12,42 saniye).

`erpsim_context.export_grouped_v6` doğrulanmış bağımsız Türkçe HTML raporu üretti: `outputs/erpsim_grouped_v6_report.html`. Aggregate metadata `docs/benchmarks/erpsim_grouped_v6_complete` altında; satır verisi/ağırlık içermez. Yerel kesinti/dtype devam adaptörünün kaynak bağı ve sekiz devralınan model [protokolde](ERP_SIM_GROUPED_V6.md) açıklandı.

## Kart gerçek paket kontrolleri

`pytest tests/test_payment_artifacts.py`: **4 geçti** (13,79 saniye). Resmî kaynağın hash, 284.807 satır ve 492 pozitif doğrulaması; gerçek zaman ayrımı; bütün son test negatiflerinin korunması; beş modelin eğitim nüfusu/parametre/29 girdi şeması; tekrar hesaplanan doğrulama eşikleri, seçim ve test skor/metrikleri kontrol edildi.

Kart API, servis, indirme, ayrım, pipeline ve iki deneyin aggregate metadata testleri: **45 geçti**. Bağımsız incelemede API/servis/gerçek artifact birleşimi ayrıca **20 geçti**. Bu test sayıları farklı kapsamlar içerir; tek koşunun toplamı gibi toplanmaz. Kısıtlı Windows ortamındaki iki TestClient koşusu yanıt vermedi; aynı testler normal yerel izinlerle ayrı süreçte tamamlandı. Deney/model/kaynak dosyası değiştirilmedi.

## Gerçek Edge kontrolleri

`npm run smoke:erpsim-grouped -- http://127.0.0.1:8000 --screenshots`:

- **5 karar modu × 4 sonuç = 20 liste**, beş kaynak/yerel TreeSHAP kanıtı.
- Skor/eşik/karar, yayıncı etiketi, dış kat modeli ve katkı toplamı gerçek yanıtlarla eşleşti.
- İki UI model modu, 390 px taşma kontrolü, kontrollü GET 503'te eski metrik/kanıt gizleme ve toparlanma geçti.
- **26 API GET**, sıfır tarayıcı hatası, sıfır GET dışı istek.
- Kontrolün iki ilk denemesi metin seçicisi nedeniyle takıldı; belge kimliği için satır ve başlık seçicileri düzeltildi. Uygulama verisi veya model sonucu değiştirilmedi.

`npm run smoke:card-payments -- http://127.0.0.1:8000`:

- **6 model modu × 4 sonuç = 24 liste**, altı model kanıtı/native TreeSHAP doğrulaması.
- Model değişiminde eski kanıt temizliği, 390 px taşma kontrolü ve kontrollü GET 503'te metrik gizleme geçti.
- **31 API GET**, sıfır tarayıcı hatası, sıfır GET dışı istek.

`npm run build` geçti. `npm run lint` hata vermedi; mevcut üç Fast Refresh uyarısı bu değişikliğin dışındadır.

## Yorum

V6 geliştirme verisi daha önce araştırıldı; yeni kör gerçek şirket testi değildir. Pozitif belge desteği yalnız 18'dir. Kart veri seti gerçek işlemdir ancak iki günlük eski anonim örneklemdir; müşteri ayrımı doğrulanamaz, PCA alanları hukuki/iş açıklaması vermez. Kart testini yeni aramalar için tekrar kör test diye adlandırmayacağız. Ayrıntılar: [V6](ERP_SIM_GROUPED_V6.md), [kart V1](CARD_PAYMENTS_V1.md).
