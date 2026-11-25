# Model kalitesi V2 kabulü

10 Kasım 2026. [Sonuçlar ve sınırlar](../../LIBRARY_LEARNING_V2_2026-11-10.md).

- `evaluation.json`: aynı düzeltilmiş gruplarda yeni model ve etiketsiz taban.
- `source/`: 16 kaynaklı gerçek tarayıcı kabulü ve bütün analiz kimlikleri.
- `quality/`: oranların TP/FP/FN/TN'den bağımsız hesabı, görünür karşılaştırma
  tablosu ve yeni öğrenilmiş bulguda gerçek yerel model isteği/yanıtı.
- `main/`: açık uygulama, gerçek model yanıtı, dosya/olay koruması.
- `*-development/`: test açılmadan incelenen bütün doğrulama denemeleri.
- `python-tests.xml`, `verification.json`: 59 Python / 64 arayüz testi;
  başarısız ve yarıda kalan denemeler.

Değerlendirme görüldükten sonra özellik/model/eşik ayarı yapılmadı. İlk rapor
üretimindeki değişken gölgelemesi düzeltildi; başarısız koşu sonuç sayılmadı.
Kesilen ücretsiz inceleme başarılı denetim sayılmadı.

Hiçbir kaynakta precision/recall birlikte %80'i aşmadı. Bütün beş kaynakta
aynı düzeltilmiş tabana göre F1 arttı. ERPsim'deki 10 pozitif; SAP'deki üç ve
kartellerdeki iki test bileşeni güçlü genelleme iddiası için yetersizdir.

`package_build.json` / `package_verification.json`: son ZIP ve 7.966 dosyanın
manifest doğrulaması. `portable/` gerçek 14 kaynaklı ekran koşusu;
`portable-quality/` metriklerin bağımsız hesabı ve yeni ML bulgusunda gerçek
model çağrısı. `portable-comparison.json`, kaynak/taşınabilir kurulumdaki
bütün sayım ve metriklerin aynı olduğunu gösterir. Python sürümü değiştiği
için motor hash'lerinin aynı olması beklenmez. Bu son makbuzlar ZIP
üretiminden sonra oluşur; ZIP kendisinin son hash'ini içermez.
