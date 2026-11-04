# 21 Ekim: ikinci geliştirme turu

İstenen beş alan uygulandı ve çalıştırıldı: alarm yükü, eksik geçmiş,
şirket/zaman ayrımları, hız ve DataCo. Nihai protokol **42 fit** içerir:
12 sağlamlık, 18 Avrupa ve 12 DataCo. Üretim modeli değiştirilmedi.
İlk tur sonuçları [önceki raporda](RESEARCH_UPGRADES_2026-10-21.md),
kabul koşulları [ikinci tur planında](RESEARCH_PHASE2_PLAN_2026-10-21.md).

## Alarm yükü: yeni defter, sabit model

Eski ortak finans V2 CatBoost'u yeniden eğitilmeden kullanıldı. Yeni sentetik
FinRCA kalibrasyon defterinin **35.158** ana kaydının skor dağılımından %5
kesimi seçildi; etiket veya verilmiş vaka listesi bu seçime girmedi.
Model/eşik dondurulduktan sonra başka tohumla **35.122** kayıtlık test defteri
üretildi. Bütün fatura/ödeme/banka hareketi/muhasebe fişi ana kayıtları
operasyonel tablolardan listelendi ve vaka etiketleri açılmadan skorlandı.

| Karar | Alarm | İnceleme payı | Bilinen pozitifleri bulma |
|---|---:|---:|---:|
| Önceki sabit eşik | 17.456 | %49,70 | 1.477/1.500 = %98,47 |
| Kalibrasyondan seçilen eşik | 1.622 | %4,62 | 848/1.500 = %56,53 |
| %1 kapasiteli sıra | 352 | %1,002 | 175/1.500 = %11,67 |
| %5 kapasiteli sıra | 1.757 | %5,003 | 902/1.500 = %60,13 |

Kapasite `ceil(pay × bütün ana kayıtlar)` ile hesaplanır; eşit puanlarda
kimlik kullanılır, etiket kullanılmaz. Kalibrasyon kesimi
`0.9966943229169739`; önceki eşik `0.3519451236340923`.
Bu işlem skor sıralamasını iyileştirmez: daha az inceleme karşılığında daha
fazla bilinen vaka kaçırılır. Kalibrasyon dağılımındaki kesim yeni defterde
aynı alarm payını garanti etmez; kapasiteli sıra yükü yuvarlama sınırında tutar.

750 etiketli meşru istisnanın önceki eşikte 39'u, diğer üç kararda hiçbiri
alarma girdi. Bu, bütün defterde yanlış alarm olmadığı anlamına gelmez.
Etiketsiz kayıtlar negatif kabul edilmez; bütün-defter precision/recall
**bilinmiyor** olarak korunur. %98,47 de yalnız bilinen vakaları bulmadır.

**800 kayıtlık** olasılıklı uzman örneği, dört varlık türü × alarm durumu
katmanlarından çıkarıldı. Dahil edilme olasılıkları, evren büyüklükleri ve
ağırlıklar saklanır. Değiştirilen kimlik/metadata, çıkarılan örnek ve eksik
etiketler hesaplama aracında reddedilir. [Uzman inceleme kılavuzu](PHASE2_EXPERT_REVIEW.md).
Gerçek uzman etiketleri henüz yoktur; sentetik test fixture'ları araştırma
etiketi yerine kullanılmadı.

## Eksik geçmiş: aynı bütçeli karşılaştırma

366.750 aynı eğitim satırı ve aynı kaynak ağırlıkları kullanıldı. CatBoost
200 iterasyon, HGB 100 iterasyon; 11/22/33 eğitim tohumları. Bu, eşit duvar
saati veya eşit model kapasitesi iddiası değildir. Standart ve değiştirilmiş
CatBoost aynı bütçededir. Eksiklik eğitiminde satırların %25'inde 72 ek alanın
tamamı, %25'inde yarısı kaldırıldı; satır sayısı artırılmadı. Etiketler alan
kaldırma kararına girmedi.

Yeni kalibrasyon 2×60.000, yeni test **2×60.000 farklı işlem**. Modeller ve
tam/kısmi/eksik geçmiş için eşikler test dünyaları üretilmeden donduruldu.
İki testin bütün tahminleri etiket değerlendirmesinden önce kilitlendi.
Üç tohum × üç stres hali test evrenini dokuz katına çıkarmaz.

| Yöntem | Tam geçmiş yakalama | Yarım geçmiş yakalama | Geçmişsiz yakalama | Geçmişsiz precision |
|---|---:|---:|---:|---:|
| Standart CatBoost | %85,07 | %75,52 | %23,89 | %97,77 |
| Eksiklikle eğitilen CatBoost | %83,41 | %78,85 | %51,43 | %90,22 |
| Eksiklikle eğitilen HGB | %91,98 | %91,59 | %79,20 | %88,81 |
| Geçmişsiz temel CatBoost | %68,81 | %68,81 | %68,81 | %88,20 |
| Geçmiş durumuna göre temel modele geçiş | %85,07 | %68,81 | %68,81 | %88,20 |

Değerler iki dünya ve üç eğitim tohumu ortalamasıdır; tek bir güven aralığı
veya tüm şirketlerde garanti değildir. Bu tablo her geçmiş durumu için ayrı
kalibrasyon eşiğini kullanır. Sabit tam-geçmiş eşiğiyle stres ölçümleri de
tam raporda ayrı saklanır. Önceki tur 300 iterasyon/test evreniyle sayısal
olarak birebir karşılaştırılamaz.

Önceden seçilmiş CatBoost adayı için geçmişsiz yakalama >=%65, precision
>=%85 ve tam geçmiş kaybı <=3 puan koşullarının tamamı **sağlanmadı**.
CatBoost geçmişsiz yakalamasında aynı tur referansına göre 27,54 puan
iyileşti; HGB daha güçlü araştırma adayıdır. Teste bakıp HGB üretime seçilmedi.

Temel modele geçiş kontrollü eksiklik durumunun bilindiği araştırma politikasıdır.
`context_decisions.decide` doğrulanmış kullanılabilirlik bayrağıyla temel model
veya açık `insufficient_evidence` kararı sağlar. Çekimser kayıtlar normal
yapılmaz; kapsama ve karar verilemeyen pozitifler korunur.
[Karar sözleşmesi](CONTEXT_DECISIONS.md). Gerçek adaptörlerde bayrakların
doğruluğu ve temel modelin ayrıca kalibrasyonu gerekir.

## Avrupa: kartel ve tedarikçi ortaklığını birlikte kaldırma

Karteller, ortak tedarikçileri üzerinden bağlı bileşenler halinde birleştirildi.
Sabit rastgele bileşen ayrımıyla eğitim 7.193, kalibrasyon 6.097, test 2.326
kayıt. Kalibrasyonda 17, testte 14 kartel grubu var. Üç bölümün hiçbir
çiftinde ortak kartel veya tedarikçi yok. Dönem yılı model girdisinden çıkarıldı.

| Yöntem | Precision | Yakalama | AP |
|---|---:|---:|---:|
| CatBoost | %96,02 | %2,96 | %42,26 |
| HGB | %100,00 | %0,41 | %45,35 |

HGB'nin %100 precision değeri çok az pozitif bulmasına dayanır; kullanışlı
genelleme başarısı değildir. Yeni ayrım, çıkarılan yıl girdisi ve farklı
bütçe birlikte değişti; kötüleşmenin nedeni tek bir faktöre atfedilemez.

İleri dönem deneyi eğitim 2004–2013, kalibrasyon 2014–2017, test 2018–2021.
Testte 2.592 etiketli kaydın **hiçbiri pozitif değil**; recall/AP hesaplanamaz.
Yalnız zaman ayrımında etiketli negatifte alarm oranı CatBoost %92,19,
HGB %92,63. Kartel ve tedarikçiyi zamanla birlikte de ayırınca eğitim 1.421,
kalibrasyon 99, test 2.592 kayıt kalıyor; negatifte alarm payları %98,70 ve
%44,06. Bunlar kaynak etiketlerine göredir; negatif etiket her sözleşmede
adli olarak hilesizlik kararı değildir. Zaman ayrımı tek başına ortak
tedarikçileri kaldırmaz; bütün ortaklık sayıları raporda saklanır.

Bu verinin tamamı daha önce incelendi. Bu çalışma yeni kör dış doğrulama
değil, daha sıkı **geriye dönük yeniden değerlendirme**. Test sonuçlarına
göre ayrım, eşik veya model ayarlanmadı. Gerçek şirket genellemesi doğrulanmadı.

## DataCo V5: ilk sipariş düzeyli deney

[Yayıncı kaynağı](https://data.mendeley.com/datasets/8gx2fvg2k6/5),
dosya SHA256 `fa6d022ed437155e1a2f0378710602848703c8a7f203f7ff5d77805bf8480aa6`.
180.519 satır, önce **65.752 siparişte** toplandı; 1.488 siparişin kaynak
durumu SUSPECTED_FRAUD. Hedef kesinleşmiş hile değil, bu şüphe durumudur.

Sipariş durumu, teslimat sonucu, gerçek sevkiyat tarihi/süresi, kar, kişisel
veri, kimlik ve izin listesinde olmayan bütün alanlar modelden çıkarıldı.
Müşteri kimliği ve sipariş tarihi yalnız ayrım için kullanıldı.
Zaman eşikleri bütün aynı zaman damgalı siparişleri aynı bölümde tutar;
sonraki bölüm müşterileri önceki bölümlerden temizlendi.

| Bölüm | Sipariş | Şüpheli |
|---|---:|---:|
| Eğitim | 8.986 | 209 |
| Kalibrasyon | 9.041 | 203 |
| Test | 13.151 | 295 |
| Ortaklığı önlemek için çıkarılan | 34.574 | 781 |

Müşteri ortaklığı sıfır, zaman sırası kesin. Çıkarma işlemi değerlendirme
evrenini değiştirir; bütün DataCo'yu temsil ettiği iddia edilmez.
Yeni modeller bu göreve yeniden eğitildi; mevcut fatura ağırlıklarının
sıfır-atış aktarımı değildir. Kategoriler yalnız eğitimde öğrenildi.

| Girdi / model | Precision | Yakalama | AP |
|---|---:|---:|---:|
| Ödeme yöntemi dahil / CatBoost | %8,15 | %99,44 | %8,05 |
| Ödeme yöntemi dahil / HGB | %8,01 | %82,37 | %8,53 |
| Ödeme yöntemi çıkarılmış / CatBoost | %1,30 | %2,03 | %2,21 |
| Ödeme yöntemi çıkarılmış / HGB | %2,28 | %94,24 | %2,34 |

Şüpheli siparişlerin hepsi TRANSFER olduğundan ödeme yöntemi kısayol olabilir.
Bu alanı çıkarma deneyi önceden tanımlandı. Testte şüpheli oranı %2,24;
çıkarma sonrası AP bu tabana yakın. Yüksek yakalama tek başına başarı değil:
örneğin son satır etiketli negatiflerin yaklaşık %92,62'sini alarma gönderir.
Kalibrasyon precision hedefi karşılanamazsa protokolün max-F1 geri dönüşü
kullanılır; %90 test precision elde edildiği iddia edilmez.

## Aynı sonuçlarla daha hızlı tarama

Yayıncının ve önceki deneylerin dosyaları değiştirilmedi. Satıcı bazlı fatura
indeksi ve sınırlı saf normalizasyon önbellekleri kullanan yerel çıkarıcı,
eski 35.196 kayıt × 232 özelliğin **tamamıyla birebir** eşleşti. Aynı sabit
modelin bütün skorları da birebir aynı.

Önceki kayıtlı özellik+skor süresi **746,673 saniye**, yeni çalışma
**282,035 saniye**: **2,647 kat** hızlanma. >=2 kat hedefi karşılandı. Bu,
tarihsel aynı makine kaydıyla tek yeni çalışma karşılaştırmasıdır; tekrar
ölçüm güven aralığı veya servis süresi garantisi değildir. Yeni test
defterinin taraması ayrıca 187,301 saniye sürdü; ayrı kayıt evrenidir.

## Doğrulama, arayüz ve tekrar çalıştırma

`/karsilastirmalar` sayfasına ikinci tur bölümü eklendi. Geçmiş ve Avrupa
ayrımı seçimleri, bütün olumsuz sonuçlar, bilinmeyen metrikler ve uzman
şablonu gösterilir. Mobil açıklamalar yatay tablo dışında sarılır.
GET uçları yalnız tamamlanmış yayınları okur; eğitim veya dış kaynaktan veri toplama başlatmaz.
Rapor/kod kimliği doğrulanamazsa sonuçlar gizlenir. Uzman şablonunun hash'i
yayınlanmış tahmin kilidine bağlıdır. Ham DataCo kişisel verileri API'ye verilmez.

Model/protokol/tahmin kayıtları `outputs/research_phase2_v1/`, yayınlanmış
sonuçlar `docs/benchmarks/research_phase2_v1/`. Doğrulama:

```powershell
.venv/Scripts/python.exe -m research_phase2.pipeline verify
```

Temiz, henüz bu deneylerin yapılmadığı çalışma alanında ayrı aşamalar:
`speed`, `robustness`, `cartel`, `dataco`, `operations`, ardından `publish`.
Kayıtlı protokol ve yayınların üzerine yazılmaz; aynı kaynak ve kodla bitmiş
alt deneyler okunabilir. Hatalı ön deneme `outputs/research_phase2_v1_preflight_20261021/`
altında korundu. Avrupa'nın sıkı ayrımında tümü eksik eğitim kolonlarının HGB
binleme hatası tespit edilince bunlar **yalnız eğitim verisine göre ve iki
öğreniciye aynı şekilde** çıkarıldı; nihai tur düzeltilmiş kodla baştan çalıştı.

Ücretsiz DeepSeek işçilerine yalnız boş, ayrı dizinlerde genel istatistik/
yayıncı şema görevi verildi; özel raporlar gönderilmedi. İki iş süre sınırında
kaldı ve tamamlandı sayılmadı. Örnekleme işinden gelen kısmi kod ana ajan
tarafından incelendi/test edildi; DataCo kodu ve kalan uygulama yerelde yazıldı.
Ücretli yedek veya GLM kullanılmadı.

Kesin test, derleme, lint, kaynak bütünlüğü ve gerçek Edge masaüstü/mobil
kayıtları [doğrulama dosyasında](benchmarks/research_phase2_20261021_validation.json).
Yeni varsayılan model seçilmedi. Bundan sonraki en değerli dış girdi,
bağımsız etiketli gerçek fatura/defter kayıtlarıdır; mevcut testler bir sonraki
iyileştirmede yeni kör test olarak tekrar kullanılamaz.
