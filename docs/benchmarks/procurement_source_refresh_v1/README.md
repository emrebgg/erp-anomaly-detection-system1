# Kaynak gözlemi ve 1.19.0 hesaplama arşivi

7 Kasım 2026. Hedef sürüyor. Bu dosyalar yeni yürürlük aralığı veya gerçek kurum başarımı onayı değildir.

Altı güncel birincil belge yeniden alındı; tam belge baytları ve 25 seçili alıntı mevcut v7 ile eşleşti. `report.json`, mevcut güvenli gözlem aracının indirme makbuzudur; `excerpt-checks.json`, özgün alıntı seçicilerini ek olarak denetler. Tarih/kapsam ve bütünlük korumaları gevşetilmez. `temporal_extension_authorized`, `change_history_complete` ve `legal_validation` hâlâ `false` değerindedir. Aynı baytlar, mevzuatın bütün ara tarih zincirini kanıtlamaz. Resmî Gazete'nin 3–7 Kasım sayfalarına erişim henüz tamamlanamadı; çalışma korpusu ve doğrulanmış tarih sınırları değiştirilmedi.

`*.response` gerçek HTTPS yanıtlarıdır. UYAP yanıtının özetinden farklı olan belge özeti, başarılı yanıt içindeki base64 HTML'den hesaplanır. Yayıncı sürümü değişirse, metin aynı kalsa bile inceleme gerektirir. İlk HTTPX/Windows denemelerinin özetleri korunur; bütün başarısızlıklar başarı sayılmaz. Mevcut gözlem aracına tanımlı denetim User-Agent'ı eklenince UYAP'ın doğrulanmış bağlantısı çalıştı; TLS doğrulaması kapatılmadı. Eski gözlem testinin dosya adıyla çakışan yeni testler ayrı dosyaya taşındı; eski testler geri yüklendi.

`procurement_desktop/history/application-1.19.0.zip`, **doğrulanmış 1.19.0 dağıtımından** hazırlanmış 209 kod/kanıt dosyasını içerir. İçerik uzantıya göre seçilmez; bir HTML kanıtı eksik olduğu için başarısız olan ilk arşiv yenisiyle karıştırılmaz. Doğru arşiv SHA-256: `1f0612e20c94a65a383dda7cfc171a44748f6fc58fa32da60010093ec261f5c2`. Açılmış toplam boyut 25.300.318 bayttır. Önceki arşiv denemesi yalnız yerel `output` altında başarısızlık kanıtıdır.

`history-release-replay.json`, dağıtım manifestindeki bütün seçili dosyaların SHA-256 değerlerini ve arşivin aynı baytlarla tekrar üretildiğini gösterir. `saved-v119.json`, gerçek 1.19.0 koduyla sıfır model çağrısında yeniden hesaplanıp kaydedilen sentetik süreç dosyasıdır. Önceki 1.17 dosyası ve yedi gerçek taslaklı 1.18.1 dosyası da arşivde değişmeden doğrulandı; iki RAG paketi ve eski rapor korunuyor. 31 ilgili test geçti. Bu sayıya gerçek model çağrısı veya uzman etiketi dahil değildir.

Çevrimdışı alıntı denetimi:

```powershell
.\.venv\Scripts\python.exe -m research_tools.reobserve_procurement_sources docs/benchmarks/procurement_source_refresh_v1 --verify
```

Arşivi mevcut dağıtımdan tekrar denetlemek için `research_tools.freeze_released_calculation` kullanılır; çıktıdaki dosya listesi resmî belgelerle birlikte bağlanır. Mevcut arşiv üzerine yazılmaz. Gerçek kullanıcı deposuna işlem yapılmadı. Güncel tarih desteği ve daha geniş RAG/LLM kalite kabulü açık; hedef tamamlanmadı.

İkinci tarayıcı denemesinde 7 Kasım'ın 33423 sayılı ana dizini doğrulanmış HTTPS ile alındı. Özgün yanıt ve TLS/HTTP bilgileri `gazette-browser` içindedir. 2–6 Kasım sayfaları için ilk ve sınırlı tekrar denemeleri bağlantı sıfırlanmasıyla sonuçlandı; bunlar başarılı gözlem sayılmaz. Tek günün ana dizini, bütün ara değişiklikleri veya mükerrer sayıları kanıtlamaz. Dolayısıyla tarih aralığı yine genişletilmedi. RAG v2'nin ayrı geliştirme/ayrılmış sorgu karşılaştırması `../procurement_retrieval_challenge_v1` altındadır; bu, açık kaynak güncelliği işinin kapatılması anlamına gelmez.
