# Satış denetimi V2 · geliştirme karşılaştırması

18 Ekim 2026. Ana model **Ağırlıklı dağılım CatBoost**; üç eğitim tohumu ortalama precision **%84,61**, recall **%88,54**, F1 **%86,49**, AP **%92,75**. Birlikte %90 P/R hedefi **sağlanmadı**.

**Bu, V1’de görülmüş aynı test üzerinde geliştirme karşılaştırmasıdır; yeni bağımsız kör test değildir.** V1 sonuçları hata analizini ve V2 özellik tasarımını bilgilendirdi. Sonuçtan sonra ana aile veya eşik değişmedi. V1 kodu/ağırlıkları/ölçümleri korunur.

[V2 ekranı](http://127.0.0.1:8000/satis-denetimi?version=v2) · [V1 ekranı](http://127.0.0.1:8000/satis-denetimi?version=v1) · [Bütün sonuçlar](benchmarks/sales_audit_v2/report.json) · [Ön kayıt](SALES_AUDIT_V2_PLAN_2026-10-18.md)

## Kaynak ve veri ayrımı

**Terfi kararı:** V1 varsayılan olarak korunur. V2 recall ortalaması yükselse de precision ve AP düştü; birlikte hedef sağlanmadı ve fark aralıkları sıfırı içeriyor. Bu genel başarı artışı veya daha üstün model diye sunulmaz. Yüksek recall politikasında V2 P/R=%73,00/%93,81, V1=%67,93/%94,60; bunlar aynı doğrulama politikasıyla farklı test çalışma noktalarıdır, aynı recall düzeyinde üstünlük karşılaştırması değildir.

Yazar Luis Torgo’nun [pinli DMwR2 sales açıklaması](https://raw.githubusercontent.com/ltorgo/DMwR2/c19cb08742040b245b1c5c03069ccbe5643aff72/man/sales.Rd): satış temsilcisi, ürün, miktar, tutar ve dış denetim etiketi. Şirket ve denetim yöntemi açıklanmıyor; bağımsız doğrulanmış gerçek şirket hilesi iddiası yoktur.401.146 ham raporun385.414 bilinmeyeni negatif sayılmadı. V1 ile aynı kopya/çelişki temizliğinden13.248 kanonik denetlenmiş rapor/1.267 pozitif kaldı.

V1 ile birebir aynı temsilci ayrımı:7.929 eğitim/756 pozitif,2.877 eşik doğrulaması/258 pozitif,2.442 test/253 pozitif. Eğitim/doğrulama/test temsilcileri ayrıdır. Test hiçbir model seçimi, fit, bağlam, imputer veya eşik hesabına girmez. Ancak V1 sonuçları görüldüğünden V2 tasarımının bu testten tamamen bağımsız olduğu iddia edilemez. Üç model tohumu aynı2.442 kaydı kullanır; sayılar toplanmaz.

## Ne geliştirildi?

V1 tohum11’de34 kaçırmanın15’inde ve36 yanlış alarmın15’inde en az20 destekli ürün profili yoktu. V2, V1 özelliklerini koruyup13 ek bağlam özelliği kullanır: en az5 kayıtlı ürünlerde miktar ve birim tutar orta-sıra yüzdelikleri, birim tutar IQR ölçekli farkı/5–95 yüzdelik farkları, en yakın ve en fazla10 komşu tutara uzaklık; miktar çeyrek gruplarında en az10 destek varsa ayrı birim tutar medyanı/MAD. Destek sayıları ve profil varlığı açık girdilerdir; düşük destek belirsizliği gizlenmez. Matematiksel eşit oranların kayan nokta farkıyla ayrı sıralanmasını önlemek için yeni bağlamdaki log değerler12 ondalığa yuvarlanır. V1 model girdileri değişmez.

Bütün dağılımlar yalnız eğitim temsilcilerinin199.052 ham kaydından etiketsiz öğrenilir. Bilinmeyenlerin normal olduğu varsayılmaz. OOF katında doğrulama temsilcisinin başka etiketsiz kayıtları da referansa alınmaz. Miktara bağlı tutar farkı ticari olarak meşru fiyat kademelerini temsil edebilir; tek başına hile kanıtı değildir. Tarih olmadığından bu statik incelemedir, geçmişe dayalı canlı doğrulama değildir.

## Model seçimi ve maliyet

Plan/kod **9bf3412** commitinde gerçek veri eğitimi başlamadan sabitlendi. Beş tek öğrenici, aynı eğitimde üç temsilci ayrımlı OOF katta karşılaştırıldı. Her katta tüm ürün bağlamı ve modeller yeniden fit edildi. Birleştirilmiş OOF AP’si en yüksek aile ana yöntem seçildi; tam eşitlikte kayıtlı aday sırası. Seçim yalnız tohum11 ile bir kez yapıldı; final modeller11/22/33 tohumlarında eğitildi. Bu OOF skorları seçim istatistiğidir, nihai genelleme ölçümü değildir.

Aday | Eğitim OOF AP | Seçim
---|---:|---
V1 ürün bağlamlı CatBoost | %87,51 | Kontrol
Dağılım bağlamlı CatBoost | %87,33 | Kontrol
Ağırlıklı dağılım CatBoost | %87,60 | Ana aile
Dağılım bağlamlı LightGBM | %83,70 | Kontrol
Dağılım bağlamlı ExtraTrees | %84,38 | Kontrol

Seçimde15, finalde12 yeni öğrenici fit edildi; V1’in6 mevcut ham/ürün CatBoost ağırlığı aynen yeniden kullanıldı. Toplam yeni fit+kalibrasyon süresi yaklaşık 832.6 saniye. Dört yeni öğrenicinin ve üç yeni boosting üyesinin sabit ortalamaları ikincil kıyaslardır; testte daha iyi çıksalar da ana yöntem yapılmaz. Aynı CatBoost kapasitesiyle bağlam etkisi ve farklı aile etkisi ayrı satırlardadır.

Bütün aile seçimi, üç final paketi ve bütün eşikler sabitlenip SHA-256 freeze oluşturulduktan sonra ayrı evaluate komutu test skorlarını hesapladı. Önceki V1 testinin görülmüş olması bu V2 dondurmasıyla silinmiş sayılmaz.21 deney kodu bağımlılığı, üç ham kaynak dosyası ve V1 manifest/ağırlıkları özetlerle bağlanır.

## Aynı testte bütün yöntemler · ana F1 eşiği

Yöntem | Precision | Recall | F1 | AP | Alarm oranı
---|---:|---:|---:|---:|---:
V1 ham CatBoost | %81,34 | %83,93 | %82,52 | %88,34 | %10,72
V1 ürün bağlamlı CatBoost | %86,68 | %85,64 | %86,15 | %93,34 | %10,24
Dağılım bağlamlı CatBoost | %80,90 | %90,38 | %85,38 | %92,96 | %11,58
Ağırlıklı dağılım CatBoost | %84,61 | %88,54 | %86,49 | %92,75 | %10,85
Dağılım bağlamlı LightGBM | %79,49 | %83,14 | %81,26 | %87,86 | %10,84
Dağılım bağlamlı ExtraTrees | %75,47 | %86,69 | %80,69 | %90,28 | %11,90
Üç yeni boosting ortalaması | %81,03 | %88,54 | %84,56 | %92,18 | %11,34
Dört yeni öğrenici ortalaması | %79,93 | %87,88 | %83,65 | %92,22 | %11,41
Eğitimde seçilen tek model (ana) | %84,61 | %88,54 | %86,49 | %92,75 | %10,85

## V1 ile eşleştirilmiş farklar

Ölçüm | Ortalama fark (yüzde puan) | Koşullu %95 aralık
---|---:|---:
precision | -2,08 | -5,33 … +1,05
recall | +2,90 | -0,78 … +6,57
f1 | +0,34 | -2,36 … +3,20
average_precision | -0,59 | -1,76 … +0,59

1.000 ortak test temsilcisi bootstrap çekilişi bütün model tohumlarında aynı grup ağırlıklarını kullanır. Aralıklar sabit eğitilmiş modellere ve denetlenmiş kohorta koşulludur; model seçimi/yeniden eğitim, denetim seçimi, ürün bağımlılığı ve başka şirket belirsizliğini içermez. Pozitif fark bile görülmemiş kaynakta veya literatüre karşı üstünlük kanıtı değildir.

Tohum | Precision | Recall | TP | FP | FN | TN | Yeni TP | Kaybedilen TP | Yeni FP | Giderilen FP
---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:
11 | %87,15 | %85,77 | 217 | 32 | 36 | 2157 | 9 | 11 | 13 | 17
22 | %83,52 | %90,12 | 228 | 45 | 25 | 2144 | 17 | 3 | 23 | 8
33 | %83,15 | %89,72 | 227 | 46 | 26 | 2143 | 17 | 7 | 24 | 12

Her satır aynı2.442 rapor /253 pozitiftir; tohumlar arasında sayılar toplanmaz. Gösterim için önceden sabit ilk tohum11 kullanılır. Dört karar değişimi filtresi yeni yakalananlar kadar yeni kaçırmaların da kaynak satırlarını açar. Bütün2.442 kayıt listelenir.

## Eşikler ve yanlış alarm bedeli

Ana yöntem politikası | Precision | Recall | F1 | Alarm oranı
---|---:|---:|---:|---:
Doğrulamada en yüksek F1 (ana) | %84,61 | %88,54 | %86,49 | %10,85
Sabit0,5 | %82,49 | %89,99 | %86,07 | %11,30
Doğrulamada recall≥%90 | %73,00 | %93,81 | %82,09 | %13,32
Doğrulamada precision≥%90 | %92,25 | %75,23 | %82,86 | %8,45

Eşikler yalnız2.877 doğrulama raporunda seçildi. Doğrulamada%90 hedefi testte garanti değildir. Ana eşik maksimum F1; yüksek recall için recall≥%90 sağlayan en yüksek eşik, yüksek precision için precision≥%90 sağlayan en düşük eşik. Precision eşiği mümkün değilse bütün skorların üstünde kesim ve sıfır alarm. Ana yöntem veya eşik testte daha iyi göründüğü için değiştirilmedi. Skorlar kalibre edilmiş şirket geneli hile olasılığı değildir.

## Kayıt bazında gerçek model katkıları

İlk tohumun bütün test kayıtları için seçilmiş modelin yerel TreeSHAP katkıları ayrı bir immutable pakette hesaplandı.28 gerçek girdi, başlangıç ham değeri, pozitif/negatif katkılar ve ham model çıktısı saklanır. Başlangıç+bütün katkılar=ham çıktı ve sigmoid(ham çıktı)=dondurulmuş model skoru eşitlikleri bütün kayıtlarda doğrulanır. Katkılar modelin log-odds birimindedir; nedensel etki, mevzuat gerekçesi veya doğrulanmış hile açıklaması değildir. API açıklama paketi ile ana model paketi arasındaki özeti de denetler; değişmiş/eksik kanıtta katkı göstermez. Hazırlama ve matematiksel doğrulama özeti ayrı metadata klasöründedir.

## Yeniden üretim

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-sales.txt
.\.venv\Scripts\python.exe -X utf8 -m sales_audit.pipeline --phase fit
.\.venv\Scripts\python.exe -X utf8 -m sales_audit.pipeline --phase evaluate
.\.venv\Scripts\python.exe -X utf8 -m sales_audit_v2.pipeline --phase fit
.\.venv\Scripts\python.exe -X utf8 -m sales_audit_v2.pipeline --phase evaluate
.\.venv\Scripts\python.exe -X utf8 -m sales_audit_v2.explain
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_sales_audit_v2_protocol.py tests/test_sales_audit_v2_api.py tests/test_sales_audit_v2_metadata.py tests/test_sales_audit_v2_artifacts.py tests/test_sales_audit_v2_explanations.py -q
.\run_web.ps1 -Rebuild
```

API eğitim/indirme yapmaz; yalnız doğrulanmış yerel çıktı okur. `/api/research/sales-audit-v2`, `/api/research/sales-audit-v2/cases?change=lost_tp` ve `/api/research/sales-audit-v2/explanation/{source_row}` GET uçlarıdır. Uzman-only modunda araştırma uçları kapalıdır. Ham veri, modeller, skorlar, tekil kayıtlar ve görüntüler Git dışında; yalnız kaynak içermeyen plan/freeze/manifest/fit/seçim/rapor özetleri repodadır. Tam paket varsa tekrar komutları doğrular, yeniden fit etmez; değişmiş plan veya yarım kayıt sessizce üstüne yazılmaz.

## Sayısal tekrar üretim sınırı

Paralel ExtraTrees tahminindeki toplama sırası, bazı eşit/çok yakın skorları yaklaşık1e-16 düzeyinde değiştirebiliyor. Bu, sıralama bağlarını ayırdığı için yeniden hesaplanan AP’de yaklaşık1,6e-6 mutlak fark oluşturdu. Yayımlanan metrikler dondurulmuş NPZ skorlarından tam eşleşmeyle doğrulanır; yeniden yüklenen bütün skorlar1e-12 toleransta, bütün yöntem/eşiklerde test kararları tam eşleşir. Ana seçilmiş CatBoost’un TreeSHAP katkıları da dondurulmuş skoru yeniden üretir. Bu fark başarı artışı sayılmaz. Kayıtlı ortamda görülen Pandas4Warning, LightGBM’in görülmemiş ürün kodunu eksik kategoriye dönüştürmesiyle ilgilidir; gelecek Pandas ana sürümüne uyumluluk iddiası yoktur. Dondurulmuş V2 deney kodu sonuçtan sonra değiştirilmedi.

## Sonraki araştırma

V2 sonucu nasıl çıkarsa çıksın bu görülmüş testi ayar hedefi yaparak yeni kör başarı ilan etmeyiz. Aday veya parametre sayısı artırılacaksa seçim sürecinin tamamını dış temsilci katında ölçen nested doğrulama ve ardından yeni bağımsız kaynak gerekir. Veri denetim yöntemi belirsizliğini model karmaşıklığı veya LLM gideremez. Tarih/fatura/ödeme/mevzuat alanları bu kaynakta yoktur; bu anomaliler ölçüldü sayılmaz.
