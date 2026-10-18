# ADBench · etiket kullanımı eşit literatür karşılaştırması V1

**18 Ekim kaynak denetimi:** fault ikili etiketi, UCI'nin yedi kusur türünden `Other_Faults` sınıfıdır; diğer kusurlar negatiftir. Bu sonuç sağlam/kusurlu levha ayrımı veya fabrika satın alma hilesi değildir. [Doğrudan etiket ve özellik eşleştirmesi](FAULT_LABEL_AUDIT.md).

Amaç, genel bir anomali benchmark'ında yayımlanmış temel modelleri aynı etiket bütçesiyle yeniden çalıştırıp sabit bir yöntemin ölçülebilir kazanç sağlayıp sağlamadığını sınamaktır. Hastane satın alma ve etiket bulunmayan risk kuyrukları bu deneyin hedefi değildir. Önceki deneyler değiştirilmez.

## Kaynak ve karşılaştırma hedefi

[ADBench, NeurIPS2022](https://papers.neurips.cc/paper_files/paper/2022/hash/cf93972b116ca5268827d575f2cc226b-Abstract-Datasets_and_Benchmarks.html), [ek materyal TabloD19](https://papers.neurips.cc/paper_files/paper/2022/file/cf93972b116ca5268827d575f2cc226b-Supplemental-Datasets_and_Benchmarks.pdf), [resmî kod](https://github.com/Minqi824/ADBench). Veri ve kod referansı commit `3dac8221081e190f157d78e93bfa8867f90d0965` olarak sabitlendi. `Supervised.py`, `run.py`, `data_generator.py` ve `myutils.py` incelendi; indirilen kod çalıştırılmadı.

TabloD19, **eğitim anomalilerinin %100'ünün etiketli** olduğu rejimin AP (AUCPR) sonuçlarını verir. Bu çalışmada da **bütün yöntemler aynı eğitim etiketlerini** görür. Etiketsiz yöntemle etiketli modeli karşılaştırıp etiketsiz başarı artışı iddia edilmez. AP, accuracy, tek eşikte precision veya recall değildir.

| Veri seti | Satır / alan / pozitif | Rol | Yayımlanan en iyi AP (16 yöntem) |
|---|---|---|---:|
| fault | 1.941 / 27 / 673 | Önceden sabit birincil hedef | %83,70 · CatBoost |
| PageBlocks | 5.393 / 10 / 510 | Keşifsel ek kontrol | %93,54 · CatBoost |
| Wilt | 4.819 / 5 / 257 | Keşifsel ek kontrol | %94,53 · FTTransformer |

Bu üç kaynak önceki beş veri setlik yerel pilotta skorlanmadı. Seçim öncesinde makaledeki sonuçlar biliniyordu; tüm veri setleri hiç görülmemiş evrensel kör örneklem gibi sunulmaz. Pozitif hedefler benchmark'ın anomali sınıflarıdır; doğrulanmış işletme hilesi, üretim hattı denetimi veya satın alma ihlali değildir.

## Bölümler ve yöntemler

Yayıncı kodunda tohum listesi açıkça1/2/3'tür. Aynı %70/%30 stratified ayrım ve yalnız eğitimde öğrenilen MinMax ölçeği kullanılır. Kaynak satır kimlikleri korunur. Bu üç kaynak10.000 satırın altında olduğundan alt örnekleme veya çoğaltma yapılmaz. `adbench_style` modu literatür prosedürünü izler; ayrıca `group_holdout` modunda aynı tam girdi vektörü eğitim/teste bölünmez. Bu ikinci modun sonuçları makale değerleriyle doğrudan karşılaştırılmaz.

Beş temel model yayıncı `Supervised.py` ailesinden gelir: RandomForest, LightGBM, XGBoost, CatBoost ve olasılık çıktılı RBF-SVM. `random_state=seed` kullanılır. Güncel kütüphane varsayılanları kaydedilir; thread ve log ayarları hesap bütçesini sınırlar. Tarihî kütüphane/model ağırlıkları ve yayıncıya ait satır bazlı test tahminleri olmadığı için eski sayılar bit düzeyinde yeniden üretildi denmez.

Birleşik yöntem standart **stacking**'dir:

- CatBoost:1.000 iterasyon, derinlik6, lr0,04.
- LightGBM:600 ağaç,15 yaprak, lr0,03, min_child10, özellik oranı0,9.
- ExtraTrees:400 ağaç, bütün alanlar.
- SVM: öğrenilen StandardScaler + RBF, C10; temel SVM ise yayıncı varsayılan C1 ve dış MinMax kullanır.
- Lojistik regresyon, beş kat **grup ayrımlı eğitim dışı** temel tahminlerinden birleşimi öğrenir. Aynı tam girdi grubu iç eğitim ve doğrulamaya bölünmez; her eğitim satırının tek eğitim dışı tahmini vardır. Son temel modeller bütün dış eğitim bölümüne yeniden kurulur.

Bu standart bileşim yeni bir algoritma icadı değildir. İç üyelerin ayarları tek-model varsayılanlarından farklıdır ve daha fazla eğitim hesabı kullanır. Kazanç varsa bunu yalnız stacking işlemine bağlayan kontrollü bir ablation sonucu değildir. Hiperparametre, tohum, model ve test eşiği araması yapılmaz. Bütün yöntemler için karar eşiği önceden **0,5** sabittir; bu çıktı kalibre edilmiş gerçek hile olasılığı sayılmaz.

Üç veri × iki bölüm yöntemi × üç tohum × altı yöntem = **108 dış model paketi**. Birleşik modelin iç kat eğitimleri buna ek hesaptır. Bütün paketler ilk test skorundan önce tamamlanır, `freeze.json` ile bağlanır. Test sonucuna göre önerilen yöntem değiştirilemez. Bütün temel yöntemlerin ve olumsuz sonuçların raporlanması zorunludur.

## Başarı ölçütü ve belirsizlik

Birincil değerlendirme **fault/adbench_style** olarak sabittir. Başarı ölçütü: üç tohum ortalama AP'si en güçlü yeniden çalıştırılan temel modeli en az1 yüzde puan geçmeli; bu en güçlü ortalama temel modele karşı üç tohum farkı da olumlu olmalı; eşleştirilmiş grup bootstrap %95 alt ucu sıfırdan büyük olmalıdır. Makaledeki en iyi yuvarlanmış değerden fark ayrıca gösterilir; literatür sayısı ile eşleştirilmiş istatistiksel test yapılamaz.

1.000 bootstrap tekrarında tam girdi grupları örneklenir. Ortak kaynak gruplarına üç tohumda aynı ağırlık verilir; örtüşen testler bağımsız sayılmaz. Her tekrarda en güçlü temel model yeniden belirlenerek önerilen yöntemle fark alınır. AP hesaplaması eşit skorları ve sıfır ağırlıkları sklearn ile aynı ele alır. Bu aralık **eğitilmiş modeller sabitken koşulludur**; modellerin yeniden eğitilmesi ve daha geniş kaynak/zaman bağımlılıkları dahil değildir. Ek veri setleri keşifseldir; en iyi çıkan ek kaynağa sonradan birincil hedef denmez.

## Tamamlanan sonuçlar · 17 Ekim 2026

Birincil hedefte önceden belirlenen ölçüt sağlandı. **fault / yayıncı prosedürü / üç tohum ortalaması**:

| Yöntem | Makale AP | Yeniden çalıştırılan AP | ROC-AUC | Precision (0,5) | Recall (0,5) | F1 (0,5) |
|---|---:|---:|---:|---:|---:|---:|
| RandomForest | %82,69 | %82,69 | %89,22 | %79,71 | %62,21 | %69,88 |
| LightGBM | %83,41 | %83,41 | %89,64 | %79,19 | %69,64 | %74,11 |
| XGBoost | %81,64 | %82,07 | %89,11 | %76,72 | %68,98 | %72,64 |
| CatBoost | %83,70 | %83,70 | %89,80 | %79,79 | %64,52 | %71,34 |
| SVM | %74,86 | %74,86 | %82,56 | %77,08 | %51,98 | %62,03 |
| Sabit cross-fit stacking | — | **%87,11** | **%92,13** | **%81,74** | **%70,79** | **%75,87** |

Dört temel yöntemin AP'si makaledeki değere iki basamakta yuvarlanıyor. XGBoost daha yüksek çıktı; eski ve güncel kütüphane farklılıkları göz ardı edilmedi. En güçlü yeniden çalıştırılan yöntem yine CatBoost. Birleşimin AP artışı **+3,41 yüzde puan**; tohum farkları **+3,55 / +4,80 / +1,88 puan**. Ortak grup bootstrap koşullu %95 aralığı **+1,96 … +4,54 puan**. AP %87,11, recall %87,11 demek değildir; sabit0,5 eşiğindeki recall %70,79'dur.

Ek kontroller:

| Veri / bölüm | En güçlü yeniden çalıştırılan AP | Birleşim AP | Fark | Koşullu %95 aralık |
|---|---:|---:|---:|---:|
| fault / tam girdi grupları ayrı | %81,00 | **%83,90** | +2,90 puan | +1,49 … +3,85 |
| PageBlocks / yayıncı prosedürü | %93,54 | %93,50 | -0,04 puan | -1,74 … +0,90 |
| PageBlocks / gruplar ayrı | %94,01 | %93,92 | -0,09 puan | -1,51 … +0,60 |
| Wilt / yayıncı prosedürü | %93,39 | %94,22 | +0,83 puan | -0,45 … +2,09 |
| Wilt / gruplar ayrı | %94,69 | %95,14 | +0,45 puan | -0,68 … +1,70 |

PageBlocks'ta kazanç yok. Wilt artışı belirsiz; ayrıca yayıncı prosedüründeki %94,22, makaledeki en iyi FTTransformer %94,53 değerini geçmez. Bu durumlar korunur; çalışma evrensel üstünlük olarak sunulmaz. Önceden sabitlenen **fault** hedefinde, bu benchmark'ın2022 temel modellerine göre kazanç elde edilmiştir. Bütün18 bölüm ve108 tahmin sonucu [toplu raporda](benchmarks/adbench_supervised_literature_v1/report.json). Testler artık görülmüştür; yeni ayarlar yeni sürüm ve açık geliştirme kaydı gerektirir.

## Tekrar üretim ve kanıt

```powershell
.\.venv\Scripts\python.exe -X utf8 -m literature_benchmark.pipeline --phase fit
# Bütün eğitimler ve dondurma tamamlandıktan sonra:
.\.venv\Scripts\python.exe -X utf8 -m literature_benchmark.pipeline --phase evaluate
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_literature_protocol.py tests/test_literature_api.py tests/test_literature_artifacts.py -q
```

Ham NPZ dosyalarının SHA-256, boyut, şekil, etiket ve sonlu değer kontrolleri vardır; `allow_pickle=False` kullanılır. Çıktı `outputs/adbench_supervised_literature_v1` dizinindedir. Plan, model başına checkpoint, pre-test freeze ve son manifest değişmiş girdileri sessizce kullanmayı engeller. Tamamlanmış koşu tekrar eğitim yapmadan doğrulanır. Yerel artefakt testi bütün108 modeli kaynak satırlarında yeniden skorlar ve bütün metrikleri karşılaştırır.

API `/api/research/literature-benchmark` yalnız yerel doğrulanmış paketi sunar; eğitim/indirme yapmaz. Eksik/değişmiş kaynak veya kod503 döndürür. Ekran `/karsilastirmalar` sayfasının ilk bölümündedir; kaynak sürümü yanlışsa veya doğrulama hatası varsa eski sonuç gizlenir. Ham veri, satır tahminleri ve ağırlıklar Git dışında; yalnız toplu plan/freeze/report/manifest yayımlanır.
