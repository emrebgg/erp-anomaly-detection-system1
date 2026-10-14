# ERPsim sabit skor birleşimi v4

## Amaç ve kapsam

Bu çalışma, ERPsim v2 hesap bağlamı ve v3 kaynak şeması sınıflandırıcılarının beş dondurulmuş belge skorunu önceden belirlenmiş aritmetik kurallarla birleştirir. Yeni bir sınıflandırıcı eğitmez, birleşim ağırlığı öğrenmez ve skorları kalibre etmez. İncelenen kayıtlar yayıncı tarafından etiketlenmiş ERPsim simülasyon verileridir; şirket denetimi, gerçek hile doğrulaması veya Türk mevzuatına uygunluk kanıtı değildir. Veri kümesinin kapsamı ve yayıncı bağlamı için [ERP-Fraud arXiv makalesine](https://arxiv.org/abs/2206.04460) bakınız.

V4 raporunun analiz kimliği `39d1bade66d59ae09658a4323da1d431f5aebabd27d7d9879cd412e83a860726` değeridir. Sonuçlar ve seçimler [rapor](docs/benchmarks/erpsim_fusion_v4/report.json), [plan](docs/benchmarks/erpsim_fusion_v4/plan.json), [dondurma kaydı](docs/benchmarks/erpsim_fusion_v4/freeze.json), [geliştirme seçim kaydı](docs/benchmarks/erpsim_fusion_v4/development_selection.json) ve [katlı yeniden oynatma kaydı](docs/benchmarks/erpsim_fusion_v4/development_replay.json) içinde saklanır.

## Yöntem

Birleşim girdileri, dondurulmuş v2 ve v3 modellerinin her belge için ürettiği beş skordur:

| Anahtar | Kaynak |
|---|---|
| `v2::doc_account_cb` | V2 hesap özellikli belge modeli |
| `v2::row_account_cb_max` | V2 hesap özellikli satır modelinin belge içindeki maksimum skoru |
| `v3::doc_source_cb` | V3 kaynak şemalı belge modeli |
| `v3::row_source_account_cb_max` | V3 kaynak ve hesap özellikli satır modelinin belge içindeki maksimum skoru |
| `v2::doc_context_cb` | V2 bağlam özellikli belge modeli |

Bu skorların her biri 0–1 aralığında tutulur; değerleri kalibre edilmiş hile olasılığı olarak yorumlanmaz. Altı sabit aile her iki işlemle de çalıştırılarak 12 aday oluşturur:

| Aile | Bileşenler | Ortalama ve maksimum |
|---|---|---|
| `doc_pair` | V2 hesap belge + V3 kaynak belge | `doc_pair_mean`, `doc_pair_max` |
| `row_pair` | V2 hesap satır maksimumu + V3 kaynak-hesap satır maksimumu | `row_pair_mean`, `row_pair_max` |
| `cross` | V2 hesap satır maksimumu + V3 kaynak belge | `cross_mean`, `cross_max` |
| `other_cross` | V2 hesap belge + V3 kaynak-hesap satır maksimumu | `other_cross_mean`, `other_cross_max` |
| `four` | İlk dört bileşen | `four_mean`, `four_max` |
| `context_source` | V2 bağlam belge + V3 kaynak belge | `context_source_mean`, `context_source_max` |

`mean` eşit ağırlıklı aritmetik ortalamadır; `max` bileşen skorlarının eleman bazında maksimumudur. Bu, [scikit-learn soft voting](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.VotingClassifier.html) ile aynı modelleme iddiası değildir: burada yeni tahminciler değil, zaten eğitilmiş iki çalışmanın sabit skorları birleştirilir. Dondurulmuş tanım [fusion_v4.py](erpsim_context/fusion_v4.py) içindedir.

Geliştirme havuzu `normal_2`, `fraud_1` ve `fraud_2` koşularındaki 32.558 belgeyi içerir; bunların 18’i pozitiftir. Dondurulmuş v2/v3 modelleri, üç katın her birinde kendi kat-özel referansları kullanılarak doğrulama belgelerinde yeniden çalıştırılmıştır. Toplam 15 bileşen yeniden oynatması (kat başına beş model) önbellekteki OOF skorlarıyla `1e-12` toleransta eşleşmiştir. Bu adım yeni model veya özellik referansı eğitmemiştir; [development_replay.json](docs/benchmarks/erpsim_fusion_v4/development_replay.json) her üç katı geçti olarak kaydeder.

Her adayın eşiği yalnız geliştirme OOF skorlarından seçilir: önce precision ve recall değerlerinin ikisi de en az 0,90 ve doğru pozitif sayısının en az 3 olduğu eşikler aranır. Bu koşul sağlanmazsa F1 en yüksek eşiğe gidilir; eşitlikler precision ve eşik sırasıyla çözülür. Bayrak kuralı `skor >= eşik` biçimindedir. Aday seçimi de yalnız geliştirme sonuçlarını kullanır: iki hedefin karşılanması, F1, AP, precision ve aday adı sırası. Böylece stress sonuçları seçimi değiştirmez.

Kod, kaynak, ebeveyn, model ve geliştirme artefaktları SHA-256 değerleriyle dondurulmuştur. V4, v2 ebeveyn kimliği `dd93d2dcae939c10940b7807266328a5775f832900b94919d1cc8322ea3010ee` ve v3 kimliği `8f230aa7174b78ddc290404b8c70c8c7986ffa81ad058dc70a805d2efa4d64fc` değerlerini kaydeder. Dondurma kaydı 20 kod dosyasını, 159 kaynak bağımlılığını, birleşim tanımını ve dört geliştirme dosyasını bağlar. Mevcut geliştirme scout JSON’u da denetim metadata’sı olarak kaynak bağımlılıklarında kayıtlıdır; hiçbir öğrenilmiş ağırlık veya kalibrasyon içermez.

## Geliştirme seçimi

Seçilen aday `four_max` olmuştur. Geliştirme eşik seçiminde her iki 0,90 hedefi sağlanmadığı için bu adayın çalışma noktası maksimum F1 kuralından gelir.

| Aday | P | R | F1 | AP | TP | FP | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| `doc_pair_mean` | 0,522 | 0,667 | 0,585 | 0,4010 | 12 | 11 | 6 |
| `doc_pair_max` | 0,545 | 0,667 | 0,600 | 0,3902 | 12 | 10 | 6 |
| `row_pair_mean` | 0,462 | 0,667 | 0,545 | 0,4500 | 12 | 14 | 6 |
| `row_pair_max` | 0,462 | 0,667 | 0,545 | 0,4631 | 12 | 14 | 6 |
| `cross_mean` | 0,520 | 0,722 | 0,605 | 0,3965 | 13 | 12 | 5 |
| `cross_max` | 0,520 | 0,722 | 0,605 | 0,4549 | 13 | 12 | 5 |
| `other_cross_mean` | 0,500 | 0,667 | 0,571 | 0,4551 | 12 | 12 | 6 |
| `other_cross_max` | 0,500 | 0,667 | 0,571 | 0,4608 | 12 | 12 | 6 |
| `four_mean` | 0,500 | 0,722 | 0,591 | 0,4432 | 13 | 13 | 5 |
| **`four_max`** | **0,520** | **0,722** | **0,605** | **0,4702** | **13** | **12** | **5** |
| `context_source_mean` | 0,545 | 0,667 | 0,600 | 0,3920 | 12 | 10 | 6 |
| `context_source_max` | 0,545 | 0,667 | 0,600 | 0,3831 | 12 | 10 | 6 |

V4’ün seçilmiş OOF sonucu eski advanced geliştirme seçimini geçer: F1 `0,6047` ≥ `0,5405`, AP `0,4702` ≥ `0,4173` ve TP `13` ≥ `10`; rapordaki `promotion_eligible` bu nedenle `true` değerindedir. Bu yalnız dondurulmuş OOF geçidinin sonucudur; bağımsız test veya sürüm etkinleştirme kararı değildir.

## Önceden görülmüş stres koşuları

`fraud_3` koşusu 37.407 satır, 10.207 belge ve 14 pozitif belge içerir. Önceden görülmüş bu koşuda dondurulmuş geliştirme seçimi `four_max` için sonuç 7 TP, 2 FP ve 7 FN’dir: precision `0,7778`, recall `0,5000`, F1 `0,6087`, AP `0,71235`. V3’ün seçilmiş `doc_source_cb` modeli de aynı eşik karar sayımlarını (7/2/7) üretmiştir; AP `0,55324` değerinden `0,71235` değerine çıkmıştır. Bu yeniden kullanılan stress koşusu kör test değildir ve sonuçları üretim başarısı olarak yorumlanmamalıdır.

Tam aday tablosu, stress sıralamasının seçim amacıyla kullanılmasını önlemek için `four_max` seçimini geliştirme tablosundan taşır. Diğer adayların stress metrikleri yalnız inceleme içindir.

| Aday | Geliştirme P/R/F1/AP | `fraud_3` TP/FP/FN | `fraud_3` F1 | `fraud_3` AP | `normal_1` FP |
|---|---|---:|---:|---:|---:|
| `doc_pair_mean` | 0,522 / 0,667 / 0,585 / 0,4010 | 7 / 2 / 7 | 0,609 | 0,63252 | 0 |
| `doc_pair_max` | 0,545 / 0,667 / 0,600 / 0,3902 | 7 / 2 / 7 | 0,609 | 0,65044 | 1 |
| `row_pair_mean` | 0,462 / 0,667 / 0,545 / 0,4500 | 8 / 1 / 6 | 0,696 | 0,69373 | 9 |
| `row_pair_max` | 0,462 / 0,667 / 0,545 / 0,4631 | 8 / 1 / 6 | 0,696 | 0,74174 | 10 |
| `cross_mean` | 0,520 / 0,722 / 0,605 / 0,3965 | 7 / 2 / 7 | 0,609 | 0,61221 | 1 |
| `cross_max` | 0,520 / 0,722 / 0,605 / 0,4549 | 7 / 2 / 7 | 0,609 | 0,67134 | 3 |
| `other_cross_mean` | 0,500 / 0,667 / 0,571 / 0,4551 | 9 / 1 / 5 | 0,750 | 0,70877 | 2 |
| `other_cross_max` | 0,500 / 0,667 / 0,571 / 0,4608 | 9 / 1 / 5 | 0,750 | 0,70909 | 4 |
| `four_mean` | 0,500 / 0,722 / 0,591 / 0,4432 | 8 / 2 / 6 | 0,667 | 0,66894 | 5 |
| **`four_max`** | **0,520 / 0,722 / 0,605 / 0,4702** | **7 / 2 / 7** | **0,609** | **0,71235** | **3** |
| `context_source_mean` | 0,545 / 0,667 / 0,600 / 0,3920 | 7 / 3 / 7 | 0,583 | 0,68599 | 0 |
| `context_source_max` | 0,545 / 0,667 / 0,600 / 0,3831 | 6 / 2 / 8 | 0,545 | 0,62299 | 1 |

Seçilmiş modelin senaryo sonuçları belge düzeyindedir; tüm satırları hileli olarak etiketlemez:

| Senaryo | Pozitif belge | Bulunan belge | Recall |
|---|---:|---:|---:|
| Corporate Injury I | 2 | 0 | 0,000 |
| Invoice Kickback I | 2 | 1 | 0,500 |
| Invoice Kickback II | 2 | 0 | 0,000 |
| Larceny I | 2 | 1 | 0,500 |
| Larceny II | 1 | 1 | 1,000 |
| Larceny III | 3 | 2 | 0,667 |
| Larceny IV | 2 | 2 | 1,000 |

`normal_1` koşusunda 54.677 satırın oluşturduğu 17.087 belgenin tümü negatif etikettedir. Seçilmiş `four_max` bunlarda 3 yanlış alarm üretmiştir. Tabloda diğer sabit adayların yanlış alarm sayıları da yer alır; bu stres çıktısı model seçimine dahil edilmemiştir.

## V3 karşılaştırması ve yorum

V3’ün seçilmiş modeli `doc_source_cb` geliştirmede P `0,5714`, R `0,6667`, F1 `0,6154`, AP `0,3926` üretmiştir. Seçilmiş V4 birleşiminde precision ve F1 bir miktar düşmüş (P `0,5200`, F1 `0,6047`), recall yükselmiş (`0,7222`) ve AP artmıştır (`0,4702`). Bu tek OOF havuzunda gözlenen aday seçimi farkıdır; 18 pozitif geliştirme belgesiyle belirsizlik yüksektir.

V4, v1’in varsayılan inceleme seçimini değiştirmez. Fusion v4 ayrı ve isteğe bağlı bir deneydir; promotion gate’in geçmesi otomatik yayın veya UI varsayılanı yapmaz. Yerel geliştirme ön tarama kaydı (outputs/erpsim_fusion_dev_scout.json, Git dışı) hash’lenmiş kaynak listesinde denetim metadata’sı olarak bulunur; v4 sabit aile/işlem tanımları `fusion_v4.py` içindedir ve scout kaydı ağırlık ya da kalibrasyon öğrenmez. Stress sonuçlarına dayalı seçim yapılmamıştır.

## Sınırlılıklar

- Geliştirmede yalnız 18 pozitif belge vardır. 12 adayın karşılaştırılması OOF seçim iyimserliğini artırır; bu OOF sonuçları bağımsız başarı tahmini değildir. Model ve eşik seçiminde sonuçları tekrar kullanmanın iyimserlik yaratabileceğine dair genel açıklama için [scikit-learn çapraz doğrulama ve veri sızıntısı rehberine](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage) bakınız.
- `fraud_3` önceki deneylerde görülmüş ve v3’te kullanılmıştır. Yeniden ölçülmesi kör test, bağımsız dış doğrulama veya zaman içinde genelleme göstermez.
- `normal_1` de bağımsız kuruluş veya kullanıcı örneği değildir; 17.087 negatif belge bu koşudaki yanlış alarm sayısını verir, gerçek işletme yanlış alarm oranını değil.
- Ebeveyn modeller aynı ERPsim verisi ve ilişkili kaynak alanlarından skor üretir. Birleşim bağımsız kanıt eklemez; maksimum ve ortalama işlemleri kalibrasyon sağlamaz.
- Yayıncı senaryo etiketleri gerçek şirket incelemesi, hukuki nitelendirme veya Türk mevzuatı doğrulaması değildir. Belge alarmı bütün satırların hileli olduğu anlamına gelmez.

## Tekrar üretme

Depo kökünden, sabitlenmiş ebeveyn artefaktları mevcutken deney aşamaları şu CPU tabanlı komutlarla çağrılır. V2 ve V3 komutları ebeveyn çalıştırmalarını üretir; bunları kullanmak yeni eğitim ve artefakt yazımı başlatabilir. V4 komutu mevcut ebeveyn manifestlerini doğrular, kat bazlı ebeveyn yeniden oynatmasını yapar ve yeni sınıflandırıcı eğitmez.

```powershell
.\.venv\Scripts\python.exe -X utf8 prepare_erpsim_account.py
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v2 --root . --output outputs/erpsim_account_v2
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v3 --root . --output outputs/erpsim_source_v3_complete
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_fusion_v4 --root . --output outputs/erpsim_fusion_v4
```

Bu belgenin sonuçları çalışma alanındaki kaydedilmiş [v2 hesabı](docs/benchmarks/erpsim_account_v2/report.json), [v3 kaynak şeması](docs/benchmarks/erpsim_source_v3_complete/report.json) ve [v4 fusion](docs/benchmarks/erpsim_fusion_v4/report.json) raporlarından alınmıştır. Harici yöntem kaynakları: [ERP-Fraud veri kümesi ve makale](https://arxiv.org/abs/2206.04460), [soft voting API tanımı](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.VotingClassifier.html) ve [scikit-learn veri sızıntısı rehberi](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).
