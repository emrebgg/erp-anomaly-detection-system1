# Alan karşılaştırması ve açıklama doğrulaması · 18 Ekim 2026

- Protokol commit: **cf82197**, eğitimden ve yeni test skorlarından önce. İki kaynak, üç model tohumu,24 fit; hepsi dondurulduktan sonra değerlendirme.
- **100.000 SynB2B satırının74 geçmiş özelliği**, etiketsiz ham alanlardan baştan üretildi ve kullanılan özellik dosyasıyla tam eşleşti.
- Altı ağırlık paketiyle iki kaynağın bütün yöntem/test skorları yeniden hesaplandı; kayıtlı tahminler1e−12 toleransta eşleşti, kayıtlı tahminlerden metrikler aynen üretildi.
- Satış yan paketinde2442 kaynak kaydı, özgün model skorları ve tüm2379 duyarlılık hesabı yeniden üretildi. Kaynak etiket/sonuç alanları değiştirilse de açıklama aynı kaldı. Eksik bool değerlerinin Parquet'teNone / pandas'taNaN olması, karşılaştırmada nullable boolean olarak normalize edildi; model/skor dosyası değiştirilmedi.
- Native TreeSHAP: oyuncak modelde iki max dalı ve eşitlik durumu; yerel beş ağda iki bileşenin katkı matematiği; **gerçek raporda seçilen tek genel CatBoost** ayrıca doğrulandı. İşlem etiketi değişimi gerekçeyi değiştirmiyor. İlk tarayıcı denemesi yalnız max adayı destekleyen okuyucuyu503 ile reddetti; okuyucu kayıtlı tek model seçimini de destekleyecek şekilde düzeltildi. Model veya eşik değişmedi.
- API: eksik/bozuk paket503, bilinmeyen işlem404, yanlış sürüm422, yazma405, uzman-only erişim403. Satış SHAP ve ham kanıt skorları uyuşmazsa kapalı kalır. Kod/kaynak/rapor SHA değişimi ayrı testlerle reddedildi.
- Hedefli Python komutu: `python -m pytest tests/test_domain_benchmark.py tests/test_sales_evidence.py tests/test_invoice_active_explanation.py tests/test_sales_audit_v2_explanations.py tests/test_sales_audit_v2_api.py -q`: **30 geçti**,11,07s.
- Web lint geçti; üç eski FastRefresh uyarısı (`badge`, `button`, `tabs`) sürüyor. TypeScript ve üretim derlemesi geçti.
- Gerçek Edge: `web/e2e/smoke-domain.cjs`, `smoke-sales-audit-v2.cjs`, `smoke-prospective.cjs` geçti. İki yeni kaynakta bütün8 yöntem, beş sentetik senaryo, üç tohum,74 girdi katkısı, satış ham kanıt/duyarlılığı, mobil390px taşmasız görünüm, yanlış sürüm ve bozuk kanıt gizleme doğrulandı. Tarayıcı GET dışındaki bütün isteklere kapalı çalıştı; yazma veya sayfa hatası yok.
- Yerel ekran görüntüleri: `outputs/playwright/domain/` ve `outputs/playwright/sales-audit-v2/`; kaynak/model/satır dosyaları gibi Git'e eklenmedi.
- Ücretsiz OpenCode inceleme işi `12cc13e1daad41878e618a4d282313da`, sağlayıcının **süresi dolmuş API anahtarı** nedeniyle başarısız oldu; hiçbir inceleme çıktısı üretmedi, ücretli modele geçilmedi. Ana süreç incelemesi ve yerel testler uygulandı.

GitHub CI yalnız dağıtılan kod ve metadata ile çalışır; ham kaynak/ağırlık gerektiren testler orada atlanır. Tam yerel kaynak testleri bu yüzden ayrıca çalıştırılır. Güncel commitin CI sonucu final teslimdeki bağlantıdan kontrol edilir. Bütün sayılar kendi kaynak/protokol kapsamındadır; bu doğrulama sentetik veriyi gerçek şirket hilesi kanıtına dönüştürmez.
