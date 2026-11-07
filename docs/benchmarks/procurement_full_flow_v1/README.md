# 1.18.1 tam işlevsel kabul kanıtı

7 Kasım 2026. Bütün ERP kayıtları sentetiktir. Temiz ZIP'ten açılan uygulamada, gerçek JSON/XLSX yüklemeleriyle yedi bulgunun tamamında yedi yerel Gemma çağrısı kabul edildi. Bu kayıtlar bağımsız hukuk veya gerçek kurum başarımı ölçümü değildir.

- `fixtures/`: üç güncel sipariş ve ayrı 30 öğrenme / 20 kalibrasyon geçmişi; iki dosya biçimi, eksik durumlu olumsuz giriş ve beklenen temel sayılar.
- `saved-case.json`: kaynak girdiler, ML/süreç hesapları ve iki RAG paketindeki bütün istek/ham yanıt/model/kaynak kimlikleri. Ayrı ham makbuzları tekrar kopyalamaz.
- `restored-case.json`, `backup.json.gz`: son UI yedeği ve geri yüklenmiş aynı snapshot.
- `reasoning_review.json`, `records_only.json`: tam ve model çıktıları gizli insan dosyaları. İnsan alanları boştur; uzman onayı yoktur.
- `browser-summary.json`, `report.html`, `mobile.png`: son paketin tam tarayıcı akışı ve 390 piksel görünümü.
- `reopen-summary.json`: aynı temiz pakette yeniden hesaplama, geçmiş koruma, yeni dosyada temizleme; sıfır model çağrısı.
- `large-review-summary.json`: 2.198.793 baytlık, başarısız yeniden deneme eklenmiş dosyanın gerçek arayüzde açılıp sentetik görüşle indirilmesi. Ek hizmet yokluğu taklittir; gerçek kabul metinleri değişmez. Model veya sunucuya yazma isteği yoktur.
- `archive.json`, `archive-verification.json`, `preflight.json`, `package-compatibility.json`: 1.18.1 arşiv bütünlüğü, sıfır kayıtla 25 kaynak, kendi Python ortamında yeni hesap ve eski 1.17 snapshot uyumu. Kullanıcı deposu kullanılmadı.
- `python-focused.log`, `python-detection.log`: son kodda 46 + 114 farklı test.
- `initial-provider-*`, `earlier-harness-failure.json`: Ollama kapalı ilk koşu ve metadata çatışmasını toplamayan eski test beklentisi. Son koşunun başarısı bunları silmez.

Arşiv SHA-256: `57cc421eabb6d9a8c24d582998102f9c1fc12ffe358831c0de3a17836644c88e`. Yol: `output/local-build/releases/Satinalma-1.18.1-20261107-ready.zip`. 377.146.156 bayt / 7.801 dosya. Kurulu kullanıcı uygulaması yükseltilmedi. Ollama açık bırakıldı.

Çevrimdışı tekrar: `python -m research_tools.verify_full_flow_acceptance docs/benchmarks/procurement_full_flow_v1`. Dosya SHA-256 değerleri ve snapshot'ın yeniden hesaplanan kuralları, ML/süreç kayıtları ve RAG paketleri doğrulanır; LLM çağrılmaz. Dosya özeti, kaynağın veya kişinin kimliğini doğrulamaz.

Tarayıcı tekrarları: `web/e2e/smoke-full-upload-flow.cjs`, `smoke-process-reopen.cjs` ve `smoke-large-local-review.cjs`. İlk script gerçek model çağırır; yalnız `output/tests` altında ayrı iki depo kabul eder. Büyük dosya fikstürü `large-local-review-contract.cjs <saved-case.json> <output-dir>` ile sıfır yeni model çağrısıyla üretilir. Yeni kabul çıktıları için ayrı klasörler kullanılmalıdır.
