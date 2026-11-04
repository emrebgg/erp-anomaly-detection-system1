# Açıklama sadakati için odaklı kaynak araştırması

2 Kasım 2026. Birincil makale sayfaları ve Ollama'nın resmî JSON/şema belgeleri kontrol edildi. Bu çalışma sistematik literatür taraması veya kapsamlı yenilik araştırması değildir. [Künyeler](typed_explanation_sources_2026-11-02.bib).

| Birincil kaynak | İncelenen fikir | Projeyle fark |
|---|---|---|
| [Fang ve diğerleri, ACL Findings 2023](https://aclanthology.org/2023.findings-acl.351/) | Kural tabanlı içerik seçimi ve izinli yanıt dilbilgisiyle hibrit üretim | Biz küçük, sonlu bir atom/sunum sözleşmesi kurduk; makalenin dataflow sistemini veya insan değerlendirmesini yeniden uygulamadık |
| [Thomson ve diğerleri, INLG 2023](https://aclanthology.org/2023.inlg-main.16/) | Açık veri görünümleriyle içerik planının kontrolü | Biz ölçü türü ve belge referanslarını açık taşıdık; bunun tek başına LLM metin sözleşmesini iyileştirmediğini raporladık |
| [Huang ve diğerleri, ICLR 2024](https://arxiv.org/abs/2310.01798) | Dış geribildirim olmadan öz düzeltmenin sınırları | Modeli kendi doğruluğunun hakemi veya hukuk uzmanı yerine koymadık; bütün öz düzeltme yöntemleri hakkında genel hüküm çıkarmadık |

Projeye uyarlama bizim mühendislik tercihimizdir: hesaplanan karşılaştırma ve referans durumundan değiştirilemez gözlem oluşturmak; LLM'ye yalnız sunum ve inceleme sorusu seçtirmek; gelen seçimi bağımsız kodla denetlemek. Bu yaklaşım yeni bir genel öğrenme algoritması olarak sunulmaz. Türkçe satın alma bağlamında uygulama, açık sözleşme ve hata analizinin tekrar üretilebilirliği incelenir.

Sonuçlar iki ayrı soruyu ayırıyor: ek veri alanları aynı serbest metin görevinin sözleşme geçişini bu koşuda artırmadı; izinli atom/sunum görevinde içerik kısıtları uygulama tarafından korundu. İkincisinin daha dar görev olduğu ve model olmadan da aynı olgu içeriğinin üretilebildiği açık yazılmalıdır. Okunabilirlik/yararlılık ölçülmeden LLM katkısı için başarı oranı verilmez.

Şema mekanizması için [Ollama resmî belgeleri](https://docs.ollama.com/capabilities/structured-outputs) kullanıldı. API'nin JSON/şema desteği, serbest cümlenin doğru anlama veya doğru hukuka sahip olduğunu kanıtlamaz. Bu ayrım yeni deneyin olumlu ve olumsuz sonuçlarında korunur.
