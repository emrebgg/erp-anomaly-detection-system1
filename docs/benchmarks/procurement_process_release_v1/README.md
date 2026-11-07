# 1.18.0 Windows x64 paket kabulü

7 Kasım 2026. Özellik kaynağı `2d235ba`. Paket, geliştirici ortamından bağımsız kendi Python 3.14.10 çalışma ortamında kontrol edildi. Test depoları ayrıdır; kullanıcı deposu kullanılmadı. Kabul kontrolleri LLM çağırmadı.

- `process-rag-package-summary.json`: paket klasöründe gerçek yerel model hesabı, kaydedilmiş üç taslağın yedekten değişmeden açılması, 1.17 süreç dosyasının korunması ve iki rapor.
- `process-rag-clean-copy-summary.json`: aynı kabulün ZIP'ten yeni klasöre çıkarılmış kopyada tekrarı. Bu, yeni bir bağımsız model başarı örneği değildir.
- `process-rag-archive-summary.json`: 377.140.542 baytlık ZIP'in SHA-256 değeri ve 7.798 dosyanın manifest doğrulaması. Manifest dışı ek dosya ve veritabanı dosyası bulunmadığı da kontrol edildi.
- `package-browser-summary.json`: ZIP'ten çıkarılmış uygulama, kendi başlatıcısıyla 8796 portunda ayrı test deposunda açıldı. Gerçek Edge/CPU model, indirme, kaydetme/yeniden açma, rapor ve mobil görünüm geçti. Bu koşu yeni LLM çağrısı yapmadı; süreç RAG taslaklarının gerçek model kanıtı ayrı dizindedir.

Arşiv: `output/local-build/releases/Satinalma-1.18.0-20261106-final.zip`. SHA-256: `81929366d1a3daf06361095000e1034490a579738339280e5e975a4872bce8a4`.

Kabulü paket Python'u ile tekrarlamak için `research_tools/accept_process_release.py` kullanılır; dört mutlak yol alır: paket kökü, son süreç RAG makbuz klasörü, 1.17 `saved-case.json` dosyası ve yeni çıktı dosyası. Script yanlışlıkla geliştirici uygulamasını içe aktarırsa testi reddeder. Paket başlatıcısının `--check` kontrolü temiz kopyada 25 temel resmî kaynak ve sıfır kayıtla geçti. Paket kurum başarımı veya hukuki doğruluk onayı değildir.
