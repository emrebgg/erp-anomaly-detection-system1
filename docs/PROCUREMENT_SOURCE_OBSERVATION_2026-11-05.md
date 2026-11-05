# Resmî kaynak gözlemi — 5 Kasım 2026

Kullanıcı hedefi için seçili hükümleri güncel resmî metinlerle yeniden karşılaştırmak gerekir. Bu çalışmada dokuz güncel belge yeniden alındı ve uygulamanın sabit kaynağıyla bayt düzeyinde aynı bulundu. Bu sonuç hukuki süreklilik, mevzuatın bütünü veya kurum işleminin uygunluğu onayı değildir.

## Sonuç ve uygulamaya etkisi

| Kaynak | Resmî dosya | Sonuç |
|---|---|---|
| 4734 | KİK işlenmiş metni | Aynı baytlar |
| Doğrudan temin | KİK Tebliğ metni | Aynı baytlar |
| 2026 standart limitleri | KİK Tebliğ dosyası | Aynı baytlar |
| VUK m.230 | GİB resmî veri yanıtı | Aynı baytlar |
| Kamu İhale Genel Tebliği | KİK güncel ZIP dosyası | Aynı baytlar |
| Mal alımı muayene ve kabul | KİK güncel ZIP dosyası | Aynı baytlar |
| 5018 | UYAP resmî belge servisi, yayıncı sürümü 9 | Çözülen HTML aynı; yanıt ve belge özetleri ayrı |
| 4735 | KİK işlenmiş metni | Aynı baytlar |
| 62/ı başvuruları | KİK Tebliğ dosyası | Aynı baytlar |

Belgenin iki tarihte aynı olması, arada değişiklik bulunmadığını tek başına kanıtlamaz. İlgili yayın/değişiklik kayıtları ayrıca kontrol edilmelidir. 1–5 Kasım Resmî Gazete günlük kopyalarında doğrudan bağlantı sıfırlanması görüldü; tarayıcı denemesi de başarısız oldu. Web aracı 3 Kasım içeriğini gösterebildi; diğer tarihler için arama parçaları tam yayın geçmişi kabul edilmedi. Eksik aralık nedeniyle yeni bir hukuki tarih kapsamı etkinleştirilmedi.

KİK'in dört kategori uç noktası GET isteğinde XML, önceki kayıtta JSON döndürdü. Farklı taşıma biçiminin farklı özeti bir mevzuat değişikliği diye sunulmadı. Aynı uç noktaların JSON POST denemeleri 406 döndü. Kategori kayıtları yeni tarih kapsamının delili olarak terfi ettirilmedi.

Çalışan ürün 1.10.0 olarak kaldı. Motor, kaynak kayıtları, tarih sınırları ve kullanıcı verileri değiştirilmedi. Güncel belge gözlemi ile hukuki tarih geçerliliği ayrı sonuçlardır.

## Tekrarlanabilir araç

`research_tools.observe_procurement_sources` sabit kaynak bütünlüğünü kontrol eder, yalnız tanımlı resmî HTTPS adreslerinden okur ve gözlemi yeni klasöre kaydeder. Windows'ta TLS el sıkışması başarısız olursa sertifika doğrulamasını koruyan Schannel/curl kullanır. Başarısız istek, değişen bayt ve değişen yayıncı sürümü ayrı kaydedilir. Geçerli taşıma ile alınmış bozuk yayıncı yanıtı da denetim için korunur. Mevcut kanıt klasörünün üzerine yazılmaz.

```powershell
.venv/Scripts/python.exe -m research_tools.observe_procurement_sources output/yeni-kaynak-gozlemi
.venv/Scripts/python.exe -m research_tools.observe_procurement_sources docs/research/2026-11-05/procurement-source-observation --verify
```

İkinci komut çevrimdışı tutarlılık denetimidir; yeni kaynak veya LLM çağrısı yapmaz. İstek zamanını ya da yayıncının hukuki yetkisini imzayla doğrulamaz. Sonuçlarda hukuki doğrulama ve tarih kapsamını açma yetkisi daima `false` kalır. Yeni sabit kaynak paketi hazırlanmadan önce yayın geçmişi ve somut hüküm kapsamı ayrıca incelenmelidir.

17 odak test geçti. Aynı belge, hata sayfası, değişen yayıncı sürümü, bozuk/tekrarlanan JSON alanı, doğrulanmamış taşıma, yabancı adres, kanıt üzerine yazma ve değiştirilmiş değerlendirme kayıtları denetlendi. Çevrimiçi gözlemde dokuz belgenin dokuzu aynıydı; saklanan dokuz yanıtın çevrimdışı yeniden hesabı da geçti. Bu sayılar hukuk doğruluğu oranı değildir.

[Gözlem raporu](research/2026-11-05/procurement-source-observation/report.json), [kanıt kilidi](research/2026-11-05/procurement-source-observation/publication-lock.json), [başarısız ve alternatif taşıma denemeleri](research/2026-11-05/procurement-source-observation/transport-attempts.json). Kaynak adresleri rapordaki her gözlemde bulunur. Başlangıç noktaları: [KİK mevzuat dizini](https://www.kik.gov.tr/Mevzuat.aspx?AnaSayfa=true&keyword=4734), [UYAP 5018 kaydı](https://mevzuat.adalet.gov.tr/mevzuat/102938), [GİB m.230 verisi](https://gib.gov.tr/api/gibportal/mevzuat/madde/findById?maddeId=7130&status=2).
