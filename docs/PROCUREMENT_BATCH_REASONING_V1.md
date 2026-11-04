# Çok bulgulu satın alma dosyasında model seçimi

3 Kasım 2026. Kullanıcı sürümü **1.7.0**. Mevzuat motoru ve seçili kaynaklar V6 olarak korunur.

## Bulunan sorun ve davranış

Önceki sürümde 13 uygun bulgulu dosya, model hiç çağrılmadan `payload_limit` ile bütünüyle şablona dönüyordu. Ölçülen başlangıç: 13 bulgu, 18.882 bayt model girdisi, sıfır model denemesi (`output/goal-batch-validation/baseline-large-review.json`).

Uygun bulgular şimdi en fazla 12 bulgu ve 16 KiB sıkıştırılmış seçici girdisiyle gruplara ayrılır. Her grubun numaraları kendi bulgu, dayanak ve soru kimliklerine bağlanır. Başarılı seçimler birleştirilir; başarısız bir grup diğerlerini silmez. Başarısız/işlenmemiş bulguların bütün olguları, koşullu kaynak gerekçeleri, eksik unsurları ve karşı açıklamaları korunur.

Bu yol ana inceleme, ihale, sözleşme ve banka/ERP ekranlarında uygulanır. Banka modülünün model rolü yalnız belge önceliğidir; kanun veya hüküm seçimine yükseltilmedi. Her bulguda model seçimi kullanılıp kullanılmadığı, sonuçta ve raporda toplam kapsam gösterilir. Model olmadan hazırlananların nedeni sonuç ekranında açılabilir. Liste, ilgili kaynak kayıt kimliklerini de gösterir.

Bir incelemede en fazla **64 POST denemesi** ve model seçimi için **180 saniye çalışma bütçesi** vardır. Kalan bütçe her gruptan önce denetlenir; model kimliği kontrolünde harcanan süre POST sınırından düşülür. Olgu/kaynak hesaplama ve sonuç doğrulama bu sürenin dışında olduğundan toplam yanıt süresi 180 saniyeyi aşabilir. Model yoksa yeni gruplara tekrar tekrar istek yapılmaz; model özeti değişirse önceki doğrulanmış seçimler korunarak devamı bırakılır. Limit, süre veya tek bulgunun metin boyutu nedeniyle işlenemeyenler açıkça belirtilir. Bunlar bütün kayıtların incelenmediği anlamına gelmez; hesaplanan kontroller ve kaynaklı gerekçe tamamlanır, model kapsamı ayrı sayılır.

## Saklama ve doğrulama

Eski tek çağrılı hesaplayıcılar ve dört alanın çekirdek doğrulayıcıları değiştirilmedi. Yeni `bounded_batches_v1` zarfı; grup sırası, kimlik kapsamı, deneme sayısı, model özeti, seçim kaynağı ve geri dönüş seçimlerini ayrıca doğrular. Bir grup için başarısızlık bildirildiğinde seçim, o bulgunun sabit kaynaklı karşılığıyla aynı olmalıdır. Yalnız dış özeti tekrar hesaplamak değişmiş olgu, kaynak, seçim veya model kapsamını geçerli kılmaz.

Yeni zarfın politika dosyası ayrıca özetlenir. Sonraki değişikliklerde bu biçimde saklanmış kayıtların politika uyumu korunmalı veya önceki doğrulayıcı sabit arşivde tutulmalıdır. Grup bilgisi içeren yeni yedek için 1.7.0 veya bu biçimi destekleyen sürüm gerekir. Eski V4/V5/V6 kayıtları özgün biçimleriyle doğrulanır; geçmişe grup/model başarısı eklenmez.

## Somut kanıt

- **751 genel test geçti**: `full-regression.log`. Önceki dar/integrasyon koşuları da tutulur; test kümeleri örtüşür, toplam bağımsız vaka sayısı yapılmaz.
- Dört modül için tam ve kısmi seçim; yanlış kimlik/olgu/kapsam, kaynak bağlamını terfi ettirme, limit/süre ve model değişimi denetlendi. Son kayıt, rapor ve yedek kontrolleri: `batch-storage-regression.log` (**100 test**, genel kümeyle örtüşür).
- Gerçek modelle 25 bulgu: üç POST denemesinde **25/25** seçim, kaydetme ve rapor. `full-browser/result.json`.
- Bilerek ikinci grupta hata verilince üç denemenin ikisi Ollama'ya iletildi: **14/25** model seçimi korundu, **11** bulgu kaynaklı gerekçeyle hazırlandı. Bu, modelin kendiliğinden yaptığı bir hata olarak sunulmaz. `partial-label-browser/result.json`; yanlış grupta model etiketi/önceliği gösterilmediği de sınandı.
- 200 siparişlik sınır: **200/200** uygun bulgu, **19 gerçek POST**, sıfır enjekte hata, kaydetme/rapor dahil **90,364 saniye**. `actual-200/result.json`; giriş 162.818 bayt. Bu, aynı onay–araştırma sırası senaryosundan farklı kimliklerle oluşturulmuş bir kapasite girdisidir; 200 bağımsız hukuki vaka değildir.
- 1.6.1 paketinin dokuz kayıtlı gerçek test dosyası, V4/V5/V6 motorlarıyla yeni uygulamada geri yüklendi ve raporlandı; özetleri aynı kaldı. `three-version-restore.json`.

Kanıt dizini `output/goal-batch-validation`. Ham istek/yanıtlar `actual-model-probe/model-calls.json` ve `partial-label-probe/model-calls.json` içinde. `model-call-summary.json` POST denemeleriyle gerçekten Ollama'ya iletilenleri ve enjekte hataları ayırır. Bütün girdiler sentetiktir; gerçek kurum veya bağımsız hukuk doğruluğu ölçümü yapılmış değildir. Mevcut [hedef gereksinimleri](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md) geçerlidir.

## Son Windows paketi ve çalışan kopya

1.7.0 ZIP'i **4.770 dosyayla** boşluk içeren temiz klasöre çıkarılıp manifest üzerinden doğrulandı; kullanıcı veritabanı içermez. SHA-256: `800d93a79aa4e96da9f5ad5a80b1129099f732a2bd4e9ea92e084657316e39a6`. Paketle çalışma alanının 209 dağıtılan kod, kaynak, eski motor arşivi ve arayüz dosyası birebir eşleşti. Çalışma alanındaki üç araştırma hizmeti dosyası yerel pakete dahil edilmediği için tüm çalışma alanının kurulum özeti farklıdır; paket kurulum özeti `9580466f2832ba6730052d7899e5eac5b0f995f607c656c89b659a24ed603c6c` olarak ayrıca doğrulandı. Kanıtlar: `release-verification.json`, `final-byte-comparison.json`.

Son paketin kendi çalışma ortamında **sekiz Edge akışı** geçti: Excel/kayıt/yedek, ana inceleme ve m.71, geçmiş V5 yedeği, ihale, sözleşme, banka/ERP, tam 25 bulgulu model seçimi ve bilerek bir grubu başarısız bırakılan 25 bulgulu kısmi seçim. İlgili `packaged-*` dizinlerindeki `result.json` ve ekran görüntüleri saklandı. İlk tam grup denemesi gerçek bir HTTP 500 yüzünden kısmi sonuç verdi ve beklenen tam kapsam kontrolünü geçemedi; `packaged-full-browser` başarısız kaydı silinmedi. Sonraki tam deneme `packaged-full-browser-retry` içinde ayrı tutulur.

`http://127.0.0.1:8780` üzerinde 1.7.0 çalışıyor. Geçiş öncesi yedek `pre-1.7.0-user-backup.json.gz` olarak alındı. Mevcut bir kaydın bütün alanları, görüntü özeti, not revizyonu ve geçmişi aynı kaldı; arşiv raporu yeniden açıldı. Kaynak bütünlüğü 24/24 gösteriyor; bu hukuki uygunluk onayı değildir. `active-1.7.0-verification.json`.

## Gerçek hizmet hatası ve kaynak sınırı

Ollama 0.31.2, RTX 5070 Ti üzerinde ilk yüklemelerin birinde `CUDA error: shared object initialization failed` ve süreç çıkışı `0xc0000409` kaydetti; uygulamadaki karşılığı HTTP 500 ve kısmi seçim oldu. Sonraki ek yük denemesinde de doğal HTTP 500 gözlendi. Bu hatalar enjekte edilmedi. `observed-ollama-error.txt` ve ilgili ham yanıtlar korunur; başarılı yeniden deneme ilk hatayı ortadan kaldırmış sayılmaz.

Ollama'nın [açık hata/düzeltme kaydı](https://github.com/ollama/ollama/pull/18978), benzer Windows/CUDA hatası için `CUDA_MODULE_LOADING=EAGER` ile yeniden başlatmayı önerir; kayıt bu inceleme sırasında açık durumdaydı. NVIDIA [yükleme belgesi](https://docs.nvidia.com/cuda/cuda-programming-guide/04-special-topics/lazy-loading.html) ayarın anlamını doğrular. Çalışan ana model hizmetini yeniden başlatma işlemi otomatik güvenlik denetimince reddedildi. Alternatif olarak ayar yalnız ayrı bir deneme sürecine verildi; deneme hizmeti sürüm ve model listesi isteklerinde 40'ar saniyede yanıt vermedi. Model çıkarımı başlayamadığı için bu ayarın sorunu çözdüğü söylenemez. Deneme süreçleri kapatıldı, ana hizmet ve kalıcı ortam ayarları korunmuştur. `ollama-eager-trial-process.json`, `ollama-eager-trial-result.json` ve günlükleri.

Ölçüm anında yaklaşık 1,9 GB fiziksel ve 0,8 GB sanal bellek boştu; ekran kartı belleğinin 15,8/16,3 GB'ı kullanılıyordu. Eşzamanlı kaynak baskısı gözlemdir; tek başına hatanın nedenini ispatlamaz. Tamamlanmış test hizmetleri kapatıldı. Bu makinede her koşulda hatasız model çalışması iddiası doğrulanmış değildir; uygulamanın kaynaklı sonuç, doğru model kapsamı ve kayıt koruması bu hatalarda da denetlendi.

Son paketle ek üç sentetik kapasite girdisi de işlendi; bu koşuda hiç hata enjekte edilmedi. İhale için 13 uygun bulgunun 3'ünde model seçimi vardı (2 POST, 79,717 saniye; ilk grupta HTTP 500). Sözleşmede 26 bulgunun 14'ünde seçim vardı (3 POST, 181,365 saniye; bir grupta okuma zaman aşımı, kalanında süre sınırı). Banka/ERP'de 52 bulgunun 24'ünde belge önceliği seçildi (3 POST, 181,440 saniye; kalan gruplarda zaman aşımı/süre sınırı). Her üçü `llm_partial` olarak döndü; tam model kapsamı veya hukuki doğruluk başarısı sayılmadı. İşlenmeyen model gruplarının kaynaklı karşılıkları korundu. Üç sonuç da kaydedildi, yeniden açıldı ve doğru model kapsamıyla raporlandı (`persistence-checks.json`). Girdi, tam yanıt, istek sayısı ve süreler `packaged-module-batches` dizininde bulunur. Son paket hizmetinde toplam 19 POST'un 19'u modele iletildi; dört denemede yanıt alınamadı. Ayrı hata-enjeksiyon hizmetinde üç denemenin ikisi iletildi, biri bilerek başarısız bırakıldı (`packaged-model-call-summary.json`). Bu sonuçlar model katkısının mevcut kaynaklara bağlı olduğunu ayrıca gösterir.
