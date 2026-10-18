# Satış denetimi V1 · doğrulama kaydı

Kaynak/sonuç açıklaması [SALES_AUDIT_V1.md](SALES_AUDIT_V1.md). Eğitim öncesi kayıt commit `089a549`; ana model, özellikler, bütün kontrol modelleri, eşikler ve grup ayrımı testten önce sabitti. Üç paket önce `fit` ile tamamlandı; test NPZ/raporu bulunmadığı doğrulandıktan sonra ayrı `evaluate` çalıştı. Dondurulmuş deneme kodunda sonuç sonrası değişiklik yapılmadı.

## Yerel kontroller

- Protokol, API, metadata, tam artifact replay ve önceki prospective/controls/literature/invoice metadata/API kontrolleri: **33 geçti**. Ardından kod/kaynak/rapor değişikliklerini reddeden üç yeni test dahil API grubu: **8 geçti**. Birlikte 36 ayrı kontrol.
- Tam yerel replay üç model paketini yükledi; modelleri yeniden eğitmeden bütün test skorlarını ve bütün yöntemlerin üç eşik politikasındaki confusion/mikro ölçümlerini yeniden hesapladı. Eşiklerin yalnız doğrulama skorlarından çıktığını doğruladı.
- Aynı kaynak satırları, denetim etiketleri, temsilci ayrımı ve yalnız eğitim temsilcilerinden ürün profili yeniden kuruldu. Üç paket aynı 2.442 test raporunu kullanıyor. Demo satırları kaynak alanlarıyla karşılaştırıldı; 219TP/36FP/34FN/2.153TN ile eşleşti.
- Bilinmeyenin negatif yapılmaması, çelişki dışlama, kopya temizliği, eksik değer koruma, kimlik/etiketin özellikten dışlanması ve küçük gerçek öğreniciyle tahmin testi geçti.
- API yalnız GET; eksik/değişmiş pakette 503, uzman-only modunda 403, yanlış filtre/sayfa/limitte 422. Kayıt sıralama/sayfalama/JSON null dönüşümü ve dosyaya yazmama doğrulandı.
- `npm run lint` tamamlandı; mevcut üç UI Fast Refresh uyarısı sürdü, yeni hata yok. `npm run build` başarılı.
- Gerçek Edge: `node web/e2e/smoke-sales-audit.cjs` başarılı. Dört sonuç filtresi, sayfalama, üç eşik, üç model tohumu tablosu, 390px genişlikte taşmama, rapor/kayıt hatalarının izolasyonu ve sürüm uyuşmazlığında sonuç gizleme test edildi. Yazma isteği, `/api/meta` bağımlılığı ve tarayıcı çalışma hatası yok.
- Önceki karşılaştırmaların gerçek Edge testi `node web/e2e/smoke-prospective.cjs` başarılı. Dört kaynak/12 paket/12 yöntem, mobil ve hata/sürüm korumaları geçti.
- Ekran görüntüleri yerelde `outputs/playwright/sales-audit/desktop.png` ve `mobile.png`; görsel olarak incelendi. Ham veri ve bu bireysel kayıt görüntüleri Git’e eklenmez.

## Sonuç yorumu

Birlikte %90 precision/recall kapısı başarısızdır. Ana %86,68/%85,64 sonucu, kaynak şirketi açıklanmayan **denetlenmiş satış raporları** içindir. Yüksek recall %94,60’a karşı precision %67,93 bedeli görünür tutulur. Ürün bağlamının AP farkı +5,00 puan olsa da koşullu aralık sıfırı içerir; kesin üstünlük veya başka şirkete genelleme iddiası yoktur.

Bu test artık görülmüştür. Sonraki geliştirmeler bu sürümü değiştirerek ilk bağımsız değerlendirmeymiş gibi raporlanamaz. Denetim seçilimi, zaman ve görülmemiş ürün/şirket doğrulaması açık sınırlamalardır.
