# System 1 prototipi — 11 Ekim 2026 doğrulama kaydı

Bu sürümün ilk kapsamı muhasebe fişleridir. Gerçek BPI Challenge 2019 satın alma logu ayrı bir inceleme akışı olarak sunulur. Bütün ERP, mevzuat ihlali veya gerçek hile tespitinde doğrulanmış başarı iddiası yoktur.

## Ölçülen sonuç

Aktif model: `ledger2026_cents_v1_ensemble_controls`, `reference_hours_control_hybrid`. TRAIN/H1 seçimi; 191 öğrenilmiş özellik, beş yapılandırmanın ortalaması ve kabul edilmiş iki açık kontrol. Kuruş toplamları ve aynı ön işleme, eğitim/çıkarım tutarlılığı için kullanılır.

| Değerlendirme | Precision | Recall | TP | FP | FN |
|---|---:|---:|---:|---:|---:|
| H1, seçim/doğrulama | %99,51 | %93,98 | 203 | 1 | 13 |
| H2, dengeli | %99,10 | %96,07 | 220 | 2 | 9 |
| Seed 20261011, dengeli | %99,14 | %94,59 | 804 | 7 | 46 |
| Seed 20261012, dengeli | %99,27 | %96,00 | 816 | 6 | 34 |
| Seed 20261013, dengeli | %99,26 | %95,29 | 810 | 6 | 40 |

Kaynak DIB General Ledger 2026 sentetiktir. H2 geliştirmede daha önce görüldü; seed koşuları da önceki sürümlerde incelendi. Bu sürüm için bütünüyle kör test değildir. Yeni seed sonuçlarıyla model/eşik değiştirilmedi. Üç koşu aynı şirket profiline aittir; bağımsız şirket aktarımını ölçmez. İki yıllık seed paydaları altı aylık H2 ile birleştirilmez.

İlk H2 çalışmasında eşikler değişmeden model dosyasının yeniden serileştirilmesi bayt SHA'sını değiştirdi. Önceki freeze korunur; olay, model bileşeni karşılaştırması ve geçerli çıktı hash'leri `evaluation_integrity.json` içindedir. Bu koşunun bayt değişmezliği sağlandı denmez. Gereksiz yeniden yazma düzeltildi; değiştirilmiş freeze veya çıktılarda yeniden değerlendirme kontrolü kapanır.

## Profil müdahalesinde bulunan sınır

Seed 20261011 üzerindeki 25 hesap ve 6 kullanıcının kimliği bire bir yeniden adlandırıldı; satır/fiş ilişkileri ve etiketlerin anlamı korunur. Sabit modelde bu hesap/kullanıcıların tamamı eğitimde görülmemiş oldu. Dengeli sonuç **%56,11 precision / %37,29 recall: 317 TP / 248 FP / 533 FN**. Başlangıçtaki aynı koşu %99,14 / %94,59 idi. Bu açık düşüş, mevcut eğitim normlarının şirketin hesap planı/kullanıcı profiline bağımlı olduğunu gösterir; yeni şirket başarısı iddia edilmez.

Yeni kimlikli kayıtların `entered_date` alanına ayrıca +8 saat uygulandığında alarm sayısı **565 → 8.374**, değişen alarm kararı **8.033** oldu. Tarih müdahalesi etiket anlamını değiştirebildiği için bu aşamada eski etiketlerle precision/recall hesaplanmadı. Çalışma saati örüntülerinin ayrıca doğrulanması gerekir.

İki müdahalenin tahminleri etiket dosyası okunmadan kaydedildi; protokol/model/eşik hash'leri sabittir. Sonuçla model/eşik yeniden ayarlanmadı. İz: `outputs/ledger2026_cents_v1_ensemble_controls/profile_stress/replica20261011_report.json`. Bu deney aynı üretici verisi üzerindedir; bağımsız şirket testi değildir. Yükleme, genel bakış, fiş detayı ve kanıt JSON'unda uygun kapsam/eksik geçmiş/profil uyarıları taşınır.

## Gerçek veri üzerinde çalışan akış

[BPI Challenge 2019](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/) gerçek, anonimleştirilmiş şirket logudur: **251.734 kalem / 1.595.923 olay / 76.349 satın alma belgesi**. Yayıncı MD5 ve dosya boyutu indirmede doğrulanır; ham/işlenmiş veri, model, kod, kontroller ve uzman örneklemi SHA manifestiyle bağlanır.

79 süreç kontrolü adayı ve 2.725 istatistiksel adayın birleşimi **2.803 kayıt**. Bunlar doğrulanmış anomali veya hile sayısı değildir. Dört süreç türü, izin verilen fatura/mal kabul sırası ve belirsiz eşzamanlı olaylar ayrı ele alınır. Detay ekranında kaynak olaylar ve kontrol kapsamı incelenebilir. Dosyalar sonradan değişirse servis 503 ile kanıt sunmayı durdurur.

Bağımsız anomali etiketleri yoktur; gerçek precision/recall alanları boş bırakılır. **240 kayıtlık** uzman örneklemi, alarm durumu ve dört süreç kategorisiyle tabakalı seçilmiştir: 120 alarm + 120 alarm olmayan. Araştırmacı CSV'sinde seçim olasılığı/ağırlık ve boş karar alanları vardır. Ayrı uzman kanıt paketi skor, alarm gerekçesi ve örnekleme tabakasını içermez. Uygulama erişim rolleri sağlamadığı için uzman körlüğü bağımsız protokolle yönetilmelidir. Ayrıntı: [REAL_DATA_VALIDATION.md](REAL_DATA_VALIDATION.md).

## Giderilen uygulama sorunları

- Para hassasiyeti/sonluluk/taşma, zorunlu alanlar, şirket aidiyeti ve dosya boyutu doğrulanır. Etiket/üretici alanları operasyonel girdiden çıkarılır.
- Tam fiş birimi, şirket/kesim zamanı ve uygun geçmişle puanlama. Bağlantılı kanıt yalnız kullanılan uygun kayıt sürümünü gösterir; gelecekteki/belirsiz hedefler dışlanır. Bütün kullanıcı/referanslar gösterilir.
- Model/girdi/geçmiş/eşik/ön işleme kimliğine bağlı, checksum doğrulanan kalıcı analiz. Yeniden başlatmada geri açılır; 200 analiz / 2 GiB kota eski sonuçları sessizce silmez.
- Uzun yüklemeler arka planda; iki kabul edilmiş iş sınırı dosya gövdesinden önce uygulanır. Sağlık isteği puanlama kuyruğunu beklemez.
- Denetçi görüşleri analiz sürümüne bağlıdır; oluşturma/değiştirme/silme aynı işlemde eklemeli geçmişe yazılır. Eski sürüm kararı yeni sonuca otomatik taşınmaz.
- Arayüzde kaynak değişiminde eski veri yeni kayda taşınmaz; hata/yükleme sırasında karar yazımı kapatılır. CSV dökümü bütün filtreli kuyruğu içerir. Sayfa/grafik kodu ayrı yüklenir.
- Model seçimi H1'e bağlı; gerçek adaylar veya önceki H2 üzerinden eşik seçilmez. Yapısal ilişki sezgisinden türetilen kanıtsız recall üst sınırı kaldırıldı.

## Çalıştırılan kontroller

| Kontrol | Gözlenen sonuç |
|---|---|
| Tam yerel Python paketi, gerçek veri/model mevcut | **187 başarılı, 1 atlandı**, 532,21 saniye |
| Son eklenen kuruş/freeze/bootstrap/profil/gerçek veri kontrolleri | **32 başarılı**, 18,02 saniye; tam paketle örtüşür, toplama eklenmez |
| Son uyarı aktarımı regresyonu, gerçek muhasebe modeli | **1 başarılı**, 83,35 saniye; profil/geçmiş uyarısının fiş detayı ve kanıt JSON'unda korunduğu doğrulandı |
| Arayüz lint + TypeScript + üretim build | Başarılı; üç mevcut Fast Refresh uyarısı |
| Playwright, salt okunur mock akışı | Başarılı; canlı denetçi kararını yazmaz/silmez |
| Playwright, izole gerçek API akışı | Başarılı: gerçek olay kanıtı, kör uzman paketi, kaynak indirme, CSV + geçmiş yükleme işi |
| Kilitli bağımlılıkların yerel dry-run kurulumu | Değişiklik gerektirmedi |
| Model/veri olmayan son geçici kaynak kopyası | **143 başarılı / 46 atlandı**, 77,23 saniye; büyük veri/ağırlık kontrolü olmadan, tam yerel pakete eşit değildir |
| Yeni uygulamanın canlı hazır olma kontrolü | Başarılı, ilk yükleme 16,84 saniye; sıcak istek süresi değildir |

Tam pakette atlanan tek test CatBoost olmayan seçili modelin CatBoost açıklamasına özgüdür. CI, Git'e alınmayan büyük veri/ağırlıklar olmadan çalışır; model testleri atlanabilir. GitHub Actions sonucu ayrıca PR'dan izlenmelidir.

## Aşama 2 için kalan kabul işi

Uygulama yerel araştırma demosu olarak hazırdır. Gerçek başarı için bağımsız uzman incelemesi henüz tamamlanmadı. İki değerlendirici örnekleri ayrı incelemeli, kanıt yetersizliğini işaretlemeli ve anlaşmazlıkları uzlaştırmalıdır. Tasarım ağırlıklarıyla alarm precision'ı ve kuyruk dışı kaçırmalar raporlanmalıdır; süreç sapması ile mevzuat/hile kararları ayrı tutulmalıdır.

Yeni şirket için hesap planı, kullanıcı profili ve çalışma saatleri uygun geçmişle doğrulanmalı; ayrı şirket/zaman değerlendirmesi gerekir. Mevzuat katmanına geçerken mevcut kaynak kanıtı kullanılabilir, fakat mevzuat uygulanabilirliği ve uzman test vakaları ayrıca hazırlanmalıdır. Kimlik doğrulama/rol ve üretim işletimi bu yerel prototipin doğrulanmış kapsamı dışındadır.

Tekrar üretim komutları: [README.md](README.md). Güncel ölçümlü hocaya rapor: `python project_report.py` → `outputs/HOCA_PROTOTIP_RAPORU.md`.
