# ADBench controls V1: güçlü modeller, ablation ve recall

**Sonuç:** fault üzerinde stacking, ayarlanmış aile seçimini ve basit ortalamayı geçti; eğitimde seçilen sabit ExtraTrees üyesini geçmedi. PageBlocks ve Wilt ortalamalarında yüksek recall elde edildi; precision %90 altında. Bütün olumsuz sonuçlar korunur. Bu bir geliştirme kontrolüdür; yeni kör test veya yeni algoritma üstünlüğü iddiası değildir.

Önceki literatür V1 kodu, verileri, modelleri ve sayıları değişmedi. Yeni plan/kod test skorlarından önce `247702c` commitine kaydedildi. Dokuz bölümün bütün modelleri, seçimleri ve eşikleri tamamlanıp dondurulduktan sonra ayrı evaluate komutu çalıştırıldı.

## Protokol

- Kaynaklar: sabitlenmiş ADBench fault, PageBlocks, Wilt; üç tohum1/2/3. V1 ile aynı dış girdi grubu ayrımı.
- Dış %70 eğitim gruplarının %20'si yalnız eşik doğrulaması; yaklaşık %56 model eğitimi / %14 doğrulama / %30 test. Doğrulamada yeniden fit yapılmaz.
- Eğitim, doğrulama, test ve iç beş kat arasında aynı tam girdi grubu yok. Her iç kat kendi MinMax ölçekleyicisini öğrenir. SVM ayrıca kendi StandardScaler katmanını kullanır.
- Aynı sabit CatBoost, LightGBM, ExtraTrees, SVM modelleri: tek üye seçimi, eşit olasılık ortalaması ve OOF lojistik stacking.
- CatBoost ve LightGBM için dört sabit aday; seçim yalnız model eğitiminin beş grup katındaki birleştirilmiş OOF AP'sine göre. Sabit üye ve ayarlanmış aile seçimi de yalnız OOF AP ile.
- Ayrı doğrulamada recall≥%90 sağlayan en yüksek eşik; bağlı skorlar birlikte pozitif. AP eşikten bağımsız. Testte hedef recall garanti değildir.
- Karşılaştırma: önceden seçilen fault / stacking − eğitimde seçilen ayarlanmış aile. Bu, testte en iyi çıkan tek modele karşı üstünlük iddiası değildir.

## Gerçekleşen sonuçlar

Üç tohumun aritmetik ortalamaları; P, R ve F1 ayrı ayrı ortalanır. Test bölümleri örtüştüğü için kayıt/TP/FP sayıları birleştirilmez. Eşikler yalnız doğrulamada seçildi.

| Veri | Stacking AP | Precision | Recall | Sabit0,5 recall | İncelenen oran |
|---|---:|---:|---:|---:|---:|
| fault | %82,56 | %61,69 | %88,61 | %64,36 | %49,86 |
| PageBlocks | %93,69 | %83,42 | %94,12 | %84,53 | %10,67 |
| Wilt | %95,15 | %85,55 | %93,07 | %84,85 | %5,88 |

fault'ta recall artışı yüksek inceleme yüküyle geldi: ortalama kayıtların yaklaşık yarısı işaretleniyor. %90 precision / %90 recall hedefinin tüm görevlerde sağlandığı iddia edilemez. Wilt'in2. tohumunda stacking precision %73,53, recall %97,40; ortalama güçlü olsa da kararlılık sorunu var.

## Birleşim gerçekten katkı sağlıyor mu?

AP puanı farkları stacking − karşılaştırma. Aralıklar ortak kaynak girdi gruplarının eşleştirilmiş bootstrap1000 örneğine dayanır; modeller sabittir. Yeniden eğitim belirsizliği, çoklu karşılaştırma düzeltmesi ve bağımsız kör test çıkarımı içermez.

| Veri | Karşılaştırma | AP farkı | %95 koşullu aralık |
|---|---|---:|---:|
| fault | OOF ile seçilen tek üye | -0,150 | -0,698 … +0,350 |
| fault | Aynı üyelerin ortalaması | +1,926 | +1,072 … +2,836 |
| fault | OOF ile seçilen ayarlanmış aile | +2,015 | +0,889 … +3,240 |
| PageBlocks | OOF ile seçilen tek üye | +0,420 | -0,412 … +1,328 |
| PageBlocks | Aynı üyelerin ortalaması | +0,080 | -0,068 … +0,238 |
| PageBlocks | OOF ile seçilen ayarlanmış aile | +0,534 | -0,702 … +1,699 |
| Wilt | OOF ile seçilen tek üye | +0,170 | -0,918 … +1,228 |
| Wilt | Aynı üyelerin ortalaması | +0,191 | -0,146 … +0,536 |
| Wilt | OOF ile seçilen ayarlanmış aile | +1,089 | -0,165 … +2,539 |

fault: üç tohumda da OOF ile ExtraTrees seçildi; AP %82,71, stacking %82,56. Ayarlanmış CatBoost'un %80,55 AP'si bu daha güçlü sabit üyeyi geçemedi. Dolayısıyla yalnız ayarlanmış aileye karşı +2,02 puan farkını seçerek genel üstünlük iddia etmek yanlış olur. PageBlocks ve Wilt'te ek katkı küçük/belirsiz.

## Bütün yöntemler

| Veri | Yöntem | AP | Precision | Recall | F1 | İncelenen oran |
|---|---|---:|---:|---:|---:|---:|
| fault | Sabit CatBoost | %79,86 | %58,93 | %87,29 | %70,35 | %51,34 |
| fault | Sabit LightGBM | %78,36 | %57,19 | %86,96 | %68,80 | %53,06 |
| fault | Sabit ExtraTrees | %82,71 | %61,93 | %87,95 | %72,66 | %49,23 |
| fault | Sabit SVM | %72,45 | %45,73 | %89,44 | %60,48 | %67,92 |
| fault | OOF ile seçilen tek üye | %82,71 | %61,93 | %87,95 | %72,66 | %49,23 |
| fault | Ayarlanmış CatBoost | %80,55 | %59,28 | %86,47 | %70,23 | %50,66 |
| fault | Ayarlanmış LightGBM | %79,50 | %57,19 | %86,80 | %68,87 | %52,72 |
| fault | OOF ile seçilen ayarlanmış aile | %80,55 | %59,28 | %86,47 | %70,23 | %50,66 |
| fault | Aynı üyelerin ortalaması | %80,64 | %60,98 | %85,81 | %71,24 | %48,83 |
| fault | Aynı üyelerin stacking modeli | %82,56 | %61,69 | %88,61 | %72,69 | %49,86 |
| PageBlocks | Sabit CatBoost | %93,63 | %82,67 | %92,81 | %87,39 | %10,63 |
| PageBlocks | Sabit LightGBM | %93,10 | %81,52 | %91,72 | %86,27 | %10,65 |
| PageBlocks | Sabit ExtraTrees | %93,79 | %83,70 | %93,03 | %88,10 | %10,51 |
| PageBlocks | Sabit SVM | %89,89 | %72,18 | %93,25 | %81,37 | %12,22 |
| PageBlocks | OOF ile seçilen tek üye | %93,27 | %83,15 | %93,90 | %88,14 | %10,69 |
| PageBlocks | Ayarlanmış CatBoost | %93,41 | %83,45 | %92,81 | %87,84 | %10,53 |
| PageBlocks | Ayarlanmış LightGBM | %93,28 | %81,12 | %92,81 | %86,51 | %10,84 |
| PageBlocks | OOF ile seçilen ayarlanmış aile | %93,15 | %82,76 | %93,46 | %87,74 | %10,69 |
| PageBlocks | Aynı üyelerin ortalaması | %93,61 | %83,16 | %94,55 | %88,48 | %10,75 |
| PageBlocks | Aynı üyelerin stacking modeli | %93,69 | %83,42 | %94,12 | %88,43 | %10,67 |
| Wilt | Sabit CatBoost | %93,93 | %85,48 | %91,77 | %88,41 | %5,74 |
| Wilt | Sabit LightGBM | %92,90 | %75,29 | %93,07 | %82,76 | %6,73 |
| Wilt | Sabit ExtraTrees | %94,53 | %78,99 | %93,94 | %85,14 | %6,52 |
| Wilt | Sabit SVM | %94,98 | %86,43 | %92,64 | %89,39 | %5,72 |
| Wilt | OOF ile seçilen tek üye | %94,98 | %86,43 | %92,64 | %89,39 | %5,72 |
| Wilt | Ayarlanmış CatBoost | %94,06 | %87,45 | %92,21 | %89,60 | %5,65 |
| Wilt | Ayarlanmış LightGBM | %93,29 | %73,44 | %94,81 | %82,49 | %6,96 |
| Wilt | OOF ile seçilen ayarlanmış aile | %94,06 | %87,45 | %92,21 | %89,60 | %5,65 |
| Wilt | Aynı üyelerin ortalaması | %94,96 | %84,25 | %93,07 | %87,93 | %5,99 |
| Wilt | Aynı üyelerin stacking modeli | %95,15 | %85,55 | %93,07 | %88,74 | %5,88 |

## Maliyet ve denetlenebilirlik

- Ayarlanmış aile: 4aday × 5kat + seçilen modelin tam eğitimi =21 temel fit; aile başına tavan24. Stacking24 temel +1 meta fit. İki ayarlanmış aile arasından seçen daha güçlü kontrol42 temel fit kullanır.
- Bu **eşit CPU/duvar saati bütçesi değildir**; model sayısı sınırlandırılmıştır. Aile maliyetleri ve gerçek süreler raporda. SVC dahili probability fitleri temel fit sayısında yoktur.
- Sabit üyenin6 fiti,5 kat OOF denetimi ve tam fitini içerir. Seçilen tek üye için24 fit, dört tam modelin ortak ablation akışındaki maliyetidir; asgari dağıtım maliyeti değildir.
- Gerçek çalışmada ortak ağırlıklar ve OOF tahminleri yeniden kullanılmaktadır. Dokuz bölümün toplamı **502 temel fit**, eğitim ve doğrulama tahmin süresi yaklaşık **887,54 saniye**; daha sonra yalnız test tahmini/ölçümü. Süreler bu makinenin yükünden etkilenir.
- `plan.json`, `freeze.json`, `manifest.json`, `report.json` ve dokuz `*.fit.json` toplu kayıtları Git'tedir. Ham veri, tahmin satırları ve ağırlıklar Git'e eklenmez. Kod, kaynak, model, eşik seçimleri ve sonuç dosyaları SHA-256 ile bağlanır.

## Kapsam sınırları ve sonraki karar

- Bu kaynaklar ve dış testler önceki deneyde görülmüştür. Yeni sonuçlar geliştirme kontrolüdür, bağımsız doğrulama değildir. Yeni eğitim büyüklüğü farklı olduğu için önceki %87,11 AP veya makale tablosuyla doğrudan yarış yapılmaz.
- fault etiketi UCI'deki Other_Faults kusur sınıfına eşittir; negatifler de diğer kusur türleridir. Sağlam/kusurlu levha veya satın alma hilesi ayrımı değildir. [Etiket ve özellik denetimi](FAULT_LABEL_AUDIT.md).
- Etiketli öğrenmedir. Şirket kayıtları, bütün ERP anomalileri veya etiketsiz öğrenmede gerçek precision/recall kanıtı değildir. Anomali oranları üretimde farklı olabilir.
- Sonraki doğrulamada: daha önce kullanılmamış kaynakları test açılmadan belirle; sabit üye seçimini, basit ortalamayı ve stacking'i birlikte koru; model/eşik seçimini eğitim-doğrulamada tut; bütün sonuçları ve gerçek süreleri raporla. Stacking'i zorunlu kazanan kabul etme.

## Tekrar çalıştırma

```powershell
.\.venv\Scripts\python.exe -X utf8 -m benchmark_controls.pipeline --phase fit
.\.venv\Scripts\python.exe -X utf8 -m benchmark_controls.pipeline --phase evaluate
.\run_web.ps1 -Rebuild
```

Tamamlanmış paket varsa yeniden eğitim yerine bütünlük doğrulanır. Plan/kod değişmişse mevcut çıktı korunarak hata verilir; yeni deney ayrı sürüm gerektirir. API hiçbir eğitim veya veri indirmesi başlatmaz.

[Deney ekranı](http://127.0.0.1:8000/karsilastirmalar) · [Bütün sonuçlar](benchmarks/adbench_controls_v1/report.json) · [Eğitim öncesi plan](CONTROLS_PLAN_2026-10-18.md) · [Eşik ayarı için resmî yöntem dayanağı](https://scikit-learn.org/stable/modules/classification_threshold.html).
