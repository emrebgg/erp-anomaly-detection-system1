# Uzman ve kurum verisi olmadan tez çalışma yolu

2 Kasım 2026. Kullanıcının erişim durumuna göre mevcut çalışma kapsamıdır. Tezin kabulü ve kapsamı danışman tarafından değerlendirilir; bu belge akademik başarı garantisi değildir.

## Araştırmanın yanıtlayabileceği soru

Güncel geliştirme: [tipli kanıt raporu](PROCUREMENT_GROUNDING_RESULTS.md). Aynı serbest metin görevine ek alan vermek tek başına iyileşme sağlamadı. Uygulamaya eklenen kanıta bağlı açıklama, ölçü ve referans durumlarını hesaplanan gözlemlerden aktarır; model isteğe bağlı olarak yalnız sunumu seçer. Bu özellik hukuk uzmanı doğrulaması sayılmaz.

**Satın alma kayıtlarında hesaplanabilen anomali işaretleri, seçilmiş resmî mevzuat kaynaklarına tarih ve kapsam kısıtlarıyla bağlanıp yerel LLM ile denetlenebilir biçimde açıklanabilir mi?**

“Sistem hangi işlemin kesin olarak hukuka aykırı olduğunu doğru buluyor?” sorusu mevcut etiketlerle yanıtlanamaz. Tespit edilen durum, inceleme adayı veya eksik kanıttır. “Mevzuat bağlantısı” kaynak politikasına uygunluk ve izlenebilirlik anlamında kullanılır; somut işlemin hukuki hükmü anlamında kullanılmaz.

## Tamamlanabilir üç deney

| Deney | Veri ve karşılaştırma | Raporlanacak kanıt |
|---|---|---|
| Hedefe odaklanan tespit | Aynı sentetik eğitim kayıtlarıyla ikili/çok sınıflı iki öğrenici; dondurulmuş eşik, yeni sentetik ağlar | AP, çalışma noktasında precision/recall, inceleme yükü; olumsuz birincil sonuç dahil |
| Kontrol ve kaynak politikası | 1.016 tekil sentetik girdi, 1.152 kontrol sorusu; tam/eksik, kapsam ve belge ilişkisi koşulları | Beklentiyle eşleşme, eşleşmeyen 36 muhafazakâr karar, kaynak kısıtları; geliştirici etiketi olduğu açıklanır |
| Açıklama sözleşmesi | Aynı 48 vaka için deterministik şablon, JSON ve şema kısıtlı yerel LLM | Ham yanıt, kapsama, atıf kimliği, metin sözleşmesi, geri dönüş, süre; sınırlı sözcük bayrakları ayrı |

Son iki deneydeki kaynak/kimlik kontrolü bağımsız hukuk değerlendirmesi değildir. Tek sentetik üreticide yapılan tespit deneyi de gerçek hastane başarısı değildir. Ayrı veri birimleri ve başarı yüzdeleri birleştirilmez. Sentetik kontrol verisinde tüm soruların eşleşmesi için tartışmalı etiketler model çıktısına çevrilmez.

## Veri geliştirme ilkesi

Yeni veri yalnız satır sayısını büyütmek için üretilmez. Her ek koşul bir belirsizliği sınamalıdır: taksit ve fazla ödeme ayrımı, iptal/iade, eksik aktarım, kısmi kabul, farklı para/birim/vergi temeli, eski işlem tarihi, kapsam dışı kurum ve eşzamanlı işaretler. Beklentiler ayrı dosyada tutulur. Aynı girdiyi paylaşan veya yalnız bir alanı değişen varyantlar aynı grupta kalır. Geliştirmede görülmüş bölümler bağımsız kör test diye adlandırılmaz.

Mevcut V2 zaten bu amaçla geliştirilmiştir. Yeni açıklama deneyindeki 48 girdi farklıdır; 34 farklı olgu paketi vardır. Bulgusuz paketlerin ve benzer metinlerin tekrarlanması, yeni bağımsız anlamsal örnek varmış gibi sunulmaz. Kullanılan 32 aile/ayar grubu da daha geniş arketip bağımlılığını ortadan kaldırmaz.

## Ölçülmeyen alanlar

- Bağımsız uzmana göre hukuki doğruluk: **ölçülmedi**.
- İki incelemeci uyumu ve insan okunabilirliği: **ölçülmedi**.
- Gerçek hastanede yanlış alarm ve yakalama oranı: **ölçülmedi**.
- Bütün mevzuatın güncelliği ve somut kurumun kapsamı: **doğrulanmadı**; yalnız paketlenmiş seçili parçaların belirtilen tarih delilleri kullanılır.
- LLM'nin metin anlamının tamamı: **doğrulanmadı**; sözcük taramalarından anlam doğruluğu yüzdesi çıkarılmaz.

5018 m.33'ün güncel değişiklik zinciri açık kaldığı için ilgili arşiv nüshası güncel dayanak olarak LLM'ye verilmez. Başka bir LLM'ye hakem rolü verilerek uzman açığı kapatılmış sayılmaz.

## Toplantıda önerilen karar

Danışmanla erişim varsayımı açıkça belirtilerek tez kapsamı sentetik deney, kaynak yönetimi ve açıklama denetlenebilirliği etrafında sabitlenir. Kurum/uzman pilotu geleceğe bırakılır. Yeni model seçmeden önce mevcut olumsuz sonuçlar tartışılır; daha iyi görünen sonucu almak için görülmüş değerlendirme eşikleri değiştirilmez.

Sonraki yazım sırası: veri sözleşmesi ve kapsam; deneyler ve ölçümler; kilitli raporlardan sonuç tabloları; sınırlamalar; literatürle tartışma. Yeni açıklama çıktıları bağlam eksikliği gösterirse, bilgi aktarımını iyileştiren değişiklik ayrı sürüm, yeni plan ve ayrı değerlendirme vakalarıyla denenir. Mevcut deneyin sonuçları sonradan iyileştirilmiş gibi yeniden yazılmaz.

Kullanım dosyaları: [tez yöntemi](THESIS_METHOD_AND_EVALUATION.md), [tespit deneyi sonuçları](REPEAT_SPECIALIST_RESULTS.md), [veri V2](PROCUREMENT_DATA_V2.md), [LLM ön planı](PROCUREMENT_LLM_PLAN.md).
