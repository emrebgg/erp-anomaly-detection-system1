# Zayıf veri setlerinde model iyileştirme · 16 Aralık 2026

Kapsam: V5 yedi veri seti karşılaştırmasında en zayıf iki kaynak, `ieee_cis_real` ve `eu_cartels`. Çerçeve aynı kaldı: öğrenme etiketleri hedef, ayrı doğrulama bölümü model ve eşik seçimi; değerlendirme etiketleri yalnız skorlamadan sonra okunur. Dondurulmuş `model-trial-v5.json` değiştirilmedi. Değerlendirme bölümü keşif sırasında birçok kez okundu, bu yüzden aşağıdaki sayılar bağımsız kör test değildir.

## IEEE-CIS (kronolojik 60/20/20)

Değişiklikler:

- `card1`, `addr1` kodları sayısal girdi; `P_emaildomain`, `R_emaildomain` kategorik girdi olarak eklendi (önceden yalnız eğitim referansı anahtarıydı). Değerlendirme satırları eğitimden sonradır; kodlar sınırın iki yanında tekrar edebildiği için model kısmen bilinen varlık riskini öğrenir.
- Yalnız bu kaynak için iki yüksek kapasiteli aday (`XGBoostDeep`, `LightGBMDeep`) doğrulama havuzuna eklendi. Diğer kaynakların aday havuzu aynı.

| | Önce (V5) | Sonra |
|---|---|---|
| Seçilen aday | in_sample_v2/ExtraTrees | in_sample_v2/HybridGBDTEnsemble |
| TP / FP / FN | 76 / 97 / 152 | 85 / 104 / 143 |
| Precision | %43,9 | %45,0 |
| Recall | %33,3 | %37,3 |
| F1 | %37,9 | %40,8 |
| AP | %39,0 | %41,4 |

Denenen ve alınmayanlar: geçmişe dönük (yalnız önceki işlemler) varlık sayaçları değerlendirmede kötüleştirdi (F1 %38,3), çünkü sayaçlar zamanla büyüyor ve erken eğitim dağılımıyla uyuşmuyor. Veride `TransactionDT` ve V sütunlarının çoğu yok; bilinen güçlü "kullanıcı kimliği" (card1+addr1+gün−D1) özelliği kurulamıyor. %80/%80 hedefine bu alan setiyle ulaşmak gerçekçi değil; anlamlı sıçrama için kaynak parquet'ten daha fazla alanla veri kütüphanesi dosyası yeniden hazırlanmalı (katalog ve hash değişir).

## AB kartelleri

Bulgu: sabit hash bölmesi 11 bağlı alıcı/kartel bileşeni üzerinde çalışıyor ve fiilen eğitim = BG, ES+FR, HU, PT; doğrulama = SE; değerlendirme = LV (+4 FR satırı). V5 sayısı tek bir ülkeye (Letonya, pozitif oranı %16, eğitimde ~%50) aktarımın tek ölçümüdür. Eğitimde kurulan alıcı/teklif veren özellikleri değerlendirmede hiç eşleşmez (bileşenler ayrık), bu yüzden ülke dışı genellemeye katkıları sıfırdır.

Denenen özellikler (ülke içi etiketsiz bağlam istatistikleri, ülke içi yüzdelik sıralar) ülke-dışarıda çapraz doğrulamada ortalama AP artışı sağlamadı; bağlam istatistikleri ortalamayı düşürdü. Bu yüzden model değiştirilmedi; değerlendirme güvenilirliği iyileştirildi:

`research_tools/eu_cartels_component_cv.py` her büyük bileşeni sırayla dışarıda tutar, eşiği başka bir dışarıda tutulan bileşende seçer, test bileşeninin etiketini yalnız skordan sonra okur. Sonuç `docs/benchmarks/eu_cartels_component_cv_v1/result.json`:

| Test bileşeni | Pozitif oranı | Precision | Recall | F1 | AP |
|---|---|---|---|---|---|
| BG | %55 | %30,4 | %9,1 | %14,0 | %67,0 |
| ES+FR | %50 | %83,8 | %70,9 | %76,8 | %88,6 |
| SE | %33 | %59,0 | %17,2 | %26,6 | %51,7 |
| HU | %51 | %50,7 | %100 | %67,3 | %60,9 |
| LV | %16 | %35,9 | %99,8 | %52,8 | %60,3 |
| PT | %51 | %63,5 | %100 | %77,7 | %69,4 |
| **Ortalama** | | | | **%52,5** | **%66,3** |

Yorum: sıralama gücü (AP) ülkeler arasında makul, fakat eşik ülkeden ülkeye taşınmıyor (pozitif oranı %16–%55). Tezde tek LV sayısı yerine bu tablo ve ortalaması raporlanmalı; eşik ülke bazında yerel etiketle ayarlanmadan %80/%80 iddiası kurulamaz.

## Yeniden çalıştırma

```
python research_tools/eu_cartels_component_cv.py
python research_tools/benchmark_library_models_v5.py   # dondurulmuş V5 dosyasını yeniden yazar; yalnız bilinçli güncellemede
```
