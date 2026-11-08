# Cerno · Toplantı provası ve ek kabul · 8 Kasım 2026

Bu kayıt, `03901fa` sonrasındaki düzeltmeleri ve ek testleri kapsar. Önceki kabul ve büyük veri koşusu [önceki raporda](CERNO_USER_READINESS_2026-11-08.md), uygulamadaki düğmelerle 20 dakikalık akış [toplantı rehberindedir](CERNO_TOPLANTI_20_DAKIKA.md). Arayüz 2.0.0; motor/yerel sunucu 1.20.3. Hesaplama ve mevzuat politikaları değiştirilmedi.

## Düzeltilen sorunlar

- Eksik alanlı insan değerlendirmesi dosyası ekranı düşürebiliyordu. Dosya ve tarayıcı önbelleği artık aynı yapısal doğrulamadan geçer; hatalı içerik mevcut çalışma yerine yüklenmez. Bütünlük denetimi kaynak/sonuç değişikliklerini bildirir; yazarın kimliğini doğruladığı iddia edilmez.
- Farklı yıllık alım girdileri aynı ana analiz özetine sahip olabiliyordu. Görüş karşılaştırması artık kayıt kimliği, tam kayıt sürümü, analiz/motor özeti, dosya bütünlüğü ve değerlendirme türünü birlikte gerektirir. Gizli ilk görüş ile sonuçların gösterildiği görüş karşılaştırılmaz. Eksik yanıt anlaşmazlık sayılmaz; dayanak kayıtları ile kaynak seçimleri birlikte izlenir. Model taslağı puanı ayrı sütun ve dışa aktarım alanıdır.
- Değerlendiriciye yalnız ana modülün kısıtlı metni gösteriliyordu. Modül bulguları, hesaplanan olgular, kaynak alıntıları, gerçek model seçimleri ve kabul edilmiş açıklamalar artık değerlendirme bölümünde açılabilir.
- Kaynak alıntısındaki nesne biçimli konum doğrudan ekrana yazdırılıyordu. HTML parçası, Word parçası, paragraf ve PDF sayfası konumları okunabilir metne dönüştürüldü.
- PDF kütüphanesi listeleri yerinde değiştirdiği için tam rapor üretiminden sonra ekrandaki API önbelleği PDF yerleşim nesneleri içerebiliyordu. PDF artık raporun bağımsız kopyasıyla üretilir. İki PDF'den sonra indirilen değerlendirme dosyasının analizinin hem ilk API yanıtıyla hem kayıtlı sonuçla birebir aynı olduğu gerçek tarayıcıda doğrulandı.

## Yeni doğrulamalar

Kanıt kökü: `output/playwright/cerno-meeting-03901fa-20261108/`. Gösterim dosyaları: `output/meeting/Cerno-Toplanti-20261108/`.

| Kontrol | Sonuç | Kanıt |
|---|---|---|
| Satın alma, mevzuat, kalemler, dosya girişi, kapsam, ihale/sözleşme/ödeme/bütçe, toplu seçim, model durumu, süreç ve değerlendirme alan testleri | **704 geçti**, 451,45 sn | `domain.log`, `domain.xml` |
| Veri/bütünlük ve sızıntı denetimleri | **16 geçti**, 7,78 sn | `data-quality.log`, `data-quality.xml` |
| Arayüz yardımcıları, çalışma durumu, paket sınırı ve görüş karşılaştırması | **64 geçti** | `unit-comparison-final.log` |
| Kod kontrolü ve üretim derlemesi | Geçti | `lint-comparison-final.log`, `build-export-isolation.log` |
| Excel içe aktarma, kaydetme/not/yeniden açma, güvenli metin, bozuk yedek reddi, eski analizi reddetme, taslak kurtarma | Geçti | `readiness-release.log` |
| 12 sayfa × 4 genişlik, mobil ve klavye menüsü | Geçti | `readiness-release/` |
| Bozuk değerlendirme dosyası, gerçek modül metni, düzenle/indir/yenile, gizli dosya, aynı/farklı kayıt ve kapsam, değişmiş içerik | **7 tarayıcı akışı geçti** | `evaluation-final.log`, `evaluation-final/result.json` |
| Gerçek Ollama seçimi, kaynaklı taslak ve RAG | Son denemede üçü de kabul edildi; hesaplanan üç bulgu değişmedi | `rehearsal-final.log`; toplantı `kanitlar/model-selection.json`, `model-draft.json`, `rag-result.json` |
| Kaydedilmiş gerçek model sonucundan rapor/paket/insan değerlendirmesi ve iki karşılaştırma örneği | Geçti; ekran hatası/dış ağ isteği yok | `rehearsal-export-fixed.log`, toplantı `kanitlar/rehearsal.json` |
| Bağımsız Python 3.14.10 taşınabilir kurulumuna üç sentetik kaydı arayüzden geri yükleme | Geçti; **3 yeni kayıt** | `portable.log`, `portable/result.json` |
| Taşınabilir kurulumda kayıtlı süreç geçmişiyle yeniden inceleme | Geçti; **30 öğrenme / 20 kalibrasyon / 2 güncel süreç**, bir sapma işareti | `portable/result.json` |
| Çıktı dosyaları | Rehber 4 sayfa, tam PDF 8 sayfa, özet PDF 1 sayfa; Word/Excel ZIP ve XML geçerli; gizli dosyada analiz yok | `exports-verified.json` |

Uzun prova ilk seferinde PDF'nin ekran verisini değiştirmesini ortaya çıkardı. Gerçek model çağrıları bu hatadan önce başarıyla tamamlandı. Düzeltmeden sonra aynı kayıtlı gerçek sonuçtan devam edilerek indirme ve sonraki ekranlar tekrar sınandı; ardından ayrı taşınabilir kurulumda PDF sonrası paket analizi için birebir eşitlik kontrolü yapıldı. Bunlar tek ve kesintisiz bir başarılı koşu olarak raporlanmaz. Önceki başarısız prova çıktıları başarı sayısına eklenmez.

## Model ve süreç sonuçlarının yorumu

Gerçek model: yerel Ollama, `gemma4:12b-it-q4_K_M`. Model kaynak/soru önceliğini ve açıklama taslağını destekler; miktar ve tutarı kontrol motoru hesaplar. A3 kabul-miktar bulgusunda iki dayanak seçildi; A1/A2 için kapsamı doğrulanmış dayanak eşlemesi bulunmaması korunur.

Bazı önceki canlı RAG denemeleri `provider_error` ile reddedildi ve kabul edilmemiş metin gösterilmedi; son deneme `llm_draft` ile kabul edildi. Model gecikmesi ve üretim reddi hâlâ mümkündür. Rehber kayıtlı gerçek model çıktısı ve kural tabanlı inceleme ile gösterime devam etmeyi açıklar. Başarıyla oluşmuş bir metin, hukuki doğruluk onayı değildir.

Süreç örneğinde güncel normal sürecin skoru **0,5350**, yavaş/tekrarlı sürecin skoru **0,5733**, ayrı kalibrasyonla belirlenen eşik **0,5702**. Bu nedenle yalnız ikinci süreç işaretlendi. Güncel iki süreç öğrenmeye katılmadı. Skor hile olasılığı değildir; sentetik örnekten gerçek kurum doğruluğu çıkarılmaz.

Önceki kapasite testindeki **120 bağımsız sentetik dosya / 104.640 satır** bu çalışmada yeniden çalıştırılmadı; motor değişmedi. Aynı önceki koşudaki 500 kayıt, saklama/geri yükleme hacmi içindir ve 500 bağımsız anomali örneği değildir. Bu sayılar precision/recall değildir. Gerçek uzman görüşleri henüz toplanmadı; tarayıcıda girilen prova puanları gerçek uzman verisi olarak sunulmaz.

## Teslim ve veri ayrımı

- Başlatma: kökte veya pakette `Toplanti_Baslat.cmd`; adres `http://127.0.0.1:8786/`.
- Toplantı deposu: `%USERPROFILE%\SatinalmaIncelemeToplanti`. Günlük kullanım deposu `%USERPROFILE%\SatinalmaInceleme` üzerinde test yazması yapılmadı.
- Üç sentetik örnek: 01 miktar/fiyat farkı ve gerçek model metni; 02 eşleşen belgeler; 03 süreç ve ayrı kalibrasyon. `Toplanti_Ornekleri.json.gz` yalnız bu üç örneği içerir; gerçek kullanıcı kaydı ve uzman puanı içermez.
- Yeni paket: `output/local-build/releases/Cerno-2.0.0-20261108-meeting.zip`. İçindeki `toplanti/` rehber, örnekler, raporlar ve üç kayıtlık yedeği içerir. Yeni bilgisayarda yedek arayüzden eklenir; mevcut kayıtların üzerine yazılmaz. Ollama/model ayrıca hazır olmalıdır.
- Başka kuruluma geri yükleme ve süreç yeniden çalıştırma ayrı 8787 test adresinde doğrulandı. Test veritabanları dağıtım paketine alınmaz.

Ücretsiz DeepSeek ikinci incelemesinin kapsam/tamlık/dayanak önerileri ana sohbet tarafından kaynak ve testlerle doğrulandı ve uygulandı. Daha önce zaman aşımına uğrayan ücretsiz iş tamamlanmış inceleme sayılmadı. Antigravity yöntem incelemesindeki iddialar da yerel kodla karşılaştırıldı; doğrulanmamış öneriler teslim iddiasına dönüştürülmedi.
