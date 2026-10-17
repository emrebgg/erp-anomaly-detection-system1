# Gerçek NHS satın alma duyuruları · yapılabilirlik pilotu

Amaç, hastane/sağlık alanındaki gerçek satın alma kayıtlarına erişip kaynak kanıtı olan bir inceleme kuyruğu kurmaktır. Bu pilotta anomali etiketi yoktur: **precision, recall ve doğrulanmış hile sayısı bilinmiyor**.

[Contracts Finder resmî API](https://www.contractsfinder.service.gov.uk/apidocumentation), [GOV.UK OCDS yayını](https://www.gov.uk/government/publications/open-contracting). Sabit sorgu Ocak2025'te yayımlanan `award` duyurularını alır; ihale/sözleşme tarihi farklı bir ay olabilir. Paketlerin lisans alanı OGL3.0 bildirir. 17Ekim2026'da 38 sayfa / 3.800 duyuru indirildi, API next bağlantısı kalmayana kadar ilerlendi. Ham JSON, sayfa URL'leri, SHA-256 özetleri ve yakalama zamanı yerel snapshot'ta korunur. Tarihî API kayıtları sonraki düzeltmelerle değişebilir; başka gün indirme byte düzeyinde aynı olmak zorunda değildir.

## Seçim ve kaynak sınırı

Alıcı adında NHS, hospital veya health board olan duyurular seçildi. Bu seçim NHS merkezi birimlerini de içerir, yalnız hastaneler değildir. 335 seçili duyurudan; OCID/award-ID başına en yeni pencere içi kayıt, aktif durum, sonlu pozitif tutar ve para birimi şartlarıyla **334 benzersiz award** çıkarıldı. Sonraki iptal/geçersiz değer eski aktif kaydı korumaz.

Bu kayıtlar satın alma sonuç duyurularıdır; ERP olay günlükleri, purchase order, gerçek ödenmiş fatura, kalem miktarı veya birim fiyat değildir. Çerçeve anlaşma/lot/çok yıllık kapsam değerleri bulunabilir. Toplamları gerçekleşen harcama veya kayıp saymak doğru olmaz.

## Etiketsiz betimsel yöntem

Aynı para birimi + iki haneli CPV bölümü + alım yöntemi içinde en az20 kayıt varsa `log(1+award_amount)` medyanı ve MAD'i hesaplanır. MAD sıfırsa puan yoktur. Pozitif sapma `(log_amount-median)/(1.4826*MAD)` kullanılır. Skorlanan kayıtların en yüksek %5'i içinde ayrıca skor≥3,5 olanlar inceleme adayı olur. Parametreler kaynak indirmesinden önce yazıldı; hedef etiket/model seçimi yoktur.

334 award'ın **123'ü** yeterli benzer grup/alan taşır; **3 aday** çıkar. Kalan211 kaydı normal kabul etmiyoruz; bu yöntemle puanlanamadılar. Benzer CPV bölümü bile sözleşme kapsamlarını eşitlemez. Yüksek toplam tutar normal sözleşme ölçeğinden kaynaklanabilir. Bu sonuç fazla ödeme veya birim fiyat tespiti değildir.

Her aday resmî OCDS record bağlantısı, kaynak release/award kimliği, kurum, toplam tutar, benzer kayıt sayısı ve grup medyanı taşır. Aday şirket/kurumları hileli diye etiketlemiyoruz. Kaynak JSON/kanıt metinleri Git'te yayımlanmaz; yalnız [toplu kapsam raporu](benchmarks/hospital_procurement_v1/report.json) tutulur.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m general_benchmark.hospital
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_hospital_procurement.py tests/test_research_artifacts.py -q
```

Mevcut snapshot hash'leri değişmişse işlem reddedilir. API `/api/research/hospital-procurement` eğitim/indirme yapmaz; ham sayfa hash'lerini doğrulayıp bütün kayıt/adayları yeniden kurar ve yerel dosyalarla karşılaştırır. Hata halinde503 verir. Ekran `/karsilastirmalar` içindedir.

Sonraki aşamada ürün kodu, miktar/birim, gerçek alım fiyatı ve zaman bilgisi olan veri bulunursa fiyat/tekrar/teslim uyumu ayrı protokolle incelenebilir. NHS SCMD gösterge maliyetleri gerçek sözleşme fiyatının yerine konmaz. Uzman veya bağımsız etiket olmadan gerçek anomali precision/recall'u hesaplanamaz.
