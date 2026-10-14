# 14 Ekim 2026 — ERPsim System 1 doğrulaması

Pilot muhasebe belgeleriyle sınırlıdır. Yeni hesap/satır v2 ve geniş kaynak/hesap v3 deneyleri, 200.629 kaynak satırlı SAP ERPsim simülasyonunda ölçülmüştür. Yayıncı etiketleri vardır; gerçek şirket denetçisi doğrulaması yoktur. Gerçek BPI ve SALT aday sayıları bu precision/recall sonuçlarıyla birleştirilmez.

## Sonuç ve kabul kararı

| Deneyde OOF ile seçilen model | OOF TP / FP / FN | OOF F1 | OOF AP | Önceden görülmüş stres TP / FP / FN | Stres precision / recall |
|---|---:|---:|---:|---:|---:|
| Önceki gelişmiş CatBoost | 10 / 9 / 8 | 0,5405 | 0,4173 | 8 / 3 / 6 | %72,73 / %57,14 |
| v2 `doc_account_cb` | 9 / 8 / 9 | 0,5143 | 0,4413 | 4 / 1 / 10 | %80,00 / %28,57 |
| v3 `doc_source_cb` | 12 / 9 / 6 | 0,6154 | 0,3926 | 7 / 2 / 7 | %77,78 / %50,00 |

Geliştirme paydası **32.558 belge / 18 pozitif**, stres paydası **10.207 belge / 14 pozitif**. v3 daha çok pozitif geliştirme belgesi buldu, fakat AP düştü. Önceden sabitlenmiş F1/AP/TP kabul koşulları birlikte sağlanmadı; iki yeni sürüm de başarılı yükseltme olarak etkinleştirilmedi. Önceki v1 ekranı varsayılandır. v3'ün seçili modeli `Corporate_Injury_I`, `Invoice_Kickback_I` ve `Invoice_Kickback_II` stres senaryolarında hiç belge bulamadı. Yüksek precision/recall ve bütün anomali türlerini yakalama hedefi sağlanmış değildir.

Tam aday, eşik, negatif koşu ve senaryo tabloları: [v2 raporu](ERP_SIM_ACCOUNT_V2.md), [v3 raporu](ERP_SIM_SOURCE_V3.md). Sonuçların düşük çıkması rapordan aday çıkarma veya stres sonucuna göre eşik/model değiştirme nedeni yapılmadı.

## Tamamlanan geliştirmeler

- Eğitim katında tamamen negatif belgelerden hesap/rol destekleri ve fiyat oranı medyan/MAD referansları öğrenilir. Pozitif belgenin negatif kardeş satırları referansa alınmaz.
- CatBoost, kategorileri açık belirtilmiş LightGBM ve gerçek sıfırı eksikle karıştırmayan seyrek XGBoost v2'de karşılaştırılır. v3 geniş kaynak şemalı dört CatBoost öğrenicisini karşılaştırır.
- Belge başına maksimum satır ve en yüksek iki satır ortalaması ayrı sabit adaylardır. Satır modelleri satır etiketiyle öğrenir; belge etiketi her satıra kopyalanmaz.
- Yeni modeller CPU'da çalışır. Eski TabICL/GPU deneyi kendi sürümünde kalır.
- Belge özetlemenin eşitlik kontrolünde geliştirme verisindeki süre 67,7 saniyeden 19,9 saniyeye indi; bütün eğitim süresi için aynı hızlanma iddiası yoktur.
- Kesilen v3 kayıtları korunur; devam ayrı çıktı kimliğiyle tamamlandı. Son modeller/eşikler stres koşularından önce donduruldu.
- API raporu dondurma kaydıyla, kaynak etiketleri belge hedefleriyle ve gösterilen ölçümler tahminlerle eşleştirilir. Güven aralıkları ve senaryo sonuçları da yeniden hesaplanır.
- Arayüzde sürüm/model seçimi, belge ve satır girdisi ayrımı, katkı veren kayıtlar, TP/FP/FN/TN kaynak kanıtı ve doğrudan sürüm bağlantıları vardır. Model girdileri nedensel açıklama değildir.
- Temiz CPU kurulumu için ham kaynak doğrulaması ve üç eski kıyas metadata dosyasını hazırlayan araç eklendi. Mevcut farklı dosyayı üzerine yazmaz.

## Yerel kontrol kaydı

Önceki geniş Python koşusu **557 geçti / 4 atlandı**; atlananlardan üçü o anda henüz dondurulmamış v2 paketini bekliyordu. Sonrasında tamamlanan v2 paketinin üç kontrolü geçti. Bu kayıt temiz klondaki CI ile aynı veri kapsamı değildir.

Yeni model/özellik/devam/API/bütünlük/hazırlama odaklı toplu koşu **89 geçti**. Kaynak ölçüm testleri güven aralığı/senaryo kontrolleriyle genişletildi ve **28 geçti**. Bağımsız yeniden eğitim denetiminin dört sentetik kontrolü geçti. Bu sayılar ayrı koşuları belirtir; aynı testlerin tekrarları toplam başarı sayısı gibi toplanmaz.

Tamamlanan v3 paketi için **7 kontrol geçti**: geliştirmeden yeniden model/eşik seçimi, etiket/kimliklerin girdi dışında tutulması, iki stres koşusunun tam kaynak-belge kapsamı, dört nihai modelin kayıtlı skorları yeniden üretmesi, altı satır/belge adayının birleştirme/eşik eşitliği ve bozulmuş paketin reddi. Deney dosyaları değişmedi.

Arayüz build ve lint komutları geçti. Lint, mevcut üç UI bileşeninde Fast Refresh uyarısı veriyor; yeni hata yok. Yerel API v1 ve v2 raporları yeni kaynak/ölçüm kontrollerinden geçti. Gerçek Edge tarayıcı kontrolü de geçti: üç sürüm, dokuz v2 ve altı v3 adayının sonuç sayıları/örnekleri/kaynak kanıtı, maksimum/iki satır birleştirmesi, sürüm değişiminde temizlenen seçim, mobil taşma ve doğrudan sürüm bağlantısı. Kontrol yalnız GET/HEAD istekleri kullandı; karar veya yükleme yazmadı. Bağımsız yeniden fit denetimi simülasyonun geliştirme kayıtlarında yapılır; gerçek şirket doğruluk ölçümü değildir.

GitHub Linux CI'de **517 test geçti / 118 atlandı / 1 uyarı**. Web build/lint ve güvenlik kontrolü de geçti. Veri/ağırlık paketleri depoda bulunmadığı için kaynak/paket gerektiren kontroller CI'de atlanır; bu sonuç yerelde yapılan v2/v3 model tekrar üretiminin yerine geçmez.

## Aşama 2'ye geçiş sınırı

System 2 için kaynak kanıtı hazırlanmıştır; tespit hedefi henüz sağlanmadı. Sıradaki bilimsel adım, modeli ve kabul ölçütlerini sabitleyip bağımsız etiketli zaman/şirket grubunda veya kör uzman değerlendirmesinde sınamaktır. Yalnız 18 geliştirme pozitifiyle daha çok model denemek yeni başarı kanıtı sağlamaz. Mevzuat gerekçelendirmesi için ayrı alanlar ve uzman tarafından doğrulanmış kurallar gerekir.

## Bağımsız yeniden eğitim denetimi

Üç katın normal referansları geliştirme kaynağından yeniden öğrenildi ve **12 sınıflandırıcı bağımsız yeniden fit edildi**. Bütün katların doğrulama olasılıkları, altı belgesel OOF aday skoru ve iki ham satır OOF sütunu kayıtlı sonuçlarla eşleşti. En büyük mutlak fark **0**; kontrol toleransı `1e-12`. Kod/kaynak/ağırlık özetleri başlangıç ve bitişte aynı kaldı. Denetim stres verisini yüklemedi; model/eşik seçmedi ve deney dosyalarını değiştirmedi. Bu kontrol ölçümlerin tekrar üretimini doğrular, gerçek şirket başarısı veya kabul kapısının geçilmesi anlamına gelmez.

Bağımsız denetim kaydı: `docs/benchmarks/erpsim_source_v3_refit_audit/report.json`; bu dosyanın SHA-256 değeri `report.sha256` içinde tutulur.
