# ERP Satın Alma Süreçlerinde Mevzuat Destekli Anomali Analizi

7 Kasım 2026. Kullanıcının son genel özeti, önceki kapsam ifadelerinin önündedir. Bu belge hedefi tanımlar; tamamlanmış özellik veya doğrulanmış başarı ilan etmez.

## Genel özet

Son kullanıcı hazırlığı: [1.20.3 teslim kabulü](DELIVERY_ACCEPTANCE_2026-11-07.md); [1.20.2'nin özgün kapsam/kabul tabanı](USER_READINESS_2026-11-07.md) korunur. İlk kullanım, eski kayıt uyumu, düşük bellek tercihi ve yıllık alım taslağının hatalı aktarımda kaybolması düzeltildi. Kullanıcının son talimatına göre engellenmiş dış kaynak/veri/uzman işleri teslimden ertelenir; doğrulanmış sayılmaz. Tam işlev kapsamı, tarih/kapsam dışında çekimserlik ve kanıt kontrolleri sürer.

Kurumsal kaynak planlama (ERP) sistemlerindeki satın alma kayıtları, olağan dışı işlemlerin incelenmesini sağlar. Ancak bu işlemleri belirlemek, nedenlerini ve nasıl önlenebileceklerini açıklamak için yeterli değildir. Bu projede, satın alma süreçleri için bir karar destek uygulaması geliştirilecektir. Uygulama, anomalileri belirleyecek ve ilgili mevzuata dayanarak açıklayacaktır.

İlk aşamada satın alma kayıtları analize hazırlanacaktır. Makine öğrenmesi ve kural kontrolleriyle olağan dışı işlemler aranacaktır. Süreç madenciliğiyle işlem sıraları, tekrarlar ve bekleme süreleri incelenecektir. Belirlenen her bulgu, dayandığı kayıtlar ve hesaplamalarla birlikte saklanacaktır.

Ardından kaynak getirme destekli üretim (RAG) yöntemiyle ilgili mevzuat maddeleri bulunacaktır. Bu maddelerin kuruma, işlem türüne ve işlem tarihine uygunluğu kontrol edilecektir. Büyük dil modeli (LLM), işlem kanıtlarını ve mevzuat maddelerini kullanarak açıklama hazırlayacaktır. Yeterli bilgi bulunmadığında bu durum belirtilecektir. Anomali bulunması tek başına mevzuat ihlali sayılmayacaktır.

## Tamamlanmayı gösterecek kanıtlar

| Gereksinim | Kabul için incelenecek kanıt |
|---|---|
| Kayıt hazırlama | Dosya aktarımı, alan/kimlik/para/tarih doğrulaması ve eksik veri davranışı |
| ML ve kural kontrolleri | Ayrı model/kural kökenleri, kaynak kayıtlarına bağlı sonuç ve ölçüm sınırları |
| Süreç madenciliği | Aynı süreç kimliği altında olay sırası, tekrar ve bekleme hesabı; eksik geçmiş ve kapsam sınırları |
| Bulgu kanıtları | Saklanan kaynak kayıtları, hesaplamalar, sürüm kimlikleri; kayıt/yeniden açma/rapor tutarlılığı |
| RAG | Sorguyla kaynak getirme, seçilen özgün hüküm parçaları, kaynak kimliği, kurum/işlem/tarih filtreleri; kapsam dışında çekimserlik |
| LLM açıklaması | Gerçek model isteği/yanıtı, olgu–hüküm ilişkisi ve eksik bilgi açıklaması; model çalışmadığında açık durum |
| Sonuç sınırı | Anomali, eksik kanıt ve hukuki ihlal kavramlarının ayrı tutulması |

İş analisti onayından yazılım iyileştirme önerisi üretme, son özette yer almıyor; bu çalışma paketinin kabul koşulu değildir. Mevcut insan değerlendirmesi akışları korunur.

Her tamamlanan değişiklik doğrulanıp ayrı, anlamlı bir commit ile kaydedilir. Mevcut deneylerin sonuçları ve açık doğrulama sınırları [güncel gereksinim–kanıt kaydında](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md) yer alır; tarihli araştırma belgeleri yeni özetin yerine geçmez.

Önceki işlevsel kabulde **1.18.1 işlevsel kabulü tamamlandı**. Temiz Windows paketinde gerçek dosya aktarımı, yedi bulguda yedi gerçek yerel LLM açıklaması, saklama/rapor/yedek, yeniden hesaplama ve büyük insan dosyası akışları geçti. [O tarihteki kabul ve açık ölçüm sınırları](FULL_FLOW_AUDIT_2026-11-07.md), önceki kabulün ardından bulunan sorunları ve düzeltmeleri gösterir. Gerçek kurum başarımı veya bağımsız hukuki yeterlilik ölçülmüş sayılmaz. Özgün 1.20.2 paket kabulü kullanıcı hazırlığı kaydında, güncel 1.20.3 teslimi bu belgenin başındaki kabul bağlantısındadır.

6 Kasım ilk geliştirme adımı: [sorgudan kapsam/tarih filtreli mevzuat getirme](PROCUREMENT_RAG_RETRIEVAL_2026-11-06.md) eklendi. Ardından 1.16.0 geliştirme kodunda [seçili kayıt bulgusu → RAG → LLM açıklaması ve kayıt/rapor/yedek](PROCUREMENT_RAG_RATIONALES_2026-11-06.md) bağlandı. 1.17.0'da [bağlı ERP süreçleri, geçmişten yerel ML ve ortak bulgu listesi](PROCUREMENT_PROCESS_REVIEW_2026-11-06.md) eklendi. 1.18.0'da [süreç bulgularının gerçek LLM açıklaması, uygun kaynakta RAG bağlantısı ve açık hukuki dayanak eksikliği](PROCUREMENT_PROCESS_RAG_2026-11-07.md) tamamlandı. [İşlevsel kabul ve açık ölçüm sınırları](PROJECT_ACCEPTANCE_2026-11-07.md), genel özetin her maddesini mevcut kanıtla eşler. Gerçek kurum başarımı ve bağımsız getirim/gerekçe yeterliliği ölçülmüş sayılmaz.
