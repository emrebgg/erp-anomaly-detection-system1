# ERPsim V6 · Grup ayrımlı iç içe doğrulama

## Amaç ve başarı ölçütü

Bu deney, önceki rastgele belge katlarının ve aynı OOF skorlarıyla model/eşik seçiminin yarattığı iyimserliği azaltır. Hedef precision ve recall'ın birlikte en az %90 olmasıdır; hedef karşılanmazsa karşılanmış gibi sunulmaz. Önceki deneyler ve toplantı varsayılanı değiştirilmez.

Kaynak, yayıncı senaryo etiketli **SAP ERPsim GAME simülasyonu**. Geliştirmede `normal_2`, `fraud_1`, `fraud_2` koşularındaki 108.545 satır, 32.558 belge ve yalnız 18 pozitif belge bulunur. Veri önceki çalışmalarda görülmüştür; yeni protokol yeni kör test sağlamaz. Bu deney `fraud_3` veya `normal_1` satırlarını, etiketlerini ya da sonuç dosyalarını okumaz.

## Grup imzası

İmza yalnız izin verilen ham kaynak alanlarından kurulur: kategorik değer kümeleri, satır sayısı, sayısal alanların ve önceden tanımlı satır içi oran/log dönüşümlerinin min/max/ortalama/standart sapmaları. Etiket, senaryo, belge/satır kimliği, zaman, koşu adı ve öğrenilmiş referans istatistikleri imzaya katılmaz. Kimlik yalnız belgenin satırlarını toplamak için kullanılır. Kaynak satırları aynı deterministik sırada azaltılır; eksik değerler ve işaretli sıfırlar açıkça normalleştirilir, parasal değerler yuvarlanmaz. Aynı SHA-256 için farklı kanonik içerik varsa işlem reddedilir.

Bu, belge özetlerine göre ihtiyatlı bir eşitlik grubudur. Her yakın benzerliği, aynı şirket/katılımcı ilişkisini veya eğitim referansına göre eşit dönüşümü yakalama garantisi yoktur. Grup sınırları etiketlerden bağımsızdır; grupların katlara dağılımı sınıf oranını korumak için etiketleri kullanır. Çelişkili etiketli gruplar gizlenmez veya çıkarılmaz; sayıları raporlanır.

## İç içe değerlendirme

Tohum **42**, dış kat sayısı **3**, iç kat sayısı **2**. `StratifiedGroupKFold` aynı imza grubunu aynı tarafta tutar. Her iç/dış ayrımda tüm belgelerin kapsanması, grup kesişiminin boş olması ve iki sınıfın da eğitim/doğrulamada bulunması ayrıca denetlenir. Uygun ayrım oluşmazsa rastgele belge ayrımına dönülmez ve farklı tohum aranmaz.

Her dış katta şu sıra uygulanır:

1. Dış doğrulama gruplarını tamamen dışarıda tutun.
2. Dış eğitimi iki iç grup katına ayırın. Her katta ekonomik referansları yalnız eğitim tarafındaki tamamen negatif belgelerle yeniden kurun.
3. Sabit dört adayın iç OOF skorlarından model ve eşik seçin. Önce birlikte %90 precision/recall ve en az üç TP; bu yoksa maksimum F1. Eşitlikte AP, precision ve ad kullanılır. Eşik eşitliğinde precision, ardından daha yüksek eşik tercih edilir.
4. Seçimi dosyaya kaydedin. Adayları dış eğitimde yeniden eğitip dış belgeleri skorlayın; seçilmiş model/eşik çiftinin kararlarını ana değerlendirmeye alın.

Her belge ana değerlendirmeye **bir kez**, o belgenin dış kat etiketleriyle seçilmemiş model/eşik kararıyla katılır. Dış katların modelleri ve eşikleri farklı olabilir. Ana toplam TP/FP/FN/TN, precision, recall, F1 ve pozitif grup yakalama oranıdır. AP her dış katta ayrı gösterilir; farklı seçilmiş modellerin skorları birleştirilerek ana AP hesaplanmaz.

Özellik etkisini aynı ayrımlarda incelemek için dört sabit adayın her biri ayrıca raporlanır: her adayın dış kat kararı, yalnız o dış eğitimin iç OOF'sinde seçilen kendi eşiğiyle üretilir. Bu aday sonuçları görüldükten sonra en iyisini ana nested sonuç diye seçmek yapılmaz.

Son kullanım için tüm adayların dış OOF skorlarından ayrıca model/eşik seçilir ve tüm geliştirme verisinde dört final model eğitilir. **Bu son seçim ölçümü seçim yanlılığı taşır; ana nested sonuç değildir.** Dış etiketlere göre nihai model seçimi geçmiş dış değerlendirme kararlarını değiştirmez. Toplam 40 sınıflandırıcı ve 10 ayrı normal referansı kurulması planlanır.

Yöntem dayanağı: [scikit-learn grup doğrulaması](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-iterators-for-grouped-data), [StratifiedGroupKFold](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html), [iç içe doğrulama ve seçim iyimserliği](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html).

## Sabit adaylar ve yeni muhasebe özellikleri

| Aday | Kaynak özellikleri | Belge içi ilişkiler | Sabit öğrenici |
|---|---|---|---|
| `source_cb_sqrt` | Var | Yok; karşılaştırma tabanı | V5 CatBoost SqrtBalanced |
| `relation_cb_sqrt` | Var | Var | Aynı CatBoost SqrtBalanced |
| `relation_cb_balanced` | Var | Var | V5 CatBoost Balanced |
| `relation_lgb_balanced` | Var | Var | V5 LightGBM Balanced |

350 ağaçlı V5 parametreleri korunur; hiperparametre veya tohum araması, negatif azaltma, erken durdurma ve olasılık kalibrasyonu yapılmaz. Her katın kategori sözlüğü yalnız kendi eğitiminden kurulur. Sayısal eksikler NaN olarak kalır.

Yeni ilişkiler tek belgenin satırlarından hesaplanır, öğrenilmiş veya belgeler arası referans içermez. Tutarlı `(belge, Position)` birleşim tekrarları parasal toplamlarda bir kez sayılır. Çelişkili pozisyonlar ve eksik pozisyon anahtarları parasal toplamlara girmez; kapsam özellikleri bunu gösterir. Eksik/çelişkili belgelerde tam denge oranı verilmez. SAP `S/H` borç/alacak yönleri kullanılır; rol içindeki bilinmeyen yön veya eksik tutar, rolün alt toplamlarını eksik bırakır. Doğrulanmamış negatif kayıt/ters kayıt geleneği için yönlü yerel toplamlar verilmez. Kur farkı ve belge para birimi tutarlılığı kaynakta para birimi anahtarı bulunmadığı için doğrulanmaz.

Aynı belgedeki aynı malzeme ve giriş birimine sahip satırlar arasında fiyat dağılımı incelenir; farklı birimlerde miktarlar toplanmaz. Kategori kodları tutar gibi yorumlanmaz. Oran sapması tek başına hile veya mevzuat ihlali değildir. [SAP borç/alacak gösterimi](https://help.sap.com/docs/SAP_ERP/85f182df88b14367b79c5e809c5c6e8d/f16bd0531d8b4208e10000000a174cb4.html?version=6.18.latest).

## Çalıştırma ve yeniden üretme

```powershell
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_grouped_v6 --output outputs/erpsim_grouped_v6_complete
```

Plan, kaynak/kod SHA-256 ve paket sürümleri eğitimden önce kaydedilir. Tamamlanan aşamaların referansları, eğitim/doğrulama girdileri ve modelleri hash ile izlenir. Model checkpoint'i kimlik/etiket/şemaya ek olarak tüm özellik değerlerini bağlar. Kısmi çalışmaya aynı plan/kod/kaynak ile devam edilir; değişmiş dosya veya kayıtsız kısmi model reddedilir. Tam paket manifest ile doğrulanır; sonraki çağrı yeniden eğitmez.

Yerel ilk çalışmada sekiz sınıflandırıcı tamamlandıktan sonra süreç durdu. Devam kontrolü, Parquet'ten geri okunan grup kimliklerinin `object` yerine pandas `StringDtype` olması nedeniyle eşitlik denetiminde durdu. İlk eğitim kodu ve kısmi paket değişmedi. `resume_grouped_v6` adaptörü yalnız bu depolama dtype karşılaştırmasını değer eşitliğine dönüştürür; bütün kayıtlı dosya byte'larını ve model girdisi hash'lerini yine kontrol eder. Sekiz modelin giriş hash'leri geri okunan veride aynı kaldı. Yeni plan adaptör kodunu, eski planı, checkpoint'i ve bütün eski dosyaların hash'lerini bağlar; devam paketi `outputs/erpsim_grouped_v6_complete` altındadır. Bu aynı deneyin sessizce değiştirilmesi veya yeni başarı ölçümü değildir; açıkça kaynak bağı kurulmuş devam onarımıdır.

Yalnız bu çalışma alanındaki korunmuş kısmi paket için devam komutu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.resume_grouped_v6
```

İlk kısmi paket yeni planın kaynak bağıdır; devam paketi korunurken silinmemelidir. Tamamlanmış paket için komut yalnız doğrular. Farklı kısmi koşular otomatik olarak birleştirilmez.

Ham kaynaklar, grupların belge eşlemeleri, model girdileri, etiketler ve ağırlıklar Git dışında tutulur. Aggregate metadata, tamamlanan deneye bağlı olarak ayrıca yayımlanabilir.

## Tamamlanan yerel sonuç · 15 Ekim 2026

40 sınıflandırıcı ve 10 normal referansı tamamlandı. 32.558 belgenin 18'i pozitif, 32.540'ı negatiftir; tüm negatifler değerlendirmede kaldı. 22.666 ham imza grubu ve 17 pozitif grup var; dış veya iç kat sınırını aşan grup yok. Ana nested sonuç **9 TP / 21 FP / 9 FN / 32.519 TN**, precision **%30**, recall **%50**, F1 **0,375**. Pozitif grupların **8/17'si (%47,06)** yakalandı. Her iki %90 hedefi karşılanmadı; `promotion_eligible=false`.

| Dış kat | TP | FP | FN | Precision | Recall | AP |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 4 | 16 | 2 | %20 | %66,67 | 0,2645 |
| 2 | 3 | 3 | 3 | %50 | %50 | 0,4917 |
| 3 | 2 | 2 | 4 | %50 | %33,33 | 0,4566 |

Bu daha sıkı protokol, V4/V5'in rastgele belge ayrımıyla doğrudan başarı sıralaması değildir. Model/eşik seçimini dış etiketlerden ayırmak ve benzer belgeleri aynı tarafta tutmak ölçüm iyimserliğini azaltır; yüksek başarı sağlanmış gibi sunulmaz. Ana nested ölçümde farklı dış modellerin skorları birleştirilerek AP hesaplanmaz.

Analiz kimliği: `173fbece7597a919f8c0c8d18fdab3ea88c28b8fe5d49d26aeff5f0e05ee7bbf`. [Aggregate metadata](docs/benchmarks/erpsim_grouped_v6_complete/report.json), [ekran](http://127.0.0.1:8000/grup-dogrulama). 40 kaydedilmiş modelin parametreleri, eğitim girdileri, dış/iç skorları; ham kaynak etiketleri, grup ayrımları ve bütünlük hatası davranışı dört yerel artifact testiyle doğrulandı.

## Yorum sınırları ve sonraki adım

18 pozitif belgeden güçlü bir genelleme garantisi çıkmaz. Grup korelasyonu, katlar arası farklar ve önceki geliştirme araştırması sürer. Belge Wilson aralıkları grup bağımsızlığını sağlamaz. Gerçek şirkete aktarım için bağımsız etiketli veri veya kör uzman değerlendirmesi gerekir. System 2/LLM bu deneyde yoktur.
