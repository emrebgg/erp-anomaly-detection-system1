# GitHub temiz kurulum kontrolleri

4 Kasım 2026. Uygulama ve araştırma kaynakları `develop` dalına `1d1414c` ile gönderildi. Yerel derleme ve 30 seçili test geçti. GitHub'ın [ilk tam kontrolünde](https://github.com/emrebgg/erp-anomaly-detection-system1/actions/runs/41847908493) arayüz başarılı oldu; Python tarafında **2.493 geçen, 7 başarısız, 199 atlanan test ve 6 hazırlık hatası** görüldü. Bu ilk koşum başarılı ilan edilmez.

Hatalar, dağıtılmayan yerel deney çıktıları, eğitim ağırlıkları ve yayıncı veri dosyalarına doğrudan bağlı testlerden kaynaklandı. Bu dosyalar GitHub'a yüklenerek veya uygulamanın bütünlük kontrolleri gevşetilerek sorun kapatılmadı.

## Düzeltme

- Altı API testi, depoda zaten bulunan sabit `freeze.json` üst verisini kullanır. İndirme, salt okunur yollar, hata yanıtı ve yanlış doğrulama iddiasını reddetme kontrolleri temiz kurulumda çalışmaya devam eder. Bu testlerde kullanılan doğrulayıcı taklidi önceden de vardı; gerçek yayın doğrulamasının yerine sunulmaz.
- Deneyin tamamı yerel olarak bulunmuyorsa yalnız o deneyin veri/ağırlık gerektiren bütünleştirme testleri açık nedenle atlanır. Deney klasörü varsa eksik veya bozuk bileşenler hata üretir; kısmi kurulum geçerli gösterilmez.
- Faz iki kapasite testinin yalnız yayımlanmış rapora bağlı iddiaları her kurulumda çalışır. Kilitli nüfus/inceleme örneği kontrolü ayrı tutulur.
- Yanlış uzman/hukuk/gerçek hastane doğrulaması iddialarını sınayan testte yalnız rapor okuması değiştirilir. Model üst verisinin de yanlışlıkla bozulup ilgisiz nedenle 503 üretmesi önlenir.

Üretim kodu, resmî kaynaklar, kayıt doğrulayıcıları, hesaplamalar, model politikası ve çalışan 1.9.3 paketi bu düzeltmede değişmedi.

## Yerel kanıtın kapsamı

| Deneme | Sonuç | Anlamı |
|---|---|---|
| Dört düzeltilen modül, tam yerel deneylerle | 51 geçti, atlama yok | Özgün bütünleştirme iddiaları yerel ortamda çalışmayı sürdürür. |
| Aynı son dosyalar, veri/ağırlık içermeyen ayrı kaynak kopyası | 44 geçti, 7 atlandı | Dağıtılan metaveri/API kontrolleri çalışır; yedi yerel bütünleştirme testi tamamlanmış sayılmaz. |
| Ayrı kopyada kasıtlı eksik deney klasörleri | Yedi kontrol de çalıştı ve beklenen hatayı verdi; atlama yok | Kısmi kurulum sessizce atlanmaz. Bu negatif deneme başarılı uygulama testi diye sayılmaz. |
| Tek kullanımlık süreçte iddia doğrulamasını kasıtlı devre dışı bırakma | Üç iddia testi de eksik doğrulamayı yakaladı | Düzeltilen test, ilgisiz dosya hatasıyla yanlış nedenle geçmez. Kaynak dosyalar değiştirilmedi. |

Günlükler ve test sonuçları yerelde `output/goal-github-clean-check` altındadır. Bu sonuçlar dört modül içindir; tüm Python takımının yeni GitHub koşumu yerine geçmez. Ücretsiz DeepSeek çalışanı salt okunur kod incelemesi yaptı; kabuk/diff erişimi reddedildiği için dosya okumalarıyla sınırlıydı. Son korumalar ve bulguları ana süreçte testlerle denetlendi. Bu inceleme bağımsız mevzuat uzmanı değerlendirmesi değildir.

GitHub'a çalışma kaynakları, testler, belgeler ve çalışması için gereken sabit motor/kaynak arşivleri gönderilir. Yerel kurulum paketleri, geçici çıktılar, eğitim verileri, ağırlıklar ve kullanıcı veritabanları dışarıda tutulur. Dosya özetlerine bağlı 311 kaynak/arşivin Git'e alınan baytları çalışma kopyasıyla eşleştirildi.

Bu çalışma projenin gerçek kurum başarısını veya gerekçelerin bağımsız hukuki doğruluğunu kanıtlamaz. Genel Excel/JSON tercihi geçerlidir; kullanıcı gerçek veri ve uzman erişiminin henüz olmadığını bildirmiştir. Hedef tamamlandı olarak işaretlenmez. Başlığın gereksinimleri ve kalan açıklar [1.9.3 tamamlanma denetiminde](PROCUREMENT_COMPLETION_AUDIT_2026-11-04_V193.md) korunur.
