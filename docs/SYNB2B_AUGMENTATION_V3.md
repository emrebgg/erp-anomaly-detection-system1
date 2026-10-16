# SynB2B V3: sade arayüz ve ayrı ağlarla eğitim

**Ana ekran:** [Sonuçlar](http://127.0.0.1:8000/) · [İşlem inceleme](http://127.0.0.1:8000/synb2b-inceleme) · [Fatura denemesi](http://127.0.0.1:8000/fatura-denemesi). İlk iki sayfa etiketli SynB2B model deneyidir; üçüncüsü ayrı, stateless temel iş kuralı gösterimidir. Eski deneyler **Diğer çalışmalar** altında korunur; eski muhasebe özeti `/arastirma/genel-bakis` yolundadır.

## Ana sonuç: aynı 500.000 yeni kayıtta kıyas

Model/eşik dondurulduktan sonra oluşturulan beş test ağının bütün normal ve pozitif kayıtları değerlendirilir. Her ağ geçmişi boş başlatır; önceki etiketsiz işlemler geçmişi günceller, sınıflandırıcı yeniden eğitilmez.

| Sabit model | Precision | Recall | F1 | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|---:|
| V2 · aynı yeni kayıtlar | %92,76 | %86,99 | 0,8978 | 6.524 | 509 | 976 | 491.991 |
| **V3 · seçilen d6** | **%90,37** | **%93,48** | **0,9190** | **7.011** | **747** | **489** | **491.753** |

Net **487 ek TP / 238 ek FP**; kaçırılan pozitif sayısı 976'dan 489'a indi. Recall +6,49 yüzde puan, precision −2,39 puan değişti. Önceden belirlenen birleşik P/R ≥%90 kabul kapısı geçildi. **İki test ağında precision %90'ın altındadır**; ağlar veya şirketler için genel bir başarı garantisi değildir.

Model ve eşik testten seçilmedi: `aug_catboost_d6`, **0,3520850197321028** eşiğiyle kalibrasyonda seçilip donduruldu. Testte farklı bir adaya geçilmedi. Derin model, çok sınıflı model ve tekrar uzmanıyla sabit maksimum birleşimi de sonuçlarıyla korunur.

Kayıt bazında sonradan yapılan eşleştirilmiş hata incelemesi: V2'nin bulamadığı **521** pozitif bulundu, V2'nin bulduğu **34** pozitif artık kaçırıldı; **322** yeni yanlış alarm oluştu, **84** eski yanlış alarm kalktı. Net artış bütün eski başarıların korunduğu anlamına gelmez. Bu hesap dondurulmuş iki flag sütunu ve yayıncı etiketleri üzerinde yapılmıştır; model/eşik değiştirilmemiştir.

## Kaynak ve etiketler

[SynB2B-Fraud · Zenodo 21668281](https://zenodo.org/records/21668281), Abhishek Sharma (2026), **CC BY 4.0**, [DOI](https://doi.org/10.5281/zenodo.21668281). Orijinal dosya 100.000 işlem / 1.500 enjekte pozitif içerir. `fraud_injected` ve `fraud_topology` yayıncının ürettiği etiketlerdir; model tahmini doğruluk etiketi yapılmaz.

Yeni ağlar aynı kaydın sabitlenmiş üreticisiyle yerelde oluşturuldu. Üretici SHA-256: `f2dccd5b603062ef36955ee5459e8c0a40cb353b4652371e18d80d5653a94e1a`; orijinal Parquet SHA-256: `00d63a34e5658d989671c2603990fb76644fce70aae9e735296173108823509b`. Yayıncı boyut/MD5 kaydı da tekrar doğrulandı. İncelenmiş, özet doğrulamasından geçen modülün yalnız üretim işlevi çağrılır; `main()` çalıştırılmaz.

**Bütün veri sentetiktir.** Değerlendirme birimi işlem kaydıdır; fatura görseli veya bağımsız hile vakası değildir. Tutar, vade, hesap ve alıcı/satıcı ilişkileri incelenir. Kalem, vergi, sipariş, mal kabul, OCR, Türkiye mevzuatı veya bütün P2P zinciri bu modelle doğrulanmaz. Uzman etiketleyici bu sentetik ölçümün önkoşulu değildir; gerçek şirket başarısı ayrıca o veriye ait doğrulama gerektirir.

## Önceden sabitlenen ayrım

| Rol | Kaynak / tohumlar | İşlem | Pozitif |
|---|---|---:|---:|
| Eğitim | Orijinal verinin yalnız ilk 60.000 eğitim kaydı + `2026101611`, `2026101612`, `2026101613` | 360.000 | 4.995 |
| Kalibrasyon | `2026101614`, `2026101615` | 200.000 | 3.000 |
| Yeni test | `2026101621`–`2026101625` | 500.000 | 7.500 |

Her üretilen ağ 100.000 işlem, 1.500 pozitif, her türde 300 pozitif içerir. Parametreler `n=100000`, `fraud_rate=0.015`, `span_days=540`, `start=2024-01-01`. Önceki V2 test tohumları `2026101601`–`2026101605` hiçbir role alınmadı. Orijinal kalibrasyon/test satırları da V3 eğitimine eklenmedi.

Bu bir tohum/ağ ayrımıdır; gerçek şirket ayrımı değildir. Ham kimlik adları farklı ağlarda tekrar edebilir. Her ağın geçmiş özellikleri bağımsız hesaplanır; kimlikler yalnız eşitlik/grup ve kaynak ilişkisi için kullanılır. Birleştirilmiş eğitim ve inceleme kimliklerine ağ öneki eklenir; ağ/tohum kimliği model özelliği değildir.

Plan eğitimden önce; dört yeni ağırlık, bütün eşikler, kalibrasyon sonuçları ve geliştirme dosyaları test üretiminden önce kaydedildi. Test üretimi tamamlanmış dondurma gerektirir. Her testten önce ve final raporundan sonra kod/ağırlık/geliştirme özetleri tekrar kontrol edilir. Tamamlanmış paket üzerine yazılmaz.

## Öğreniciler ve seçim

**74 geçmiş özelliği değişmedi**: V2'nin 52 temel + 22 fatura ilişkisi alanı. Eşzamanlı olaylar birbirinin geçmişi değildir. Etiket, senaryo ve ham kimlik değerleri tahmin girdisi olmaz. Yenilik, ayrı üretilmiş ağlarla daha çeşitli eğitim/kalibrasyon ve sınırlı aday karşılaştırmasıdır. Kapasite de değiştiğinden bütün kazancı yalnız veri sayısına atfeden bir nedensel ablasyon iddiası yapılmaz.

Dört yeni öğrenici 1.000 iterasyon, öğrenme oranı 0,04 ve seed 42 ile eğitildi: CatBoost d6/d8, çok sınıflı d6 ve T2 uzmanı d6. Çok sınıflı adayda senaryo yalnız eğitim hedefidir. T2 uzmanında hedef T2=1, normal ve diğer türler=0'dır. `aug_t2_max`, genel d6 ile uzman skorlarının sabit maksimumudur; öğrenilmiş veya testte ayarlanmış birleşim değildir. Uzman tek başına ana aday yapılmadı.

Her yeni adayın eşiği **iki kalibrasyon ağının her birinde P≥%90 ve en az 10 TP** sağlayan eşiklerde birleşik recall en büyüklenerek seçilir; uygun eşik yoksa birleşik maksimum F1 kullanılır. Aday seçimi önce bu ağ kapısını, sonra recall/F1/AP'yi kullanır. V2 kıyası eski eşiğini korur. Kabul kapısı yalnız dondurulmuş adayın ana kullanıma alınmasını kabul/reddeder; testten alternatif model/eşik seçmez.

| Aday | Kalibrasyon P / R | Yeni 500k P / R | TP / FP / FN |
|---|---|---|---|
| V2 · dondurulmuş | %93,58 / %87,00 | %92,76 / %86,99 | 6.524 / 509 / 976 |
| **Genel d6 · seçilen** | **%90,65 / %93,37** | **%90,37 / %93,48** | **7.011 / 747 / 489** |
| Genel d8 | %90,76 / %93,27 | %90,48 / %93,23 | 6.992 / 736 / 508 |
| Çok sınıflı d6 | %90,55 / %93,30 | %90,32 / %93,23 | 6.992 / 749 / 508 |
| Genel d6 + T2 maksimum | %90,75 / %93,20 | %90,58 / %93,25 | 6.994 / 727 / 506 |

## Türler ve bütün test ağları

| Tür | V2 TP / 1.500 | V3 TP / 1.500 | V3 recall | V3 FN |
|---|---:|---:|---:|---:|
| T1 · Yeni satıcı patlaması | 1.280 | 1.404 | %93,60 | 96 |
| **T2 · Yakın tutarlı tekrarlar** | **882** | **1.174** | **%78,27** | **326** |
| T3 · Vade değişikliği | 1.499 | 1.500 | %100 | 0 |
| T4 · Ortak hesaplı satıcı ağı | 1.363 | 1.433 | %95,53 | 67 |
| T5 · Hesap yönlendirmesi | 1.500 | 1.500 | %100 | 0 |

T2 recall'u aynı yeni kayıtlarda **%58,80 → %78,27**; en zayıf tür hâlâ T2'dir. V2'nin önceki başka beş tohumdaki %60,87 değeri bu eşleştirilmiş kıyasın paydası değildir.

| Test tohumu | P | R | TP / FP / FN | T2 TP / 300 |
|---|---:|---:|---|---:|
| 2026101621 | **%89,99** | %93,47 | 1.402 / 156 / 98 | 231 |
| 2026101622 | %90,23 | %93,60 | 1.404 / 152 / 96 | 240 |
| 2026101623 | **%89,51** | %93,27 | 1.399 / 164 / 101 | 232 |
| 2026101624 | %91,63 | %93,40 | 1.401 / 128 / 99 | 234 |
| 2026101625 | %90,53 | %93,67 | 1.405 / 147 / 95 | 237 |

Beş ağ sınırlı bir dayanıklılık örneklemidir. Geliştirmede aynı üretici ve önceki V1/V2 sonuçları biliniyordu. Yeni test tohumlarının dondurmadan sonra üretilmesi başka üretici/şirket genellemesi sağlamaz. Güven aralığı veya her tür/ağda ≥%90 başarısı iddia edilmez. Yeni beş ağ artık görülmüştür; bir sonraki ayar turunda yeni kör test olarak yeniden kullanılamaz.

## Çalıştırma ve doğrulama

Temiz klonda Python kilit bağımlılıklarını kurun; ham veri ve ağırlıklar Git'te yoktur. Önce V1, kontrol ve V2 kıyas paketleri gerekir:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.pipeline --task-type GPU
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.controls_pipeline
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.controls_pipeline_v2
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.pair_pipeline_v2 --task-type GPU
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.augmentation_pipeline_v3 --task-type GPU
.\run_web.ps1 -Rebuild
```

CPU seçeneği `--task-type CPU`; süre ve sayısal sonuçlar değişebilir, gerçek ortam planda kaydedilir. Tamamlanmış çıktı tekrar çağrıldığında yalnız doğrulanır. Yarım çıktı korunur; başka `--output` kullanılabilir, API varsayılan `outputs/synb2b_augmented_v3` yolunu okur. Hazır olmayan/değişen paket 503 verir; başka sürüme sessiz dönüş yoktur. Eski API varsayılanı V1'dir; sade arayüz açıkça V3 ister.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests/test_invoice_augmentation_v3.py tests/test_invoice_augmented_api_v3.py tests/test_invoice_augmented_metadata_v3.py tests/test_invoice_augmented_artifacts_v3.py
cd web
npm run build
npm run lint
node e2e/smoke-invoice-workspace.cjs http://127.0.0.1:8000 --version=v3 --screenshots
node e2e/smoke-invoice-workspace.cjs http://127.0.0.1:8000 --version=v2
```

Yerel tam paket denetimi beş modelin tüm 500.000 test skoru/flag/ölçümlerini, kalibrasyon eşik/seçimini ve her rolden bir ağın 74 geçmiş özelliğini yeniden hesaplar. Bütün normal kayıtlar paydada kalır; kaynak referansların aynı ağ/ilişkide daha eski olduğu doğrulanır. 51 odak/regresyon testi geçti; banka alanının kaynak kanıtına eklenmesi ayrıca sınanır. Ağırlık/veri olmayan CI'da dört tam paket testi atlanır; metadata/birim/API testleri çalışır.

Analiz kimliği **`6ef0cfa08333d3d1e975c7ffa74fa5162b3fae28ae35108283839b12637d45c4`**. [Plan, dondurma, bütün toplu sonuçlar ve dosya özetleri](benchmarks/synb2b_augmented_v3). Git'e yalnız toplu metadata eklenir. Model, ham satır, satır etiketi/tahmini ve özellik matrisi yerelde kalır.

İnceleme kimlikleri `tohum:TX...` biçimindedir; farklı ağlardaki aynı ham işlem kimliği karışmaz. V3 liste/payda bu beş ağın tüm 500.000 kaydıdır. Canlı kural formu ve 50 faturalık önceki uygunluk testi bu ML başarısına eklenmez. Öğrenilmiş skorlar hile olasılığı, hukuki karar veya System 2 gerekçesi değildir.
