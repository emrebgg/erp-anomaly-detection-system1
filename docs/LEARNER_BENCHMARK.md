# Fatura kayıtlarında öğrenici karşılaştırması

Deney: `learner_benchmark_v1`. Amaç aynı işlem geçmişinde mevcut güçlü
CatBoost kontrolüne karşı LightGBM ve XGBoost'un katkısını ölçmektir.
Önceki 90 özellik deneyi başarısız kaldı; bu deney aynı 74 özelliği kullanır.

## Önceden kayıtlı protokol

1. **Eğitim:** V3'ün aynı 360.000 işlemi. CatBoost'un 11/22/33 tohumlu,
   1.000 ağaç / derinlik6 / öğrenme oranı0,04 ağırlıkları önceki eşleşmiş
   deneyden dosya bazında aynen alınır. LGBM ve XGB de 1.000 tur, en çok
   derinlik6 ve oran0,04 kullanır. Yaprak araması, düzenlileştirme ve kategori
   işlemleri farklı olduğundan tam kapasite/FLOP eşliği iddia edilmez.
2. **Aile seçimi:** mevcut iki geliştirme ağındaki 200.000 işlemde, üç model
   tohumunun ve iki ağın ortalama AP'si en yüksek tek aile seçilir.
   Eşikler bu seçime girmez. Eşitlikte ilan sırası CatBoost/LGBM/XGB.
   Bütün dokuz model ve tek aile seçimi dondurulur.
3. **Bağımsız eşik ayarı:** dondurmadan sonra 2026101851/52 tohumlarıyla iki
   yeni 100.000'lik ağ üretilir. Her model, **iki ağın her birinde precision
   ≥%92 ve ≥10 TP** koşuluyla toplam recall'ı yükselten kendi eşiğini alır.
   Eşitlikler F1, precision, yüksek eşik sırasındadır. Uygun eşik yoksa toplam
   maxF1 yedek eşiği kullanılır ve precision kapısı başarısız sayılır.
   İkincil profil yalnız toplam doğrulama recall'ı ≥%95 sağlayan en yüksek
   eşiği kullanır; bu profil her ağda %95 veya yüksek precision garantisi değildir.
   Bu ağlarda aile yeniden seçilmez; bütün eşikler tekrar dondurulur.
4. **Yeni test:** ancak son dondurmadan sonra 2026101853/54/55 tohumlarıyla
   toplam 300.000 işlem üretilir. Her ağda 1.500 pozitif / 300 T2 vardır.
   Ana aday, önceden seçilmiş tek aile ve %92 precision politikasıdır.
   Bütün ailelerin sonuçları saklanır; testte iyi görünen başka aile seçilmez.

Yeni ana adayın bütün koşulları sağlaması gerekir: CatBoost'tan farklı aile,
her test ağında üç tohum ortalama precision ≥%90, genel recall ≥%90,
aynı şekilde eşik ayarlanmış CatBoost'a göre recall artışı ≥1 puan ve
koşullu eşli %95 aralık alt ucu >0, T2 ortalama recall düşmemesi, AP kaybı
≤0,1 puan ve bütün ana aday doğrulama precision kapılarının geçilmesi.
Başarı kapısı kendiliğinden üretime geçiş değildir; mevcut V3 korunur.

## Veri ve açıklama sınırları

Bütün yeni ağlar **aynı yayıncının sentetik üreticisinden** gelir. Bu deney
gerçek şirketin satış departmanı başarısı, bağımsız üretim mekanizmasına
genelleme veya SOTA kanıtı değildir. İşlem geçmişi özellikleri her ağda
sıfırdan, yalnız önceki olaylardan hesaplanır. Hile etiketi/topoloji yalnız
hedef ve ölçümdür; ham kimlikler model girdisi değildir.

LGBM/XGB kategori sözlüğü yalnız eğitimde oluşturulur; yeni kategori eksik
olarak temsil edilir. [LGBM API](https://lightgbm.readthedocs.io/en/latest/pythonapi/lightgbm.LGBMClassifier.html)
ve [XGBoost kategori belgesi](https://xgboost.readthedocs.io/en/stable/tutorials/categorical.html)
doğrultusunda pandas kategorileri kullanılır. XGB ağırlıkları kategori
bilgisini koruyan UBJSON biçimindedir. Kütüphane sürümleri planda sabittir.

Üç model tohumu aynı test işlemlerini görür; sayılar toplanmaz. Makro
ortalamalar üç ağ ve üç tohumu eşit ağırlıklandırır. Eşli bootstrap satıcı
gruplarını her sabit ağ içinde aynı çekilişle örnekler; gerçek şirketler
evreninin belirsizliği değildir. %92 doğrulama tamponu önceki ağlar arası
oynaklık nedeniyle ilan edilmiştir; gerçek dağılımda precision garantisi yoktur.
Model skoru kalibre edilmiş hile olasılığı değildir. LLM/System2 kullanılmaz.

## Tekrar çalıştırma

```powershell
.venv/Scripts/python.exe -X utf8 -m learner_benchmark.pipeline --phase prepare
# plan ve hesaplama kodunu commit et
.venv/Scripts/python.exe -X utf8 -m learner_benchmark.pipeline --phase fit
# selection.json ve fit.json özetlerini commit et
.venv/Scripts/python.exe -X utf8 -m learner_benchmark.pipeline --phase calibrate
# freeze.json ve calibration.json dosyalarını commit et
.venv/Scripts/python.exe -X utf8 -m learner_benchmark.pipeline --phase evaluate
```

Plan/toplulaştırılmış kanıtlar `docs/benchmarks/learner_benchmark_v1/`,
tam kaynak/ağırlık/skorlar yalnız yerel `outputs/learner_benchmark_v1/`
altındadır. Yeni eşiklerin, aile seçiminin veya test sonuçlarının değiştirilmesi
mevcut dondurulmuş paketin doğrulamasını bozar; yeni araştırma yeni sürüm gerektirir.

## Dondurulmuş sonuçlar · 18 Ekim 2026

Önkayıt **1fd331d**, dokuz model/aile dondurma **8b9c92e**, bağımsız eşik
dondurma **32680c6** commitlerinde kaydedildi. Yeni test ağları son dondurmadan
sonra üretildi. Altı yeni CPU öğrenicisinin tamamında gerçek ağaç/tur sayısı
1.000 olarak doğrulandı; üç CatBoost referans dosyası önceki ağırlıklarla
bayt düzeyinde aynıdır.

Geliştirme AP ortalamaları: CatBoost **%98,1269**, LGBM **%98,0255**,
XGB **%98,0153**. Önceden belirlenen kuralla **CatBoost** seçildi.
Yeni doğrulama ve test sonuçları bu aile seçimini değiştirmedi.

| Yeni test / ana precision profili | Precision | Recall | F1 | AP | T2 recall |
|---|---:|---:|---:|---:|---:|
| Seçilen CatBoost / kontrol | %93,4749 | %91,4222 | %92,4354 | %98,2127 | %69,1111 |
| LightGBM | %93,1812 | %91,1630 | %92,1599 | %98,0648 | %67,8889 |
| XGBoost | %93,1140 | %91,0222 | %92,0555 | %98,0185 | %67,7778 |

| Aynı yeni test / doğrulamada toplam recall≥%95 profili | Precision | Recall | T2 recall |
|---|---:|---:|---:|
| Seçilen CatBoost / kontrol | %88,2855 | %95,0815 | %83,9630 |
| LightGBM | %87,6632 | %95,1704 | %83,4815 |
| XGBoost | %87,4039 | %95,0889 | %83,6667 |

Değerler üç test ağını ve üç model tohumunu eşit ağırlıklandırır. XGB'nin
tam örneklemli deterministik ayarlarında tohumlar aynı tahminleri verir;
aynı işlemlerin üç bağımsız yeniden gözlemi değildir. AP profil değişiminden
etkilenmez; yalnız alarm eşiği değişir. LGBM'nin yüksek recall profilindeki
küçük recall farkı testten aile seçmek için kullanılmadı.

| Yeni ağ | CatBoost ana P / R | CatBoost yüksek recall P / R |
|---|---:|---:|
| 2026101853 | %92,97 / %91,69 | %87,78 / %95,11 |
| 2026101854 | %93,52 / %91,07 | %88,15 / %95,22 |
| 2026101855 | %93,93 / %91,51 | %88,93 / %94,91 |

Ana profilin üç ağında da ortalama P/R≥%90 sağlandı. Ancak yeni aile
seçilmediği ve kontrole göre kazanç bulunmadığı için **öğrenici üstünlüğü
hipotezi başarısızdır**. Seçilen aile kontrolün kendisi olduğundan fark ve
eşli fark aralığı sıfırdır; bu, genel performans belirsizliğinin sıfır olduğu
anlamına gelmez. Yakın tekrarlar ana profilde hâlâ belirgin açık oluşturur.

Yalnız model tohumu11 ve 300.000 farklı işlemde ana profil **4.092 TP /
274 FP / 408 FN**; yüksek recall profili **4.272 TP / 545 FP / 228 FN** verdi.
Aynı modellerde eşik değişikliği **180 ek pozitif / 271 ek yanlış alarm**
getirdi. Bu sayılar üç model tohumu toplanarak üretilmedi. Önceki deneylerin
farklı test ağlarındaki P/R değerleriyle doğrudan artış/azalış sonucu çıkarılmaz.

## Canlı inceleme ve karar

`/karsilastirmalar` sayfasının ilk kartı bu deneyi gösterir. İki profil seçimi
hem tabloyu hem işlem kuyruğunu hem açıklamanın eşiklerini birlikte değiştirir.
Kuyruk model tohumu11 içindir. Alarmlar, yanlış alarmlar, kaçırılanlar,
yeni/kaybedilen tespitler, ek/azalan yanlış alarmlar ve yakın tekrarlar ayrı
görülür. Seçilen aile kontrolün kendisi olduğundan fark kuyrukları boştur;
bu, kayıt eksikliği değildir.

Bir işleme **İncele** ile girilince üç modelin skoru, eşiği ve ayrı yerleşik
TreeSHAP açıklaması açılır. Her açıklama 74 girdi ve başlangıç değeriyle ham
log-odds skorunu yeniden kurar; sigmoid çıktısı kayıtlı skorla doğrulanır.
CatBoost/LGBM için toplama toleransı 1e-7, XGB'nin float32 çıktısı için
2e-4'tür; gerçek hata ve kullanılan tolerans ekranda gösterilir. Ayrıca skor
dönüşümünün en çok1e-6, kayıtlı skorla en çok1e-7 farkına izin verilir.
Başlangıç değeri ham log-odds temel değeridir; marj eşiği veya gerçek hile
olasılığı değildir. Çoklu/tekrarlanan işlem satırıyla açıklama reddedilir.
Etiket/senaryo yalnız denetim sonucunu değerlendirmeye yarar, gerekçe üretmez.

Üretimdeki V3 ve eski çalışmalar korunur. Sonraki model araştırmasının
önceliği yalnız yeni kütüphane eklemek değil, eğitim/geliştirme tarafında
yakın tekrar ile geçerli tekrarlanan faturanın ayrımını sınayan önceden
ilan edilmiş kayıp/örnekleme/birleşim deneyleridir. Böyle bir aday için
yine başka görülmemiş test ağları gerekir. Gerçek satış veya ERP başarısı
ayrıca uygun etiketli gerçek alan verisiyle ölçülmelidir.
