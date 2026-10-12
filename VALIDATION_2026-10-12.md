# 12 Ekim 2026 — büyük gerçek veri doğrulaması

Bu sürüm gerçek ERP satış siparişleriyle çalışır; mevcut muhasebe modelini yeni şirkete doğrudan uygulamaz. Gerçek satın alma logundaki süreç kapsamını da ayrı dedektörlerle genişletir. Gerçek anomali etiketleri yoktur; precision/recall veya doğrulanmış hile sayısı raporlanmaz.

## Gerçek satış

- SAP SALT'ın yayıncı tarafından duyurulan, SHA ile sabitlenen RelBench arşivi alındı; dört tabloda 4.748.942 satır, 500.908 satış siparişi ve 2.319.540 kalem doğrulandı.
- Kaynak oluşturulma yılı grupları: 2018 eğitim, 2019 inceleme bütçesi, 2020 ayrı iş yükü değerlendirmesi. Yayımlanmış tamamlanmış sipariş görüntüsüdür; tarihsel master-data ve işlem anı başarısı iddiası yoktur.
- Kaynak incelemesi kalem tarihlerinin başlıktan kopyalandığını gösterdi. V1 kod/model/raporu arşivlendi; ölü iki süre özelliği çıkarılarak v2 sabit düzenle yeni klasöre üretildi. V1 sonuçları görüldüğünden yeni kör test iddiası yoktur.
- V2 üç kanalla 9.555 aday üretti. 2020 grubunda 5.735 aday (%3,27); doğrulamada 1.913 (%1,17). Dağılım/iş yükü değişimi, gerçek recall artışı değildir.
- Model öncesi/sonrası bayt hash'i aynı; dosya/plan/eşik bağları servis tarafından yeniden doğrulanır. SQL kuyruk, 25.000 siparişlik puanlama, filtreli Arrow kanıtı ve en fazla 200 kalemlik önizleme kullanılır.
- Aday ve aday olmayan gruplardan 180 siparişin bağımsız kaynak örneklemi hazırlandı. Paketler skor/adaylık/tabaka içermez; karar alanları boş ve uzman incelemesi tamamlanmadı.

Kaynak ve alan sınırlamaları: [REAL_SALES_VALIDATION.md](REAL_SALES_VALIDATION.md). Çalışan arayüz: `/gercek-satis`.

## Gerçek satın alma logu

BPI 2019'un 1.595.923 olayı / 251.734 kalemi, zaman gruplarından öğrenilmiş olay geçişleri ve robust benzer grup normlarıyla ayrıca puanlandı. Aynı zaman damgasında sıra uydurulmaz. Yeni kuyruk 2.300 aday; eski kuyruk 2.803; ortak 622; eklenen 1.678; birleşik kapsam 4.481. Farklar aday kapsamıdır; etiketli doğruluk değildir.

V2 yeniden girişinde model fit/dump edilmeden doğrulanır; yarım/farklı freeze reddedilir. İlk v1'in dosyaları ve kaynak kod özeti korunur. Mevcut 240 BPI uzman örneklemi yeni dedektörlerin doğruluk ölçümü olarak kullanılamaz.

## Kontroller

| Kontrol | Sonuç |
|---|---|
| Tam yerel regresyon paketi, mevcut veri/modellerle | **224 başarılı, 1 atlandı**, 529,02 saniye |
| Kaynak semantiği düzeltmesinden sonra v2 model/API/servis/freeze ve BPI hedef kontrolleri | **36 başarılı**, 5,95 saniye; tam paketle örtüşür, toplam test sayısına eklenmez |
| Son kaynak önizlemesi regresyonları | **4 başarılı**; 201. kalemde ikinci müşteri varsa tek müşteri/adres ataması yapılmadı |
| Arayüz lint / TypeScript / production build | Başarılı; üç mevcut Fast Refresh uyarısı |
| Salt okunur mock tarayıcı kontrolü | Başarılı; eski kuyruk/veri değişimi ve hata görünürlüğü |
| Gerçek SALT/BPI tarayıcı kontrolü | Başarılı; kaynak kanıtı, kör örneklem, ek süreç kuyruğu; yalnız GET/HEAD, karar/yükleme yazımı yok |
| Model yeniden giriş | Kaynak/model/eşik bağları doğrulandı; tekrar eğitim yok |

Tam paket, v2 semantik düzeltmesinin bazı son adımlarından önce başlatıldı; bu adımlar hedef testlerle ayrıca doğrulandı. Atlanan tek test seçili model CatBoost olmadığı için CatBoost açıklamasına özeldir. CI, dağıtılmayan büyük veri/ağırlık olmadan çalışır; tam yerel doğrulamaya eşit değildir.

Mevcut denetçi veritabanı değiştirilmedi. BPI servis indekslemesi yeni analiz kimliği üretir; önceki manifest/özet/uzman dosyaları `outputs/bpi2019/analysis_history/` içinde korunur. Eski kararlar SQLite'da kendi sürümüne bağlı kalır; yeni sürüme sessizce atanmaz.

## Kabul sınırı

Gerçek kaynakta çalışmak, gerçek yüksek precision/recall elde edildiğini kanıtlamaz. Sonraki kabul işi bağımsız uzman etiketleri, aday olmayan örneklerden kaçırma tahmini, ağırlıklı nüfus metrikleri ve kanıt yeterliliğidir. Yeni şirket/ülke, fiyat/vergi/fatura/ödeme alanları ve mevzuat uygulanabilirliği ayrı doğrulanmalıdır.
