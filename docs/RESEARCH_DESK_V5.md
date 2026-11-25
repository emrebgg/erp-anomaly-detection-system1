# Hata, yeni ağ doğrulaması ve insan incelemesi V5

11 Kasım 2026. Uygulamanın **Doğrulama ve sunum** bölümü beş işi bir araya
getirir: hata analizi, hedefli yöntem, yeni ağ değerlendirmesi, uzman
incelemesine hazırlık ve hoca gösterimi. Yol `/arastirma-masasi`.

## Hata bulguları

Beş kaynağın bütün etiketli ve puanlanmış değerlendirme kayıtları sayıldı;
TP/FP/TN/FN aktif raporlarla birebir eşleşti. Boyutlar birbirine eklenmez:
ülke, yaş veya senaryo tabloları aynı kayıtların farklı dilimleridir.

- SynB2B'nin 64 kaçırılan hedefinin tamamı yayıncının T2 yakın tutarlı
  tekrar fatura türünde. Diğer dört türde kaçırılan hedef yok.
- SAP muhasebede 162 kaçırılan kayıt senaryo 15'te; 240 yanlış alarm
  senaryo 13'te. SAP değişiklikte 120 kaçırılan yine senaryo 15'te;
  67 yanlış alarm senaryo 18'de. Bu alanlar tanı içindir, modele verilmedi.
- Avrupa kaynağındaki 750 yanlış alarmın tamamı LV diliminde; 12 hedef
  kaçırıldı. Ülke ilişkisi hukuki ihlal veya nedensel açıklama sayılmaz.
- ERPsim belge satır sayısı dilimleriyle incelendi. Yalnız on pozitif
  destek ve doğrulanmamış yeniden dağıtım yetkisi açık bırakıldı; özgün
  ERPsim kayıtları inceleme paketine konulmadı.

Yalnız pozitif tür diliminde kesinlik hesaplanmaz; bu dilim normal
kayıtlar içermediğinden yüzde yüz kesinlik iddiası üretilemez. Kaynak
etiketi bilinmeyen veya modelce puanlanmayan kayıt normal sayılmaz.

## Hedefli yöntem ve gerçek yeni ağlar

Hata bulgusu, kütüphane girdilerinde bulunmayan geçmiş fatura eşleşmesi
bağlamını hedefler. Projedeki doğrulanmış 74 özellikli geçmiş-bağlamlı
V2 ve çok ağda öğrenilmiş V3 hatları yeniden eğitilmeden kullanıldı.
Özellikler yalnız daha eski etiketsiz işlemleri kullanır; aynı zaman
damgasındaki işlemler birbirini geçmiş olarak göremez. V3'ün önceki
çalışmasında öğrenme ve doğrulama ağları ayrıdır; model/eşik seçimi yeni
testte yapılmadı. Ağırlıklar bu çalışma sırasında değişmedi.

[Yeni ağ planı](RESEARCH_DESK_PROTOCOL_V5.md), üretimden önce commitlendi.
Kaynak, üretici, kod, model ve eşik özetleri dondurulduktan sonra
2026111101/1102/1103 tohumlarıyla üç ağ oluşturuldu. Her ağ 100.000 işlem,
1.500 enjekte hedef ve beş türün her birinde 300 örnek içerir. Eski ağ
tohumlarıyla kesişme reddedildi. Alıcı, tedarikçi, banka, fatura ve işlem
kimliklerine ağ öneki eklenerek dünyalar ayrıldı. Bütün kayıtlar tutuldu.

| Aynı yeni 300.000 kayıt | Kesinlik | Yakalama | F1 | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mevcut kütüphane | %85,39 | %79,36 | %82,26 | 3.571 | 611 | 929 | 294.889 |
| Geçmiş bağlamı V2 | %92,39 | %87,36 | %89,80 | 3.931 | 324 | 569 | 295.176 |
| Çok ağlı geçmiş bağlamı V3 | %89,77 | %93,44 | %91,57 | 4.205 | 479 | 295 | 295.021 |

Mevcut kütüphaneye göre **634 ek hedef**, **132 daha az yanlış alarm**.
V2'ye göre V3 274 ek hedef yakalarken 155 ek yanlış alarm üretir; bu bedel
saklanır. Ortak %80 kesinlik/yakalama koşulu üç yeni ağda da sağlandı;
ortak %90 yeni toplamda sağlanmadı. Genel doğruluk, dengeli doğruluk ve
AP de indirilen kanıtta bulunur. Normal kayıtlar paydaya dahildir.

Bu deney aynı yayıncı üreticisinin **yeni sentetik ağlarında** aktarımı
ölçer. Üç ağ 300.000 bağımsız şirket deneyi değildir. Bağımsız gerçek
şirket, başka üretici veya hukuk başarısı olarak sunulmaz. Kütüphane
modeli tam alıcı grubuna bakan retrospektif bağlamı; V2/V3 yalnız geçmiş
bağlamını kullanır. Bu kullanım farkı tabloda görünür.

## Ölçülmüş gerekçe ve uzman hazırlığı

19 kayıtlık paket, dört etiketli kaynaktan bulunan/kaçırılan/yanlış alarm
örneklerini, altı Türkiye kontrol modülünü, tam BPI kaynak örneğini ve
yeni ağdan bir bulunan hedef ile bir yanlış alarmı içerir. Kaynak,
yayıncı sentetiği ve geliştirici kontrolü ayrı adlandırılır. Kaynak
kimliklerinin tamamı çözülür; kapsam yoksa mevzuat uydurulmaz.

Yeni iki örnekte donmuş V3'ün 74 TreeSHAP katkısı hesaplandı. Başlangıç
değeri ve bütün katkıların toplamı ham logit tahminiyle 1e-8 toleransta
eşleşti; kaydedilmiş skor yeniden üretildi. Gösterilen eş işlem kayıtları
gerçekten daha eski. Altı en büyük katkı ekranda, bütün 74 katkı JSON'da.
Bu model açıklamasıdır; hilenin nedeni veya geçerli işlem değişikliği
iddiası değildir. [CatBoost yöntem belgesi](https://catboost.ai/docs/en/concepts/shap-values).

Paket üç kayıtta gerçek kaydedilmiş LLM yanıtını da gösterir. Kaynak bağı
kabulü anlam/hukuk doğruluğu değildir. İnsan formunun beş ölçütü: kaynak
gözlemi, sayısal tekrar, mevzuat kapsamı/tarihi, alternatifler/sınırlılık
ve kesin hükümden kaçınma. Form boş ve bekliyor başlar. Ad/not/yanıtlar
kayıt ve analiz kimliğine bağlı olarak tarayıcıda saklanır ve JSON
indirilebilir. Kimlik/uzmanlık doğrulanmaz; formun dolması otomatik uzman
onayı veya doğruluk yüzdesi üretmez. Bağımsız insan incelemesi bekleniyor.

## Dış kaynak araştırması

Mevcut SynB2B'nin bütün 100.000 kaydı, AB'nin de bütün 18.807 etiketli
kaydı zaten kullanılmıştır. AB'deki 3.842.670 etiketsiz satırı normal
sayarak yeni etiketli test üretmek reddedildi.

[Zenodo 14990053](https://zenodo.org/records/14990053) için yayıncı API'si,
CC BY 4.0 ve CSV MD5 kimliği doğrulandı. İndirilen 519 satırda hile hedefi
yok; adında fraud bulunması etiket sayılmadı. [EuroProcure-10-ML](https://huggingface.co/datasets/Urwashanza/EuroProcure-10-ML-Fraud-Risk)
zayıf gözetimli risk etiketleri taşır; kesin hile/hukuk ölçümü sayılmadı.
[DIB General Ledger](https://zenodo.org/records/22014653) yeni sentetik
muhasebe adayı olarak kaydedildi; şema uyarlaması ve ayrı protokol
olmadan aktarım oranı uydurulmadı. Yeni gerçek şirket doğrulaması yapılmış
sayılmaz. [SynB2B yayıncı kaydı ve CC BY 4.0 üretici](https://zenodo.org/records/21668281).

## Doğrulama ve yeniden üretim

`research_tools.research_error_v5`: aktif raporları okur, hata dilimlerini
çıkarır. `fresh_network_validation_v5`: eski modelleri doğrular, mühürler,
yeni ağları üretir ve yeniden öğrenmeden puanlar. Sonuç görüldükten sonra
tohum, aday veya eşik değiştirilmedi. `fresh_case_explanations_v5`: yalnız
testten sonra seçilmiş gösterim örneklerinin katkı/önceki kayıt hesapları.
`build_research_desk_v5`: arşivlenmiş uygulama kanıtını birleştirir.

64 hedefli Python testi, 71 arayüz testi, lint, tür kontrolü ve üretim
derlemesi geçti. Gerçek tarayıcıda 19 örneğin tamamı, beş hata kaynağı,
60 bağımsız oran hesabı, üç ağın türleri, form saklama/kayıt ayrımı,
iki indirme, beş adımlı gösterim ve dört bölüm × dört genişlik kontrol
edildi. Değişmiş kanıtta eski içerik gizlendi. Yeni eğitim/LLM çağrısı
tarayıcıdan yapılmadı. Önceki genel 1.685 test yeniden yapılmış sayılmaz.
[Bütün kanıtlar](benchmarks/research_desk_v5/README.md).

V12 ZIP'inin 8.291 dosyası doğrulandı; 202 çalışma/arayüz dosyası güncel
kaynakla aynı. ZIP'ten yeni çıkarılmış Python ortamında da dört bölüm,
19 örnek, iki ölçülmüş yeni model açıklaması, form aktarımı ve hoca akışı
geçti. Mevcut iki saklanmış model raporunun özgün kayıt/başarım akışı da
aynı kopyada geçti. Bu paket kontrolü yeni ağların native ortamda yeniden
eğitildiği iddiası değildir; deney arşivi açıkça ayrı gösterilir.

[V12 Windows paketi](../output/local-build/releases/Cerno-20261111-research-desk-v12.zip):
478.690.237 bayt. SHA-256:
`c6c1a0e8dab0a6e6c239109c214fba053c4393ded8e6d69f4af0158db5d5a09a`.
Kullanıcı veritabanı, yerel anahtar/önbellek ve eğitilmiş araştırma modelleri
pakette yoktur. Ana uygulamada 16 rapor ve eski oranlar aynı kaldı;
üç kullanıcı dosyası/yedi olayın bütün alanlarının özeti değişmedi.
Paket içindeki belge üretim anını, bu dış kabul son doğrulamayı gösterir.
