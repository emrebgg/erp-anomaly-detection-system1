# Kullanıcıya teslim · 1.20.3

7 Kasım 2026. Kullanıcı, engellenen adımlarda durmak yerine ilerlenmesini istedi. Bu kayıt, başlığın yedi işlev gereksinimini ve gerçek kullanıcıya açılabilir yerel paketi kapsar. Erişilemeyen resmî yayın zinciri, gerçek kurum/bağımsız etiket ve uzman ölçümleri açıkça ertelenir. Tarih/kapsam ve kanıt kapıları korunur. Önceki `blocked` kayıtları kendi talimat bağlamında değiştirilmez. [Güncel teslim kabulü](../../DELIVERY_ACCEPTANCE_2026-11-07.md), [ilk açılış rehberi](../../../TESLIM.md).

## Paket

`Satinalma-1.20.3-20261107-delivery.zip`: **423.856.375 bayt**, SHA-256 `b0542afb53a9789ae4c8778831efeed4b977c285ed18f6c9d5ae332290c2b5cb`. Arşivdeki 7.854 üye doğrulanarak yeni klasöre çıkarıldı; kendi Başlat dosyası ve Python ortamıyla çalıştırıldı. 308 kaynak/arşiv/ekran dosyası son kodla eşleşir. Önceki sürümün 33 bağımlılık paketi aynı sürüm ve tekerlek özetindedir. Kullanıcı veritabanı dağıtılmaz. `package-seal.json`, `package-verification.json`, `source-parity.json` kanıtları saklar. Kod düzeltmesi `6a30530`.

Uygulama Python farkı yalnız sürüm/çalışma kimliğidir. Hesaplama, korpus, RAG/LLM politikaları ve tarihsel okuyucular 1.20.2 ile aynıdır. Yeni sürüm, yıllık alımın aktarım/yeniden açma arayüzünü ve kullanım notunu değiştirir. Önceki 1.20.2 ZIP'i ve üç donmuş kabul/engel klasörü byte düzeyinde yeniden doğrulandı; değişmedi (`frozen-evidence-check.json`).

## Giderilen veri kaybı

Salt okuma incelemesi, yıllık alımda yeni dosya/örnek daha doğrulanmadan eski girdi ve sonucun silindiğini; bozuk, bulunamayan veya yanlış türde kayıt bağlantısının bellekteki taslağı boşalttığını buldu. Bu bir dış engel değildi ve giderildi.

Önceki girdi, dosya adı ve sonuç; yeni kayıtlar doğrulanana ve kaydedilmemiş çalışmayı değiştirme onayı verilene kadar korunur. Hatalı aktarım ve iptal eski çalışmayı korur. Doğrulama sürerken eski sonuç görünür; düzenleme, kaydetme ve model üretimi bekletilir. Geçerli kayıtlı dosyadan yeniden inceleme açıkça yeni hesap gerektirir ve sunucudaki eski snapshot'ı değiştirmez.

- `source-budget-preservation.json` ve `packaged-budget-preservation/summary.json`: geciktirilmiş aktarımda salt okuma, bozuk dosya, dosya/örnek iptali ve onayı, bozuk/eksik/yanlış türde kayıt bağlantıları, geçerli kayıt bağlantısının iptali/onayı, değişmeyen snapshot ve 390 piksel görünümü geçti. Model üretim isteği sıfırdır.
- `source-annual-budget.json` ve `packaged-annual-budget/result.json`: Excel/JSON, yedi hesaplama karşı örneği, kaynak görünürlüğü, sayfalar arası taslak, kaydetme/rapor, açık yeniden inceleme, model seçiminin sıfırlanması, mobil ve koyu görünüm geçti. Yedi girdinin özgün yanıtları, rapor ve `annual-inputs/` sentetik dosyaları saklanır. Bunlar bağımsız hukuki doğruluk örneklemi değildir.
- `budget-tests.log`: 71 yıllık alım hesaplama, aktarım ve çalışma zamanı testi geçti. `web-build.log`: TypeScript ve üretim derlemesi geçti. Yeni geniş Python koşusu veya gerçek model üretimi yapılmadı.

## Kullanıcı akışı ve geçmiş uyumu

`first-use/result.json`: boş başlangıç, Excel şablonu, kaynak/model yardım bağlantıları, gerçek Excel aktarımı, inceleme, açık kaydetme, kalıcı notlar, rapor, yedek önizleme/birleştirme, bozuk yedek ve mobil görünüm geçti. Tarayıcıdan dış kaynak isteği yoktur. Görseller ve kullanılan yedek sentetiktir. Denemeler yalnız `output/tests/user-delivery-1203` depolarına yazdı; gerçek kullanıcı kurulumu/deposu değiştirilmedi.

`packaged-history.json`: kendi paket ortamı, 1.20.2'nin yedi gerçek açıklamalı snapshot'ını ve 1.17 dosyasını özgün sonuçla açtı; iki rapor ve yedek uyumu korundu. Yeni model çağrısı sıfırdır. Son 1.20.2 akışındaki yedi gerçek düşük bellek yanıtı, değişmeyen politikalar ve bu tekrar ile teslimin model kanıtını sağlar. Beş kaynaklı, iki yalnız olgusal yanıt vardır. Önceki adımdaki toplam 11 gerçek denemenin 8 kabul/3 hata ayrımı korunur; bu sürüm yedi yeni üretim yapmış gibi sunulmaz. [Özgün model değerlendirmesi](../procurement_user_readiness_v1/live-model-assessment.json).

Önceki geniş koşu 1.589 geçti / bir test varsayımı hatasıyla bitti. Düzeltilen dosyanın sekiz testi daha sonra geçti. Bu, son kodda tek ve tamamen yeşil geniş koşu olarak sunulmaz; yeni 71 testle örneklem sayısı gibi toplanmaz. [Özgün sonuçlar](../procurement_user_readiness_v1/README.md).

`service-cleanup.json`: kendi 8796/8797 deneme uygulamaları kapatıldı; kullanıcının 11434 Ollama hizmeti açık bırakıldı. Başka uygulamalar kapatılmadı.

## İnceleme ve başarısız denemeler

`review-initial.json`: ücretsiz DeepSeek salt okuma incelemesi tamamlandı ve yıllık alım veri kaybı bulgusu doğrulanıp giderildi. Aynı incelemenin “Yeni inceleme sessiz siler” iddiası reddedildi: okunmayan `clearLocalDraft` yardımcısı zaten onay ister. Yerel ZIP özeti dış erişim engeline bağlı değildir ve gerçekten denetlendi. Diğer tercih sıfırlama gözlemi yeni inceleme davranışı olarak değerlendirildi. Ayrıntılar `review-dispositions.json` içinde.

`review-post-fix.json`: ikinci ücretsiz DeepSeek işi zaman aşımıyla bitti; anlamlı nihai değerlendirme vermedi ve başarılı son inceleme sayılmadı. İki iş de toplandı, ücretli modele geçilmedi. Son düzeltmenin kabulü üst ajanın kaynak/paket tarayıcı ve ilgili hesaplama kontrollerine dayanır; bağımsız hukuk onayı değildir.

`failed-attempts/` iki başarısız test kurulumunu korur. Yeni testin eksik `expected_budget_sha256` alanı doğru biçimde 409 ile reddedildi; test bağlamı düzeltildi. Eski yeniden inceleme testi, bilerek korunan eski düğmeye bakarak erken doğruluyordu; artık yeni doğrulanmış kayıt adını bekler. İki son kaynak ve paket koşusu geçti. Kısıtlı yerel ağ denemeleri kabul sonucu sayılmadı. Hatalar gizlenmedi veya başarılı koşu sayısına eklenmedi.

## Ertelenen dış işler ve sonuç sınırı

`assessment.json` ve `requirements.json`, yedi işlev gereksiniminin kanıtını ve erteleme kararını kaydeder. Resmî 2–7 Kasım ana/mükerrer yayın zinciri tamamlanmadı. Korpus v7 ve hükme göre 1/3 Kasım 2026 sınırları genişletilmedi. Gerçek kurum başarımı, bağımsız getirim/gerekçe yeterliliği veya hukuki doğruluk ölçülmedi. `legal_validation=false`; anomali kesin ihlal değildir.

Bu teslim, son kullanıcı talimatı altında yerel kullanıcı hazırlığını tamamlar; ertelenen işler başarılı sayılmaz. Kullanıcıya tarih/kapsam, kaynak ve eksik kanıt durumları gösterilmeye devam eder. Yeni ve eski kanıt dosyaları ayrı tutulur. `manifest.json`, bu klasördeki diğer bütün dosyaların özgün bayt özetlerini içerir; `copied-evidence-index.json` her kopyanın kaynağını gösterir.
