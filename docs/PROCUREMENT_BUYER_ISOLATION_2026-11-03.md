# Kurumlar arası banka referansı ayrımı

3 Kasım 2026 · kullanıcı sürümü 1.7.1. Mevzuat kaynak paketi V6 olarak korunur; hesaplama motorunun kimliği değişir.

## Yeniden üretilen hata

Kalemlerin tam ödendiği tarih belirlenirken banka referansı tekrarları bütün kurumların ödeme satırlarında sayılıyordu. Aynı referans başka bir alıcı kurumda da bulununca ilk kurumun kalem kabul incelemesi `insufficient_evidence` durumuna düşüyordu. Böylece ilişkisiz kayıt eklemek, hem gerçek kabul miktarı adayını hem de tutarlı bir karşı örneği değiştiriyordu.

Başlangıç kanıtı `output/goal-relationship-audit/cross-buyer-baseline.json` içinde. Düzeltmeden önce iki yeni karşı örnek testi başarısız oldu; aynı kurum referansının belirsiz kalması testi geçti (`red-regression.log`). Düzeltmeden sonra kalem grubunun 33 testi geçti (`line-regression.log`). Bunlar geliştirici testleridir; bağımsız hukuk veya gerçek hastane etiketleri değildir.

## Yeni davranış

Tam ödeme için incelenen faturanın alıcı kurumuyla ilişkilendirilebilen referanslar aynı kurumda değerlendirilir. Faturası bulunmayan, dolayısıyla kurumu belirlenemeyen bir ödeme aynı referansı taşıyorsa belirsizlik korunur. Aynı kurum içindeki ortak banka referansı da hâlâ gerçek işlem ve dağıtım belgeleriyle mutabakat gerektirir. Farklı hesapların aynı referansı kullanması gibi daha ayrıntılı ayrım, hesap/gerçek hareket anahtarı bulunan ayrı Banka/ERP modülünün konusudur.

Arayüz kabul girdilerinde fatura ve ödeme toplamları kalem miktarıyla uyumlu tutuldu: birim fiyat 10 TRY, 12 adet fatura ve 120 TRY tam ödeme; önceki kabul toplamı 10 adet. Başka kurumun aynı referanslı ödemesi eklenince 12–10 miktar adayı ve yalnız ilgili belgelere bağlı olguları değişmez. Aynı kurum veya kurumu bilinmeyen ödeme ise belirsiz kalır. 10 adet/100 TRY karşı örneğinde kabul miktarı işareti oluşmaz. Beş girdi `inputs` dizinindedir.

Bu düzeltme yeni bir hukuki ihlal kararı üretmez. Kalem kabul bulgusu, mevcut doğrulanmış 5018 m.33/1 ve Mal Alımları Denetim Muayene ve Kabul İşlemlerine Dair Yönetmelik bağlantılarıyla koşullu incelenir; belge ve kapsam eksikleri ayrıca gösterilir. Yeni hüküm, yürürlük tarihi veya mevzuat doğruluğu iddiası eklenmedi. Kaynak parçalarının tarih sınırları aynıdır.

## Önceki hesapların korunması

1.7.0'ın doğrulanmış dağıtımından 142 dosyalı, 17.881.900 bayt açılmış içerikli sabit hesaplama arşivi oluşturuldu. SHA-256: `acf09f62cc5ac4b54d2404e3e4ac469e4578029c7b3fad09b3dc4e27425a3342`. Eski motor `b5d089b8a64504db62ea567167453f115096804fd4838ecdd441fff35536c489` ve V6 kaynak dizini `56464ba06d7bf2adba7aec9ba0d2e57e9bcd0ac9955cb63061886fa0b41f2c5f` çifti bu arşivle doğrulanır. V4/V5 arşivleri korunur. 1.7 toplu model zarfı da kendi donmuş politika koduyla açılır.

Yeni motor: `71a22e43cd03488c4a4cc2f7fd61c02fd577a635916ab65b7dd926c320d2e1aa`. Eski bulgunun yeni motor sonucuna sessizce dönüştürülmesine izin verilmez; eski rapor arşiv olarak işaretlenir. Güncel değerlendirme ayrı incelemedir. Yeni hesaplama için dış özetin yeniden hesaplanması, değiştirilmiş eski olgu veya grup kapsamını geçerli kılmaz.

## Paket

1.7.1 Windows ZIP'i manifest üzerinden **4.771 dosyayla** temiz klasöre doğrulandı; kullanıcı veritabanı içermez. SHA-256: `a20ec911fe26aca611b00e137345ebd049e06bbd02db4a61e51c5867b22ffb8a`. Dağıtılan 212 kod, kaynak, arşiv ve arayüz dosyası çalışma alanıyla birebir karşılaştırıldı. `release-verification.json`, `package-source-comparison.json` ve `v6-history-seal.json` kanıtları korunur.

## Doğrulama sınırı

Geniş koşuda **758 satın alma testi** geçti (`full-regression.log`, 758,35 saniye). Çalıştırılan küme `tests/test_procurement*.py` dosyalarıdır; önceki sürümdeki 751 sayısının aynı dosya kümesi olduğu varsayılmadı ve sayılar bağımsız vaka sayısı olarak toplanmadı. İlk yeni arşiv koşusunda 39 test geçti, bir testin kimlik eşleme beklentisi başarısızdı; düzeltme sonrası geniş koşu yeni arşiv testlerini de içerir.

Son pakette beş farklı ilişki girdisi gerçek Edge arayüzünde işlendi; ilgili kalemin olguları karşılaştırıldı, kaynak kartları görsel olarak incelendi, yeni sonuç kaydedilip raporlandı ve 390 pikselde yatay taşma olmadığı kontrol edildi. Önceden kaydedilmiş bir toplu model raporu arayüzden arşiv olarak açıldı (`packaged-buyer-browser-normalized/result.json`). İlk ham örnek dosyasında durum/olay alanları açıkça yazılmadığı için aktarım doğru biçimde reddedildi; sentetik senaryonun bilinen durumları açıkça yazılarak girişler normalleştirildi. İlk ret ve ham dosyalar korunur; gerçek kullanıcı dosyalarına otomatik durum tahmini eklenmedi.

Gerçek 1.7.0 paketinin test deposundan alınan 13 kayıtlı inceleme 1.7.1 paketine geri yüklendi. V4/V5/V6 görüntüleri, notlar ve durumlar aynı kaldı; dört modülün gerçek model ve grup bilgisi de korundu. Geri yükleme her kaydın özgün geçmişini koruyup tek yeni geri yükleme olayı ekledi; revizyon bu nedenle bir arttı. On üç rapor da kendi eski motoruyla açıldı (`actual-v6-restore.json`).

Gerçek `qwen3.5:9b-q8_0` modeli düzeltilen karma kurum örneğinde **bir POST denemesinde**, 1.094 girdi / 22 çıktı belirteciyle izinli Yönetmelik dayanağını seçti. Model özeti `441ec31e4d2aedceb97dd834b036db104d943fbe3dbc1e5c8ac95eeaa9141c77`. Toplam yanıt süresi **96,83 saniye** idi; bu makinedeki koşunun ölçümüdür, hız garantisi değildir. Kaynak kimlikleri ve 12/10 miktar olguları doğrulandı; sonuç kaydedilip raporlandı, kayıtlı dosyada modelin kaynak önceliği arayüzde de görüldü (`real-model-summary.json`, `real-model-saved-case.json`, `real-model-browser.json`). Seçimin mekanik kabulü bağımsız hukuki doğruluk ölçümü değildir. Önceki yerel model GPU hatasına kalıcı çözüm uygulandığı iddia edilmez.

Ana uygulama `http://127.0.0.1:8780` üzerinde **1.7.1** olarak çalışır. Geçiş öncesi kullanıcı yedeği alındı. Kullanıcının tek kayıtlı dosyasının bütün alanları, görüntü özeti ve not revizyonu değişmedi; eski raporu açıldı (`active-1.7.1-verification.json`). Test dosyaları kullanıcı deposuna eklenmedi. Test hizmeti 8791 kapatıldı; ana model hizmetinin ayarları değiştirilmedi. Paketler arasındaki mevcut dosya farkı yalnız kalem ilişki hesabı, uygulama sürümü/kurulum kimliği, eski motor yönlendirmesi ve kullanım notudur; yeni eski-motor arşivi ayrıca eklendi. Mevzuat dosyaları, model seçimi politikası, arayüz ve bağımlılık özetleri aynı kaldı (`release-diff.json`).

Bu çalışma, ilişkisiz kurum kayıtlarının incelemeyi değiştirmesine ilişkin somut hesaplama hatasını giderir. 1.7 sürümündeki 200 kayıtlık kapasite ölçümü kendi sürümüne aittir; yeni bağımsız vaka veya yeni sürümün hukuk başarısı sayılmaz. Gerçek kurum verisinde yanlış alarm/kaçırma oranı ve bağımsız hukuk değerlendirmesi [gereksinim matrisinde](PROCUREMENT_GOAL_REQUIREMENTS_2026-11-03.md) açık kalır.

Ücretsiz OpenCode inceleme görevi `9197fe819cc04a5a95c75ec46035704b`, hiç dosya okuyamadan kullanım kotası hatasıyla sonlandı; bağımsız inceleme sayılmadı ve ücretli modele geçilmedi. İlk eski yedek kontrolü, geri yüklemenin denetim geçmişine bir `restored` revizyonu eklediğini hesaba katmayan denetim beklentisiyle durdu. Geri yükleme yeniden uygulanmadı; sonradan asıl görüntünün değişmediği, eski geçmişin korunduğu ve tek yeni geri yükleme olayının eklendiği ayrı kontrolle incelendi. İlk yeni arşiv testindeki kayıt kimliği eşleme hatası da giderildi; önceki başarısız günlük korunur.
