# Satın alma incelemesi V3 · 1 Kasım 2026

Uygulama: `/satin-alma-inceleme`. Bu sürüm model alarmını belge incelemesine bağlar, kalem düzeyinde miktar/fiyat/kabul karşılaştırır ve kontrol değerlendirmesini mevzuat eşleştirmesinden ayrı raporlar. Hukuki ihlal veya gerçek hastane doğruluğu ilan etmez.

## Model alarmından incelemeye

`/fatura-odeme` sayfasındaki V3 kanıt paketinden **Satın alma incelemesine aktar** seçilir. Sunucu, yalnız kayıt referansını kabul eder ve yayın kilitleri doğrulanan modeli/kanıt paketini yeniden okur. Modelin sınıfı, skoru, eşiği ve kararı değiştirilmez. SynB2B ve FinRCA için canlı aktarım kontrol edildi.

Yayıncı cevapları inceleme paketine veya LLM girdisine girmez. FinRCA ödeme dağıtımı banka işlemi sayılmaz. SynB2B işlem kaydından fatura numarası, para birimi, ülke, kurum kapsamı, sipariş veya kabul belgesi uydurulmaz. Özgün kayıtlar ayrı kanıt tablosunda gösterilir. Kurum/ülke varsayılanı bilinmiyor, veri kökeni sentetiktir. Daha erken denetim tarihine gelecek kayıt taşınamaz.

## Kalem karşılaştırması

| Kontrol | Gerekli dayanak | Belirsizlik davranışı |
| --- | --- | --- |
| Birim fiyat | Açık sipariş kalemi bağı, aynı ürün/birim/para birimi/KDV esası, sözleşme referansı | Kur veya birim dönüşümü ve bilinmeyen KDV tahmin edilmez |
| Toplam fatura miktarı | Tam sipariş/fatura kalemleri; aynı sipariş kaleminin faturalar arasında toplamı | Bağlantısız alacak notu/düzeltme ve eksik aktarımda çekimser kalır |
| Ödenen miktar / kabul | Tam ödeme/banka geçmişi ve tam kabul kalemleri; kesin ödenmiş faturalar | Kısmi ödeme/avans miktara çevrilmez; aynı gün zaman sırası belirsizdir |

Birden çok kısmi teslim toplanır. Ödemeden önceki iadeler net kabulü azaltır; sonraki iadeler geçmiş ödeme anını değiştirmez. Aynı kabul miktarı sonraki faturalar için yeniden kullanılamaz. Başka kısmi ödemeli faturanın kabul dağıtımı belirsizse normal kararı üretilmez. Teknik kalite, yetki ve asıl belgenin içeriği bu karşılaştırmadan kanıtlanmaz.

Aktarımın eski dört ana tablosu korunur. İsteğe bağlı `order_lines`, `invoice_lines`, `receipt_lines` tabloları ve ayrı üç `*_complete` beyanı eklendi. Ana tablo başına 200, kalem tablosu başına 400 kayıt ve toplam 256 KiB sınırı var. Kalem miktarı/fiyatı altı ondalığa kadar `Decimal` kullanır; mantıksal değer, sıfır/negatif miktar ve sonlu olmayan sayı reddedilir. Eksik referans kısmi aktarım sayılır; ad benzerliğiyle eşleştirilmez.

Sekiz çalışma örneği bulunur. **Kalem eşleştirme · iki kısmi teslim, tam ödeme** normal karşılaştırmayı; **miktar ve birim fiyat aşımı** üç ayrı işareti; **kısmi ödeme** çekimserliği gösterir. Kalem panelinde miktar/fiyat/vergi esası düzenlenebilir; değişiklik eski sonucu temizler.

## Resmî mevzuat kanıtı

16 resmî dosya ve 23 seçili metin parçası sabitlendi. Aynı gün 16 URL yeniden indirildi ve bütün dosyalarda aynı SHA-256 özeti elde edildi. Bu kontrol resmî elektronik imza veya uzman hukuk onayı değildir.

- VUK 230 yalnız **1–3. bentler**: güncel [GİB madde kaydı](https://gib.gov.tr/mevzuat/kanun/434/madde/7130) ile [TBMM 2365 sayılı Kanun](https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc064/kanunmgkc06402365.pdf) m.34 ve m.99 eşlendi. Başlangıç 01.01.1981. 1985'te değişmiş sevk irsaliyesi bendi bu doğrulamaya dahil edilmedi.
- [Mal kabul yönetmeliği](https://www.kik.gov.tr/DokumanDownload.aspx?DokumanID=1426) yalnız **m.2 kapsam, m.24 kısmi kabul, m.30 başlangıç**: resmî ZIP içindeki özgün `.doc` özeti korunur. Seçili fiziksel UTF-16 parçaları Word ile açılan metinle karşılaştırıldı; çalışma zamanında özgün dosya/üye özeti ve parça eşitliği kontrol edilir. Değişmiş m.13/25 için yürürlük zinciri ilan edilmez. Kapsam/sözleşme belgesi ayrıca gerekir; doğrudan temin otomatik kapsama alınmaz.
- [HMB 2024 konsolide 5018 nüshası](https://ms.hmb.gov.tr/uploads/sites/23/2024/07/KAMU-MALI-YONETIMI-VE-KONTROL-KANUNU-1.pdf), PDF sayfa 20 m.33/1 özgün metni eklendi. **2026 güncel değişiklik zinciri doğrulanamadı.** Mevzuat Bilgi Sistemi PDF ve ana sayfa denemeleri bağlantı sıfırlaması/zaman aşımı verdi. HMB dosyasının indirildiği tarih, hükmün güncel olduğunun kanıtı sayılmaz. Bu kaynak LLM'ye tarihsel olarak doğrulanmış dayanak diye verilmez.

V2'deki 4734 m.5/3, Doğrudan Temin Tebliği m.4/2 ve m.14/3–5, 2025/2026 standart 22/d limitleri korunur. Kaynak kontrolü 01.11.2026 sonrasına sessizce uzatılmaz. PDF metin parçaları `pypdf==6.10.0` ile dosya ve sayfa üzerinde karşılaştırılır.

## Ölçüm ve uzman incelemesi

Sabit `evaluation_cases/inputs.json` kayıtları ile `answers.json` beklentileri ayrı dosyalardır. Beklentiler analiz veya LLM girdisine verilmez. **44 geliştirici senaryosunda 106/106 kontrol beklentisi ve 12/12 kaynak/tarih/kapsam beklentisi** karşılandı. Bunlar geliştirme sırasında kullanılan kontrollü sentetik örneklerdir; bağımsız holdout, gerçek hastane P/R veya hukuki doğruluk ölçümü değildir. Sınıf karışıklık matrisi ve yalnız bu sete ait kontrol precision/recall değerleri [ayrı rapordadır](benchmarks/procurement_legal_v3_scenarios.json). Mevcut ML deney sonuçlarına eklenmez.

Rapor girdi, beklenti, kod ve mevzuat sicili özetlerini taşır; değişmiş veya eski rapor API'de 503 ile kapanır. Ekran yalnız sürümle eşleşen raporu gösterir. LLM'nin hukuki gerekçesinin anlamsal doğruluğu **ölçülmedi**.

Üç yerel LLM örneğinin ilk çalışmasında biri taslak, ikisi eksik bulgu nedeniyle kaynak özeti verdi. Üretim şemasına tam bulgu sayısı ve izinli bulgu kimlikleri eklendikten sonraki üç örnek atıf/sayı/kapsam denetimlerini geçti. Bu mekanik kontrol semantik hukuk onayı değildir. `output/procurement-legal/llm-review-sample.json` son çıktıları; `expert-review-pack.json` bütün kayıtları, bulguları, kaynakları ve boş uzman puanlama alanlarını içerir. Kimse adına uzman etiketi üretilmedi veya paket dışarı gönderilmedi.

## Tekrar çalıştırma

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements-tested.txt
python -m research_tools.check_procurement_sources --download
python -m research_tools.evaluate_procurement --expert-pack --llm-sample
```

Son komut raporu yeniden yazar. API'ye yeni rapor alınmadan önce içerik incelenip `evaluation_release.py` rapor özeti güncellenmelidir; metrik üretmek tek başına yayın onayı değildir. `freeze_procurement_scenarios` yalnız beklentilerin bilinçli gözden geçirilmesi içindir; normal değerlendirme girdileri yeniden üretmez.

Doğrulama: 216 ilgili Python testi; üretim web derlemesi; lint (üç önceden var olan bileşen uyarısı); gerçek Edge ile önceki altı kontrol akışı ve V3 kalem/model aktarımı. Yerel servis portu 8775. Ücretsiz OpenCode görevleri başlangıç hatası veya zaman aşımı verdi; kullanılabilir sonuç alınmadı ve uygulama ana oturumda tamamlandı.
