# Yakın tekrar faturaları · kayıtlı geliştirme ve yeni ağ testi

Amaç, genel yüksek skorda zayıf kalan T2 yakın tutarlı tekrarları daha yüksek recall ile yakalarken yanlış alarmı sınırlamak. Önceki deneyin kaynak ve sonuçları değiştirilmez. Bu profil ayrı araştırma sürümüdür; mevcut V3 otomatik olarak değiştirilmez.

## Eğitimden önce sabitlenen protokol

- SynB2B'nin ilk50.000 işlemi eğitim, sonraki20.000 işlemi eşik/aile doğrulaması. Doğrulamada198 pozitif, bunun65'i T2. Son30.000 kayıt önceki deneyde görülmüştür; bu kaynaktaki V2 değerlendirmesi **geliştirme karşılaştırmasıdır**.
- Bütün yeni modeller aynı50.000 kayıttan öğrenir; doğrulama daha sonra modele yeniden eklenmez. Aynı eğitimde74 özellikli kontrol CatBoost;90 özellikli CatBoost; SqrtBalanced90; hedefi yalnız T2 olan ağırlıklı uzman; aynı90 özelliği kullanan HGB eğitilir. Sabit400 ağaç/derinlik6/lr0,05, HGB100 iterasyon. Üç model tohumu11/22/33; toplam15 fit.
- Yeni16 özellik yalnız daha eski alıcı/satıcı ilişkisinin aynı tutar±%2 gözlemlerinden gelir:1/7/30/90 günlük sayılar, aynı hesap/vade geçmişi, yakın tekrarların son haftaya yoğunlaşması, eski/yeni yoğunluk oranı, aynı tutarın olağan sıklığı ve seçilen benzer faturanın kendi önceki geçmişi. Aynı zaman damgasındaki işlemler birbirini göremez; etiket/senaryo/kimlik değerleri girdi değildir. İşlem kimliği yalnız eşleştirme içindir.
- Adaylar:74 özellikli kontrol;90 özellikli genel;90 özellikli ağırlıklı; genel+T2 uzmanının yüksek skoru. HGB aynı-bilgi kontrolüdür, aile seçiminde kullanılmaz. **Yalnız tohum11 doğrulaması** ortak aileyi belirler; diğer tohumlar testte kazanan aileye dönüşemez.
- Her yöntemin ana eşiği: doğrulamada pooledprecision≥%95, iki ayrı10.000'lik zaman yarısının her birinde precision≥%90 ve en az10TP; bunlar arasında en yüksek recall, eşitTP'de en yüksek eşik. Uygun eşik yoksa maxF1 fallback ve başarısız gate açıkça saklanır. Aile sırası: gate, recall, F1, AP; hiçbir aile gate geçmezse F1, recall, AP. Aynı sonuçta önce listelenen daha basit aday. Ek olarak sabit0,5 ve doğrulamada≥%95 recall eşiği ayrı gösterilir.
- **Bütün ağırlıklar, ortak aile ve her tohumun eşikleri dondurulduktan sonra** yayıncının sabit SHA256 ile doğrulanan üreticisiyle üç yeni100.000 kayıtlık ağ oluşturulur. Tohumlar2026101831/32/33, fraud_rate0,015, span_days540, start2024-01-01. Her ağ1500 pozitif/300T2; geçmiş sıfırdan başlar. Model/eşik değişmeden bütün kayıtlar puanlanır.
- Makro sonuç üç yeni ağa eşit ağırlık verir. Her tohum aynı kayıtlardır; sayılar üçle çarpılmaz. Tedarikçi grupları ağ içinde ortak500 bootstrap çekilişiyle bütün model tohumlarında birlikte yeniden örneklenir. Recall/T2 recall farkı aralığı sabit ağırlıklar/üç ağ koşulludur, şirketler evrenini temsil etmez.
- Önceden belirlenen başarı eşiği: her yeni ağın üç model tohumu ortalama precision'ı≥%90; makro recall≥%90; eşleşmiş kontrole göre T2 recall farkı≥5 yüzde puan ve koşullu%95 alt uç>0; AP kaybı≤1 puan. Bütün koşullar gerekir. Testte daha iyi çıkan başka aday sonradan ana modele çevrilmez.
- Önceki V1'in70.000 kayıtla eğitilmiş ağırlıkları yeni kaynaklarda ayrıca sabit0,5 ile gösterilir. Bu, daha çok eğitim görmüş **tanısal referanstır**; aynı eğitim miktarlı yeni kontrolle karıştırılmaz. V1'e bu doğrulamada eşik ayarlanmaz, çünkü bu satırlar V1 eğitimindedir.

## Kapsam

[SynB2B yayıncı kaydı](https://zenodo.org/records/21668281) tamamen sentetiktir. Yeni tohumlar daha önce kullanılmamış olsa da aynı bilinen üretim mekanizmasından gelir; gerçek şirket, farklı üretici/OOD veya dış etiketli veri kanıtı değildir. Gerçek mevzuat ihlali yorumlanmaz. Eşiklerin doğrulamada sağlaması canlı kullanım garantisi değildir. LLM/System2 kullanılmaz.

```powershell
.\.venv\Scripts\python.exe -m repeat_benchmark.pipeline --phase prepare
# Kod + plan eğitimden önce Git'e kaydedilir.
.\.venv\Scripts\python.exe -m repeat_benchmark.pipeline --phase fit
# Model/family/cutoff freeze metadata, yeni ağlar üretilmeden kaydedilir.
.\.venv\Scripts\python.exe -m repeat_benchmark.pipeline --phase evaluate
```

Yerel kaynak ve modeller `data/repeat_benchmark` / `outputs/repeat_benchmark_v1`; Git yalnız toplu JSON metadata içerir. Kaynak, model, kod veya plan değişirse mevcut paketin doğrulaması reddedilir; sonraki değişiklik yeni deney sürümü gerektirir.

Eğitim öncesi kayıt5617960 sonrasında ilk koşu uzman hedefindeki pandas nullable-string→NumPy dönüşümünün tek harfe kısalmasını yakalayıp durdu. Ağırlık/checkpoint veya kalibrasyon/test tahmini kaydedilmedi; yeni ağ üretilmedi. Dönüşüm nesne dizisi üzerinden tam metin genişliğini koruyacak şekilde düzeltildi ve regresyon testi eklendi. İlk plan `registration_5617960.json` olarak korunarak, düzeltme eğitimden önce yeniden kaydedildi. Yöntem, split, seed ve seçim politikası değişmedi.

## Dondurulmuş sonuç

Düzeltilmiş eğitim öncesi kayıt **ee68f84**,15 model ve seçim/eşik kaydı **8ae7b58**. Üç yeni ağ bu son kayıttan sonra üretildi. Doğrulama tohum11 ile **weighted_catboost** seçti; testten sonra aile veya eşik değiştirilmedi.

| Üç yeni ağ / üç model tohumu ortalaması | Precision | Recall | T2 recall | AP |
|---|---:|---:|---:|---:|
| Eşleşmiş kontrol74 · precision politikası | %96,74 | %77,92 | %31,56 | %96,76 |
| Seçilen90 · precision politikası | %94,90 | %78,75 | %33,41 | %95,99 |
| Seçilen90 · sabit0,5 | %89,00 | %88,41 | raporda | %95,99 |
| Seçilen90 · doğrulamada%95 recall | %72,81 | %96,13 | %87,89 | %95,99 |

Ana politikada recall farkı **+0,83 yüzde puan**, koşullu%95 aralık **+0,19…+1,52**. T2 recall farkı **+1,85 puan**, aralık **−0,65…+4,42**; T2 üstünlüğü gösterilmedi. Precision1,84 puan, AP0,78 puan geriledi. Recall≥%90 ve T2≥5puan/aralık koşulları sağlanmadığından **başarı/adoption gate başarısız**. Yüksek-recall çalışma noktası ayrıca önceden dondurulmuştur; başarısız ana yöntemin yerine sonradan terfi ettirilmez.

Her yeni ağ100.000 kayıt/1500pozitif/300T2 içerir. Tohum11 ana eşikte:

| Ağ | TP | FP | FN | Bulunan T2 |
|---|---:|---:|---:|---:|
| 2026101831 | 1206 | 90 | 294 | 111 /300 |
| 2026101832 | 1216 | 89 | 284 | 119 /300 |
| 2026101833 | 1236 | 90 | 264 | 131 /300 |

Her model tohumu aynı kayıtları kullanır; bu sayılar üçle çarpılmaz. Model tohumu ortalamaları tabloda tek tohum sayılarından farklı olabilir. Önceki V1'in daha çok70000 eğitim kaydı gören sabit modeli bu yeni ağlarda ortalamaP%94,06 /R%85,71 verdi; bu da kendi görülmüş kaynak dönemindeki sonucu yeni ağa doğrudan taşımamak gerektiğini gösterir. Eşleşmiş kontrol karşılaştırması50.000 eğitimli yeni kontrolle yapılır.

Sonraki adım: öğrenme tarafındaki T2 sayısını ve geçerli periyodik fatura çeşitlerini artırmak; farklı üretim varsayımlarını ayrı stres testi olarak önceden kaydetmek. Bu üç test ağı artık görülmüştür; sonraki sürüm bunlarda ayarlanırsa yeni kör sonuç diye sunulmaz. Model sayısını artırmak ve eşiği düşürmek tek başına birlikte yüksek precision/recall garantisi vermez.

## İşlem açıklaması ve doğrulama

`/karsilastirmalar` üst bölümünde üç ağ, altı raporlanan yöntem ve üç karar noktası bulunur. İnceleme kuyruğu **yalnız tohum11 ve precision politikası** içindir; üstteki karar noktası seçimi kuyruğu değiştirmez. TP/FP/FN/TN ve sayfalama var. İşlemde `İncele`: ham tutar/vade/taraflar, gerçek signed TreeSHAP,90 girdi ve skorun matematiksel doğrulaması. Kaynak etiketleri açıklama girdisi değildir. Olası max adayında yalnız etkin dal açıklanır; global max-SHAP iddiası yoktur.

Yerelde13 hedefli test geçti: dört kaynağın bütün tahmin/metrikleri, dondurulmuş eğitim satırları ve yeni16 özelliğin400.000 ham kayıttan yeniden üretimi; TP/FP/FN katkı eşitliği; skor, kimlik ve paket bütünlüğü. Başlangıçta sandbox geçici dizin/ASGI döngüsü kısıtı testi engelledi; workspace içi yeni test dizini ve normal kullanıcı ortamıyla test tamamlandı. Uzun400.000 satır özelliği tekrarında60s tanı çıktısı üretildi, test81,15s'de hatasız bitti. Yerel çalışma ağacındaki ayrı test değişikliği bu çalışmaya dahil edilmedi; Git'teki nullable-string regresyon testi korunur.

TypeScript build ve lint geçti (üç eski FastRefresh uyarısı). Gerçek Edge `web/e2e/smoke-repeat.cjs`: üç ağ, altı yöntem, üç karar noktası, TP/FP/FN,90 katkı girdisi, mobil390px taşmasız görünüm, yanlış sürüm/bozuk kanıt gizleme ve GET-only kontrolü geçti. Ücretsiz OpenCode inceleme işi99f25bf761bf446ca048857a1dbaf97c süresi dolmuş sağlayıcı anahtarıyla başarısız oldu; inceleme çıktısı yok, ücretli yedek kullanılmadı.

## Ek tanısal referans · mevcut V3

Yeni adayın sonuçlarını gördükten sonra, korunmuş üretim V3'ün aynı üç ağda ölçülmesi ayrıca **8195629** commitinde, V3 skoru hesaplanmadan kaydedildi. Bu **post-hoc ek analizdir**, ilk deneyin kayıtlı ana hipotezi değildir. Tek seçim eski V3 raporundaki `aug_catboost_d6`, eşik0,3520850197321028; ağırlıklar bu ağlardan önce dondurulmuştu. Aday, eşik ve ağırlıklar değiştirilmedi, diğer V3 adaylarından kazanan seçilmedi. Yeni adayın başarısız kapısı değişmez.

V3, özgün ilk60.000+üç eğitim ağıyla360.000 kayıt ve1000 ağaç öğrenmişti. Yeni adaylar50.000/400 kullanır; doğrudan eşleşmiş kapasite/eğitim karşılaştırması değildir. Veri miktarı, kapasite ve eşik politikası birlikte farklı olduğundan farkı yalnız veri veya yeni özelliklere bağlayamayız. Sonraki kontrollü deney V3 ile aynı eğitim bütçesinde yapılmalıdır.

Üç ağın tek sabit V3 ortalaması: **precision%90,67 /recall%92,87 /F1%91,75 /AP%98,01 /T2recall%76,67**. Distinct300.000 kayıtta **4179TP /430FP /321FN /295070TN**. Bunlar üç model tekrarının toplamı değildir; aynı tek modelin ayrı ağlarıdır. Ortalamalar tek birleştirilmiş P hesabından küçük fark gösterebilir. Kaynak hâlâ tamamen sentetik, bilinen aynı üreticidir; SOTA veya gerçek şirket başarısı iddiası yoktur.

Bağımsız yan paket `outputs/repeat_production_reference_v1`, ana tekrar deneyi ve özgün V3 manifestlerinin SHA256 değerlerine bağlanır. Yeni öğrenici üretmez. `python -m repeat_benchmark.production --phase prepare` sonrası plan kaydedilir, sonra `--phase evaluate`. Üç ek test, planın iki ebeveynini/tek seçili modeli, read-only API guardlarını ve bütün300.000 skor/metrik tekrarını doğruladı (**3 geçti**,4,38s). Önceki ana paketin raporu veya kodu değiştirilmedi.
