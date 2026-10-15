# ERPsim v5 · Belge öğrenicisi karşılaştırması

## Amaç

v4 geliştirme incelemesinde beş pozitif belge kaçırılırken bazı negatif belgeler çok yüksek skor aldı. Yeni deney, aynı tamamlanmış muhasebe belgesi kapsamını koruyarak eksik değer işleme ve sınıf ağırlıklarının etkisini beş sabit öğreniciyle araştırır. Önceki v1–v4 kodları, modelleri, eşikleri ve sonuçları değiştirilmez.

Bu veri SAP ERPsim oyun simülasyonudur; yayıncı senaryo etiketi gerçek şirket uzman kararı veya mevzuat ihlali değildir. Geliştirmede 108.545 satırdan oluşan 32.558 belgenin yalnız 18'i pozitiftir. `fraud_3` ve `normal_1` önceki deneylerde görülmüştür; yeni kör test iddiası yoktur.

## Sabit adaylar

| Aday | Motor | Sınıf ağırlığı | Sayısal eksik değer |
|---|---|---|---|
| `doc_source_cb_nan_sqrt` | CatBoost | SqrtBalanced | Yerel NaN |
| `doc_source_cb_nan_balanced` | CatBoost | Balanced | Yerel NaN |
| `doc_source_cb_nan_none` | CatBoost | Yok | Yerel NaN |
| `doc_source_lgb_native_balanced` | LightGBM | Balanced | Yerel NaN |
| `doc_source_xgb_onehot_none` | XGBoost | Pozitif ağırlık 1 | Yerel NaN |

CatBoost adayları 350 ağaç, derinlik 5, öğrenme oranı 0,06 ve L2 8 kullanır. LightGBM 350 ağaç, derinlik 4/15 yaprak; XGBoost 400 ağaç/derinlik 4 kullanır. Tam sabit parametreler [models_v5.py](erpsim_context/models_v5.py) içindedir. Rastgelelik tohumu 42 ve CPU iş parçacığı sayısı 2'dir. Erken durdurma, doğrulama etiketleriyle ağaç sayısı seçimi, negatif örnek azaltma veya kalibrasyon yapılmaz.

v3'teki `-999999` sayısal eksik değer doldurması bu yeni öğrenicilerde uygulanmaz. CatBoost sayısal NaN değerlerini yerel olarak işler; LightGBM de eksik değer desteği sunar. Kategori alanları ayrı tutulur. [CatBoost eksik değer belgesi](https://catboost.ai/docs/en/concepts/algorithm-missing-values-processing), [LightGBM gelişmiş konular](https://lightgbm.readthedocs.io/en/stable/Advanced-Topics.html).

LightGBM kategori sözlüğü yalnız eğitim verisinde kurulur; kodlar modele kategorik alan olarak bildirilir, bilinmeyen kategori -1 olur. XGBoost one-hot sözlüğü yalnız eğitimde kurulur; sayısal sıfırların sparse matriste açıkça korunması, sıfır stok/miktarın eksik değerle karışmasını önler. Belge kimliği, kayıt sırası ve etiketler özellik değildir. Kaynak satıcı/malzeme kodları nominaldir; yeni kuruluşlara aktarım bu deneyle kanıtlanmaz.

## Protokol

`normal_2`, `fraud_1` ve `fraud_2`, v3'ün aynı üç belge katına ayrılır. Bir belgenin bütün satırları aynı tarafta kalır. Her katta 12 pozitif eğitim ve 6 pozitif doğrulama belgesi vardır; bütün negatifler korunur.

Ekonomik özellik referansları v3'ün dondurulmuş kat dosyalarından gelir. Bunlar yalnız ilgili eğitim katının tamamen negatif belgeleriyle kurulmuştur. Yeni öğreniciler, yeniden oluşturulan eğitim özelliklerinde eğitilir; doğrulama özellikleri yalnız skorlamak için kullanılır. Final referansı v3'ün bütün geliştirmedeki normal belgelerinden gelir. Final geliştirme özellikleri ebeveynin kayıtlı matrisiyle yeniden karşılaştırılır.

Beş adayın üç katı ve beş final modeli toplam 20 tamamlanmış sınıflandırıcı oluşturur. Model ve eşik yalnız OOF geliştirmeden seçilir: önce precision/recall birlikte en az 0,90 ve en az 3 TP; bu sağlanamazsa maksimum F1. Aday eşitlikleri AP, precision ve isimle çözülür. Önceki oldadvanced OOF F1/AP/TP kapısı ayrı ölçüttür; üretim uygunluğu değildir.

Kaynak/kod ve ebeveyn bağımlılıkları, tamamlanan modeller, OOF skorları, çalışma eşikleri ve seçim **stres değerlendirmesinden önce** dondurulur. Ebeveynlerin ham kaynak ve kod bağımlılıkları da düz kaynak listesine dahil edilir. Sonradan stres sonucu daha iyi görünen adayın seçilmesi yapılmaz. Sürekli aynı 18 pozitif üzerinde aday seçmek iyimserlik yaratabilir; bağımsız etiketli kaynak veya kör uzman doğrulaması hâlâ gerekir.

## Kesilme ve devam

Her tamamlanan sınıflandırıcı için model SHA-256, eğitim özellik dosyası SHA-256, hedef vektörü özeti, şema ve eğitim sayıları `fit_progress.json` içine kaydedilir. Aynı plan/kod/kaynaklarla tekrar çağrıda yalnız doğrulanan modeller kullanılır. Değişmiş hedef sırası, özellik matrisi, model veya plan reddedilir. Kayıtsız bir kısmi model korunur; otomatik olarak güvenilir sayılmaz.

Dondurma sonrası devam, eğitim ve seçime dönmez; kayıtlı modeller ve geliştirme dosyaları doğrulanıp yalnız stres değerlendirmesi sürdürülür. Tamamlanan manifest varsa tekrar çağrı yalnız doğrular.

```powershell
.\.venv\Scripts\python.exe -X utf8 prepare_erpsim_account.py
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v2
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v3 --output outputs/erpsim_source_v3_complete
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_fusion_v4
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v5
```

Mevcut çalışma alanında önceki hazırlama adımları tamamlanmıştır. Eğitim/model dosyaları Git dışında kalır. [Yeni veri kaynağı araştırması](DATASET_RESEARCH_2026-10-14_V5.md) ayrı bir incelemedir; yeni veri bu deneyin ölçümüne karıştırılmaz.

## Sonuç ve doğrulama

Tamamlanan ve doğrulanan analiz: `cdf8cd2e8438ac344c5ace4c04236a0f7d00cd6c1e3a5bf34e63ed321052bbc5`. [Rapor](docs/benchmarks/erpsim_learners_v5/report.json), [plan](docs/benchmarks/erpsim_learners_v5/plan.json), [freeze](docs/benchmarks/erpsim_learners_v5/freeze.json), [fit kaydı](docs/benchmarks/erpsim_learners_v5/fit_audit.json) ve [manifest](docs/benchmarks/erpsim_learners_v5/manifest.json) yalnız metadata kopyalarıdır; veri/tahmin/ağırlıklar Git dışındadır.

OOF'te seçilen `doc_source_cb_nan_sqrt`: **12 TP / 10 FP / 6 FN**, precision **%54,55**, recall **%66,67**, F1 **0,6000**, AP **0,38811**. Önceki oldadvanced OOF kapısı AP düştüğü için geçilmedi; %90 hedefi de sağlanmadı. v4'ün 13/12/5 sonucuna göre yanlış alarm azalırken doğru tespit sayısı da azaldı. v3'ün F1 0,6154 ve AP 0,39259 değerleri de geçilemedi.

Önceden görülmüş `fraud_3` koşusunda seçilen v5 **7 TP / 4 FP / 7 FN**, precision **%63,64**, recall **%50**, F1 **0,5600**, AP **0,57766** verdi. v4'ün 7/2/7 sayımı ve AP 0,71235 değerine göre iyileşme yoktur. Negatif `normal_1` koşusunun 17.087 belgesinde **5 yanlış alarm** var; v4'te üçtü. Bu nedenle v5 ayrı araştırma incelemesi olarak sunulur; toplantının varsayılan v4 seçimi korunur.

| Aday | OOF TP/FP/FN | OOF F1 | OOF AP | Stres TP/FP/FN | Stres AP |
|---|---:|---:|---:|---:|---:|
| `doc_source_cb_nan_sqrt` (seçilen) | 12 / 10 / 6 | 0,6000 | 0,3881 | 7 / 4 / 7 | 0,5777 |
| `doc_source_cb_nan_balanced` | 13 / 27 / 5 | 0,4483 | 0,3249 | 8 / 13 / 6 | 0,3401 |
| `doc_source_cb_nan_none` | 8 / 9 / 10 | 0,4571 | 0,4253 | 3 / 1 / 11 | 0,8081 |
| `doc_source_lgb_native_balanced` | 9 / 14 / 9 | 0,4390 | 0,3757 | 7 / 5 / 7 | 0,5600 |
| `doc_source_xgb_onehot_none` | 6 / 3 / 12 | 0,4444 | 0,3178 | 1 / 1 / 13 | 0,5890 |

Ağırlıksız CatBoost'un stres AP'si daha yüksek görünse de geliştirmede seçilmediği için sonradan etkinleştirilmez. Stres sonucuna göre eşik değiştirilmez. Bütün eşikler, normal koşu alarmları ve senaryo kaçırmaları raporda yer alır.

Model, kesilme/devam, katkı, API ve geriye uyum sözleşmelerinin **77 odaklı testi** geçti. Gerçek paket için **beş ek test** geçti: 15 kat modeli kayıtlı OOF'lerle yeniden karşılaştırıldı; bütün aday seçim/eşik/gate hesapları yeniden üretildi; iki stres koşusunun ham etiket/payda ve final skorları doğrulandı. Ayrı kopyada değiştirilen dosya reddedildi. Bu yeniden tahmin kontrolüdür; yeni bağımsız model eğitimi veya kör veri doğrulaması değildir.

Belge kanıtındaki yerel TreeSHAP, CatBoost/LightGBM/XGBoost'un kendi katkı hesaplarını kullanır. Başlangıç değeri + bütün katkılar = ham log-odds çıktısı ve bu çıktının sigmoid dönüşümü = model skoru kontrol edilir. En yüksek mutlak 12 katkı ile kalanların toplamı gösterilir. XGBoost one-hot sütunları özgün kaynak alanında toplanır; bu, yeniden hesaplanmış grup Shapley değeri değildir. Aynı model ve özellik girdileri kullanılır; yeni eğitim yapılmaz. [CatBoost SHAP](https://catboost.ai/docs/en/concepts/shap-values), [LightGBM Booster](https://lightgbm.readthedocs.io/en/stable/pythonapi/lightgbm.Booster.html), [XGBoost Python API](https://xgboost.readthedocs.io/en/stable/python/python_api.html).

## Geliştirme girdisi ve katlar arası benzerlik denetimi

Etiketlerden bağımsız girdi eşitliği, dondurulmuş v3 nihai referansıyla hesaplanmış 412 belge özelliği üzerinde incelendi. Sayısal NaN/sıfır ve kategorik eksik değerler modelin giriş normalizasyonuyla eşlenir; belge kimliği veya etiket parmak izine katılmaz. 32.558 belgede **22.703 farklı girdi grubu**, ilk örnek dışındaki **9.855 tekrar belge** ve **17 pozitif grup / 18 pozitif belge** var. Aynı girdi grubunda zıt etiket görülmedi. Etiketleri kullanan örneklem içi teorik oracle sonucu model başarısı veya genelleme kanıtı değildir.

Mevcut üç katta **2.724 grup** birden fazla katta yer alıyor; bu grupların **11.940 belgesi** ve **bir pozitif grupta iki pozitif belgesi** var. Kat 0/1/2 için eğitimde eş girdi grubu bulunan doğrulama belgesi sayıları sırasıyla **3.975 / 3.974 / 3.991**. Kat referansları eğitim verisine göre ayrı kurulduğu için nihai referans eşitliği her kat matrisinde eşitlik kanıtı değildir; olası benzerlik etkisini görünür kılar.

Bu tanılar yeni eğitim, stres sonucu kullanımı veya eşik seçimi yapmaz. Sonraki deney, nihai normal etiketli referansa göre gruplama yerine **etiketlerden bağımsız ham işlem imzaları** ile grupları aynı tarafta tutmalı; ekonomik referans ve kodlayıcıları yine yalnız eğitimde kurmalıdır. Yeni bağımsız koşu/şirket veya kör uzman etiketleri gereksinimi sürer.

[Girdi denetimi](docs/benchmarks/erpsim_learners_v5/feature_audit_v5.json) ve [kat örtüşmesi denetimi](docs/benchmarks/erpsim_learners_v5/feature_fold_overlap_v5.json), model manifestine sonradan eklenmeyen ayrı tanısal metadata kopyalarıdır. Kendi kaynak/kod hash bağlarını içerir; belge kimlikleri, özellik değerleri veya parmak izleri yayımlanmaz. Çalıştırmak için:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.feature_audit_v5
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.fold_overlap_v5
```

15 Ekim gerçek Edge kontrolünde beş aday, 20 sonuç sayfası ve beş adayın belge kanıtı doğrulandı. 390 px mobil görünümde TreeSHAP açıkken sayfa taşması yok. Ayrıntılı test ve sunum kaydı: [VALIDATION_2026-10-15_V5.md](VALIDATION_2026-10-15_V5.md).
