# 20 Ekim veri kullanılabilirlik kanıtları

Bu klasör ham veriyi değil, kaynak dosyaların toplu kontrol sonuçlarını içerir. [Araştırma kararı](../../../DATASET_RESEARCH_2026-10-20.md) ve [FinRCA deney protokolü](../../FINRCA_COMPARISON.md).

- `availability.json`: iki öncelikli kaynağın kullanılabilirlik sınırları, sayımlar, ücretsiz işçilerin gerçek tamamlanma durumları.
- `cartel_source_audit.json`: Rdata'nın yayıncı MD5 ve yerel SHA256 doğrulaması, 22 sütun, ülke/hedef sayımları. Yayıncı R kodu çalıştırılmadı.
- `cartel_cache_manifest.json`: tam 3.861.477 satırlık ve yalnız 18.807 etiketli satırlık yerel Parquet kopyalarının boyut ve SHA256 değerleri. Kaynakla tip/değer eşitliği yerelde doğrulandı. Bu dosyalar Git'te bulunmaz.
- `manifest.json`: yukarıdaki üç dosyanın ve sayım kodunun özetleri. API tarihli bu kontrolü sunar; canlı erişim durumu veya model başarısı değildir.

R `Date` alanları önbellekte kaynak okumasındaki sayısal değerleriyle korunur; takvim tarihine dönüşümleri henüz doğrulanmadı. Önce yayıncının filtreleri ve özellikleri taşınmalı; kartel bağlantısız milyonlarca satır negatif sınıf yapılmamalı. Bu tur Avrupa verisinde model eğitilmedi.

Tekrarlama: Zenodo kaydındaki `GTI_PP_cartels_contracts_data_NOV2023.Rdata` dosyasını `data/research_2026_10_19/cartels_rdata.Rdata` olarak alın. Ana gereksinimlere ek `requirements-research.txt` içindeki `rdata==1.1.0` gerekir. Beklenen MD5 `759708282c40e9bfbf16392a791d20ff`.

```powershell
.\.venv\Scripts\python.exe -m research_sources.cartel_audit
.\.venv\Scripts\python.exe -m research_sources.cartel_cache
```

Önceki doğrulanmış çıktıların üzerine yazılmaz. Tam veri önbelleği yaklaşık 58,5 MB, etiketli kopya yaklaşık 449 KB. Kaynak tarihi/lisansı ve etiket tanımı değişmeden model karşılaştırması yapılmalı; CC-BY-NC-3.0 kaynak için ticari kullanım hakkı varsayılmamalı.
