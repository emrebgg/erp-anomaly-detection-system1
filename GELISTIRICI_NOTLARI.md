# Geliştirici notları

11 Ekim 2026: System 1'in denetim kapsamı, kalıcılığı, para ön işlemesi ve gerçek veri demosu güçlendirildi. Kurulum/metrikler [README.md](README.md); gerçek veri protokolü [REAL_DATA_VALIDATION.md](REAL_DATA_VALIDATION.md) içinde.

## Çalıştırma

Python 3.13 ve `requirements-tested.txt`; Node 24 ve `web/package-lock.json` kullanın. `run_demo.ps1` modelleri üretir; `run_web.ps1` yalnız web/API'yi açar. Eksik artefakt için API 503 döner. `python bpi2019.py`, ardından `python real_data_review.py` gerçek veri paketini üretir. İlk model yüklemesi pahalıdır; `/api/readiness` sürüm bütünlüğünü kontrol eder.

## Dosya sorumlulukları

| Dosya/modül | Sorumluluk |
|---|---|
| ledger_cents_v1.py | TRAIN/H1 geliştirme, değerlendirme öncesi freeze, ayrı H2 değerlendirme |
| ledger_benchmark/core.py | Opt-in cents_v1 kuruş tamsayısı ve ortak fit/serve sıralaması; legacy korunur |
| ledger_benchmark/review_metrics.py | Fiş/referans bileşeni bootstrap, inceleme bütçesi ve alt gruplar |
| ledger_release.py | H1 seçim kuralı, aktif artefakt hash manifesti |
| ledger_api/store.py | Model, operasyonel görünümler, analiz ve kanıt |
| ledger_api/history.py | Şirket kapsamı, kesim tarihinde model snapshot'ıyla eşleşen kanıt |
| ledger_api/inputs.py | Boyut, alan, şirket, tarih ve kuruş doğrulama |
| ledger_api/analysis_storage.py | Atomik kalıcı analiz ve checksum doğrulama |
| ledger_api/jobs.py | Alma/puanlama boyunca sınırlı kabul, arka plan işi, kalıcı durum |
| ledger_api/reviews.py | Analize bağlı karar ve transaction içinde eklemeli geçmiş |
| procurement/real_data_export.py | BPI inceleme paketi, kaynak ve adaylar |
| procurement/real_data_service.py | Kaynak doğrulama, sayfalama ve olay kanıtı |
| web/src/hooks/use-api.ts | Kaynağa bağlı yanıt/hata; yeni kaynakta eski veriyi kaldırma |

## API sözleşmesi

- GET /api/meta, /api/health, /api/readiness.
- GET /api/datasets/{key}/summary, /entries, /export.csv.
- GET /api/datasets/{key}/entries/{id}, /evidence, /review-history.
- PUT/DELETE .../review; silmede de reviewer verilebilir.
- POST /api/upload-jobs → 202 ve iş kimliği; GET /api/upload-jobs/{id} ile durum/sonuç.
- POST /api/uploads eski istemciler için korunur; CPU işi event loop dışında.
- GET /api/real-data, /api/real-data/candidates, /api/real-data/candidates/{id}/evidence.
- GET /api/evaluation yalnız etiketli rapordur; etiket/marking operasyonel yanıtlarda yoktur.

CSV ile optional history_file, company_id, as_of, history_scope gönderilir. isolated varsayılan; supplied geçmiş aynı şirkettendir. Tam fiş satırları sağlanır. H1 çalışma noktaları kullanılır; arayüz yeni eşik icat etmez.

## Sürüm ve kalıcılık

ledger_release.json model/geliştirme/politika/tahmin/rapor hashlerini bağlar. Kalıcı yüklemeler ayrı analiz kimlikleri kullanır; RAM'den atılmaları diskten silinmeleri değildir. Aynı girdi farklı şirket/kesim tarihiyle farklı analizdir. Eski model değişirse analizi farklı modelle sessizce açıklamak yerine hata verilir.

Eski kararlar korunur ve mevcut kararlar legacy_snapshot geçmişine alınır. Eski evaluation anahtarındaki kararlar yeni modelin analiz kimliğine otomatik taşınmaz. Aynı fiş kimliği farklı analizde eski görüşü yeni sonuç gibi gösteremez. Denetçi görüşü yayıncı etiketi değildir.

LEDGER_ROOT artefakt kökü, LEDGER_REVIEWS_PATH ayrı karar SQLite dosyasıdır. Analiz/iş klasörleri veritabanının yanında açılır. Tarayıcı smoke ve TestClient için geçici yol kullanın; canlı kararlarda test çalıştırmayın.

## Kontrol ve sınırlar

Python: `python -m pytest -q -rs`; web: `npm run lint`, `npm run build`, `npm run smoke:safe`. smoke-live-api.cjs izole API URL'siyle gerçek veri/yüklemeyi kontrol eder. CI temiz kaynak üzerindedir; veri/ağırlık testlerinin atlanması tam yerel doğrulamanın yerine geçmez.

İlk cents H2 koşusunda no-op joblib yeniden yazımı oldu. Eski freeze/hash ve olay evaluation_integrity.json içinde korunur; dosya baytları değişmedi diye raporlanmaz. Aynı eşiklerde no-op kaydetme düzeltildi. Değerlendirilmiş sürümü yeniden eğitmeyin.

Muhasebe kaynağı sentetik tek şirkettir. BPI gerçek satın alma logudur; bağımsız hile etiketi yoktur. Vardiya, hesap planı ve rol değişimi için ayrı aktarım doğrulaması gerekir. Profil stresi yeni gerçek şirket etiketi değildir. Önceki sayısal recall tavanı kaldırıldı; aynı kullanıcı ilişkisi yalnız tanıdır.

Kimlik doğrulama, rol, dağıtılmış iş kuyruğu ve veri saklama politikası üretim geliştirmeleridir. Bu sürüm yerelde hocaya gösterilecek araştırma prototipidir. System 2 mevcut kanıtı kullanır; mevzuat uygulanabilirliği ve istisnalar uzman testleriyle hazırlanmalıdır.

## Büyük gerçek veri modülleri (12 Ekim)

`salt_real.py` → `salt_audit/ingest.py` (pinned SHA, güvenli ZIP, PK/FK, kaynak şeması) → `features.py` (tam sipariş) → `model.py` (TRAIN profilleri, IF ve ilişki skorları) → `pipeline.py` (doğrulama bütçesi, freeze, tam puanlama) → `integrity.py` (servisi freeze'e tekrar bağlama) → `service.py` (SQLite kuyruk, kaynak kanıtı). Dizin `outputs/salt_audit/v2`; büyük veri Git dışıdır.

SALT kalem zamanı başlıktan türetilmiştir. V2 altı yapı/çeşitlilik özelliği ve iki öğrenilmiş profil skoru kullanır; ölü iki süre özelliği dışarıdadır. Model sayısal kategori kodlarını/kimlikleri tutar gibi ele almaz. Oluşturulma yılı grupları gerçek point-in-time/snapshot geçmişi sağlamaz. V1 model/rapor/kod kayıtları arşivde kalır; başka sürümün pickle'ını güncel sınıfla sessizce puanlamayın.

Satış uçları: `/api/sales-real/meta`, `candidates`, `documents/{id}/evidence`, `export.csv`, `report.md`, `review-sample`, `review-sample/{id}/evidence`, `files/{sample.csv|protocol.json|manifest.json}`. Muhasebe modelini açmaz. Kaynak kanıtı Arrow filtreleriyle okunur, maksimum 200 kalem + gerçek toplam; ham veriyi otomatik değiştirmez. Araştırmacı CSV'si adaylığı gösterir, kör kaynak paketi göstermez.

`procurement/sequence.py` ayrı zaman-gruplu süreç dedektörü ve robust grup normu deneyidir. `sequence_service.py` bütün 2.300 adayı açar; sadece top250 CSV ile sınırlı değildir. API uçları `/api/real-data/sequence-report`, `sequence-candidates`, `sequence-candidates/{case_id}/evidence`. Önce yayıncı BPI bütünlüğü, sonra ek model/source freeze doğrulanır. Mevcut 2.803 aday ve 240 uzman örneklemiyle aynı kuyruk değildir.

Re-entry modeli fit/dump etmeden önce mevcut freeze'i doğrular; yarım freeze sessizce yeniden eğitilmez. Değişen kod/model, yeni deney sürümü gerektirir. Post-start dosya değişiminde kanıt sunumu durur. SHA kontrolleri veri bütünlüğüdür; üretim kullanıcı yetkilendirmesi değildir.

`web` altında `npm run smoke:real -- http://127.0.0.1:8000` yalnız GET/HEAD kullanır: gerçek satış kanıtı, kör örneklem ve yeni BPI süreç kanıtını gerçek tarayıcıda kontrol eder. CI büyük kaynak/ağırlıklar olmadan çalışır; conditional testlerin atlanması tam yerel doğrulamaya eşit değildir.
