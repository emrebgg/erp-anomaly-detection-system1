# ERPsim geniş kaynak ve hesap bağlamı — v3

System 1 pilotu, yayıncının etiketlediği SAP ERPsim muhasebe belgelerindeki anomali senaryolarını inceler. [Yayıncı veri sayfası](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/) ve [araştırma makalesi](https://arxiv.org/abs/2206.04460) kaynak kökenini açıklar. Bunlar oyun simülasyonunda oluşturulmuş kayıtlardır; gerçek bir şirketin bağımsız denetçi etiketleri değildir. Türk mevzuatı ve System 2 bu deneyin başarı ölçümüne dahil değildir.

## Neden ayrı bir deney?

[Hesap bağlamlı v2](ERP_SIM_ACCOUNT_V2.md), önceki güçlü modelin OOF F1 ve doğru tespit sayısını geçemedi. Yeni v3, önceki ekonomik özelliklerin daha geniş kaynak alanlarını hesap bağlamıyla birlikte karşılaştırır. Dört öğrenici ve altı aday, geliştirme verisinden belirlenen sabit protokolle eğitilir. Stres koşusu sonuçlarından model veya eşik seçilmez. Önceki bütün deneyler korunur.

## Veri ve hedef

Geliştirme: `normal_2`, `fraud_1`, `fraud_2`, toplam **108.545 kaynak satırı / 32.558 belge / 74 pozitif satır / 18 pozitif belge**. Üç katlı ayrım bütün belgeyi aynı katta tutar; tohum 42'dir. Belge kimliği koşu adıyla birlikte oluşturulur. Negatifler eğitim veya ölçümde azaltılmaz. Aynı koşuların belgeleri katlara dağıldığından bu değerlendirme bağımsız şirket veya bağımsız koşu genellemesini ölçmez.

Belge, en az bir kaynak satırında yayıncının pozitif etiketi varsa pozitif kabul edilir. Satır öğrenicileri yayıncının satır etiketleriyle eğitilir; belge hedefi bütün satırlara kopyalanmaz. Belge alarmı her satırın hileli olduğu anlamına gelmez.

`fraud_3` **37.407 satır / 10.207 belge / 86 pozitif satır / 14 pozitif belge** içerir. Önceki çalışmalarda görülmüştür; yeni kör test değildir. `normal_1` **54.677 satır / 17.087 negatif belge** içerir ve geliştirmedeki `fraud_1` ile aynı katılımcı grubundandır. Beş koşuda toplam **200.629 kaynak satırı** bulunur.

## Girdiler ve öğreniciler

Kaynağın 42 nominal kategorisi ve 10 sayısal alanı açık beyaz listeyle alınır. Ekonomik oranlar, normal medyan/MAD referansları ve belge içi dağılımlar sonucunda **124 satır / 412 belge girdisi** oluşur. v2 hesap bağlamının sayısal özellikleri eklenince **187 satır / 622 belge girdisi** oluşur. Beş hesap kategorisi zaten kaynak şemasında bulunduğundan ikinci kez eklenmez.

Etiket, koşu adı, belge/satır kimliği ve kaynak sıra numarası model girdisi değildir. Satıcı, malzeme ve hesap kodları nominal kategori olarak korunur. Bu kimliklerle öğrenilmiş davranışın başka şirket veya yeni kimliklere aktarımı doğrulanmamıştır. Kaynak belge özetleri birleşmiş satırların dağılımıdır; finansal kayıt tekilleştirmesi veya parasal maruziyet hesabı değildir. Tam belge bağlamı kullanılır; tamamlanmamış belgede anlık tespit ölçülmemiştir.

Normal referanslar yalnız ilgili katın tamamen negatif eğitim belgelerinden öğrenilir. Pozitif belgenin negatif etiketli kardeş satırları da referans eğitimine alınmaz. Hesap bağlamındaki destek farklı belge sayısıyla ölçülür; eski kaynak ekonomik referansının desteği kaynak satırı sayısıdır. Ekonomik sapma tek başına hile veya mevzuat ihlali kanıtı değildir.

| Öğrenici | Girdi | Sabit adaylar |
|---|---|---|
| `doc_source_cb` | 412 belge özelliği | Belge olasılığı |
| `doc_source_account_cb` | 622 belge özelliği | Belge olasılığı |
| `row_source_cb` | 124 satır özelliği | En yüksek satır, en yüksek iki satır ortalaması |
| `row_source_account_cb` | 187 satır özelliği | En yüksek satır, en yüksek iki satır ortalaması |

CatBoost CPU'da çalışır: 350 ağaç, derinlik 5, öğrenme hızı 0,06, L2 8, `SqrtBalanced`, tohum 42, iki iş parçacığı. Kategoriler doğal kategorik girdidir. Sayısal eksikler belge özetleme bittikten sonra eski güçlü modelin `-999999` işaretiyle temsil edilir. Bu tercih bir doğruluk garantisi değildir; aynı protokolde ayrıca karşılaştırılır.

## Model seçimi ve bütünlük

Her adayın eşiği OOF geliştirme skorlarından seçilir: birlikte precision/recall en az %90 ve en az üç TP sağlayan noktalar varsa bunlardan, yoksa en yüksek F1 noktasından. Eşitlikte precision ve eşik kullanılır. Aday seçimi hedefin sağlanması, F1, AP, precision ve ad sırasına dayanır. OOF hem model hem eşik seçiminde kullanıldığı için bağımsız başarı ölçümü değildir.

Karşılaştırma kapısı yalnız geliştirme OOF değerlerini kullanır: seçilen adayın F1, AP ve TP değerleri önceki güçlü modelden düşük olmamalıdır. Bu bir üretim sertifikası değildir. Son modeller, eşikler, geliştirme dosyaları ve kod/kaynak özetleri `freeze.json` içine kaydedildikten sonra stres koşuları puanlanır.

İlk v3 eğitimi kesildi. `outputs/erpsim_source_v3/` değişmeden korunur; devamı `outputs/erpsim_source_v3_complete/` altında ayrı kimlik alır. Devam aracı kaynak/kod, belge katları, hedefler, şema ve eğitim sayılarının uyumunu kontrol eder. Her katın normal referansları aynı kaynaklardan yeniden öğrenilir; mevcut sınıflandırıcıların byte'ları kopyalanır, eksik ve nihai sınıflandırıcılar aynı ayarlarla eğitilir. Kısmi dosyaların başlangıç özetleri devamın izidir; ilk eğitimin önceden imzalanmış model kaydı değildir. Bu nedenle ek yeniden eğitim kontrolü, bütün katların sınıflandırıcılarını geliştirme verisinden bağımsız yeniden fit ederek kayıtlı OOF olasılıklarıyla karşılaştırır. Bu kontrol stres sonuçlarına veya yeni model seçimine başvurmaz.

Sunucu dosya, kod, kaynak, model ve kimlik özetlerini doğrular. Raporun adayları, şemaları, geliştirme sonuçları ve devam bilgisi dondurma kaydıyla eşleşmelidir. Kaynak etiketlerinden belge hedefi; tahminlerden TP/FP/FN/TN, precision, recall, F1 ve AP ayrıca yeniden hesaplanır. Bozuk veya eksik sürümden başka modele sessiz dönüş yapılmaz.

## Tekrar üretim ve demo

Temiz klonda CPU bağımlılıklarını kurduktan sonra:

```powershell
.\.venv\Scripts\python.exe -X utf8 prepare_erpsim_account.py
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v2
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v3 --output outputs/erpsim_source_v3_complete
.\run_web.ps1 -Rebuild
# http://127.0.0.1:8000/etiketli-erpsim?version=v3
```

Hazırlama, yayıncı arşivini indirip yerel SHA-256 sabiti ve arşiv içeriğiyle doğrular; yayıncı tarafından duyurulmuş SHA iddiası yoktur. Eski karşılaştırmanın üç metadata dosyası Git'te bulunur. Bunlar eski v1 model paketini kurmaz. v3 ayrıca yeni v2'nin geliştirme planı/OOF çıktısını girdi olarak bağlar. Ham veri, etiket satırları, tahminler ve model ağırlıkları Git dışındadır. Yayıncı veri lisansı varmış gibi yeniden dağıtım yapılmaz.

Bu çalışma alanındaki kesilmiş deneyi sürdürme ve tamamlanan sonucu denetleme:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.resume_v3 --partial outputs/erpsim_source_v3 --output outputs/erpsim_source_v3_complete
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.audit_v3
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests/test_erpsim_source_artifacts_v3.py
cd web
npm run smoke:erpsim-account -- http://127.0.0.1:8000
```

Devam komutu temiz klon için gerekli değildir. Tamamlanan bir çıktıya giriş yeniden eğitmek yerine bütünlüğü doğrular. Yarım çıktıyı üzerine yazmayın; yöntem değişikliği ayrı kod ve deney sürümü gerektirir. Bağımsız fit kontrolü ek eğitim süresi ister ve deney dosyalarını değiştirmez.

Demo sırası: geliştirme kıyasını açın, sonra seçili modelin bir TP, bir FP ve bir FN belgesini kaynak satırlarıyla gösterin. Satır adayında maksimum veya iki satır ortalaması kuralını ve katkı veren kayıt kimliklerini inceleyin. Gösterilen model girdileri nedensel açıklama değildir. Sürüm/model filtresi deneyin seçilen modelini veya eşiğini değiştirmez. API `version=v1|v2|v3` ile aynı sürümün rapor/örnek/kanıtını sunar. Varsayılan sürüm v1 kalır; v3 bağlantısı araştırma karşılaştırmasını açar.

## Tamamlanan sonuçlar

Analiz kimliği: `8f230aa7174b78ddc290404b8c70c8c7986ffa81ad058dc70a805d2efa4d64fc`. OOF seçimi `doc_source_cb`. Kabul kapısı **geçmedi**: OOF F1 0,5405 → 0,6154 ve TP 10 → 12 arttı; AP 0,4173 → 0,3926 azaldı. Önceden belirlenen üç koşul birlikte sağlanmadığından varsayılan v1 korunur. Precision ve recall birlikte %90 hedefi hiçbir adayda sağlanmadı.


### OOF geliştirme · 32.558 belge / 18 pozitif

| Aday | Precision | Recall | F1 | AP | TP / FP / FN / TN |
|---|---:|---:|---:|---:|---:|
| `doc_source_cb` | 0.5714 | 0.6667 | 0.6154 | 0.3926 | 12 / 9 / 6 / 32531 |
| `doc_source_account_cb` | 0.5000 | 0.6111 | 0.5500 | 0.4581 | 11 / 11 / 7 / 32529 |
| `row_source_cb_max` | 0.4167 | 0.5556 | 0.4762 | 0.4023 | 10 / 14 / 8 / 32526 |
| `row_source_cb_top2` | 0.4348 | 0.5556 | 0.4878 | 0.4053 | 10 / 13 / 8 / 32527 |
| `row_source_account_cb_max` | 0.5217 | 0.6667 | 0.5854 | 0.4704 | 12 / 11 / 6 / 32529 |
| `row_source_account_cb_top2` | 0.5217 | 0.6667 | 0.5854 | 0.4649 | 12 / 11 / 6 / 32529 |


### Önceden görülmüş fraud_3 · 10.207 belge / 14 pozitif

| Aday | Precision | Recall | F1 | AP | TP / FP / FN / TN |
|---|---:|---:|---:|---:|---:|
| `doc_source_cb` | 0.7778 | 0.5000 | 0.6087 | 0.5532 | 7 / 2 / 7 / 10191 |
| `doc_source_account_cb` | 0.6429 | 0.6429 | 0.6429 | 0.6391 | 9 / 5 / 5 / 10188 |
| `row_source_cb_max` | 0.7273 | 0.5714 | 0.6400 | 0.7119 | 8 / 3 / 6 / 10190 |
| `row_source_cb_top2` | 0.7273 | 0.5714 | 0.6400 | 0.7047 | 8 / 3 / 6 / 10190 |
| `row_source_account_cb_max` | 0.8750 | 0.5000 | 0.6364 | 0.6871 | 7 / 1 / 7 / 10192 |
| `row_source_account_cb_top2` | 0.8750 | 0.5000 | 0.6364 | 0.7262 | 7 / 1 / 7 / 10192 |

Bu stres tablosu yeni kör test değildir. Testte farklı görünen aday, OOF seçiminin yerine geçirilmez.

### Seçilen modelin senaryo sonuçları

| Senaryo | Bulunan / pozitif belge |
|---|---:|
| `Corporate_Injury_I` | 0 / 2 |
| `Invoice_Kickback_I` | 0 / 2 |
| `Invoice_Kickback_II` | 0 / 2 |
| `Larceny_I` | 1 / 2 |
| `Larceny_II` | 1 / 1 |
| `Larceny_III` | 3 / 3 |
| `Larceny_IV` | 2 / 2 |

Seçilen model üç satın alma/komisyon senaryosunda hiç belge yakalamadı. Bu eksikler toplam F1 ile gizlenmez.

### Negatif stres · 17.087 belge

| Aday | Yanlış alarm |
|---|---:|
| `doc_source_cb` | 1 |
| `doc_source_account_cb` | 2 |
| `row_source_cb_max` | 14 |
| `row_source_cb_top2` | 13 |
| `row_source_account_cb_max` | 6 |
| `row_source_account_cb_top2` | 6 |

Rapor, plan, dondurma ve geliştirme seçimi özetleri `docs/benchmarks/erpsim_source_v3_complete/` altında tutulur. Bu klasör yerel veri/model paketinin yerine geçmez; ham kaynak, tahmin/etiket Parquet ve ağırlıklar Git dışındadır.

### Geliştirmedeki senaryo desteği

Kaçırmalar incelenirken geliştirme kaynağı da tekrar sayıldı. Aşağıdaki adlar yayıncıdaki ham etiketlerdir; `fraud_1` ve `fraud_2` farklı yazım kullanır. Bunlar model girdisi değildir ve burada yeni bir eşik/model ayarı yapılmaz.

| Koşu | Ham pozitif etiket | Pozitif belge | Pozitif kaynak satırı |
|---|---|---:|---:|
| fraud_1 | Corporate Injury | 2 | 14 |
| fraud_1 | Invoice Kickback 1 | 2 | 4 |
| fraud_1 | Larceny 1 | 1 | 2 |
| fraud_1 | Larceny 2 | 1 | 4 |
| fraud_2 | Corporate_Injury_I | 1 | 4 |
| fraud_2 | Invoice_Kickback_I | 2 | 6 |
| fraud_2 | Invoice_Kickback_II | 2 | 18 |
| fraud_2 | Larceny_I | 1 | 2 |
| fraud_2 | Larceny_II | 2 | 4 |
| fraud_2 | Larceny_III | 2 | 10 |
| fraud_2 | Larceny_IV | 2 | 6 |

Stres koşusundaki yedi ham senaryo etiketi geliştirmedeki `fraud_2` içinde de vardır. Kaçırılan üç tür için “eğitimde hiç yoktu” açıklaması doğru değildir. Bununla birlikte her ham türün yalnız bir veya iki belgelik desteği vardır; üç kat yalnız pozitif/negatif belgeye göre ayrılmıştır ve her türün her eğitim katında bulunması garanti değildir. Bu gözlem sınırlı desteği gösterir; kaçırmanın tek nedenini kanıtlamaz.

## Bağımsız yeniden eğitim denetimi

Üç katın normal referansları geliştirme kaynağından yeniden öğrenildi ve **12 sınıflandırıcı bağımsız yeniden fit edildi**. Bütün katların doğrulama olasılıkları, altı belgesel OOF aday skoru ve iki ham satır OOF sütunu kayıtlı sonuçlarla eşleşti. En büyük mutlak fark **0**; kontrol toleransı `1e-12`. Kod/kaynak/ağırlık özetleri başlangıç ve bitişte aynı kaldı. Denetim stres verisini yüklemedi; model/eşik seçmedi ve deney dosyalarını değiştirmedi. Bu kontrol ölçümlerin tekrar üretimini doğrular, gerçek şirket başarısı veya kabul kapısının geçilmesi anlamına gelmez.

Bağımsız denetim kaydı: `docs/benchmarks/erpsim_source_v3_refit_audit/report.json`; bu dosyanın SHA-256 değeri `report.sha256` içinde tutulur.
