# System 1 → System 2 kanıt sözleşmesi

**28 Ekim 2026 uygulama eki:** aşağıdaki belge System 1'in tarihsel paket sözleşmesidir. Yeni `payables_system2` katmanı bu paket fikrinden türetilen, yalnız operasyonel kayıtları içeren ayrı bir LLM girdisi kullanır; bağımsız karşılaştırma için System 1 tahmini, skorları ve katkıları LLM'ye verilmez. LLM çıktısı sınıf, kısa gerekçe, kayıt atıfları ve eksik bilgidir. Seçici birleşim, geçersiz yanıt veya çekimserlikte mevcut ML kararını korur. [Yeni deney ve değerlendirme düzeni](SYSTEM2_CALISTIRMA.md). Önceki raporların `system2_used: false` durumu değiştirilmez.

System 1, satıcı faturası ve ödeme kayıtlarında anomali tespiti ve hedef aile tahmini yapar. **System 2, ikinci aşamada LLM ile anomalileri anlamlandırır ve gerektiğinde resmi mevzuat kaynaklarıyla gerekçelendirir.** Bu sözleşme LLM çağrısı veya hukuki kontrol motoru değildir.

## System 1 paketi

Güncel V3 uç: `/api/payables-model-v3/system2-packet/{cohort}/{identity}`. Önceki V2 uç `/api/payables-model-v2/system2-packet/{cohort}/{identity}` ve V1 uç `/api/payables-model/system2-packet/{cohort}/{identity}` olarak korunur. Araştırma ekranındaki doğru etiket bu paketlerden ayrıdır. V3'te SynB2B profili geliştirmede seçilir; FinRCA seçilmiş V2 modeli ve eşiğiyle devam eder.

| Alan | Anlamı | Sınırı |
|---|---|---|
| `packet_id`, `provenance` | Model ve tahmin kilidine bağlı paket kimliği; sentetik kaynak durumu | Gerçek şirket doğrulaması veya bağımsız dış zaman damgası değildir |
| `primary_record` | İncelenen fatura/ödeme/banka/fiş türü ve operasyonel kimliği | FinRCA başlangıç kaydını verir; tüm defterde keşif iddiası yoktur |
| `system1.predicted_class` | Normal, dört hedef aile, kapsam dışı veya yetersiz kanıt kararı | Üretici doğru etiketi değil, model hipotezidir |
| `system1.class_scores`, `target_score`, `threshold` | Altı sınıf skoru, desteklenen hedeflerin toplam skoru ve sabit karar eşiği | Kalibre edilmiş hile veya mevzuat ihlali olasılığı değildir |
| `observed_signals` | Girdi göstergelerinden türetilen gözlemler | Nedensellik veya hukuki sonuç değildir |
| `sequence_signals`, `time_policy` | V3'te SynB2B'nin 16 ek geçmiş göstergesi ve kesin önceki zaman / aynı zaman grubu politikası; FinRCA'da ek göstergeler boş ve mevcut geriye dönük bilgi erişimi açıkça belirtilir | Daha eski tarihli sonradan gelen kayıtlar yeniden hesaplama gerektirir; gerçek zamanlı geliş sırası doğrulanmadı. Göstergeler nedensel açıklama değildir |
| `records` | İzin listeli operasyonel alanlar ve belge bağlantıları; tekrar incelemesi için aday kayıtlar | Benzer kayıt kesin mükerrer sayılmaz; eksik bağlantı kesin hata sayılmaz |
| `numeric_explanation` | Seçilen ve alternatif sınıfın ham skor farkını yeniden oluşturan gerçek model katkıları; yöntem adı ayrıca verilir | CatBoost için TreeSHAP; HGB için eğitim medyanından sabit sırayla yol katkısı. Yol katkısı sıraya bağlıdır ve SHAP değildir. Toplam hedef skorunun, iş hatasının nedeninin veya hukuki gerekçenin kanıtı değildir |
| `retrieval` | Sınırlı ilişki taraması, kesilmiş tablolar ve eksiksizliğin doğrulanmadığı bilgisi | Kanıtların tamamının getirildiği varsayılmaz |

Yerel özellikler aynı kaydın tutar/tarih/tür alanlarından, bağlam göstergeleri kayıt ilişkilerinden gelir. Kimlikler modele sayısal özellik olarak verilmez; kanıt paketinde kayıtların izlenebilmesi için operasyonel kimlikler bulunur.

V3 geçmiş özelliklerinin 90 günlük bağlamı, pakette gösterilen sınırlı aday kayıtlarından daha geniş olabilir. Getirilen kayıtlardan bütün özelliklerin tekrar hesaplanabileceği veya gerekli bütün kanıtın bulunduğu iddia edilmez; `complete_required_evidence_verified` false kalır.

## Pakete girmeyenler

Yayıncı doğru sınıfı/türü, ikili doğruluk etiketi, beklenen cevap/çözüm, mutasyon günlüğü, neden grafı ve senaryo açıklamaları verilmez. Araştırma vaka kimliği ve test ağı adı da paket gövdesine eklenmez. Kaynak dosyalarındaki değerlendirme sütunları izin listesiyle elenir. İç içe sözlüklerde cevap anahtarı bulunması testlerde ve çalışma anında reddedilir.

Bu, System 1 tahmininin System 2'ye verilmeyeceği anlamına gelmez: tahmin bir hipotez olarak verilir, doğrulanmış gerçek diye sunulmaz. System 2 kendi gerekçesini kaynak kayıtlarla desteklemeli, model tahminini tekrar etmeyi doğrulama saymamalıdır.

## İkinci aşamada beklenen çıktı

System 2 için ileride ayrı bir çıktı şeması hazırlanacak: önerilen anlamlandırma, her iddianın dayandığı tablo/kayıt kimlikleri, karşı kanıt ve geçerli istisnalar, eksik bilgi, varsa resmi mevzuat kaynağı/madde/yürürlük aralığı ve değerlendirme durumu. Gerekli veri yoksa çekimserlik korunacak. Model alarmından otomatik hukuki ihlal veya MASAK bildirim kararı çıkarılmayacak.

Gerçek veri ve uzman erişimi olmayabileceği kabul edilmiştir. Sentetik görevlerde tespit ve aile doğruluğu yayıncı etiketleriyle; kaynak iddiaları operasyonel tablolarla sınanabilir. System 2'nin kaynak sadakati, doğru kayıt kimlikleri, kaynakta bulunmayan iddialar ve eksik kanıtta çekimserliği ayrıca ölçülebilir. Bu ölçümler insan uzman tarafından doğrulanmış hukuki yorumun veya gerçek işletme başarısının yerine geçmez. Başka bir LLM'nin onayı da uzman etiketi olarak adlandırılmaz.
