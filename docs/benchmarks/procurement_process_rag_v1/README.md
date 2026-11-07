# Süreç bulgusu → RAG → LLM · geliştirme kanıtları

6–7 Kasım 2026. Sentetik iki güncel süreç ve 50 geçmiş süreç kullanıldı. Gerçek Gemma çağrıları saklandı; gerçek kurum başarısı veya bağımsız hukuk yeterliliği ölçülmedi.

Üç evre, toplam yedi gerçek model çağrısı:

- `numeric-failure`: bir ML açıklaması; model eşiği kısalttığı için `prose_number` ile reddedildi. Başarı sayılmaz.
- `display-values`: puanlara açık dört ondalık gösterim eklendi. ML ve bekleme için iki olgusal taslak, kabul–ödeme için bir koşullu kaynaklı taslak geçti. Bu evrede reddedilen kaynak kimliği hâlâ model bağlamında bulunuyordu.
- `final`: reddedilen kaynak kimlikleri de model bağlamından çıkarıldı. Üç istek güncel politikayla tekrar yapıldı; üçü geçti. Önceki yanıtlar yeni istek yanıtı gibi yeniden etiketlenmedi.

Her evrede `policy.py` tam o evrenin kaynağıdır. Doğrulayıcı, tanınan politika özetlerini kontrol etmeden kod çalıştırmaz; kayıt RAG ve süreç politikalarının değişmez kimliklerini de denetler. `manifest.json` 27 dosyayı bağlar; kendisi ve bu açıklama kendi kapsamına dahil değildir. Gerçek istek, ham yanıt, kaynak kapıları, model kimliği ve başarısızlık makbuzları korunur. Model kökeni bağımsız doğrulanmış sayılmaz.

İki başarılı tarayıcı evresinin kaydedilmiş dosyası, indirilen açıklama paketi, tam insan değerlendirmesi paketi, raporu ve ekran görüntüleri aynı koşunun farklı çıktılarıdır. Tekrarlar bağımsız başarı örnekleri değildir. Son evrede yedek de alınmıştır. Kör dışa aktarım aynı canlı koşuda doğrulanmış, model çıktılarının gizlendiği kontrol edilmiştir; kör paket ayrı bir araştırma vakası sayılmaz. Makbuzlardaki yerel çıktı yolları başka bilgisayarda bulunmak zorunda değildir.

```powershell
.\.venv\Scripts\python.exe -m research_tools.verify_procurement_process_rag docs/benchmarks/procurement_process_rag_v1
```

Bu komut paketleri ve yanıt kabulünü kendi sabit politikalarıyla, temel/süreç hesaplarını değişmemiş algoritmayla tekrar doğrular. LLM çağırmaz. Yalnız son politika uygulama kaydı olarak desteklenir; geliştirme evreleri tarihsel deney kanıtıdır. Ayrıntılar [uygulama ve sınır notunda](../../PROCUREMENT_PROCESS_RAG_2026-11-07.md).
