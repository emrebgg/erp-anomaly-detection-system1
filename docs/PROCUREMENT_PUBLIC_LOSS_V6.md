# V6: satın alma bulgularında seçili kamu zararı koşulları

3 Kasım 2026. Motor `procurement_legal_v6`; teslim sürümü 1.6.1. 1.6.0 adayındaki kaynak ve gerekçe kodu korunur; son sürümde bozuk arşiv kimlik alanlarının temiz reddi ayrıca sıkılaştırıldı. 1.5.0 paketi değişmeden korunur.

## Yeni dayanak

5018 m.71 **birinci fıkra ve ikinci fıkranın (a),(b) bentleri** eklendi. Bu, bütün m.71'in, tahsil/ceza hükümlerinin veya bütün satın alma mevzuatının denetimi değildir. Fazla ödeme m.71/2(a); mal/hizmet alınmadan ödeme m.71/2(b) ile ilişkilendirilir. Her ikisinde m.71/1'in kusur/ihmal, hukuka aykırı fiil, nedensellik ve kamu kaynağı kaybı koşulları açık tutulur.

ERP tutar farkı kesin kamu zararı değildir. Aynı borç, gerçek banka işlemi, hak sahibi, avans/mahsup ve başka borca dağıtım araştırılır. Boş/geç ERP kabul kaydı da fiziken mal/hizmet alınmadığını kanıtlamaz. Eksik kanıt varsa model bu dayanağı kullanarak aykırılık ileri süremez. Mevcut m.33/1 desteği ayrı usul/belge dayanağı olarak korunur.

## Resmî zincir

UYAP güncel m.71/1, [TBMM 5628 m.4](https://cdn.tbmm.gov.tr/KKBSPublicFile/D22/Y5/T1/KanunMetni/c3fa10a1-ecf9-4a9b-89b2-d8f88c27e4cf.html) değişikliğiyle karşılaştırıldı. (a),(b) metinleri özgün 5018 ve güncel UYAP'ta eşleşiyor. [TBMM PDF](https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc091/kanuntbmmc091/kanuntbmmc09105628.pdf) sayfa 1 yayımı **04.05.2007/26512**, sayfa 3 m.6 yayımda yürürlüğü gösteriyor. Kabul tarihi 25.04.2007 başlangıç olarak kullanılmadı. Üç sayfa görsel olarak incelendi.

TBMM taranmış PDF metin çıkarımında “zararı” sözcüğü hatalı okunuyor. Hüküm karşılaştırması bu hatalı OCR'dan yapılmadı; resmî HTML'in Windows-1254 baytları kullanıldı. HTML'in yumuşak tire ve boşlukları yalnız metinler arası karşılaştırmada normalize edildi; alıntı konumları özgün metinde birebir doğrulanır. Adalet Bakanlığı PDF'si yalnız kısmi bir yayım nüshasıdır; tüm değişiklik kanunu yerine kullanılmadı. UYAP'taki 703/213 notu son fıkrayla ilgilidir; seçili birinci fıkra/(a),(b) yerine taşınmadı.

Kaynak aralığı **04.05.2007–03.11.2026**. Öncesinde bu tanım modeli dayanağına alınmaz. `corpus_v6`: **22 belge / 40 alıntı**, SHA-256 `56464ba06d7bf2adba7aec9ba0d2e57e9bcd0ac9955cb63061886fa0b41f2c5f`. V4/V5 kaynak dizinleri değiştirilmedi. 22 resmî dosya yeniden indirildi ve aynı bulundu; bu işlem tarih sınırlarını otomatik uzatmadı.

## Sürüm ve kanıt

1.5.0 motor/korpus kimliği için ayrıca sabit arşiv oluşturuldu: 117 kod/kaynak dosyası, kullanıcı verisi yok; SHA-256 `481bd868ed5efadd6d6bdfd9687efdeb5d1dcde960cf1d51b15e459e26307b21`. Eski ve V5 kayıtlar kendi arşivleriyle yeniden hesaplanır; karışık yedekler sürüme göre bölünerek doğrulanır. Eski raporlara m.71 eklenmez. Ücretsiz OpenCode çalışanı kota nedeniyle tamamlayamadı; ana ajan uygulamayı tamamladı. Başarısız iş kaydı korunur.

`output/goal-continuation` kanıtları:

- `article71-research/selected-source-audit.json`, `corpus-v6-preparation.json`, `tbmm-5628-*.png`: kaynak ve görsel inceleme.
- `v6-source-recheck/report.json`: 22 resmî kaynağın yeniden karşılaştırılması.
- `v6-budget-browser/`: gerçek modelin m.71 seçimi, koşullu rapor, mobil görünüm ve eski yedek akışı.
- `v6-live/report.json`: altı sentetik kontrolde üç gerçek POST. Fazla ödeme ve kabul sırası örneklerinde m.71 seçildi. Tanımın başlangıcından önce m.71 verilmedi, yalnız m.33/1 seçildi. Bilinmeyen kapsam, özel hastane ve son doğrulama tarihinin dışı model çağırmadı.
- `v6-live-initial`, `v6-live-partial`: kayıt aracındaki boş seçim/telemetri alanlarını ele alma hataları nedeniyle kesilen önceki denemeler; modelin hatası veya bağımsız yeni vakalar sayılmaz.
- `v6-initial-tests.log`: ilk dar koşu 101 geçti / 4 test beklentisi-kullanımı hatası; sonraki sonuçlar ayrı tutulur.

Bu ölçümler bağımsız hukuk doğruluğu ve gerçek hastane başarı oranı değildir. Hedefin tamamı [gereksinim matrisinde](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md) izlenir.

## Son kontroller

Geniş koşu **724/724 geçti** (`v6-release-regression.log`). Son yedek kimliği korumasından sonra kayıt/arşiv/görüntü testleri ayrıca **39/39 geçti** (`v6-final-history-tests.log`). Bu kümeler örtüşür; toplam bağımsız örneklem olarak toplanmaz. İlk tam V6 koşusu 721 geçti/3 eski kaynak beklentisi hatası verdi; bu kayıt (`v6-full-regression.log`) ve ilk dar koşu korunur. Üç beklenti m.71 eklenmesine göre güncellendi; eski deney etiketleri değiştirilmedi. Dört yayımlanmış eski deney kendi motorlarıyla tekrar doğrulandı (`v6-historical-studies.json`).

1.6.1 ZIP'i **4.769 dosyayla** manifest üzerinden doğrulanıp boşluk içeren temiz klasöre çıkarıldı; kullanıcı veritabanı yok. SHA-256: `53a1d9dda447438fdda42105dca0fec57fb095f315fd098ed089d346be686971`. Paket ve çalışma alanının 66 kod/kaynak dosyası birebir eşleşti. Son paketin kendi ortamında, dış özeti yeniden hesaplanmış bozuk kimlikli yedek 422 ile reddedildi ve hiç kayıt eklenmedi (`v6-1-malformed-backup.json`).

Motor özeti: `b5d089b8a64504db62ea567167453f115096804fd4838ecdd441fff35536c489`. Yerel model: `qwen3.5:9b-q8_0`, özet `441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77`. Önceki kayıt aracındaki iki hata ve hizmet hazır olmadan başlatılan ilk tarayıcı denemesi de saklandı; bunlar başarılı koşu olarak sayılmadı.

Son 1.6.1 paketinde altı gerçek Edge akışı geçti: ana inceleme ve m.71 model seçimi; gerçek 1.5.0 karışık yedeği; ihale; sözleşme; banka/ERP; genel Excel ve yedek. İlk beşi gerçek yerel model çağrısı içerir; Excel akışı çevrimdışı kaynaklarla ve model çağırmadan geçti. Kanıtlar `v6-1-budget-source`, `v6-1-history-v5`, `v6-1-tender-review`, `v6-1-contract-review`, `v6-1-payment-review`, `v6-1-excel` altındaki `result.json` ve ekran görüntüleridir.

Çalışan kullanıcı kopyası `http://127.0.0.1:8780` üzerinde **1.6.1**. Geçiş öncesi yedek alındı; mevcut kaydın görüntü özeti ve not revizyonu aynı kaldı, eski raporu arşiv olarak açıldı. Bütünlük durumu 24/24 belge (22 ana kaynak ve 2 ayrı sözleşme belgesi) gösteriyor; bu hukuki uygunluk onayı değildir. Kanıt: `active-1.6.1-verification.json`. Test hizmetleri kapatıldı; kullanıcı hizmeti açık bırakıldı.
