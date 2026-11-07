# Bitirme denetimi ve resmî kaynak erişim engeli

7 Kasım 2026. **Hedefin tamamlandığı kanıtlanmadı.** Başlangıç commit'i `91d8d06`. Önceki hedef adımı tarihsel arşiv, hata düzeltmesi ve kanıt commitleriyle ilerleme sağlamıştı. Aynı resmî kaynak sürekliliği engeli en az üç ardışık hedef adımında doğrulandı; sınırlı tekrarlarla yeni sonuç alınamadı. Kalan kaynak kabulü ve ona bağlı temiz paket kabulü, resmî içeriğin yeniden erişilebilir olmasını veya doğrulanabilir başka bir resmî değişiklik/sürüm zincirini gerektiriyor.

`official-access-recheck.json`, 2–7 Kasım ana dizinlerinin son yerel HTTPS gözlemidir. Altı isteğin hepsi bağlantı sıfırlanmasıyla, curl çıkış kodu 35 ve HTTP 0 ile sonuçlandı. Sertifika denetimi kapatılmadı. Tek başına `ssl_verify_result=0` başarılı TLS/indirme kabul edilmedi. Aynı dizinler ve arşiv sayfası web aracında da açılamadı. Günlük ana yayınların yanında varsa mükerrerler de gerekir; bu deneme onların bulunmadığını kanıtlamaz. Alternatif resmî kataloğun bilinen yayına rağmen boş sonucu ve yürürlük aralığı vermeyen madde ağacı [önceki erişim kanıtında](../procurement_source_continuity_probe_v1/README.md) korunur.

## Gereksinim ve mevcut kanıt

| Gereksinim | Doğrudan kanıt ve bu denetimin sınırı | Durum |
|---|---|---|
| Başlık ve son genel özet | [Kapsam belgesi](../../PROJECT_SCOPE.md); analist onayından yazılım önerisi üretimi son özette kabul koşulu değildir. | Kapsam korunuyor |
| Kayıt hazırlama ve eksik veri | [Temiz paket JSON/XLSX kabulü](../procurement_rag_v2_acceptance_v1/README.md): geçerli aktarım ve eksik durumun reddi. Bugün kabul dosyalarının manifest bütünlüğü denetlendi; yeni tarayıcı koşusu yapılmadı. | Önceki işlevsel kabul korunuyor |
| ML, kurallar, sıra, tekrar ve bekleme | Aynı kabulün ayrı geçmiş/kalibrasyon girdileri, saklı hesaplar ve süreç sonucu. Bugünkü tarihsel tekrar aynı girdiyi yeniden hesapladı; kayıt ve süreç sonuçları eşleşti. | İşlevsel kanıt var; gerçek kurum başarımı ölçülmedi |
| Bulgu ve hesapların saklanması | Yedi özgün taslaklı dosya doğrulandı, ayrı depoda kaydedildi, açıldı, raporlandı ve yedekten geri döndü; yeni inceleme eski taslakları kopyalamadı. | Tekrar geçti |
| Sorgudan mevzuat getirme ve kapsam/tarih | [24 sorgu ve 72 kapsam/tarih karşı örneği](../procurement_retrieval_challenge_v1/README.md) için dondurulmuş beklenti/sonuç/aritmetik denetlendi; iki bağımsız arama makbuzu güncel kodla yeniden üretildi. Beklentiler geliştirici üretimidir. | Tanımlı deney geçti; bağımsız hukuk doğruluğu kanıtı değil |
| Gerçek LLM açıklaması | Yedi saklı Ollama/Gemma istek/yanıtı ve iki RAG paketi yeniden doğrulandı; beş kaynaklı, iki yalnız olgusal açıklama. Bunlar yedi kesin anomali değildir. | Önceki gerçek üretimler korundu; bugün sıfır yeni çağrı |
| Yetersiz bilgi ve anomali–ihlal ayrımı | RAG paketlerinde hukuki hüküm verme izni kapalı; doğrulanmış ihlal sayısı `null`, sıfıra çevrilmedi. Süreç istatistik eşiği hukuki süre sayılmıyor. 7 Kasım tarih çekimserliğinin eski tarayıcı kanıtı korunuyor. | Ayrım korunuyor |
| Eski sürümlerin korunması | [1.20.1 arşivi](../procurement_rag_v2_history_v1/README.md): 258 dosya ve bağımlılık kimlikleri bugün yeniden denetlendi; farklı yerel bileşen taklidi altında tam kayıt/rapor/yedek tekrarı geçti. Son 44 ilgili testin özgün kaydı ayrıca korunur. | Arşiv ön koşulu tamam |
| Güncel seçili hüküm kapsamı | Korpus v7 ve seçili hükümlerin 1–3 Kasım sınırları aynı; 2–7 Kasım ana/mükerrer yayın zinciri eksik. Aynı belge baytları tarih boşluğunu kapatmaz. | **Tamamlanmadı; dış erişim engeli** |
| Değişiklikten sonraki son Windows kabulü | Yayımlanmış 1.20.1 ZIP'in boyut ve SHA-256 değeri yeniden eşleşti. Yeni tarihsel okuyucu sonraki dağıtım hazırlığıdır. Güncel kaynak kabulünden sonraki yeni paket henüz yok. | **Kaynak kabulüne bağlı iş açık** |
| Değişikliklerin commitlenmesi | Önceki çalışma ağacı temizdi; bu denetim ve devam durumu da ayrı committe saklanır. | Son git durumuyla denetlenir |

`acceptance-replay.json`, beş çevrimdışı aracın gerçek sonuçlarını ve güncel motor, RAG v2 politikası, korpus, tarihsel arşiv, çalışma kimliği ve yayımlanmış ZIP özetlerini içerir. Beş denetim geçti; yeni ağ/model üretimi yapmazlar. Bunlar yeni bir geniş test koşusu değildir. [1.559 testlik taban koşu](../procurement_rag_v2_regression_20261107/README.md), [son makbuz yamasının odak/paket kanıtı](../procurement_rag_normalizer_receipt_v1/README.md) ve 44 tarihsel test ayrı kapsamlarıyla korunur; sayıları toplanmaz veya tek nihai koşu yapılmaz.

`document-review.json`, ücretsiz DeepSeek işçisinin yalnız kapsam ve devam planını okuduğu tamamlanmış incelemedir; ham kanıtları denetlemedi. İşçinin ek sorgu çeşitliliğini hâlâ yapılacak sayan yorumu benimsenmedi: 24 sorguluk tanımlı deney ve kapsam/tarih karşı örnekleri tamamlanıp burada doğrulandı. Bağımsız hukuk etiketi veya gerçek kurum başarımı ise bu deneyden çıkarılmadı. Bu ölçümler yapılmadı; daha önce bulunmadığı bilinen kurum verisi/uzman erişimi yeniden istenmedi ve uydurulmadı.

Sonraki güvenilir adım: resmî yayın/değişiklik zinciri erişildiğinde seçili hükümleri incelemek, yalnız kanıtlanan aralığı ayrı korpus kimliğiyle kabul etmek, ardından yeni temiz Windows paketinde tüm akışı doğrulamak. Mevcut korpus ve yayınlanmış ZIP değiştirilmedi. Gerçek kullanıcı deposuna işlem yapılmadı; Ollama durdurulmadı.
