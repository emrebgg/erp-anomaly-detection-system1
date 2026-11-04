# Geçmiş özelliklerinin katkısı, eğitim kararlılığı ve eksik veri stresi

21 Ekim 2026. `joint_finance_v3` tamamlandı: dört özellik görünümü × iki öğrenici × üç eğitim tohumu = **24 fit**. Yeni aday kabul hedefini geçmedi; üretimdeki model korunur. Bu bir özellik ve değerlendirme geliştirmesidir; yeni algoritma veya SOTA iddiası değildir.

## Sabit deney

- Aynı 366.750 eğitim kaydı: 360.000 SynB2B işlemi + 6.750 FinRCA vakası. Önbellekteki özellikler, eski kayıttaki kaynak/etiket hash'lerine karşı doğrulandı; yalnız kimlik eşleşmesine güvenilmedi.
- Her modelde aynı kaynak ve alt grup ağırlıkları, aynı satırlar. Ortak float32 matrisler. CatBoost 300 ağaç / derinlik 6; HGB 150 iterasyon / 31 yaprak; CPU / dört iş parçacığı. Eşit süre/kapasite iddia edilmez.
- 11/22/33 eğitim tohumları. Birincil karşılaştırma, bütün girdili CatBoost ve aynı girdili HGB'nin önceden ilan edilmiş karşılaştırması. Testte yöntem veya tohum seçimi yok.
- **204.500 yeni kalibrasyon kaydı:** iki yeni 100.000'lik SynB2B ağı ve iki yeni 2.250'lik FinRCA grubu. Önceki kalibrasyon tekrar kullanılmadı. Her fit için bütün kalibrasyon gruplarına aynı eşik; her grupta P≥%90 koşuluyla recall, koşul sağlanmazsa önceden sabitlenen macro F1 yedeği.
- Bütün 24 model ve eşik dondurulduktan sonra **306.750 yeni test kaydı** üretildi: üç SynB2B ağı (300.000 işlem) ve üç FinRCA grubu (6.750 vaka). Normal ve eksik bağlam profillerinin bütün tahminleri kilitlenmeden test etiketleri değerlendirmede açılmadı.

| Görünüm | Girdi |
|---|---:|
| Önceki geçmiş/ilişki görünümü | 159 |
| Önceki görünüm + 22 fatura çifti göstergesi + gözlenme bilgisi | 182 |
| Önceki görünüm + 50 işlem/banka göstergesi + gözlenme bilgisi | 210 |
| Bütün girdiler | 232 |

Bu koşunun bütçesi önceki V2'deki 1.000 CatBoost ağacı / 300 HGB iterasyonundan küçüktür. Önceki V2'nin farklı test yüzdeleriyle doğrudan sıralama yapılmaz. Burada özellik karşılaştırmaları, aynı yeni test ve bu koşunun aynı eğitim bütçesi içindedir.

## SynB2B sonuçları

Üç eğitim tohumu × üç dünya = dokuz ölçümün aritmetik ortalaması. Farklı test kaydı sayısı **300.000**; üçle çarpılmaz.

| Görünüm / öğrenici | Precision | Recall | AP |
|---|---:|---:|---:|
| Önceki 159 / CatBoost | %91,10 | %67,25 | %84,93 |
| Önceki 159 / HGB | %90,33 | %83,38 | %94,41 |
| Fatura çifti 182 / CatBoost | %89,82 | %81,37 | %93,60 |
| Fatura çifti 182 / HGB | %90,06 | %89,54 | %96,64 |
| İşlem/banka 210 / CatBoost | %90,51 | %84,16 | %94,99 |
| İşlem/banka 210 / HGB | %89,80 | %91,63 | %97,44 |
| Bütün 232 / CatBoost — önceden seçilen aday | %90,03 | %87,01 | %95,59 |
| Bütün 232 / HGB | %89,97 | %92,03 | %97,53 |

Ek geçmiş bilgisi CatBoost'ta recall **+19,76**, AP **+10,66 yüzde puan** sağladı. Buna rağmen aynı girdili HGB'nin AP ve recall'u daha yüksek. FinRCA ile birlikte altı dünyaya ve tohumlara eşit ağırlık veren birincil AP farkı CatBoost−HGB **−0,99 yüzde puan**; bütün girdili CatBoost−159 girdili CatBoost farkı **+5,33 puan**. İki kaynağın farklı görev ve taban oranları nedeniyle bu eşit ağırlıklı fark tek bir şirket başarısı yüzdesi değildir.

Önceden belirlenen hedef, bütün girdili CatBoost'un her tohum/dünyada P/R≥%90 vermesi ve aynı girdili HGB'ye ortalama AP farkının pozitif olmasıydı. **Hedef sağlanmadı.** HGB'nin kaynağa göre iyi görünen profili testten sonra yeni ana aday yapılmadı.

## FinRCA sonuçları ve inceleme yükü

6.750 farklı test vakasında, dokuz ölçüm ortalaması:

| Bütün girdili yöntem | Precision | Recall | AP | 10.000 etiketli normal vakada yanlış alarm |
|---|---:|---:|---:|---:|
| CatBoost | %92,63 | %99,37 | %99,78 | 1.580,74 |
| HGB | %95,93 | %98,93 | %99,81 | 840,00 |

FinRCA vakalarının %66,7'si pozitif; SynB2B'de oran %1,5. Yüksek FinRCA precision'u gerçek işletmedeki nadir hata oranında aynı precision beklenebileceğini göstermez. Görev hâlâ başlangıç kaydı verilen, geriye dönük vaka tespitidir. Yeni ayrı [tam kayıt taraması](FINRCA_DISCOVERY_V1.md) bu seçilim sınırını ayrıca inceler.

SynB2B'de bütün girdili CatBoost/HGB için 10.000 normalde yanlış alarm sırasıyla **14,68 / 15,63**. En riskli %1 incelendiğinde bilinen pozitif yakalama **%66,29 / %66,64**; %5 bütçede **%99,93 / %100**. Bunlar yalnız bu sentetik testteki sabit skor sıralamasıdır; eşikler testte değiştirilmedi. FinRCA'nın yüksek pozitif oranında %5 bütçenin teorik olarak yakalayabileceği pozitif oranı da sınırlıdır; bu bütçe değeri %90 recall hedefiyle karıştırılmaz.

## Eksik geçmiş ve eğitim kararlılığı

Eksik bağlam denemesi: eğitilmiş bütün girdili modellere, yeni eklenen 72 alan NaN ve `context_observed=0` olacak biçimde aynı test kayıtları verildi. Yeniden eğitim veya eşik ayarı yapılmadı.

- SynB2B bütün girdili CatBoost recall'u **%87,01 → %26,19**. Model ek geçmişe güçlü biçimde bağımlı; bu koşulda sağlamlık gösterilmedi.
- FinRCA'da bu 72 alan zaten bilinmiyor olduğundan recall **%99,37** kaldı. Güncel satıcı kartından tarihsel banka verisi uydurulmadı.

Bu, çıkarımda bir bilgi grubunun kaldırılmasıdır. Gerçek kayıp belge simülasyonu, yeni şirket veya farklı üretici aktarımı değildir. Kaynakların eksiklik örüntüleri kaynağı ayırt edebilir; bu sınırlama çözülmüş sayılmaz.

Aynı üç SynB2B dünyasının ortalama AP'si üzerinden eğitim tohumları arasındaki standart sapma: bütün girdili CatBoost **0,255**, HGB **0,031 yüzde puan**. Bu üç tohumla sınırlı kararlılık göstergesidir; yeni şirket belirsizliği veya istatistiksel üstünlük kanıtı değildir. Arayüz ayrıca dünya/tohum ölçümlerinin min–max recall aralığını gösterir; bu aralık yalnız eğitim tohumu belirsizliği diye adlandırılmaz.

## Kullanım ve kanıt

```powershell
.venv/Scripts/python.exe -X utf8 -m joint_finance_v3.pipeline prepare
.venv/Scripts/python.exe -X utf8 -m joint_finance_v3.pipeline calibration-data
.venv/Scripts/python.exe -X utf8 -m joint_finance_v3.pipeline train
.venv/Scripts/python.exe -X utf8 -m joint_finance_v3.pipeline generate
.venv/Scripts/python.exe -X utf8 -m joint_finance_v3.pipeline predict
.venv/Scripts/python.exe -X utf8 -m joint_finance_v3.pipeline evaluate
.venv/Scripts/python.exe -X utf8 -m joint_finance_v3.pipeline verify
```

Mevcut plan ve dondurulmuş sonuçların üzerine yazılmaz; tamamlanmış koşunun doğrulanması için `verify` kullanılır. Tamamlanmış fitler ve dünya tahminleri kendi hash kayıtlarıyla tekrar doğrulanarak kesilen tahmin aşaması sürdürülebilir. Geçici yazım klasörleri tamamlanmış test grubu sayılmaz. Kaynak/etiket/model/kod değişirse doğrulama başarısız olur.

[Plan](benchmarks/joint_finance_v3/plan.json), [bütün model, tür, bütçe ve stres sonuçları](benchmarks/joint_finance_v3/report.json), [yayın kontrolü](benchmarks/joint_finance_v3/publication.json). API: `/api/research/joint-finance-v3` ve `/report`; arayüz `/karsilastirmalar`.

İki üretici de sentetiktir ve ikisi eğitimde bulunur. Yeni tohumlar yeni şirket veya yeni kaynak değildir. Sonuçlar gerçek şirket hilesi, ödeme öncesi uyarı, mevzuat ihlali veya nedensel kök neden başarısına dönüştürülmez. Yeni geliştirmede bu testler artık görülmüş sayılır.
