# Satış denetimi V2 · doğrulama ve terfi kararı

Ön kayıt `9bf3412`. [Tam yöntem/sonuç](SALES_AUDIT_V2.md), [ön kayıt planı](SALES_AUDIT_V2_PLAN_2026-10-18.md). V1’in görülmüş testi kullanıldı; yeni kör test iddiası yok. Kayıtlı deney kodu eğitim/sonuç sonrası değiştirilmedi.

## Karar

**V1 varsayılan kalır.** V2 ortalama recall %88,54’e çıktı, precision %84,61’e ve AP %92,75’e düştü. F1 %86,15→%86,49. Birlikte %90 hedefi yok; eşleştirilmiş fark aralıkları sıfırı içeriyor. Bu tüm ölçümlerde iyileşme veya kesin üstünlük diye sunulmaz. Üç model tohumu aynı2.442 rapordadır; sayıların toplamı yeni kayıt sayısı değildir.

Önceden sabit demo tohum11: V1 219TP/36FP/34FN, V2 217TP/32FP/36FN. V2 yeni9 pozitif yakalarken önceden yakalanan11 pozitifi kaçırdı;13 ek ve17 giderilen yanlış alarm var. Bu tek koşu, üç koşunun recall ortalaması artmış olsa da kendi içinde recall artışı sağlamaz. İyi test tohumu seçilmedi.

## Yapılan kontroller

- Yeni protokol, API, kaynak içermeyen metadata, tam V2 artifact, açıklama paketi ve eski satış/benchmark/fatura kontrolleriyle58 ayrı yerel test doğrulandı. İlk birleşik koşuda56 geçti; bir tam replay testi, paralel ExtraTrees’in yaklaşık1e-16 yakın skorları farklı sıralaması nedeniyle AP tam eşitliği varsayımında başarısızdı. Sonraki replay/açıklama grubunda9 test geçti. Eski sonuç değiştirilmedi: metrikler dondurulmuş NPZ’den tam doğrulanır, modelden yeniden hesaplanan skorlar1e-12 toleransta ve bütün test kararları aynı kalır. Detay tam raporda.
- Üç OOF model paketi yeniden yüklendi. Kat temsilcileri ayrıldı; her ürün dağılımı yalnız kat eğitim temsilcilerinden yeniden kuruldu. OOF kaynak satırları, tahminleri, aile seçimi ve AP’ler tekrar doğrulandı. Seçimde15, finalde12 yeni fit ve6 eski CatBoost ağırlığının yeniden kullanımı kayıtlıdır.
- Üç final paketindeki bütün modellerin skorları ve dört eşik politikası yeniden üretildi. Kalibrasyondan gelen eşikler, test sınıf etiketleri, kaynak satırları ve temsilci rolleri doğrulandı. V1 ham/ürün CatBoost skorları ve ilk üç eşik politikası orijinal V1 ile eşleşti.
- Karar değişimi toplamları kaynak raporlardan yeniden hesaplandı. Yeni yakalanan, yeni kaçırılan, ek/giderilen yanlış alarm filtreleri ve bileşik filtre/boş sonuç davranışı doğrulandı.
- Yerel TreeSHAP paketi2.442 rapor/28 özellik içeriyor. Başlangıç + bütün katkılar = ham model çıktısı maksimum hatası **2,31e-14**. Sigmoid ham çıktı bütün dondurulmuş ana skorlarla1e-12 toleransta eşleşti. Kaynak giriş değerleri ve değişmiş açıklama/ana model bağlantısını reddetme kontrol edildi.
- API GET; eksik/değişmiş pakette503, kohort dışı açıklama kaydında404, geçersiz filtre/sayfada422 ve uzman-only modunda403. Açıklama okurken model eğitimi veya veri indirme yok.
- `npm run lint` başarılı; mevcut üç Fast Refresh uyarısı var. `npm run build` başarılı.
- Gerçek Edge V2 testi: iki sürüm arasında geçiş, dokuz yöntem/politika satırı, dört eşik, dört karar değişimi filtresi, model katkısı modalı, tüm28 girdinin tablosu, açıklama hatasının izolasyonu, rapor sürüm koruması ve390px yatay taşmama başarılı. Yazma isteği, tarayıcı hatası ve `/api/meta` bağımlılığı yok.
- Eski V1 gerçek Edge testi de başarılı. V1 dört yöntemi, ilk sonucu ve hata/sürüm korumaları korunur.
- Ekran görüntüleri yerelde `outputs/playwright/sales-audit-v2/`; görsel inceleme yapıldı. Tekil kaynak kayıtları ve görüntüler Git’e eklenmez.

Pandas’ın gelecek kategori davranışı hakkında9 uyarı tam replay’de gözlendi; kayıtlı sürümde testler çalışır. Gelecek Pandas ana sürümüne uyumluluk veya yeni şirket/veri üretimine genelleme iddiası yoktur.
