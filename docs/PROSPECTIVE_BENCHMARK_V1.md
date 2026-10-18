# Önceden kullanılmayan kaynaklarda doğrulama V1

**Sonuç: önceden belirlenen genel üstünlük eşiği sağlanmadı.** Ana politika dört sabit görev ortalamasında en güçlü yeniden çalıştırılan varsayılan aileden **0,941 AP puanı geride**. Koşullu grup bootstrap %95 aralığı **−2,319…−0,101 puan**. Bir görevin küçük artışı diğer üç görevin kaybını telafi etmedi.

SpamBase ve pendigits üzerinde üç model tohumu ortalamasında precision ve recall birlikte %90 üzerinde. Bu her eğitim tohumunda veya her kaynakta sağlanmadı; aşağıdaki olumsuz sonuçlar ve kaçırmalar korunur. Ana yöntem test sonucuna göre stacking veya ortalama ile değiştirilmedi.

## Eğitim öncesi kayıt ve kapsam

- Plan, kod ve kaynak kimlikleri model eğitimi/test skorlarından önce `31c3c8f` commitine kaydedildi. [Eğitim öncesi plan](PROSPECTIVE_PLAN_2026-10-18.md).
- Dört yeni ADBench kaynağı: Ionosphere351×32, optdigits5216×64, pendigits6870×16, SpamBase4207×57; toplam16.644 kaynak kaydı. İlk indirmede yalnız dosya bütünlüğü/şekil/etiket sayıları incelendi.
- Landsat adayı, önceki satimage-2 ile aynı özgün aileden geldiği için yeni kaynak olarak dışlandı. Rakam görevleri birbirine yakın bir alana aittir; dört bağımsız uygulama alanı iddia edilmez.
- Her kaynakta tek grup ayrımlı dış test; bölüm seed20261018, model tohumları1/2/3. Model eğitimi/karar doğrulaması/test yaklaşık %56/%14/%30. Üç tohum **aynı4995 test kayıtlarını** tekrar puanlar;14985 bağımsız test kaydı yoktur. Her görev ayrı ölçülür; farklı görevlerin precision/recall değerleri havuzlanmaz.
- Ana politika: dört sabit CatBoost/LightGBM/ExtraTrees/SVM üyesi arasından yalnız eğitimdeki beş grup katı OOF AP ile tek model seç. Eşitlikte ilk üye. Doğrulama/test etiketleri aile seçmez.
- Aynı üyelerin ortalaması ve lojistik stacking önceden sabit ek kontrollerdir. Beş varsayılan RF/LGB/XGB/CatB/SVM, aynı model eğitim kayıtlarında yeniden çalıştırıldı. Yeni kaynaklarda hiperparametre araması yapılmadı.
- Her fold ve tam eğitimde ölçekleyici yalnız kendi eğitiminden öğrenildi. Girdi grupları eğitim, eşik doğrulaması, test ve iç katlar arasında ayrıldı. Bilinmeyen yazar/kohort/temporal bağımlılıklar için ek kaynak kimliği yoktur.
- Bütün12 paketin modelleri, seçimleri ve eşikleri tamamlanıp dondurulduktan sonra ayrı evaluate komutu çalıştırıldı. Sonuçlar açılmadan test tahmin dosyası sayısı0 olarak doğrulandı.

## Ana politika: test sonuçları

Üç eğitim tohumu ortalaması. Karar eşikleri yalnız ayrı doğrulamada recall≥%90 veren en yüksek eşik olarak seçildi; bu test recall garantisi değildir. AP karar eşiğinden etkilenmez.

| Veri | En güçlü varsayılan AP | Ana AP | AP farkı | Precision | Recall | İnceleme oranı |
|---|---:|---:|---:|---:|---:|---:|
| Ionosphere | Varsayılan LGB %97,46 | %93,82 | -3,639 | %83,53 | %96,49 | %41,51 |
| optdigits | Varsayılan SVM %100,00 | %99,91 | -0,095 | %100,00 | %86,67 | %2,49 |
| pendigits | Varsayılan RF %99,80 | %99,64 | -0,158 | %100,00 | %94,33 | %2,15 |
| SpamBase | Varsayılan CatB %97,73 | %97,86 | +0,129 | %96,53 | %90,01 | %37,21 |

Kontrol eşiği: dört görevin eşit ağırlıklı AP artışı≥1 puan, her görevde olumlu fark, koşullu bootstrap alt ucu>0. Gerçekleşen makro fark -0,941 puan; aralık -2,319…-0,101. Başarısız sonuç sonradan yeniden tanımlanmadı. Optdigits varsayılan SVM'nin AP'si %100; bu mevcut karşılaştırmada AP açısından iyileştirilemez.

## Tekrar başına yakalananlar ve kaçırmalar

Her görevde aynı test kayıtları tekrar kullanılır; satırlardaki TP/FP/FN sayıları toplanmaz.

| Veri | Tohum | Seçilen | Test / pozitif | TP | FP | FN | Precision | Recall |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Ionosphere | 1 | Sabit SVM | 106 / 38 | 36 | 6 | 2 | %85,71 | %94,74 |
| Ionosphere | 2 | Sabit SVM | 106 / 38 | 36 | 6 | 2 | %85,71 | %94,74 |
| Ionosphere | 3 | Sabit ExtraTrees | 106 / 38 | 38 | 10 | 0 | %79,17 | %100,00 |
| optdigits | 1 | Sabit SVM | 1565 / 45 | 39 | 0 | 6 | %100,00 | %86,67 |
| optdigits | 2 | Sabit SVM | 1565 / 45 | 39 | 0 | 6 | %100,00 | %86,67 |
| optdigits | 3 | Sabit SVM | 1565 / 45 | 39 | 0 | 6 | %100,00 | %86,67 |
| pendigits | 1 | Sabit SVM | 2061 / 47 | 46 | 0 | 1 | %100,00 | %97,87 |
| pendigits | 2 | Sabit ExtraTrees | 2061 / 47 | 41 | 0 | 6 | %100,00 | %87,23 |
| pendigits | 3 | Sabit SVM | 2061 / 47 | 46 | 0 | 1 | %100,00 | %97,87 |
| SpamBase | 1 | Sabit LightGBM | 1263 / 504 | 450 | 15 | 54 | %96,77 | %89,29 |
| SpamBase | 2 | Sabit LightGBM | 1263 / 504 | 453 | 16 | 51 | %96,59 | %89,88 |
| SpamBase | 3 | Sabit CatBoost | 1263 / 504 | 458 | 18 | 46 | %96,22 | %90,87 |

- Optdigits: her tohumda45 pozitiften39'u bulundu,6'sı kaçtı; yanlış alarm0. Yüksek AP ve %100 precision, %90 recall anlamına gelmedi.
- Pendigits: iki tohum47 pozitiften46'sını, diğer tohum41'ini buldu. Hiç yanlış alarm yok; fakat2. tohum recall %87,23.
- SpamBase: model tohumlarının recall'u %89,29, %89,88, %90,87. Ortalama %90,01, tüm tohumların hedefi sağlaması değildir.
- Ionosphere:106 testte yalnız38 pozitif var. Seçilen üye ilk iki tohumda SVM, üçüncüde ExtraTrees. Ana AP %93,82; varsayılan LightGBM %97,46. Aile seçiminin küçük örneklemde kararlılığı halen sorundur.

## Bütün yöntemler

| Veri | Yöntem | AP | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|
| Ionosphere | Varsayılan RF | %96,18 | %76,25 | %98,25 | %85,84 |
| Ionosphere | Varsayılan LGB | %97,46 | %69,09 | %100,00 | %81,72 |
| Ionosphere | Varsayılan XGB | %94,68 | %78,26 | %94,74 | %85,71 |
| Ionosphere | Varsayılan CatB | %94,64 | %82,85 | %97,37 | %89,52 |
| Ionosphere | Varsayılan SVM | %96,11 | %89,47 | %89,47 | %89,47 |
| Ionosphere | Sabit CatBoost | %93,37 | %73,36 | %98,25 | %83,96 |
| Ionosphere | Sabit LightGBM | %98,17 | %85,64 | %99,12 | %91,88 |
| Ionosphere | Sabit ExtraTrees | %96,88 | %79,19 | %100,00 | %88,38 |
| Ionosphere | Sabit SVM | %92,33 | %85,71 | %94,74 | %90,00 |
| Ionosphere | Önceden seçilen ana politika | %93,82 | %83,53 | %96,49 | %89,46 |
| Ionosphere | Sabit ortalama | %96,50 | %82,35 | %98,25 | %89,60 |
| Ionosphere | Sabit stacking | %96,18 | %81,95 | %95,61 | %88,26 |
| optdigits | Varsayılan RF | %99,21 | %100,00 | %88,15 | %93,70 |
| optdigits | Varsayılan LGB | %99,86 | %100,00 | %86,67 | %92,86 |
| optdigits | Varsayılan XGB | %97,34 | %97,44 | %84,44 | %90,48 |
| optdigits | Varsayılan CatB | %99,81 | %100,00 | %86,67 | %92,86 |
| optdigits | Varsayılan SVM | %100,00 | %100,00 | %88,89 | %94,12 |
| optdigits | Sabit CatBoost | %99,63 | %100,00 | %86,67 | %92,86 |
| optdigits | Sabit LightGBM | %99,91 | %100,00 | %85,93 | %92,43 |
| optdigits | Sabit ExtraTrees | %100,00 | %100,00 | %90,37 | %94,94 |
| optdigits | Sabit SVM | %99,91 | %100,00 | %86,67 | %92,86 |
| optdigits | Önceden seçilen ana politika | %99,91 | %100,00 | %86,67 | %92,86 |
| optdigits | Sabit ortalama | %99,97 | %100,00 | %85,93 | %92,43 |
| optdigits | Sabit stacking | %99,95 | %100,00 | %86,67 | %92,86 |
| pendigits | Varsayılan RF | %99,80 | %100,00 | %88,65 | %93,97 |
| pendigits | Varsayılan LGB | %99,28 | %97,83 | %95,74 | %96,77 |
| pendigits | Varsayılan XGB | %97,63 | %100,00 | %80,85 | %89,41 |
| pendigits | Varsayılan CatB | %99,77 | %100,00 | %91,49 | %95,56 |
| pendigits | Varsayılan SVM | %98,31 | %100,00 | %93,62 | %96,70 |
| pendigits | Sabit CatBoost | %99,77 | %100,00 | %85,82 | %92,36 |
| pendigits | Sabit LightGBM | %98,90 | %100,00 | %87,94 | %93,58 |
| pendigits | Sabit ExtraTrees | %99,85 | %100,00 | %87,94 | %93,58 |
| pendigits | Sabit SVM | %99,54 | %100,00 | %97,87 | %98,92 |
| pendigits | Önceden seçilen ana politika | %99,64 | %100,00 | %94,33 | %97,01 |
| pendigits | Sabit ortalama | %99,77 | %100,00 | %88,65 | %93,98 |
| pendigits | Sabit stacking | %99,77 | %100,00 | %88,65 | %93,98 |
| SpamBase | Varsayılan RF | %97,48 | %94,75 | %89,48 | %92,04 |
| SpamBase | Varsayılan LGB | %97,49 | %96,01 | %90,67 | %93,27 |
| SpamBase | Varsayılan XGB | %97,14 | %95,61 | %90,67 | %93,08 |
| SpamBase | Varsayılan CatB | %97,73 | %96,35 | %89,15 | %92,61 |
| SpamBase | Varsayılan SVM | %96,03 | %91,47 | %91,47 | %91,47 |
| SpamBase | Sabit CatBoost | %97,82 | %96,33 | %90,15 | %93,13 |
| SpamBase | Sabit LightGBM | %97,91 | %96,71 | %89,29 | %92,85 |
| SpamBase | Sabit ExtraTrees | %97,50 | %94,85 | %90,08 | %92,40 |
| SpamBase | Sabit SVM | %96,38 | %92,35 | %91,07 | %91,71 |
| SpamBase | Önceden seçilen ana politika | %97,86 | %96,53 | %90,01 | %93,15 |
| SpamBase | Sabit ortalama | %98,08 | %95,94 | %90,61 | %93,20 |
| SpamBase | Sabit stacking | %98,10 | %96,11 | %91,60 | %93,80 |

## Süre, belirsizlik ve kaynak sınırları

- Toplam348 temel fit ve12 meta fit; ortak üyeler yeniden kullanıldı. Gerçek eğitim/doğrulama tahmin süresi341,47 saniye. SVC dahili probability fitleri temel sayıya dahil değildir.
- Ana politikanın24 fit iş akışı dört üyenin OOF ve tam eğitimlerini içerir; tek varsayılana eşit CPU maliyeti değildir. Optimize dağıtım20 OOF +1 seçilen model refiti kullanabilir. Gerçek süreler yöntem/tohum başına raporda.
- Koşullu bootstrap1000, aynı kaynak girdi grubuna model tohumları arasında aynı ağırlık verir; her görevde en güçlü varsayılan aile yeniden seçilir. Sabit dört göreve ve eğitilmiş modellere koşulludur; yeniden eğitim belirsizliği veya tüm görevlerin evrenine çıkarım içermez.
- Başarı beş varsayılan ailenin aynı yeni bölümlerde yeniden çalıştırılmasıyla kıyaslandı. Makaledeki farklı ayrım/etiket bütçesi/tarihî runtime veya güncel bütün literatüre üstünlük iddiası yoktur.
- Genel, tam etiketli benchmark sınıflarıdır. Rakam/radar/spam sınıfı etiketi şirket satın alma usulsüzlüğü değildir; gerçek şirket aktarımı veya etiketsiz öğrenme başarısı gösterilmedi.
- Kaynaklar bu sürümde ilk kez ölçüldü; bundan sonra görülmüş testlerdir. Yeni aile, hiperparametre veya eşik geliştirmesi yeni sürüm ve açık geliştirme kaydı gerektirir; bu testler yeniden kör diye sunulamaz.
- Eski kontrol/literatür/SynB2B deneyleri ve sayıları değiştirilmedi. Yeni ekran birinci bölümde, önceki çalışmalar aşağıda korunur.

## Sonraki teknik karar

Varsayılanlara genel üstünlük hedefi sağlanmadığından ana politikayı evrensel kazanan olarak seçmiyoruz. Sonraki geliştirme soruları: küçük eğitimde aile seçimini daha kararlı kılmak, güçlü varsayılanları da aday havuzuna katmak, az pozitifli doğrulamada recall eşiği belirsizliğini ölçmek. Bunlar bu sonuçlara göre başlayan yeni geliştirmelerdir; sonraki bağımsız doğrulama ayrı kaynak/bölüm tasarımı gerektirir. LLM açıklama katmanı bu ölçüm sorunlarını çözmez.

## Çalıştırma ve kanıtlar

```powershell
.\.venv\Scripts\python.exe -X utf8 -m prospective_benchmark.pipeline --phase fit
.\.venv\Scripts\python.exe -X utf8 -m prospective_benchmark.pipeline --phase evaluate
.\run_web.ps1 -Rebuild
```

Tamamlanmış paket yeniden eğitilmez, doğrulanır. API yalnız kayıtlı dosya bütünlüğünü doğrular; veri indirme/eğitim başlatmaz. Bozuk/eksik paket503, yanlış sürüm arayüzde gizlenir. Ham veri/ağırlık/tahmin satırları Git'te yok; plan, freeze, manifest, rapor ve12 fit özeti Git'tedir.

[Ekran](http://127.0.0.1:8000/karsilastirmalar) · [Toplu sonuçlar](benchmarks/adbench_prospective_v1/report.json) · [Plan](PROSPECTIVE_PLAN_2026-10-18.md) · [Resmî veri kataloğu](https://github.com/Minqi824/ADBench).
