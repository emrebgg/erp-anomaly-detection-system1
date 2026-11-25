# Canlı fatura analizi doğrulaması

12 Kasım 2026. Arşivdeki V3 modelin uygulama içinde gerçekten yeniden puanlama
yapması doğrulandı. Yeniden eğitim ve eşik seçimi yapılmadı.

- `model-parity.json`: üç ağ / 300.000 işlem; özgün CatBoost tahminleriyle
  sıfır farklı karar, en büyük skor farkı 2,22×10⁻¹⁶.
- `source-browser.json`, `portable-browser.json`: gerçek Edge tarayıcısından
  kullanıcı dosyası yükleme, etiket reddi, açık analiz isteği, 100 bin satırın
  hesaplanması, dört hata filtresi, önceki kayıt kanıtları, indirme, sayfa yenileme,
  375/768/1440/1920 genişlikleri ve hazır olmayan model davranışı.
- `source-raw-audit.json`, `portable-raw-audit.json`: indirilen gerçek sonuçtaki
  her kaydın ayrı kaynak etiketiyle karşılaştırılması, girdi/model kimlikleri,
  bütün skorların girdiden yeniden üretilmesi ve dört hata sayısının sayılması.
- `previous-research-regression.json`: önceki dört araştırma bölümü / 19 kanıt
  örneği / uzman formu / sunum akışının korunması.
- `package-verification.json`: taze ZIP açılımındaki bütün dosyaların kimlik
  kontrolü; `package-source-equality.json` güncel kod/arayüz/model eşleşmesi.
- `user-data-preserved.json`: aynı 3 dosya ve 7 olayın bütün satırları değişmedi.
- `completion.json`: son kontroller ve sınırlar.

100 bin satırlık kaynak ve tahmin dosyaları yerel doğrulama klasöründedir;
git geçmişine kullanıcı dosyası veya tam tarayıcı çalışma dökümü eklenmedi.
Dağıtılan gösterim verisi yalnız kamuya açık üreticinin yeni sentetik ağıdır.

Testler: 49 geçmiş/özellik/yerel uygulama kontrolü; son değişikliklerde 27 hedefli
Python kontrolü (örtüşür; toplam sayısı olarak toplanmaz), 71 arayüz testi,
arayüz lint/derleme. Önceki 1.685 testlik tam tarama bu değişiklik için yeniden
çalıştırılmadı.

Sınır: aynı üreticinin sentetik ağı. Gerçek şirkette genelleme, uzman onayı,
mevzuat doğruluğu ve kalibre edilmiş dolandırıcılık olasılığı iddia edilmez.

ZIP içindeki dokümanlar paketleme anındaki kanıt görüntüsüdür. Taze ZIP
açılımına ait son doğrulama dosyaları bu çalışma deposunda tamamlanmıştır.
