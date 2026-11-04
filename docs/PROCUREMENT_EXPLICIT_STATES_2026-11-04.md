# Eksik kayıt durumlarının varsayılmasını engelleme · 1.9.2

4 Kasım 2026. Hedefin önceki turunda 1.9.1'e geçildi; bu turda satın alma girişleri ayrıca incelendi. Gerçek kurum verisi ve bağımsız uzman erişimi henüz yok. Buradaki sonuçlar teknik aktarım ve kayıt tutarlılığı kontrolleridir; bağımsız anomali başarısı veya hukuki doğruluk değildir.

Somut kusur: sözleşme JSON dosyasında iş artışının `status` alanı yoksa şema bunu `proposed` (taslak/öneri) ile tamamlıyordu. 1 milyon TL sözleşmede 120 bin + 100 bin TL artışın durumları kaldırıldığında aktarım başarılı oluyor, her iki satır taslak sayılıyor ve artış sınırı kontrolü “işaret yok” dönüyordu. Geliştirici üretimi bu karşı örnek `baseline-contract.json` içinde; bu beklenmeyen kabulü reddetmesi gereken ilk test başarısız oldu.

Ödeme modülünün yerel JSON ve standart satın alma JSON girişlerinde de aynı tür boşluk bulundu: eksik fatura/ödeme/banka durumu şema varsayımlarına dönüşebiliyordu. Standart Excel/JSON önizlemesindeki mevcut açık durum zorunluluğu bu farklı girişlerden aşılabiliyordu.

Yeni denetim, kullanıcı girişindeki alanın gerçekten bulunup bulunmadığını şema varsayımlarından ayrı kontrol eder. Ham JSON anahtarları veya doğrulanmış nesnenin `model_fields_set` bilgisi kullanılır. Hesaplama şemalarının tarihsel varsayımları ve saklanmış sonuçlar değiştirilmez.

| Kullanıcı girişi | Açıkça verilmesi gereken alan |
| --- | --- |
| Ana satın alma incelemesi | Fatura, ödeme, sipariş durumu; fatura kaleminin türü; kabul kaleminin teslim/iade olayı |
| Banka/ERP mutabakatı | Fatura, ödeme ve banka hareketi durumu; standart dosyadan dönüşümde standart dosyanın durum/olay alanları |
| Sözleşme uygulaması | Her iş artışı satırının onaylı/taslak/iptal durumu |
| Yıllık bütçe incelemesi | Her harcama ve Kurul görüşü satırının durumu |

Eksik durum, ilgili tablo ve satır bilgisiyle 422 yanıtı üretir. Analiz, model çağrısı, geçici inceleme oturumu ve kalıcı inceleme kaydı oluşturulmaz. Açıkça verilen taslak veya iptal kayıtları onaylı sayılmaz; bekleyen veya ters kayıtlar tamamlanmış sayılmaz. Yıllık bütçe alanında açık `unknown` değeri mevcut çekimserlik politikasını korur. Alanın tamamen eksik olmasıyla aynı şey değildir.

Eski kayıtlarda ham alanın eksik olup olmadığı saklanmadığından, geçmişte otomatik doldurulmuş bir durumla açıkça girilmiş aynı değer ayırt edilemez. Bu bilgi sonradan uydurulmadı. Eski dosya, arşiv raporu ve insan değerlendirme kayıt görünümünde asıl kaynağa dönülmesi gerektiği açıklanır. Kaydedilmiş durumlar ve eski hesaplar aynen korunur. Önceki son paketten doğrulanan 1.9.1 motor arşivi: `51e0d1e02579cbd34f5da1cb96e7659fe2c4058917d485abce39bcddcbe3d88f`.

Mevzuat metinleri, desteklenen tarih aralıkları, hesaplama çekirdekleri, şemalar ve model taşıma/süre politikaları bu düzeltmede değiştirilmedi. Ödeme örneğindeki geliştirici tarafından bilinen fatura/ödeme durumları artık örnekte açıkça yazılıdır. Kaynak dosyası veya uzman değerlendirmesi yerine geçmez.

Ücretsiz DeepSeek çalışanı üç dosyalık sınırlı incelemeyi tamamladı. `status=unknown` değerinin sözleşme şemasında zaten reddedildiğini doğru belirtti; bu değer için sessiz kabul sorunu bulunmadı. Asıl hata, alan tamamen eksikken taslak varsayılmasıdır; yukarıdaki API karşı örneğiyle ayrıca doğrulandı. Dış model incelemesi hukuk uzmanı onayı sayılmadı; ücretli modele geçilmedi.

Kanıtlar [çalışma klasöründe](../output/goal-explicit-state-audit/) tutulur; teslim ve son kabul sonucu `acceptance.json` içinde kaydedilir. Bu turda yeni gerçek model isteği yapılmadı. Önceki gerçek model başarısı ve süre aşımı kaydı kendi sürümünde korunur; değişmeyen model kodu yeni bağımsız hukuk başarısı diye sunulmaz.

Doğrulama: 465 farklı ilgili testin 447’si geniş koşuda geçti. Önceki iki sentetik test hazırlığı eksik durumlara dayanıyordu; geçerli girdiyi arayüzdeki açık örnek akışından hazırlamaları sağlandı. Bu hazırlıkları kullanan 18 test tekrar geçti. `test-coverage.json`, tekrar edilen test kimliklerinin ilk koşudaki başarısız/hatalı 18 kimlikle birebir aynı olduğunu doğrular. İlk 275 ve sonraki örtüşen koşular toplanarak örneklem büyüklüğü artırılmadı. 42 yeni karşı test bu 465’in içindedir. Önceki 1.9.1’in 881 testi kendi sürümünün kanıtıdır; 1.9.2’de yeniden çalıştırılmış gibi sunulmaz.

Son pakette sözleşme iş artışı durumu, banka hareketi durumu ve standart JSON kalem türü eksik üç dosya reddedildi; mevcut taslaklar korundu. Açık durumlu sözleşme/ödeme incelemesi, kayıt, arşiv raporu, insan değerlendirme görünümü ve mobil taşma kontrolü geçti. 106 güncel değerlendirme paketi ve 61 önceki uzman paketi kontrolü geçti. Altı eski motorun 19 özgün kaydı, bunların içindeki üç gerçek model bütçe sonucu dahil, yeni pakette kendi kurallarıyla doğrulandı.

ZIP 4.794 dosya / 143.693.864 bayt; SHA-256 `1ec5cf5c7ad820aa62488b3fbf494135f9261a2ae5bc21f535da70b27d7f8a39`. 79 önceki üretim Python dosyası karşılaştırıldı; giriş denetimi için bir ortak dosya eklendi. Hesaplama çekirdekleri, şemalar, model çalışma kuralları ile 77 kaynak/korpus dosyasının baytları değişmedi. Yeni motor `f8aee266e6c9eebdacaf4ea0a9397f228a1e25818dc75039c4bb7b970c4d1d50`, paket kimliği `d2460fa8951bed5a678dd56d1406484178676bc2ed9db15ca4f662a4c52c08bc`.

Doğrulanmış 1.9.2, `http://127.0.0.1:8780` üzerinde çalışıyor. Kaynaklar 30/30 hazır; kullanıcının bir kaydının bütün alanları, notları, geçmişi ve snapshot özeti geçişte aynı kaldı. Geçiş öncesi yedek alındı; test verisi kullanıcı deposuna eklenmedi ve iki geçici test sunucusu kapatıldı. [Windows paketi](../output/releases/2026-11-04/final/satinalma-inceleme-windows-x64-1.9.2.zip).

Hedef aktiftir. Gerçek kurum verisinde bağımsız anomali başarısı, mevzuat eşlemesinin uzman değerlendirmesi ve modelin her kaynak yükündeki süre güvenilirliği henüz kanıtlanmadı. Bu turdaki somut aktarım düzeltmesi bunların yerine geçmez.
