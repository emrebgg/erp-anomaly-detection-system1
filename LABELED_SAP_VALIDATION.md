# Yayıncı etiketleriyle SAP satın alma deneyi — 13 Ekim 2026

Etiketli bir kaynak indirildi, iki ayrı System 1 modeli eğitildi ve eğitimden ayrılmış senaryolarda değerlendirildi. **Yüksek precision/recall hedefi bu deneyde sağlanmadı.** Bu kayıt başarısız senaryoları ve yanlış alarm yükünü de korur; ana muhasebe, BPI ve SALT sonuçlarıyla birleştirilmez.

## Veri ve etiketin kökeni

Kaynak: Schnepf ve arkadaşlarının [SAP-ERP-Fraud-Data deposu](https://github.com/JSch25/SAP-ERP-Fraud-Data), [makale](https://doi.org/10.1109/BigData59044.2023.10386379), sabit commit `918444c65eeb220ccb512b0cf80615b6cb9e81b1`. Lisans **CC BY-NC 4.0**; ticari olmayan araştırma/değerlendirme ve atıf koşulları korunmalıdır. Ham veri, model ağırlıkları ve satır dökümleri Git'e eklenmez.

Kaynak, SAP IDES eğitim ortamında yürütülüp Python ile çoğaltılmış iş senaryolarıdır; gerçek bir şirketin doğrulanmış hile vakaları değildir. [Üretim açıklaması](https://github.com/JSch25/SAP-ERP-Fraud-Data/wiki/Generation-of-Synthetic-SAP-ERP-Data) senaryo yapısının çoğaltılırken korunduğunu belirtir. [Etiket sözlüğündeki](https://github.com/JSch25/SAP-ERP-Fraud-Data/wiki/SAP-ERP-Data-Sets) `Fraud`, bütün varyantı; **`Fraud (2. Label)`**, hileyi işaret eden kaynak satırlarını etiketler. Hedefimiz ikinci etikettir. Bir hileli senaryonun tüm satırları pozitif kabul edilmez.

| Tablo | Kaynak satırı | İkinci etiket pozitifleri | İlk etiket pozitifleri | P2P kapsamındaki satır |
|---|---:|---:|---:|---:|
| BKPF/BSEG muhasebe | 48.160 | 3.700 | 4.420 | 39.080 |
| CDHDR/CDPOS değişiklik | 50.320 | 4.620 | 6.700 | 34.120 |

Muhasebe arşivindeki `Prozess` 4.700 farklı sayaç değeri içerir. Yayıncı açıklamasında 4.600 üretilmiş örnek yazmaktadır; bu sayılar eşit varsayılmaz ve 4.700 sayaç bağımsız iş vakası olarak raporlanmaz. Muhasebede özgün şablon `Prozess_händisch`, değişikliklerde `Prozess` alanıdır. Bu iki tablonun `Prozess` sütunlarıyla yanlış bir vaka bağlantısı kurulmaz. Büyük yetki-izi arşivi bu deneyde indirilmedi.

Özgün 1–22 şablonları satın alma kapsamı olarak seçildi. Bu eşleme muhasebedeki `FBZ2`, `MIGO_GR`, `MIRO` işlem kodlarından çıkarıldı ve kod içinde doğrulanır; yayıncının hazır bir eğitim/test ayrımı değildir. 23–32 satış şablonları bu ölçüme dahil değildir.

## Test açılmadan sabitlenen protokol

Değerlendirme birimi **kaynak satırıdır**. Muhasebe fişi veya bağımsız hile vakası başarısı olarak yorumlanmaz. Aynı şablonun bütün çoğaltılmış kayıtları tek bölmede tutulur:

| Bölme | Şablonlar | Muhasebe satırı / pozitif | Değişiklik satırı / pozitif |
|---|---|---:|---:|
| Eğitim | 1, 2, 3, 6, 7, 10, 12, 13, 15, 17, 19, 20 | 27.340 / 1.240 | 24.560 / 1.320 |
| Doğrulama | 4, 8, 11, 16, 21 | 5.860 / 740 | 4.740 / 840 |
| Test | 5, 9, 14, 18, 22 | 5.880 / 920 | 4.820 / 760 |

Bu, satırları rastgele dağıtma deneyinden daha sıkı bir şablon ayrımıdır. Bununla birlikte aynı hile ailesinin başka varyantları eğitimde bulunabilir: **görülmemiş hile ailesi veya başka şirket testi değildir**. Testte yalnız beş özgün şablon vardır. Çok sayıda satır, çok sayıda bağımsız senaryo anlamına gelmez; bağımsız satır varsayımıyla dar güven aralıkları verilmez.

İki CatBoost sınıflandırıcı (derinlik 4/6, 250 iterasyon) ve Isolation Forest (200 ağaç) karşılaştırılır; seed `20261013`. CatBoost öğrenme oranı 0,05, L2 5, dengeli sınıf ağırlıkları kullanır. Isolation Forest yalnız eğitimde yayıncı etiketi normal olan satırlarda eğitilir; bu yöntemin veri hazırlığı etiketsiz değildir. Kategorik kodlayıcı ve sayısal imputasyon yalnız bu eğitim satırlarında öğrenilir.

Seçili model **doğrulama average precision** değerine göre belirlenir; eşitlikte alfabetik olarak son model adı seçilir. Eşik yalnız doğrulamada seçilir: precision ve recall en az 0,90 ve en az 10 TP sağlanabiliyorsa bu noktalar arasında en yüksek F1, sağlanamıyorsa doğrulama maksimum F1. Bağlayıcı sıralama F1, precision, recall ve yüksek eşiktir. **İki tabloda da 0,90/0,90 hedefi doğrulamada karşılanmadı.**

Etiketler, süreç/şablon numaraları, belge/satır kimlikleri, kullanıcı adları ve sentetik zaman/sıra sayaçları model girdisi değildir. Muhasebe için işlem/hesap/yön kategorileri, tutarlar ve tamamlanmış belge/vaka bağlamı kullanılır; kimlikler yalnız özel grup anahtarıdır. Bu bağlam geriye dönük denetim içindir. Değişikliklerde ham önce/sonra metni kullanılmaz; değişen/boş alan ve uzunluk gibi göstergeler türetilir. Sayısal değerler yalnız `BRTWR`, `EFFWR`, `NETPR`, `NETWR`, `RLWRT` tutar alanlarında kullanılabilir; banka/hesap numaraları sayısal büyüklük olarak öğrenilmez. Özellik listesi raporda ve kodda açıkça bulunur.

`plan.json` eğitimden önce girdi/kod/ayrımı; `freeze.json` test skorlarından önce model baytlarını, seçili modeli ve eşikleri bağlar. Test tahminleri önce ayrı Parquet dosyasına yazılır; etiketler sonra değerlendirmeye katılır. SHA-256 manifesti kaynak, kod, modeller, tahminler ve raporu doğrular. Tamamlanmış deney üzerine yazılmaz. Test görüldükten sonra kaynak kodu/eşik bu deney için değiştirilmedi.

## Ayrılmış test sonuçları

| Tablo / model | Precision | Recall | F1 | AP | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Muhasebe · **CatBoost d4, seçili** | %27,75 | %41,41 | 0,3323 | 0,1842 | 381 | 992 | 539 | 3.968 |
| Muhasebe · CatBoost d6 | %27,78 | %40,43 | 0,3293 | 0,2205 | 372 | 967 | 548 | 3.993 |
| Muhasebe · Isolation Forest | %16,47 | %23,91 | 0,1950 | 0,1748 | 220 | 1.116 | 700 | 3.844 |
| Değişiklik · CatBoost d4 | %46,12 | %56,32 | 0,5071 | 0,6513 | 428 | 500 | 332 | 3.560 |
| Değişiklik · **CatBoost d6, seçili** | %46,24 | %56,58 | 0,5089 | 0,6536 | 430 | 500 | 330 | 3.560 |
| Değişiklik · Isolation Forest | %29,79 | %73,68 | 0,4242 | 0,5366 | 560 | 1.320 | 200 | 2.740 |

Seçili eşikler muhasebe `0.8185599911267502`, değişiklik `0.9997324268354522`. Bunlar olasılık kalibrasyonu veya evrensel risk sınırları olarak sunulmaz. Testte daha iyi çıkan başka bir modele geçilmedi; seçim doğrulamada kalır. **Bu sonuçlarla System 1 için yüksek doğruluk kabulü veya System 2'ye hazır olma iddiası yapılamaz.**

Muhasebe şablonu 18'de 320 pozitifin tamamı kaçırıldı; şablon 9'da 400 pozitifin 200'ü bulundu. Değişikliklerde şablon 9'daki 360 pozitifin 320'si kaçırıldı. Sorun yalnız genel ortalamada saklanmaz: uygulama şablon başına TP/FN, yanlış alarm ve ham kayıtları gösterir.

Test sonrasında ayrı, model/eşik değiştirmeyen bir hata analizi üretildi. Değişiklik kayıtlarında **11 özellik sınıfı / 4.240 satır**, bütün model girdileri birebir aynıyken hem pozitif hem negatif yayıncı etiketi taşır (440 pozitif, 3.800 negatif). Bu, seçilmiş özelliklerin bu kayıtlar için etiket ayrımını taşımadığını gösterir; veri setinin hatalı olduğu veya tüm kaynak alanlarının aynı olduğu anlamına gelmez. Aynı girdiye deterministik satır modeli farklı karar veremez. Muhasebe testinde böyle bir birebir etiket çakışması yoktur; buna dayanarak bütün muhasebe hataları açıklanamaz. Değişikliklerde 500 FP'nin tamamı ve 240 FN `KEY` alanındadır; muhasebe yanlış alarmlarının 935/992'si meşru şablon 5'tedir. Bu sayılar bir erişilebilir recall üst sınırına dönüştürülmez. Ayrı hata raporu kaynak/model/tahminlere bağlanır; ana testten hiçbir kayıt çıkarılmaz.

Muhasebe testinin eğitimle birebir aynı özellik vektörü yoktur. Değişiklik testindeki **4.500/4.820 satırın** vektörü eğitimde de vardır; 500 pozitif bu kapsamdadır. Geriye kalan yalnız **320 satır / 260 pozitif** üzerinde seçili model %92,59 precision / %96,15 recall verir (250 TP, 20 FP, 10 FN, 40 TN). Bu küçük, seçilmiş alt küme **ana başarı sonucu değildir**; 4.500 satır tam test paydasından çıkarılmaz. Ana sonuç %46,24 / %56,58 olarak kalır.

## Uygulama ve tekrar üretim

```powershell
.\.venv\Scripts\python.exe -m labeled_erp.pipeline
.\.venv\Scripts\python.exe -m labeled_erp.diagnostics
.\run_web.ps1
# http://127.0.0.1:8000/etiketli-erp
```

İlk komut kaynakların sabit SHA değerlerini doğrular; eksikler yayıncıdan indirilir. Yaklaşık 3,3 MB sıkıştırılmış iki tablo ve lisans/açıklama dosyaları alınır; yayıncı kodu çalıştırılmaz. Tamamlanan deney yeniden eğitilmeden doğrulanır. Varsayılan çıktı `outputs/sap_ides_labeled_v1`.

Yeni ekran **Etiketli SAP deneyi**: her tablo için tüm normal/pozitif test satırları, üç model, örtüşme denetimi ve şablon kırılımı; FN/FP/TP/TN seçimi; kayıt üzerinde kaynak alanlar, etiket, model skoru, eşik ve kullanılan özellikler. Etiketler ayrı değerlendirme ekranında gösterilir; gerçek kayıtların uzman örneklemine taşınmaz. Uzman modunda bu araştırma ekranı/API'si kapalıdır. Her okuma kaynak/model/rapor baytlarını yeniden doğrular; bozuk/eksik paket 503 verir.

API: `GET /api/labeled-erp/report`, `GET /api/labeled-erp/examples?table=accounting&outcome=fn`, `GET /api/labeled-erp/evidence/accounting/{row_id}`. Sayfalama en fazla 100 kayıt, geçersiz filtre 422, testte olmayan satır 404.

Ek hata raporu `GET /api/labeled-erp/diagnostics` üzerinden sunulur. `python -m labeled_erp.diagnostics` tamamlanmış hata raporuna tekrar yazmaz; mevcut rapor API'de içerik/hash doğrulamasıyla kullanılır.

Deney kimliği: `99c62ab837904c712df70e51a08baafbffbd2b41f1ff31e99505514058a63870`. Küçük rapor/protokol kopyaları [docs/benchmarks](docs/benchmarks) altındadır; ham veri ve ağırlıkların yerine geçmez. Yeni bir eğitim farklı yazılım/platform sürümünde farklı ağırlık/hash üretebilir; aynı kaynağın ve ayrımın yeniden eğitimi bağımsız yeni test sayılmaz.

## Sonraki kalite hedefi

Doğrulama kaydı: genel paket **390 geçti / 1 koşullu atlandı** (mevcut sabit aday CatBoost kullanmadığı için ilgili eski UI testi atlanır); son ek ve regresyonların tamamını içeren etiketli SAP paketi **57 geçti**. Kaynak/model hash değişimi, aynı boyutta/zamanda dosya değiştirme, eski analiz kimliği, geçersiz API filtreleri, uzman modunun sınırları, etiket/kimlik yeniden adlandırması, model skorlarının yeniden üretimi ve eksik hata raporu sınandı. `npm run lint` geçti (üç mevcut fast-refresh uyarısı); `npm run build` geçti. `npm run smoke:labeled` ile gerçek çalışan API ve masaüstü/mobil Edge üzerinde bütün TP/FP/FN/TN paydaları, iki tablo, etiket/kanıt uyumu ve yatay taşma sınandı; yalnız GET istekleri, insan etiketi yazılmadı.

Yeni öğrenme turundan önce yanlış alarm/kaçırılan kayıtların kaynak alanları incelenmeli, meşru bağlam ve hile bağlamı için hangi ilişkilerin eksik olduğu belirlenmeli. Mevcut test artık geliştirme sırasında görülmüştür; sonraki değişiklikler için mevcut sonuç taze kör test gibi sunulamaz. Tam vaka ilişkileri, açıkça doğrulanmış yeni bir kaynak bağlantısı ve bağımsız etiketli yeni koşu/şirket, yüksek precision/recall iddiasından önce gereklidir. Yabancı simülasyon etiketleri VUK/KDV/MASAK ihlali etiketi olarak yeniden adlandırılmaz.
