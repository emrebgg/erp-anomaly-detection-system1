# Kapsam yeniden doğrulaması V4

11 Kasım 2026. [Gereksinim–kanıt eşlemesi](../../APPLICATION_SCOPE_VERIFICATION_2026-11-11.md).

Tam yerel çıktılar `output/research/scope-verification-v4/` altındadır.
Bu dizin gerçek uygulama adımlarının ve tamamlanmış geniş taramanın
kanıtlarını tutar. Önceki başarısız denemeler başarıya çevrilmez.

Örnekler sentetiktir. Gerçek HTTP/model çağrısı, gerçek kurum verisi veya
bağımsız anlam/hukuk değerlendirmesi anlamına gelmez. Ücretsiz iki dış
OpenCode inceleme denemesi sonuçsuz kaldı; başarılı denetim olarak sayılmadı.
Ek plan-kotalı Gemini denemesi de boş yanıt/zaman aşımıyla bitti; başarı sayılmaz.

`package-*.json`: V9 ZIP bütünlüğü ve kaynakla çalışma/arayüz dosyası
eşitliği. `portable-*.json`: temiz Windows kurulumunda gecikmiş kaynak,
beş modülde özgün girdiyi yeniden açma ve gerçek model/RAG gösterimi.
`restart-acceptance.json`: gerçek kapat/aç sonrasında kaynakta dokuz,
pakette sekiz kaydın bütün alanları aynı. Bu yeniden açma model çağrısı yapmaz.

`broad-python.xml`: 107 modülde 1.685 test geçti; hata/atlama yok.
`collected-nodeids.json`: toplanan her test kimliği XML'de birebir bulundu.
Süre 52 dakika 21 saniye; önceki koşuların testleri bu toplama eklenmedi.

Son kabul kapısı `research_tools.audit_application_scope` aracıdır.
Geniş XML sonucu, 1.685 testin tekil kimlikleri, yedi gereksinimin doğrudan
kanıtları, paket/kaynak dosyaları ve açıkça seçilmiş kullanıcı deposu
birlikte doğrulanmadan kabul raporu üretmez. Yeni model çağrısı veya veri
yazımı yapmaz; yalnız inceleme raporunu yazar.

`completion-audit.json`: yedi başlık gereksinimi için 224 kabul kontrolü
geçti. Canlı uygulama ve yerel model hazır; üç kullanıcı dosyası/yedi
olayın bütün satırları aynı. Haricî kurum/uzman ve bağımsız anlam/hukuk
doğrulaması yapılmış sayılmaz.
