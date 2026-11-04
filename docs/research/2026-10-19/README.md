# Veri araştırması: kanıt ve tekrar kontrol dosyaları

19 Ekim 2026. Ana rapor: [DATASET_RESEARCH_2026-10-19.md](../../../DATASET_RESEARCH_2026-10-19.md).

Bu klasör ham veri veya model sonucu yerine kaynak metaverisi, dosya bütünlüğü ve toplu sayım kanıtlarını saklar. Bu tur eğitim ve başarı ölçümü yapılmadı.

| Dosya | İçerik |
|---|---|
| [verification.json](verification.json) | İlk resmî kaynak kontrolleri; URL, yakalama zamanı, boyut, SHA-256 ve yayıncı metaverisi |
| [followup_verification.json](followup_verification.json) | FinRCA şema/lisans/istatistik, FinMaster örnek ve kartel kod dosyalarının özetleri |
| [data_inspection.json](data_inspection.json) | BPS ZIP, kartel Rdata ve 14990053 dosya kontrolleri; sonuncunun ilk ayrıştırması geçersiz kılınmıştır |
| [schema_audit.json](schema_audit.json) | BPS, Kore ve Brezilya ağı için şema, sayım ve boş alanlar |
| [final_counts.json](final_counts.json) | DataCo kalem/sipariş; Kore satır/ihale; Brezilya yaptırım/tedarikçi ayrımı |
| [dataco_download_verification.json](dataco_download_verification.json) | Özgün DataCo CSV ve sözlüğünün yayıncı SHA-256 eşleşmesi |
| [dataco_feature_audit.json](dataco_feature_audit.json) | Şüphe durumuyla ödeme/sevkiyat alanlarının toplu çapraz sayımları |
| [zenodo14990053_corrected.json](zenodo14990053_corrected.json) | Doğru CSV ayrıştırması: 519 kayıt, 27 alan, `tag=compiled`; önceki otomatik ayırıcı sonucunun yerine geçer |
| [artifact_manifest.json](artifact_manifest.json) | Yerel araştırma dosyalarının boyut ve SHA-256 envanteri |
| [priority_candidates.json](priority_candidates.json) | Projeye aktarım için yedi öncelikli kaynağın karar kartları |
| [verify_sources.py](verify_sources.py) | İlk turdaki küçük, açık metaveri ve dosya kontrollerini yeniden yapar; yayıncı kodu çalıştırmaz |

Ham dosyalar `data/research_2026_10_19/` altındadır. Bu yerel klasörün `.gitignore` dosyası bütün içeriği Git dışında tutar. Manifestte dosya bulunması modelin eğitildiği veya veri kalitesinin tümüyle onaylandığı anlamına gelmez.

**Tekrar kontrol sınırı:** `verify_sources.py` ilk kaynak kontrol turunu tekrarlar. Büyük arşivler, sonradan bulunan Mendeley dosya API'si ve ayrıntılı toplu sayımlar ayrıca kaydedilmiş JSON kanıtlarıdır; tek komutla bütün araştırmayı yeniden yapan bir paket iddiası yoktur. Dinamik portalların metaverisi ve dosyaları daha sonra değişebilir. Karşılaştırma yapılacaksa URL yanında sabit sürüm ve dosya özeti kullanılmalıdır.

**Araç durumu:** bir ücretsiz DeepSeek envanter görevi tamamlandı. İki geniş web görevi adım sınırında başarısız oldu; döndürdükleri kısmi bulgular ana ajan tarafından bağımsız kontrol edilmeden kullanılmadı. Nihai rapor için dördüncü, dar kapsamlı bir yerel sayım incelemesi tamamlandı; karşılaştırabildiği JSON kanıtlarında önemli çelişki bildirmedi. Dış kaynak iddialarının tümüne yönelik bir onay değildir. Ücretli modele geçilmedi.

Son doğrulama: rapordaki yerel bağlantılarda eksik yok; 10 kanıt JSON'u okunabildi; manifestteki 52 dosyanın boyut/SHA-256 değerleri eşleşti. Brezilya arşivinin MD5'i de yayıncıyla eşleşti. Uygulama değişmediği için model/uygulama testleri çalıştırılmadı.
