# Etiketli satış raporu denetimi · V1

18 Ekim 2026. **Ana sonuç: precision %86,68 / recall %85,64 / F1 %86,15 / AP %93,34. Birlikte %90 hedefi sağlanmadı.** Bu değerler aynı ayrılmış testte üç eğitim tohumu ortalamasıdır. Testte en iyi model, eşik veya tohum sonradan seçilmedi.

[Ekranı aç](http://127.0.0.1:8000/satis-denetimi) · [Bütün sayısal sonuçlar](benchmarks/sales_audit_v1/report.json) · [Eğitim öncesi plan](SALES_AUDIT_PLAN_2026-10-18.md)

## Kullanıcının istediği alanla ilişki

Satış temsilcilerinin ürün, miktar ve raporlanan işlem tutarından yayıncı denetim sonucunu tahmin ediyoruz. Veri şeması mevcut SynB2B fatura modelinden farklıdır; eski ağırlıklar uyumsuz alanlara uygulanmadı. System 1 yaklaşımı satışa uygun ürün bağlamı özellikleriyle yeniden eğitildi. Mevcut fatura modeli ve önceki benchmark sonuçları değiştirilmedi. LLM veya modelin kendi alarmı doğruluk etiketi olarak kullanılmadı.

## Kaynak, etiket ve temizlik

Yazar Luis Torgo: [DMwR2 sales alan açıklaması](https://raw.githubusercontent.com/ltorgo/DMwR2/c19cb08742040b245b1c5c03069ccbe5643aff72/man/sales.Rd), [sabit kaynak deposu](https://github.com/ltorgo/DMwR2/tree/c19cb08742040b245b1c5c03069ccbe5643aff72). Kaynak commit SHA ve üç dosyanın byte sayısı/SHA-256 özeti planda saklanır. Paket GPL (>=2); ham dosyalar, modeller ve bireysel kayıtlar Git’e eklenmez.

`ID` satış temsilcisi, `Prod` ürün, `Quant` miktar, `Val` raporlanan tutar, `Insp` denetim sonucudur. `ok`, `fraud`, `unkn` dış yayıncı etiketleridir. **Şirket ve denetimin nasıl yapıldığı açıklanmıyor; kaynak “Undisclosed”.** Bağımsız doğrulanmış gerçek şirket hilesi iddiası yoktur.

401.146 ham rapor: 385.414 `unkn`, 14.462 `ok`, 1.270 `fraud`. Bilinmeyenler negatif sayılmadı. İncelenmiş aynı ID/Prod/Quant/Val girdi tekrarlarından aynı etikete sahip 2.480 satır birleştirildi; iki çelişkili girdi grubundaki dört satır dışlandı. Eksik miktar/tutar korunur. Kalan **13.248 kanonik denetlenmiş rapor: 11.981 ok / 1.267 fraud / 2.842 temsilci**. Temizlik kuralları model çalışmadan önce kaydedildi.

Etiketli olduğu için seçilen bu kohortun rastgele denetlendiği bilinmiyor. Bütün 401.146 kayıt veya başka şirketler için bu precision/recall değerleri geçerli sayılmaz. İncelemesiz kayıtlar yalnız eğitim temsilcilerine ait ürün referansında kullanılabilir; normal oldukları varsayılmaz.

## Ayrım ve dondurma

Bölüm | Kanonik kayıt | Pozitif | Temsilci
---|---:|---:|---:
Eğitim | 7929 | 756 | 1704
Eşik doğrulaması | 2877 | 258 | 569
Test | 2442 | 253 | 569

Aynı temsilci hiçbir iki bölümde bulunmaz. Bölme tohumu 20261018; ikinci grup ayrımı 20261019. Önce temsilci bazında yaklaşık %60/%20/%20 ayrılır; temsilcide pozitif bulunmasına göre tabakalanır. Etiketler bu standart tabakalama ve ölçüm dışında test özelliklerine girmez. Model tohumları 11/22/33 aynı kaynak kayıtlarını kullanır; bu üç bağımsız test veya 7.326 farklı rapor değildir.

Ürün bağlamı yalnız eğitim temsilcilerinin **199.052 ham kaydından**, denetim etiketi kullanılmadan öğrenildi. Doğrulama/test temsilcilerinin başka kayıtları da bağlama girmedi. En az 20 destekli ürünlerde log birim tutar medyanı/MAD, miktar ve tutar medyanı kullanılır; MAD ölçek alt sınırı 0,10. Testin %91,73’ünde yeterli ürün profili vardır; yetersiz profiller testten çıkarılmadı. Ürünler temsilciler arasında ortak olabilir; bu görülmemiş ürün testi değildir. Tarih yoktur, dolayısıyla geçmişe dayalı canlı/zamansal doğrulama iddiası yoktur.

**Ön kayıt commit `089a549`: kod, veri özeti, grup ayrımı, ana yöntem, eşikler ve hedef eğitimden önce sabitlendi.** Altı CatBoost ve üç Isolation Forest olmak üzere dokuz öğrenici, üç model paketinde eğitildi; birim sapması ürün referans istatistiğidir. CatBoost sabit 1000 ağaç / depth6 / lr0,04 / l2=3 / CPU4. Ham CatBoost aynı kapasiteyi kullanır. Hiperparametre veya aile taraması yok. IF300 ağaç, en fazla 100.000 eğitim referansı. Toplam eğitim + kalibrasyon süresi yaklaşık 243.7 saniye.

Üç paketin bütün modelleri ve karar eşikleri dondurulduktan sonra ayrı `evaluate` komutuyla ilk test tahminleri hesaplandı. Plan, kodun 16 bağımlılığı, üç kaynak dosyası, modeller, eşikler, kaynak satırları ve çıktılar SHA-256 ile bağlanır. `freeze.json` içindeki `test_scores_computed=false` tarihî dondurma anını ifade eder; tamamlanmış raporda test skorları vardır.

## Ana sonuç · doğrulamada en yüksek F1 eşiği

Yöntem | Precision | Recall | F1 | AP | Alarm oranı
---|---:|---:|---:|---:|---:
Aynı CatBoost, ürün bağlamı eklenmeden | %81,34 | %83,93 | %82,52 | %88,34 | %10,72
Ürün bağlamlı CatBoost (ana yöntem) | %86,68 | %85,64 | %86,15 | %93,34 | %10,24
Isolation Forest | %48,03 | %33,86 | %39,69 | %44,01 | %7,32
Birim tutar sapması | %71,97 | %37,55 | %49,35 | %50,16 | %5,41

Ürün bağlamıyla ortalama AP farkı **+5,00 puan**. Fakat temsilci bazında eşleştirilmiş bootstrap koşullu %95 aralığı **−0,13…+12,18 puan**; sıfırı içerir. Bu nedenle kesin istatistiksel üstünlük veya literatür/SOTA üstünlüğü iddia edilmez. Baseline bu çalışmada aynı veride yeniden çalıştırıldı; başka makalenin farklı ayrımındaki sayı doğrudan karşılaştırılmadı. AP sıralama ölçümüdür; accuracy veya recall değildir.

Ana precision koşullu %95 aralığı **%81,41…%91,76**, recall **%80,84…%90,89**, AP **%89,98…%95,99**. 1.000 ortak test temsilcisi yeniden örneklenir, aynı grup ağırlıkları bütün model tohumlarına uygulanır. Bu aralıklar sabit modeller ve denetlenmiş kohorta koşulludur; yeniden eğitim, denetim seçilimi, ürün/kohort bağımlılığı veya farklı şirket belirsizliğini kapsamaz.

Tohum | Eşik | Precision | Recall | TP | FP | FN | TN
---|---:|---:|---:|---:|---:|---:|---:
11 | 0.384232 | %85,88 | %86,56 | 219 | 36 | 34 | 2153
22 | 0.417236 | %87,70 | %84,58 | 214 | 30 | 39 | 2159
33 | 0.359657 | %86,45 | %85,77 | 217 | 34 | 36 | 2155

Her satır aynı 2.442 test raporu / 253 pozitif içindir. TP/FP/FN/TN sütunları tohumlar arasında toplanmaz. İnceleme ekranı önceden seçilen ilk tohum11’i gösterir: **219 doğru tespit / 36 yanlış alarm / 34 kaçırma / 2.153 doğru normal**. En iyi test koşusu seçilmedi. Bütün 2.442 kaydın TP/FP/FN/TN filtresi ve sayfalaması vardır; kimlik `source_row` dosya satırıdır, fatura numarası değildir. Skorlar kalibre edilmiş olasılık diye sunulmaz.

## Yüksek recall bedeli ve diğer eşikler

Ana yöntem eşik politikası | Precision | Recall | F1 | Alarm oranı
---|---:|---:|---:|---:
Doğrulamada en yüksek F1 (ana) | %86,68 | %85,64 | %86,15 | %10,24
Sabit0,5 | %89,40 | %83,27 | %86,22 | %9,65
Doğrulamada recall≥%90 | %67,93 | %94,60 | %79,08 | %14,43

Yüksek recall noktası testte **%94,60 recall / %67,93 precision** verdi. İlk tohumda 241TP/111FP/12FN/2.078TN: ana eşiğe göre 22 ek doğru tespit, 75 ek yanlış alarm. Ana sonucun yerine geçirilmedi. Eşikler yalnız 2.877 doğrulama raporundaki etiketlerden belirlenmiştir. Doğrulamada %90 recall testte garanti değildir. IF ve sapma eşikleri de doğrulama etiketleri kullanır; bunların skor eğitiminde etiket olmaması, tüm karar zincirinin etiketsiz olduğu anlamına gelmez.

## Nasıl tekrar çalıştırılır?

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-sales.txt
.\.venv\Scripts\python.exe -X utf8 -m sales_audit.pipeline --phase fit
.\.venv\Scripts\python.exe -X utf8 -m sales_audit.pipeline --phase evaluate
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_sales_audit_protocol.py tests/test_sales_audit_api.py tests/test_sales_audit_metadata.py tests/test_sales_audit_artifacts.py -q
.\run_web.ps1 -Rebuild
```

İlk hazırlama yazarın pinli üç dosyasını indirir ve size/hash doğrular; R kodu yürütmez, opsiyonel rdata1.1.0 veriyi çözer. API yalnız hazırlanmış yerel paketi okur, indirme/eğitim yapmaz. Kaynak/model/rapor değişirse 503 verir; arayüz eski sonucu saklayıp başarılı göstermez. Eksik opsiyonel çözümleyici temel API/metadata testlerini engellemez. Paket veya plan farklıysa mevcut deney üstüne yazılmaz. Tam hazırlanmış pakette komutu tekrarlamak yeniden eğitmez, yalnız doğrular. Temiz tekrar için yeni checkout/ayrı çıktı tasarımı gerekir.

`data/sales_audit/` ve `outputs/sales_audit_v1/` Git dışında; `docs/benchmarks/sales_audit_v1/` kaynak içermeyen plan, freeze, manifest, üç fit özeti ve raporu saklar. Temiz CI bunların özetlerini doğrular; ham veri/ağırlık bulunmuyorsa yerel tam artifact testi açık skip olur. API yolu `/api/research/sales-audit`, kayıt yolu `/api/research/sales-audit/cases?outcome=fn&page=1&limit=20`. Yalnız GET; uzman-only modunda araştırma API’si kapalıdır.

## Hocaya anlatılacak kısa metin

> Satış temsilcilerinin miktar ve tutar raporlarını kapsayan, yayıncı denetim etiketli bir kaynak bulduk. Etiketi bilinmeyenleri normal saymadık. Aynı temsilcinin eğitim ve testte görünmesini engelledik. 2.442 denetlenmiş test kaydında ürün bağlamlı modelimiz üç eğitim koşusu ortalamasında %86,68 precision ve %85,64 recall verdi. Yüksek recall eşiğinde %94,60’a ulaştık ama precision %67,93’e düştü. Yanlış alarm ve kaçırmaları kaynak alanlarıyla gösterebiliyoruz. Şirket ve denetim yöntemi açıklanmadığı için bunu bütün gerçek şirketlere genelleyen bir sonuç olarak sunmuyoruz.

## Sonraki adım

İlk test artık görüldü. Bu testte ayar yapıp yeni kör test başarısı ilan edilmez. İyileştirme gerekiyorsa bu V1 karşılaştırması korunarak yalnız geliştirme gruplarında iç içe temsilci ayrımıyla adaylar/eşikler karşılaştırılmalı; bütün seçim sürecini dışta değerlendiren yeni ve açık bir protokol kullanılmalı. Yeni kaynak veya ek bağımsız etiket olmadan burada görülen test üzerinde yapılacak artış geliştirme sonucu sayılır.

Fatura, ödeme, sevkiyat, onay zinciri, tarih ve mevzuat alanları bu kaynakta yoktur; bunların anomalileri yakalandı denemez. Anomali tipi etiketi de yok; modelin kaçırdığı34 kayda kendimiz sonradan senaryo/gerçek-hile gerekçesi uydurmayız.
