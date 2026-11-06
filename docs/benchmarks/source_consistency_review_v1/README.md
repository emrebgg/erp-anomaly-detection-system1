# Dondurulmuş kaynak tutarlılığı deneyi

18 sentetik metin, iki model, 36 gerçek çağrı. Tek deneme; onarım ve tekrar yok. Geliştirici kontrol etiketleri bağımsız hukuk uzmanı etiketleri değildir. Altı önceki model metninde doğru/yanlış etiketi yok.

- `plan.json`: karıştırılmış girdiler, kontrol türleri, değiştirilen alanlar, önceden belirlenen eşik ve kod özetleri. Kontrol etiketleri modele gönderilen `payload` nesnesinin dışında.
- `ollama-gemma4-12b-it-q4_K_M/` ve `evren-deepseek-v4.1-flash/`: 18'er ham istek, yanıt, doğrulanan model/ücretsiz fiyat ve başarısızlık kaydı. Model sunucusu imzası veya bağımsız gözlem değildir.
- `reviewer-frozen.py` ve `runner-frozen.py`: çağrılar başlamadan kopyalanan kod. Ana araştırma modülleri değiştirilirse eski plan yeniden yorumlanmaz; bütünlük kontrolü durur.
- `results.json`: kaynak/yanıt bağlantıları yeniden denetlenerek hesaplanan sonuçlar. Teknik başarısızlık doğruluk sayılmaz.
- `audit.json`: tam istek ayarları, bütün başarısız yanıtlar, model/rota ve sıfır kredi tutma kayıtlarının çevrimdışı kontrolü. Yeni API çağrısı yapmaz.
- `manifest.json`: bu dosya dışındaki yayımlanan kanıtların SHA-256 özetleri.

Her iki kol ön eleme eşiğini sağlayamadı. Canlı uygulama değiştirilmedi. Birebir alıntı, çıkarımın doğruluğunu kanıtlamaz. Yöntem, sonuçlar ve yeniden üretim: [deney raporu](../../PROCUREMENT_SOURCE_CONSISTENCY_2026-11-05.md).
