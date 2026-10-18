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
