# Yerel alan incelemesi: dondurulmuş V2 deney

24 geliştirici destekli sentetik metin × iki düşünme ayarı = 48 gerçek yerel çağrı. Aynı altı bağlamın dil varyantları; bağımsız kurum veya hukukçu testi değil. İki ayar da ön eleme eşiğini sağlayamadı; üretim uygulaması değişmedi.

- `plan.json`: çağrı öncesi plan, gizlenen kontrol etiketleri, payload nesneleri, eşit bütçeler ve çiftlerin çağrı sırası.
- `reviewer-frozen.py`, `runner-frozen.py`, `transport-frozen.py`, `language-controls-frozen.json`: çağrı öncesi kopyalar.
- `records/`: 48 istek, model kimliği, ham son yanıt, modelin seçtiği kaynaklar, çözülmüş özgün kaynak metinleri ve başarısızlıklar. Düşünme metni yerine yalnız hash/uzunluk var.
- `results.json`: bütünlük denetiminden sonra hesaplanan sonuç. Eksik/tamamlanmamış yanıt başarı değil.
- `pilot-plan.json`, `pilot-result.json`: daha önce eski protokolle yapılan tek düşünme açık çağrı. Ana deneyin parçası veya tekrar denemesi değil.
- `runtime-sample.json`: tek donanım gözlemi; tepe bellek garantisi değil.
- `manifest.json`: bu dosya dışındaki kanıtların SHA-256 özetleri. Bağımsız sağlayıcı imzası değil.

Model veya protokol kaynak dosyaları değiştirilirse eski deney sessizce yeni yöntemle yeniden puanlanmaz; bütünlük denetimi durur. [Yöntem, başarısızlıklar ve tekrar üretim](../../PROCUREMENT_FIELD_REVIEW_2026-11-05.md).
