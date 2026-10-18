# Satış raporu denetimi: eğitim öncesi plan

Sürüm `sales_audit_v1`. Kullanıcı hedefi: genel rakam/radar benchmark'ı yerine satış departmanına yakın bir veri setinde System1 başarısını ölçmek.

## Kaynak ve etiket

Yazar Luis Torgo'nun [DMwR2 deposundaki sales verisi](https://github.com/ltorgo/DMwR2), commit `c19cb08742040b245b1c5c03069ccbe5643aff72`. [Yazarın alan açıklaması](https://raw.githubusercontent.com/ltorgo/DMwR2/c19cb08742040b245b1c5c03069ccbe5643aff72/man/sales.Rd): satış temsilcisi ID, ürün Prod, miktar Quant, raporlanan tutar Val ve denetim sonucu Insp. `ok`, `fraud`, `unkn` yayıncı etiketleridir. Şirket/kaynak ve denetim yöntemi açıklanmamıştır; bağımsız doğrulanmış şirket geneli hile gerçeği iddia edilmez. Paket lisansı GPL≥2; kaynak dosyalar ve bireysel kayıtlar Git'e eklenmez.

Kaynak401.146 rapor:385.414 bilinmeyen,14.462 ok,1.270 fraud. Bilinmeyenler **negatif sayılmaz**. İncelenmiş aynı ID/Prod/Quant/Val raporlarından aynı etikete sahip2.480 kopya birleştirilir; iki çelişkili girdi grubu/dört etiketli satır ölçümden dışlanır. Bu kurallar test başarısı görülmeden belirlenir. Kalan13.248 kanonik rapor:11.981 ok/1.267 fraud,2.842 temsilci. Eksik miktar/tutar alanları korunur ve eksiklik özelliği eklenir.

UCI Online Retail II ve SAP SALT gerçek satışa yakındır; fakat mevcut kaynaklarda doğrulanmış anomali etiketleri yoktur. Bu yüzden onlardan gerçek precision/recall üretilmez. DataCo satış/sipariş alanı daha zengindir; mevcut görev için doğrudan denetim sonucu tanımlayan sales kaynağı tercih edilir. Mevcut SynB2B tamamen sentetiktir; aşağıdaki sonuçlara eklenmez.

## Ayrım ve modeller

- Etiketli temsilci grupları yaklaşık %60 eğitim/%20 doğrulama/%20 test; temsilcide fraud bulunmasına göre tabakalı, seed20261018/20261019. Üç model tohumu11/22/33 aynı rolleri kullanır. Temsilci ID'si tahmin girdisi değildir.
- Ürün bağlamı yalnız **eğitim temsilcilerinin ham kayıtlarından**, denetim etiketi kullanılmadan öğrenilir. Bu ham eğitim kayıtlarında bilinmeyenler bulunabilir; bunların normal olduğu varsayılmaz. Doğrulama/test temsilcilerinin hiçbir kaydı bağlama, modele, imputer'a veya skor referansına girmez.
- En az20 destekli üründe log birim değer medyanı/MAD, miktar ve tutar medyanı; ölçek alt sınırı0,10. Tarih olmadığından bu geçmiş zaman iddiası taşıyan canlı dedektör değil, statik rapor denetimidir.
- **Ana model sabit:** ürün bağlamlı CatBoost1000/depth6/lr.04/l2=3, CPU4. Aynı kapasiteli ham CatBoost, IsolationForest300 ve ürün birim değer sapması önceden sabit kıyaslardır. Hiperparametre veya testte aile seçimi yok.
- Kimlik ve etiketler model özelliği olmaz. Ürün kodu CatBoost'ta kategoriktir; miktar/tutar ve ürün bağlamı sayısal özelliklerdir. Mevcut fatura V3 ağırlıkları bu farklı şemaya taşınmaz; eski deneyler değişmez. Yeniden kullanılan System1 öğrenici yaklaşımı, satışa uygun yeni özelliklerle eğitilir.
- Ana karar eşiği yalnız doğrulamada maksimum F1; eşitlikte en yüksek eşik. Ayrıca sabit0.5 ve doğrulamada recall≥%90 eşiği raporlanır. Teste göre eşik/model değiştirilmez. IF ve sapma skorları eğitim referans sıralarıdır, hile olasılığı değildir.
- Üç paketin bütün modelleri ve eşikleri dondurulmadan test tahmini hesaplanmaz. Fit/evaluate ayrı komut; kod, veri, ağırlık, seçim, eşik ve çıktı SHA-256 ile bağlanır.

## Ölçüm ve sınır

Precision, recall, F1, AP, ROC-AUC, TP/FP/FN/TN ve inceleme oranı bütün yöntem/tohum/eşikler için saklanır. Mühendislik hedefi: ana modelin ana eşikte üç tohum ortalama precision ve recall değerleri≥%90; sağlanmazsa başarısız raporlanır. Tek tohumdaki başarısızlıklar gizlenmez. Üç tohum aynı raporları kullandığı için kayıt/TP/FP sayıları toplanmaz.

1000 ortak test temsilcisi bootstrap örneği, ana precision/recall/AP ve ham CatBoost'a eşleştirilmiş AP farkını hesaplar. Eğitilmiş modellere ve **denetlenmiş kaynak grubuna** koşulludur; yeniden eğitim, ürün/kohort bağımlılığı, denetim seçilim yanlılığı veya başka şirketlere genellemeyi kapsamaz.

Ölçüm bütün401.146 kayıt için değildir. Denetimin rastgele seçildiği bilinmediğinden bilinmeyen kayıtların gerçek P/R'si çıkarılamaz. Tarih, para birimi, fatura no, vergi, banka ve ödeme alanı yoktur; uçtan uca fatura/mevzuat/ödeme denetimi başarısı değildir. Testler skorlar açıldıktan sonra görülmüş sayılır.

Örnek inceleme için testte en iyi tohum seçilmez: önceden sabit ilk tohum11'in bütün test raporları kaynak alanları ve doğru/yanlış alarm/kaçırma sonuçlarıyla sunulur.

Ücretsiz OpenCode işi `27e050dad42b421c8bc2052dcdd03c4d`, sağlayıcı API anahtarının süresi dolduğu için çıktı üretmeden başarısız oldu; `get_subagent` ile toplandı. Ücretli modele geçilmedi. Kaynak araştırması ve doğrulama ana ajan tarafından tamamlandı.
