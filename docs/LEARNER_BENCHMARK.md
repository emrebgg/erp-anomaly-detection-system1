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
