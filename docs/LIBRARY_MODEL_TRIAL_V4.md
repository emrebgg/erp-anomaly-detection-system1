# Model geliştirme deneyi V4 · 11 Kasım 2026

**Beş kaynakta 70 aday/tarif karşılaştırması ve iki aşamalı gerçek değerlendirme
tamamlandı.** F1 iki kaynakta yükseldi, iki kaynakta geriledi, birinde aynı
kaldı. Kesinlik ve yakalamanın birlikte %80 hedefi yine hiçbir kaynakta
sağlanmadı. Bu sonuçlar canlı modelin yerine geçirilmedi.

Uygulamada **Model başarımı → Yeni modelleri karşılaştır** düğmesi deney
bölümüne gider. Önceki ve yeni adayın ayrı değerlendirme kesinliği,
yakalama ve F1'i yan yana; ayrıntıda hata sayıları, genel/dengeli doğruluk,
sınıf/grup desteği ve bütün adayların doğrulama sonuçları görünür.
JSON kanıt indirilebilir. Bölüm kaydedilmiş geliştirme kanıtıdır; kaynak
bu kurulumda bulunmasa da önceki ölçümü gösterebilir. Ekranı açmak eğitim
veya model üretimi başlatmaz.

## Önceden sabitlenen yöntem

[Plan](LIBRARY_MODEL_TRIAL_PROTOCOL_V4.md) denemeden önce commitlendi.
Mevcut dört adayın yanına altı sabit aday eklendi: ağırlıksız ve düzenlenmiş
ExtraTrees, dengeli RandomForest, ağırlıksız ve daha kapasiteli/düzenlenmiş
HistGradientBoosting ve iki ağırlıksız adayın eşit ortalaması. SynB2B/AB'de
iki referans tarifi, diğerlerinde tek tarif vardır: 56 bağımsız kestirici
eğitimi ve bunların 14 eşit ağırlıklı birleşimi, toplam 70 aday karşılaştırması.
Kaynaklar, grup bölümleri ve izinli özellikler aynıdır; kimlik/etiket
sütunu eklenmedi. Model ve eşik aynı doğrulama kuralıyla seçildi.

Önce beş kaynağın bütün seçimleri ve model dosyası özetleri `frozen.json`
ile donduruldu. Ayrı komut bundan sonra değerlendirme tahminlerini ve
etiket karşılaştırmasını yaptı. Sonuçtan sonra ayar/eşik değiştirilmedi.
Seçim işlevi yalnız öğrenme/doğrulama etiketlerini kabul eder; değerlendirme
etiketi değiştirilince bu izdüşüm değişmez. Önceki dört aday portföyünün
değerlendirme TP/FP/TN/FN sayıları canlı raporlarla birebir yeniden üretildi.
Bu kaynakların eski sonuçları geliştirmede görülmüştür; deney **yeni bağımsız
kör test değildir**. Farklı kaynaklar tek başarı oranına toplanmaz.

## Aynı değerlendirme kayıtlarında önceki → deney

| Kaynak | Kesinlik | Yakalama | F1 | Yanlış alarm FP | Kaçırılan FN |
|---|---:|---:|---:|---:|---:|
| SynB2B, yayıncı sentetik | %87,64 → %93,55 | %78,52 → %77,85 | %82,83 → %84,98 | 33 → 16 | 64 → 66 |
| SAP muhasebe, yayıncı sentetik | %62,38 → %61,29 | %71,07 → %67,86 | %66,44 → %64,41 | 240 → 240 | 162 → 180 |
| SAP değişiklik, yayıncı sentetik | %83,54 → %80,95 | %73,91 → %73,91 | %78,43 → %77,27 | 67 → 80 | 120 → 120 |
| ERPsim, simülasyon | %31,58 → %41,67 | %60 → %50 | %41,38 → %45,45 | 13 → 7 | 4 → 5 |
| Avrupa kartelleri, gerçek kaynak | %40,76 → %40,76 | %97,73 → %97,73 | %57,53 → %57,53 | 750 → 750 | 12 → 12 |

SynB2B'nin F1 ve kesinliği yükselse de iki ek hedef kaçırıldı; dengeli
doğruluk %89,17'den %88,88'e indi. ERPsim'de yalnız on pozitif vardır;
F1 artarken yakalama %60'tan %50'ye, AP %62,68'den %50'ye indi. SAP
muhasebede doğrulama kesinliği %53,96'dan %92,40'a çıkmasına rağmen ayrı
değerlendirme kesinliği geriledi. Doğrulamada yüksek sayı, başka gruplara
genelleme güvencesi değildir. SAP'de üç, AB'de iki değerlendirme bileşeni
vardır; bağımsız grup desteği sınırlıdır.

**Karar:** Bu aday portföyü canlı dedektöre otomatik alınmadı. Kaynak
bazında test skoruna bakarak iyi görünen denemeyi seçmek de bağımsız
doğrulama sayılmaz. Yeni mühürlü kaynak/grup değerlendirmesi ve daha geniş
pozitif/grup desteği gerekir. Bağımsız kurum, anlam veya hukuk doğruluğu
ölçülmüş sayılmaz. Aktif 16 rapor ve gerçek LLM makbuzları korunur.

## Kanıt ve tekrar

`research_tools.benchmark_library_models_v4` aracı `develop` ve `evaluate`
adımlarını ayrı çalıştırır. Kimlikler, bölümler, model ve seçim dosyası
özetleri doğrulanmadan değerlendirme yapılmaz; mevcut sonuç üzerine
yazılmaz. Pickle modelleri ve tekil tahmin dosyaları yalnız yerel `output`
dizinindedir; uygulama, Git ve dağıtım ZIP'i bunları içermez.

Uygulamanın `model-trial-v4.json` kanıtı SHA-256 ile sabittir:
`bdb2e22dc68589bfc1deafecfc08ec4089d14cebc89ec07d45e8cd426c3b55c6`.
Kaynak kimlikleri ve karar sayıları okunurken doğrulanır. Kanıt değişirse
API hata verir, arayüz eski deney tablosunu gizler.

56 hedefli Python testi, 69 arayüz testi, lint, tür kontrolü ve derleme
geçti. Önceki 1.685 testlik genel denetim bu çalışmada yeniden yapılmış
sayılmaz. [Aşamalı deney ve uygulama kanıtları](benchmarks/library_model_trial_v4/README.md).

Gerçek tarayıcıda 50 oran bağımsız hesaplandı; önceki modellerin hata
sayıları canlı beş raporla eşleşti. Bütün aday tabloları, üst düğmeden
erişim, JSON indirme ve 375/768/1440/1920 pikselde yerleşim kontrol edildi.
Değişmiş kanıt yanıtında eski tablo gizlendi. Önceki model başarımı ve
özgün kayıt akışı da tekrar geçti. Analiz/üretim isteği gönderilmedi.
Gerçek yeniden açılıştan sonra 16 rapor, LLM bilgileri ve üç kullanıcı
dosyası/yedi olayın bütün alanları aynı kaldı.

ZIP'ten yeni çıkarılmış V11'in kendi Python ortamında da deney ekranı,
70 aday karşılaştırması, indirme, değişmiş kanıt durumu ve dört genişlik
geçti. Aynı kopyada mevcut iki saklanmış model raporunun özgün kayıt ve
başarım akışı da geçti. Bu, deney modellerinin pakette yeniden eğitildiği
anlamına gelmez; arşivlenmiş deney açıkça ayrı gösterilir.

[V11 Windows paketi](../output/local-build/releases/Cerno-20261111-model-trial-v11.zip):
478.566.090 bayt; 8.276 dosyası doğrulandı. 199 çalışma/arayüz dosyası
güncel kaynakla birebir; sabit deney kanıtının özeti eşleşiyor. Kullanıcı
veritabanı, çalışma önbelleği ve bu deneyin eğitilmiş modelleri pakette yok.
Bağımlılıkların kendi eski test dosyaları deney modelleri sayılmaz.
SHA-256: `df383d378fa8564a5ed8766bd98af10ff61570dd3c168aea0f58a37cdef9de0b`.
Paket içindeki belge üretim anını; bu dış belge son kabulü ve 56 kestirici /
14 birleşim sayımının açık ayrımını gösterir.

Kaynaklar: [scikit-learn karar eşiği](https://scikit-learn.org/stable/modules/classification_threshold.html),
[ayrı veride eşik seçimi ve aşırı uyum](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TunedThresholdClassifierCV.html),
[gruplu doğrulama](https://scikit-learn.org/stable/modules/cross_validation.html).
