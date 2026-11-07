# 1.19.0 iki görüş karşılaştırma kanıtı

7 Kasım 2026. İncelemeci adları ve puanlar **sentetik test verisidir**, gerçek uzman etiketi değildir. Kaynak analiz, önceki uçtan uca sınamadaki yedi gerçek Gemma taslağı ve sentetik ERP kayıtlarıdır; bu turda yeni model çağrısı yapılmadı.

- `first.json`, `second.json`: aynı 1.18.1 incelemesinin aynı görünümüne eklenen iki yapay görüş. Eski dosyalar 1.19.0'da açıldı. Bir işlem puanı aynı, biri farklı, beşi boş/belirsizdir. Kaynak seçimi ve bir model taslağı puanında ayrıca fark vardır.
- `comparison.json`: temiz ZIP'teki gerçek arayüzden indirilen karşılaştırma; puan/gerekçe/atıflar, iki özgün dosyanın içerik özetleri, hesap yöntemi ve rapor özeti. Hukuk doğruluğu veya uzlaşma kararı yoktur.
- `browser-summary.json`, `desktop.png`, `mobile.png`: son 1.19.0 paketinde çift yükleme, filtreler, indirme, yanlış dosyaların reddi, önceki taslağı koruma ve mobil metrik görünümü. Sıfır POST/model isteği.
- `export-verification.json`: indirilen rapor özgün iki dosyadan yeniden hesaplandı; giriş ve rapor özetleri doğrulandı. Sözleşme testi yanlış metrikle yeniden özetlenen raporu da reddeder.
- `package-compatibility.json`: paketin kendi Python ortamında yeni ML/süreç hesabı, yedekten eski 1.18.1 snapshot'ının değişmeden açılması ve 1.17 snapshot uyumu; sıfır model çağrısı.
- `archive.json`, `archive-verification.json`, `preflight.json`: arşiv ve 7.803 dosya doğrulandı; sıfır kayıtla 25 temel kaynak. Kullanıcı veritabanı dağıtılmadı.
- `python-regression.log`: son 18 yerel uygulama/yeniden inceleme testi. `legacy-replay.json`: önceki 26 kanıt dosyasının ve yedi taslaklı snapshot'ın yeniden hesaplanması.
- `initial-label-failure.txt`, `initial-startup-failure.txt`: ilk erişilebilir ad hatası ve sunucu hazır olmadan başlatılan paket testi. Sonuçlar silinmedi; son koşuda ikisi de aşıldı.

Arşiv: `output/local-build/releases/Satinalma-1.19.0-20261107-review.zip`. 377.168.809 bayt / 7.803 dosya. SHA-256: `620885837e9cf8a7244d8c8e77cb2329020a6a611ad89a612c654fd4660298cd`. Kurulu kullanıcı uygulaması ve kayıtları değiştirilmedi; Ollama açık bırakıldı.

Özgün raporu tekrar doğrulama (repo kökünden):

```powershell
cd web
node e2e/verify-review-comparison.cjs ../docs/benchmarks/procurement_review_comparison_v1/first.json ../docs/benchmarks/procurement_review_comparison_v1/second.json ../docs/benchmarks/procurement_review_comparison_v1/comparison.json
```

Güncel karşılaştırma kurallarıyla uyuşmayan rapor reddedilir; test yeni model çağırmaz veya dosya değiştirmez. Manifest dosyaların baytlarını bağlar; kişi/kaynak doğrulaması değildir. Yeni sentetik senaryolar `npm run test:review-comparison -- <yeni-output-klasörü>` ile üretilebilir. `smoke:review-comparison`, yalnız `output/tests` altında ayrı depo kullanan yerel uygulamayı kabul eder.

Gerçek veri toplama için [ayrı görüş protokolü](../../PROCUREMENT_REVIEW_PROTOCOL_2026-11-07.md) kullanılır. Gözlenen puan uyumu, form tamlığından ve hukuki doğruluktan ayrıdır; aynı sürecin örtüşen bulguları bağımsız vaka sayılmaz.
