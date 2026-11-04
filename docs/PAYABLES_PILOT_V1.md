# Fatura–ödeme pilotu V1 · 21 Ekim 2026

**Tarihsel kapsam ayrımı:** bu rapor eski ikili modellerin görülmüş testlerini koşullu olarak ayrıştırır. Güncel ana ekran [kapsama özel yeni modeli](PAYABLES_MODEL_V1.md) gösterir; aşağıdaki rapor açılır bölümde korunur. Yeni modelin precision hesabı kapsam dışı hedef alarmlarını da içerdiğinden yüzdeleri doğrudan karşılaştırmayın.

[Tez kapsam kararının](TEZ_KAPSAMI_2026-10-21.md) ilk uygulaması tamamlandı. Ana ekran artık muhasebe/finans bölümündeki **satıcı faturası ve ödeme kontrolünü** açar. Dört kontrol ailesi, kaynak ve ağ seçimi, yanlış alarm/kaçırma listeleri, kaynak kanıtı ve model katkıları aynı akıştadır. Önceki SynB2B sonuç ekranı `/synb2b-sonuclar` yolunda korunur.

## Veri ve etiket eşlemesi

| Kontrol ailesi | SynB2B | FinRCA |
|---|---|---|
| Fatura tekrarı | T2 invoice cycling | F01 duplicate invoice |
| Ödeme geçerliliği ve tekrarı | Ölçülmedi; ödeme dağıtımı yok | F05 payment without valid invoice, F06 invoice paid twice |
| Fatura–ödeme bakiyesi | Ölçülmedi; ödeme dağıtımı yok | F07 partial payment residual balance |
| Satıcı hesabı ve ödeme eşleşmesi | Yalnız T5 wire redirection | F11 vendor master change conflict, F14 bank/ERP amount mismatch, F15 incorrect payment/bank match |

SynB2B T1/T3/T4 ve FinRCA F02/F03/F04/F08/F09/F10/F12/F13 bu ilk sürümün dışındadır. Özellikle F12/F13 kayıt yokluğu, işlem iletim/clearing penceresi ve zamanlama incelemesi gerektirir; mevcut hesap/eşleşme ailesine zorla eklenmedi. Sonradan ayrı bir kontrol olarak genişletilebilir.

Alan listeleri [katalogda](../payables_pilot/core.py) kayıtlıdır. Dört ailenin bütün alan adları FinRCA'nın sabit kaynak şeması ve SynB2B'nin özgün Parquet şemasıyla karşılaştırıldı. FinRCA'da `tax` alanının bulunması Türk KDV oranı veya istisna bilgisinin bulunduğu anlamına gelmez. Hesap değişikliğinin geçmiş kanıtı ile güncel satıcı hesabı ayrı tutulur; `audit_log`, cevap anahtarları ve mutasyon günlüğü mevcut model girdisine eklenmedi.

## Ne hesaplandı?

Önceden tamamlanmış ortak finans V2 deneyinin **aynı sabit CatBoost ve güçlü HGB modelleri, aynı eşikleri ve aynı kayıtlı test tahminleri** kullanıldı. Eğitim, yeni çıkarım veya eşik araması yapılmadı. Eski deneylerin dosyaları değiştirilmedi. Bu bir **görülmüş testlerde tanısal kapsam ayrımıdır**; yeni kör test, yeni model başarısı veya hukuki doğrulama değildir.

306.750 kaynak kaydı: 3.900 hedef pozitif, 297.750 normal ve 5.100 kapsam dışı pozitif. Kapsam dışı pozitifler normal yapılmadı. Precision/recall/AP paydasında yalnız seçili hedef pozitifler ve kaynağın **bütün** normal vakaları bulunur. Bu koşullu oranlar bütün işlem akışında hedef alarm doğruluğu değildir. Eski model bütün özgün hata türleri üzerinde eğitildiğinden kapsam dışı vakalara da yüksek puan verebilir.

| Kaynak / sabit model | Hedef pozitif | Normal | TP / FP / FN | Precision | Recall | AP |
|---|---:|---:|---|---:|---:|---:|
| SynB2B · CatBoost | 1.800 | 295.500 | 1.605 / 448 / 195 | %78,18 | %89,17 | %93,39 |
| SynB2B · güçlü HGB | 1.800 | 295.500 | 1.605 / 450 / 195 | %78,10 | %89,17 | %93,22 |
| FinRCA · CatBoost | 2.100 | 2.250 | 2.089 / 153 / 11 | %93,18 | %99,48 | %99,82 |
| FinRCA · güçlü HGB | 2.100 | 2.250 | 2.081 / 165 / 19 | %92,65 | %99,10 | %99,75 |

Her kaynaktaki üç ağ aynı üreticiden sentetiktir. Farklı kaynakların oranları tek yüzdeye toplanmadı. Satır sayıları eğitim tohumu tekrarlarıyla çoğaltılmadı. Kaynak/ağ sonuçları raporda ayrıca korunur. Bu sonuçtan model üstünlüğüne ilişkin istatistiksel veya yeni şirkete genelleme iddiası çıkarılmaz.

SynB2B tekrar ailesinde aday 900 pozitifin 705'ini buldu; 195'i kaçtı (%78,33 recall). Hesap yönlendirmesi ailesinde 900/900 bulundu. Bu, iki kontrol ailesinin bütün gerçek örüntülerinin tanındığı anlamına gelmez; sadece yayıncının bu enjekte etiketleri içindir.

## İnceleme kapasitesi

Sıralama etiketle filtrelenmeden her ağın **bütün kayıtlarında** hesaplanır. Eşit puanlarda kayıt kimliği kullanılır. Ağ başına kapasite `ceil(pay × kaynak kayıt sayısı)`; seçilen kayıtların hedef/normal/kapsam dışı dağılımı ancak sonra ölçülür.

| Kaynak / kapasite | İncelenen | Bulunan hedef / toplam hedef | Normal | Kapsam dışı |
|---|---:|---|---:|---:|
| SynB2B · %1 | 3.000 | 922 / 1.800 = %51,22 | 1 | 2.077 |
| SynB2B · %5 | 15.000 | 1.800 / 1.800 = %100 | 10.500 | 2.700 |
| FinRCA · %1 | 69 | 25 / 2.100 = %1,19 | 0 | 44 |
| FinRCA · %5 | 339 | 163 / 2.100 = %7,76 | 0 | 176 |

FinRCA'da başlangıç kaydı verilmiş 6.750 **vaka** sıralanır; bu, şirket defterinin genel taraması değildir. Yüksek pozitif oranı ve kapsam dışı senaryolar nedeniyle küçük kapasitedeki hedef yakalama düşüktür. Bu sıralamada hedef aileye özel bir model veya yeni eşik seçilmedi.

## Çalışan inceleme ve mevzuat görünümü

- `/` ve `/fatura-odeme`: dört kontrol ailesi, model karşılaştırması, iş yükü, kayıt inceleme.
- Kayıt listesinde aile **yayıncı değerlendirme etiketinden** gelir; modelin tahmin ettiği hata türü değildir. Normal kayıtlar ailelere atanmaz. Aile filtresinde normal yanlış alarmlar bütün normal kayıtlardan gösterilir.
- Bir kaydı açınca eski V2 modelinin kaynak satırları, geçmiş fatura referansları, gözlenen göstergeleri ve 232 gerçek TreeSHAP katkısı doğrulanarak gösterilir. Model katkıları kök neden veya hukuki ihlal kanıtı değildir.
- `/mevzuat`: VUK/KDV/MASAK için gerekli veri, resmi kaynak ve **hukuki değerlendirme yapılmadı** durumu. TTK/KGK/TMS-TFRS ve ihtiyaç halinde KVKK sonraki genişlemedir.
- API yalnız GET sunar; rapor açmak eğitim veya indirme başlatmaz. Rapor/kapsam kimliği veya dosya bütünlüğü uyuşmazsa sonuç ve kanıt gösterilmez. Uzman incelemesi kipinde bu araştırma API'leri kapalıdır.

VUK/KDV için resmi giriş noktası [GİB mevzuat araması](https://gib.gov.tr/mevzuat/arama?tur=vergi-mevzuati), MASAK için [yükümlülükler](https://masak.hmb.gov.tr/yukumlulukler) ve [yükümlüler](https://masak.hmb.gov.tr/yukumluler) sayfalarıdır. Madde düzeyinde bir hukuk motoru kurulmadı; doğru işlem tarihi, yürürlük, uygulanabilirlik ve uzman doğrulaması sonraki hukuki iş paketinde gereklidir.

## Sonraki deney için sabitlenecek protokol

Bu tanısal görünümdeki açık sorun, eski modelin bütün özgün anomalilere alarm vermesi; hedef dört aileye özel operasyonel sıralama yapmamasıdır. Yeni eğitimden önce ayrı bir deney planı kaydedilecek:

1. **Hedef:** dört aileyi, doğrulanmış normal sınıfı ve kapsam dışı anomali sınıfını ayrı tutmak. Dış aileler normal etikete çevrilmez. Aile bilgisi yalnız eğitim hedefinde/değerlendirmede kullanılır; kimlik, cevap metni ve senaryo adı özellik olamaz.
2. **Karşılaştırma:** mevcut sabit ikili model tanısal referans; aynı satır ve bütçede yalnız tek kayıt alanlarıyla çalışan aday, ilişki bağlamlı aday ve güçlü kontrol. Aynı bilgilere erişen güçlü kontrol olmadan bağlam üstünlüğü iddia edilmez.
3. **Seçim:** eğitim/grup ve kalibrasyon ayrımları, etiket eşlemesi, kaynak ağırlıkları ve eşik politikası testten önce sabitlenir. Model/eşik dondurulduktan sonra önceden kullanılmamış sentetik test dünyaları oluşturulur; tahminler etiket değerlendirmesinden önce kilitlenir. Burada açılmış altı dünya yeni kör test diye tekrar kullanılmaz.
4. **Operasyonel ölçüm:** hedef aileye verilen alarmın hedef pozitiflerdeki yakalaması; normal yanlış alarmlar ve kapsam dışı alarmların getirdiği iş yükü ayrı sayılır. Hedef alarm precision'ında normal ve kapsam dışı hedef-dışı alarmlar açıkça hesaba katılır; bu rapordaki koşullu precision ile karıştırılmaz. %1/%5 kapasite bütün kaynak kayıtlarında korunur.
5. **Eksik kanıt:** kaynak/adapter tarafından doğrulanmış veri kullanılabilirliğiyle karar verilir. SynB2B'nin desteklemediği ödeme dağıtımı kontrolleri ölçülmüş sayılmaz. Çekimser kayıtlar normal yapılmaz; kapsama ve bütün hedef pozitiflerde yakalama korunur.
6. **Aktarım ve hukuk:** yeni sentetik dünya gerçek şirket doğrulaması yerine geçmez. Gerçek fatura/ödeme örneğinde alarm verilen/verilmeyen kayıtlardan bağımsız uzman etiketi; mevzuat açıklamasında ayrı kaynak/madde/uygulanabilirlik değerlendirmesi gerekir.

Bu bölüm yeni deneyin tasarım gereksinimleridir; eğitilmiş yeni model veya tamamlanmış deney olarak raporlanmaz.

## Tekrarlama ve doğrulama

Kaynak yayın: [FinRCA sabit sürüm taksonomisi](https://github.com/PratikGhawate/FinRCA-AI-Bench/blob/76c93ec32536e29826e2ab9e68b58e0351410bc7/docs/failure_taxonomy.md), [şema](https://github.com/PratikGhawate/FinRCA-AI-Bench/blob/76c93ec32536e29826e2ab9e68b58e0351410bc7/docs/schema.md). Ücretsiz DeepSeek işçisi yalnız bu herkese açık kaynakları inceledi; yerel dosya okumadı. İş `9704518039d34022aa522341c0d2581a` tamamlandı, raporlanan maliyet 0. Ana ajan sınıf/alan eşlemesini özgün yerel kaynak şemaları ve dondurulmuş etiketlerle ayrıca doğruladı.

Yayın [rapor ve protokol](benchmarks/payables_pilot_v1/report.json), [yayın bütünlüğü](benchmarks/payables_pilot_v1/publication.json). Kayıt düzeyindeki türetilmiş tablo `outputs/payables_pilot_v1/cases.parquet` içinde yereldir; Git'e ham kayıt veya model eklenmez.

```powershell
.venv/Scripts/python.exe -X utf8 -m payables_pilot.pipeline build
.venv/Scripts/python.exe -X utf8 -m payables_pilot.pipeline verify
.venv/Scripts/python.exe -m pytest -q tests/test_payables_pilot.py tests/test_review_mode.py tests/test_joint_finance_v2.py --basetemp=output/tests/payables-pilot-validation
```

Arayüz doğrulaması: `web/e2e/smoke-payables-pilot.cjs`; gerçek Edge ile masaüstü ve 390px mobil, kaynak/ağ/aile/sonuç filtreleri, hem yanlış alarm hem kaçırılan kaydın kanıtları, mevzuat kapsamı, uyumsuz sürümün gizlenmesi ve GET dışında istek yapılmaması sınanır. Bu tarayıcı kontrolleri kullanıcı adına inceleme kararı yazmaz.

**Son doğrulama:** 25 odaklı test geçti; TypeScript/üretim derlemesi ve lint tamamlandı. Lint'te mevcut üç UI bileşeninin Fast Refresh uyarısı bulunuyor; yeni dosyalarda hata yok. Gerçek Edge ekran kontrolleri geçti, 390px'de sayfa taşması ve tarayıcı çalışma hatası yok. [Doğrulama kaydı](benchmarks/payables_pilot_20261021_validation.json).
