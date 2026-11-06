# Resmî hastane satın alma bulguları: kaynak kabulü

**Düzeltme:** İlk kısa özetteki “aynı firma” varsayımı kaldırıldı. Gizlenmiş firma adları, örnekler arasında tedarikçi eşitliğini kanıtlamaz. İlk kabul kaydı yerelde korundu; kaynak kabulünün 1.1 sürümü bu sınırı açık tutar. Raporun baytları değişmedi.

5 Kasım 2026. Tokat Gaziosmanpaşa Üniversitesi'nin resmî sitesindeki **2023 yılı Sayıştay raporu** alındı. Belge Eylül 2024 tarihli; 47 sayfa, 499.149 bayt. SHA-256: `6416e0b9f9fd314588559b7ac8d76f89306f2ce6cfbb786656f6d580dc868671`. Sayıştay sunucusuna bağlantı başarısız olduğundan üniversitenin yayımladığı kopya kullanıldı; iki sunucunun baytlarının aynı olduğu iddia edilmez. [Resmî kurum kopyası](https://strateji.gop.edu.tr/depo/menuler/birim_10310/sayistay_raporlari_974/html_icerik/files/2023%20Y%C4%B1l%C4%B1%20Say%C4%B1%C5%9Ftay%20Denetim%20Raporu.pdf).

Döner sermaye bölümünün basılı 19–24. sayfaları görsel olarak incelendi. Üç aday: 22/f ilaç alımı koşulları, yıllık alım sınırı ve bölünmüş alım. Kaynak; denetçi tespiti, idare cevabı ve gerekçeyi birlikte sunuyor. Bunlar düzenlilik denetimi bulguları; mahkeme hükmü veya bağımsız ERP etiketleri değil.

[Kaynak kabul kaydı](benchmarks/official_procurement_cases_v1/source_admission.json) sayfa eşlemesini, eksik işlem alanlarını, mevzuat bağlantılarını ve sınırları içeriyor. 22/f ile m.5/3 için mevcut sabit mevzuatın 2023 başı/sonu çözümü doğrulandı. Yıllık alım kaynağı bütünlüğü de geçti; 2023 standart parasal limitleri mevcut pakette yok. Yıl sınırı denetimi, bilinmeyen işlem tarihlerini doldurmak değildir.

İlaç/tedarikçi kimlikleri, tutarlar ve belge bağlantılarının eksikliği nedeniyle özgün ERP satırları üretilmedi. Bu aşamada yeni LLM denemesi veya gerçek kurum başarım ölçümü yapılmadı. Kaynak, mevzuat gerekçesinin dış anlatılarla sınanması için hazır; karşılaştırmanın kapsamı ve etiketleri üretimden önce ayrıca dondurulmalı. İdare savunması doğrulanmış olguya, rapor özeti mevzuatın özgün metnine yükseltilmemeli.

Tam belge ve okuma kanıtları yerel `output/official-procurement-cases-20261105/` altında. Bağlı ücretsiz işçinin kaynak taraması tamamlandı; çıkarımları ana ajan sayfalarla karşılaştırdı. Çalışan 1.12.0, kullanıcı verileri ve canlı mevzuat korpusu değiştirilmedi. [Hedefin açık gereksinimleri](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md).
> 5 Kasım kaynak düzeltmesi: Bulgudaki tekrarlanan “…Medikal” redaksiyonu, farklı ürün gruplarında aynı tedarikçi olduğunu kanıtlamaz. Kabul kaydı v1_1 bu kimlik çıkarımını kaldırır; önceki kopya yerel denetim izinde korunur. Sonraki model deneyi düzeltilmiş kayıtla dondurulmuştur.
