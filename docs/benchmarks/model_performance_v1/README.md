# Model başarımı görünümü V1

11 Kasım 2026. [Yöntem ve sonuçlar](../../MODEL_PERFORMANCE_2026-11-11.md).

Bu dizin yeni ekranın gerçek uygulama kanıtlarını saklar. Model öğrenme
deneyi yeniden yapılmış sayılmaz; mevcut raporların aynı kaldığı doğrulanır.

- `performance.json` / `performance.csv`: Gerçek ekrandan indirilmiş 17
  kaynağın ölçümleri, ölçülememe nedenleri, analiz ve çalışma kimlikleri.
- `source-browser.json`: Beş etiketli kaynakta bağımsız oran hesabı,
  TP/FP/TN/FN kayıt sayıları, özgün kayda geçiş, ayrı aday tablosu, altı adım,
  gerçek LLM bilgisi, indirme, hata/boş/süren durumlar ve dört ekran genişliği.
- `python.xml`: Bu değişiklik için 51 hedefli test; hata/atlama yok.
- `frontend-summary.json`: 69 arayüz testi, lint ve derleme sonucu.
- `user-data-preserved.json`: Üç kullanıcı dosyası/yedi olayın bütün
  alanlarının aynı SHA-256 özeti. Kayıt içerikleri burada yayımlanmaz.
- `external-review.json`: Son ücretsiz OpenCode incelemesi 220 saniyede
  sonuç raporu üretmeden zaman aşımına uğradı; başarılı denetim sayılmadı.
  Doğrudan kod incelemesi ve uygulama kontrolleri ana oturumda tamamlandı.
- `package-*.json`: V10 ZIP kimliği, 8.263 dosyanın doğrulanması ve 198
  çalışma/arayüz dosyasının güncel kaynakla eşitliği.
- `portable-browser.json`: ZIP'ten çıkarılmış kendi Python ortamında iki
  özgün etiketli raporla aynı tarayıcı kabulü; yeni öğrenme deneyi değildir.
- `main-restart.json`: Ana uygulamada gerçek kapat/aç sonrası bütün rapor,
  oran ve LLM bilgileri aynı; BPI taraması tamamlanmış olarak geri açıldı.
- `completion.json`: Test sonuçları, kaynak/paket tarayıcı kanıtları,
  ZIP kimliği, gerçek yeniden açılış ve yerel model servisi birlikte doğrulandı.

Kaynakta ERPsim girdisi yerel olarak bulunduğundan beş ölçüm vardır.
Dağıtım lisansı doğrulanmayan ERPsim ve Invoice Agent girdileri ZIP'e
alınmaz. Windows paketinin ayrı doğrulaması bu iki kaynağa oran uydurmaz.
Yerel anahtarlar, çalışma önbellekleri ve kullanıcı veritabanı kanıta veya
pakete eklenmez. Ekranın okunması yeni model çağrısı yapmaz.
