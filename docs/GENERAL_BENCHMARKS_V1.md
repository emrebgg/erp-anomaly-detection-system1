# Genel etiketsiz öğrenme karşılaştırması V1

Bu deney etiketli benchmark verilerinin **eğitim etiketlerini kullanmadan** çalışan yöntemleri ölçer. Testte kaynak etiketleri değerlendirme için açılır. Gerçek etiketsiz veri üzerinde precision/recall elde edildiği iddiası değildir. [Canlı sonuçlar](http://127.0.0.1:8000/karsilastirmalar).

Kaynak [ADBench resmî deposu](https://github.com/Minqi824/ADBench), sabit commit `3dac8221081e190f157d78e93bfa8867f90d0965`. Beş NPZ dosyası yalnız sayısal `X/y` olarak, `allow_pickle=False` ile açılır; boyut, SHA-256, şema, sonlu değerler ve sınıf sayıları kontrol edilir. Kaynak deposunda BSD-2 lisansı bulunur; alt veri setlerinin özgün köken/lisansları ayrıca korunmalıdır. Ham dosyalar yeniden dağıtılmaz.

| Veri | Kaynak satır | Alan | Pozitif | Kapsam |
|---|---:|---:|---:|---|
| annthyroid | 7.200 | 6 | 534 | Tanı/anomali sınıfları |
| cardio | 1.831 | 21 | 176 | Tanı/anomali sınıfları |
| mammography | 11.183 | 6 | 260 | Tanı/anomali sınıfları |
| satimage-2 | 5.803 | 36 | 71 | Uydu sınıfından türetilen anomaliler |
| shuttle | 49.097 | 9 | 3.511 | Mekik verisi/anomali sınıfları |

## Testten önce sabitlenen düzen

ADBench tarzı bölüm: 1/2/3 tohumları, büyük kaynakta en fazla 10.000 satır, %70/%30 etiket oranını koruyan ayrım, yalnız eğitimde öğrenilen MinMax ölçeği. Kaynak kodun tohum tüketimi korunur. Modern scikit-learn ile yeniden çalıştırma, eski PyOD/kütüphane sonuçlarının bit düzeyinde aynısı değildir.

Ayrı `group_holdout` kontrolünde aynı girdi vektörleri aynı bölümde tutulur. Grup hedefi yalnız ayrım için kaynak etiketlerinin maksimumudur; model girdisi olmaz. Bu modda eğitim/test ortak girdi grubu sıfırdır. Tam girdi grubu, hasta/kurum/cihaz kimliği bağımsızlığı kanıtlamaz.

100 ağaçlı Isolation Forest, 5 komşulu kNN ve 20 komşulu novelty LOF eğitimde etiket görmez. Birleşim, üç skorun eğitim referanslarına göre ampirik orta-sıralarının eşit ortalamasıdır. Test kümesinin boyutu veya diğer test satırları bir kaydın model skorunu değiştirmez. Model seçimi, etiketli eşik ayarı veya testten aday değiştirme yoktur. Otuz bölümdeki tüm modeller ilk test skoru hesaplanmadan `freeze.json` ile bağlanır.

Birincil metrik AP, ek metrik ROC-AUC. Top %1 ve %5 kuyruk P/R değerleri de raporlanır. İnceleme sayısı gerçek anomali sayısından alınmaz; eşit skorlar kaynak satır kimliğiyle çözülür. Bunlar toplu kuyruk ölçümüdür; gerçek zamanlı karar eşiği değildir.

## Sonuç · tekrar grupları ayrı, üç tohum ortalaması

| Veri | Isolation Forest AP | Sabit birleşim AP | Fark (yüzde puan) |
|---|---:|---:|---:|
| annthyroid | %32,10 | %21,77 | -10,33 |
| cardio | %57,17 | %34,45 | -22,72 |
| mammography | %18,32 | %19,18 | +0,85 |
| satimage-2 | %91,99 | %18,53 | -73,45 |
| shuttle | %97,99 | %34,41 | -63,58 |

Birleşim genel iyileşme sağlamadı; ana fatura modeli değiştirilmedi. Mammography kazancı üç tohumun birinde tersine döndü. Üç tekrar örtüşen kaynak kayıtları içerir; bağımsız deney veya anlamlılık kanıtı sayılmaz. Hastane satın alma, finansal hile veya klinik kullanım başarısı çıkarılamaz. [30 bölümün dört yöntem sonucu](benchmarks/general_unsupervised_v1/report.json).

```powershell
.\.venv\Scripts\python.exe -X utf8 -m general_benchmark.pipeline
.\.venv\Scripts\python.exe -X utf8 -m pytest tests/test_general_unsupervised.py tests/test_research_artifacts.py -q
```

Tamamlanmış koşuda ilk komut yeniden eğitim yerine kaynak/kod/model/çıktı hash'lerini doğrular. Kayıtsız veya farklı planlı bir dizin sessizce üzerine yazılmaz. Çıktı `outputs/general_unsupervised_v1`; Git'te yalnız plan/freeze/report/manifest toplu kayıtları vardır. Görülmüş testlerde yeni ayar yapılıp kör başarı gibi sunulamaz.
