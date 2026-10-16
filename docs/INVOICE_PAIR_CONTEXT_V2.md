# Fatura ilişkileri V2: tespit kazancı ve yeni sentetik ağlar

**Demo:** [Etiketli faturalar · V2](http://127.0.0.1:8000/etiketli-faturalar?version=v2#etiketli-sonuclar). System 1 çalışır; LLM kullanılmadı. Bu deney, satış faturası pilotundaki yöntemleri sınamak için kullanılan **tamamen sentetik B2B işlem ağıdır**. Gerçek bir fabrikanın satış faturalarında başarı ölçümü değildir.

V1'in yakın tutarlı tekrar fatura zayıflığı için, yalnız daha eski işlemlere bakan fatura ilişkileri eklendi. Kalibrasyonda seçilen V2, modeller ve eşikler dondurulduktan sonra oluşturulan **beş yeni ağın 500.000 işlemi / 7.500 enjekte pozitifinde** aşağıdaki sonucu verdi. Geçmiş her ağda boş başlar; normal kayıtların tamamı paydaya dahildir.

| Sabit model | Precision | Recall | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|
| V1 · aynı yeni ağlar | %94,57 | %80,56 | 6.042 | 347 | 1.458 | 492.153 |
| V2 · kalibrasyonda seçilen | **%93,00** | **%87,71** | **6.578** | **495** | **922** | **492.005** |

**536 ek pozitif yakalandı; 148 ek yanlış alarm oluştu.** Recall 7,15 yüzde puan arttı; precision 1,57 puan düştü. Her iki ölçütte birlikte %90 hedefi sağlanmadı. Bu sonuç aynı yayıncı üreticisinin yeni rastgele ağlarında dayanıklılıktır; gerçek şirket, farklı üretici veya ülke aktarımı değildir. Beş ağ, belirsizliğin tümünü temsil etmez.

## Kaynak, kapsam ve etiketler

[SynB2B-Fraud · Zenodo 21668281](https://zenodo.org/records/21668281), Abhishek Sharma, 2026, **CC BY 4.0**. [Kalıcı DOI](https://doi.org/10.5281/zenodo.21668281). Yayıncının orijinal Parquet'i 100.000 işlem / 1.500 enjekte pozitif içerir. Alıcı, satıcı, tutar, zaman, ödeme vadesi ve hesap alanları vardır. Fatura görseli, kalemler, vergi, satış siparişi, sevkiyat ve tahsilat zinciri yoktur. Kaynak senaryoları şirket hilesinin uzmanlarca doğrulanmış etiketleri değildir.

Yeni ağlar, aynı kayıttaki **sabitlenmiş `generate_synb2b_fraud.py`** işleviyle yerelde oluşturuldu. Rastgele yeni bir internet betiği çalıştırılmaz: indirilen üretici byte özeti kontrol edilir, ana program çağrılmaz. Üretici dosyası incelendi; dosya boyutu 12.445 byte, SHA-256 `f2dccd5b603062ef36955ee5459e8c0a40cb353b4652371e18d80d5653a94e1a`. Orijinal Parquet SHA-256 `00d63a34e5658d989671c2603990fb76644fce70aae9e735296173108823509b`.

T2 üreticisi geçmiş meşru bir işleme benzeyen, aynı hesap ve vadeyle 0,2–6,5 gün sonra, yaklaşık ±%1,5 tutar farkıyla yeni bir işlem ekler. Normal işlemlerde de tekrar ve tutar benzerliği olabilir. Bu nedenle “benzer fatura” ilişkisi tek başına kesin mükerrerlik veya hile hükmü değildir.

## Protokol ve model seçimi

1. V1 kaynak/kod/model özetleri doğrulandı; eski ağırlıklar, kararlar ve eşik korunur.
2. Orijinal veride aynı zaman ayrımı kullanıldı: **60.000 eğitim / 20.000 kalibrasyon / 20.000 önceki test**. V1 test hataları geliştirme öncesinde görüldüğü için V2'nin son 20.000 kaydı **yeni kör test değildir**.
3. Plan; kod, kaynak, parametreler ve aşağıdaki beş tohumla eğitimden önce yazıldı. Dört yeni aday yalnız eğitim kayıtlarında öğrenildi. V1 modeli yeniden eğitilmeden beşinci kıyas olarak kullanıldı.
4. Eşikler yalnız kalibrasyonda seçildi: precision ≥%90 ve en az 10 TP sağlayan eşiklerde recall en büyüklenir; uygun eşik yoksa F1 politikası kullanılır. Aday seçimi birlikte P/R hedefini, sonra precision kapısı ve recall/F1/AP sırasını kullanır. Seçimden sonra yeniden fit yapılmaz.
5. Ağırlıklar, eşikler, kalibrasyon sonuçları ve özetleri **yeni ağlar üretilmeden önce** donduruldu. Yeni ağlarda model/eşik ayarı, tohum seçimi veya başarısız kayıt çıkarımı yapılmadı. Bütün beş adayın bütün ağlardaki sonuçları saklandı.

| Aday | Kalibrasyon P | Kalibrasyon R |
|---|---:|---:|
| V1 · dondurulmuş | %90,10 | %75,83 |
| **pair_catboost_d6 · seçilen** | **%90,13** | **%87,50** |
| pair_catboost_d8 | %90,41 | %82,50 |
| pair_catboost_balanced | %90,18 | %84,17 |
| pair_multiclass_d6 | %90,52 | %79,58 |

Seçilen eşik **0,4336249942044461**; model 700 ağaç, derinlik 6, öğrenme oranı 0,04. Dengeli ağırlıklı, derin ve çok sınıflı adaylar kalibrasyonda seçilmedi. Çok sınıflı adayda senaryo yalnız eğitim hedefidir; tahmin girdisi değildir. Skorlar kalibre edilmiş hile olasılığı olarak sunulmaz.

## Eklenen 22 özellik

V1'in 52 özelliği korunup toplam **74** özellik kullanıldı. Yeni alanlar aynı alıcı/satıcı ilişkisinin son 7/30/90 günlük gözlenebilir geçmişini özetler:

- En yakın tutarlı önceki işlemin tutar farkı, yaşı, vade ve hesap eşleşmesi.
- Aynı hesap/vade içindeki en yakın işlem, tutar benzerliği sayısı ve aralığı.
- Geçmiş medyan işlem aralığına göre yeni işlemin ne kadar erken geldiği.
- Son işlem bağlamı ve geçmişte görülen benzer tekrarların oranı.

Her zaman damgasındaki işlemler, o damgadaki diğer işlemler geçmişe eklenmeden puanlanır. Gelecek işlem, etiket, senaryo, ham kimlik değeri veya kimlik sıralaması model özelliği değildir. Alıcı/satıcı/hesap kimlikleri yalnız eşitlik ve geçmiş gruplaması içindir. Kaynak referans kimlikleri ayrı kanıt dosyasındadır; 74 model sütununa girmez.

Yeni ağlarda geçmiş yalnız daha önce gözlenen **etiketsiz** kayıtlarla güncellenir. Bu protokol sabit sınıflandırıcıyla sıralı çıkarımdır; bütün ağı görerek geriye dönük özellik üretme değildir. Alıcı/satıcı ilişkileri orijinal zaman dilimleri arasında devam edebilir; şirket veya ilişki ayrımlı test değildir.

## Yeni ağların bütün sonuçları

Her tohum: 100.000 işlem, 1.500 pozitif, beş türün her birinde 300 pozitif. Parametreler `n=100000`, `fraud_rate=0.015`, `span_days=540`, `start=2024-01-01`.

| Önceden belirlenen tohum | TP / FP / FN | Tüm kayıt P | Tüm kayıt R | T2 V2 TP/300 | T2 V1 TP/300 |
|---|---|---:|---:|---:|---:|
| 2026101601 | 1.314 / 82 / 186 | %94,13 | %87,60 | 181 | 78 |
| 2026101602 | 1.310 / 110 / 190 | %92,25 | %87,33 | 177 | 91 |
| 2026101603 | 1.312 / 93 / 188 | %93,38 | %87,47 | 186 | 75 |
| 2026101604 | 1.330 / 125 / 170 | %91,41 | %88,67 | 197 | 92 |
| 2026101605 | 1.312 / 85 / 188 | %93,92 | %87,47 | 172 | 88 |

V2'nin beş ağdaki senaryo sonucu:

| Yayıncı senaryosu | TP / pozitif | Recall |
|---|---:|---:|
| T1 · Yeni satıcı işlem patlaması | 1.295 / 1.500 | %86,33 |
| **T2 · Yakın tutarlı tekrar faturalar** | **913 / 1.500** | **%60,87** |
| T3 · Ödeme vadesi değişikliği | 1.499 / 1.500 | %99,93 |
| T4 · Ortak hesaplı satıcı ağı | 1.371 / 1.500 | %91,40 |
| T5 · Ödeme hesabı yönlendirmesi | 1.500 / 1.500 | %100 |

T2, V1'in **424/1.500 = %28,27** sonucundan yükseldi; **587 tekrar hâlâ kaçıyor**. Genel recall bunu tek başına anlatmaz. Her ağın son %20 dönemindeki P/R de arayüzde ayrı gösterilir. Geçmişin birikmesi ve daha kolay T3/T5 örneklerinin son dönemde yoğunlaşması bu dilimi etkiler; daha yüksek olan bu oranlar 500.000 kaydın birincil sonucunun yerine geçirilmez.

## Önceden görülmüş 20.000 kayıt

| Model | P | R | TP | FP | FN | TN | T2 |
|---|---:|---:|---:|---:|---:|---:|---|
| V1 | %98,59 | %91,24 | 698 | 10 | 67 | 19.225 | 19/62 · %30,65 |
| V2 | %98,78 | %95,29 | 729 | 9 | 36 | 19.226 | 42/62 · %67,74 |

Bu bir **geliştirme karşılaştırmasıdır**. V2'nin yeni veya gerçek veri başarısı diye sunulmaz. Eski V1 ekranı ve sonuç paketi değişmez. 50 sentetik faturanın temel kural uygunluk testi de ayrı korunur: aynı örneklerde geliştirilmiş V2 19 TP / 0 FP / 1 FN; oracle JSON kullanılır, OCR ölçülmez.

## Çalıştırma ve doğrulama

Temiz klonda `data/`, `outputs/`, ağırlıklar ve satır düzeyinde etiket/tahminler yoktur. Önce [V1 hazırlama adımlarını](LABELED_INVOICE_BENCHMARK.md) tamamlayın. Python kilit bağımlılıkları ve web kurulumu README'dedir.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.pipeline --task-type GPU
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.controls_pipeline
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.controls_pipeline_v2
.\.venv\Scripts\python.exe -X utf8 -m invoice_benchmark.pair_pipeline_v2 --task-type GPU
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests/test_invoice_pair_features_v2.py tests/test_invoice_pair_api_v2.py tests/test_invoice_pair_protocol_v2.py tests/test_invoice_pair_metadata_v2.py tests/test_invoice_pair_artifacts_v2.py
.\run_web.ps1 -Rebuild
# Ayrı terminal:
cd web
node e2e/smoke-invoice-pairs-v2.cjs http://127.0.0.1:8000 --screenshots
```

CPU seçeneği `--task-type CPU`'dur; süre ve sayısal sonuçlar değişebilir. GPU/CPU ortamı plan dosyasına kaydedilir. Tamamlanmış çıktı yeniden çağrıldığında yalnız doğrulanır. Yarım çıktı üzerine yazılmaz; farklı `--output` dizini kullanılır. API varsayılan `outputs/synb2b_pairs_v2` paketini açar. Kaynak, paket veya kod özeti uyuşmazsa HTTP 503 döner; eski metrikler/sessiz V1 dönüşü gösterilmez.

Bu çalıştırmanın analiz kimliği: `8b679efafb5e680ccdc0f76b2165c8f431a8d29d23ee1987001827bfbb44e649`. [Plan, dondurma, rapor ve dosya özetleri](benchmarks/synb2b_pairs_v2). Git yalnız toplu metadata'yı içerir. Yerel paket testi her beş ağın çift özelliklerini ve bütün beş modelin skor/karar/ölçümlerini yeniden hesaplar; kalibrasyon seçimini ve orijinal dönem kanıtlarını da sınar. Kaynak/ağırlık olmayan CI klonunda üç tam paket testi atlanır; metadata ve birim/API testleri çalışır.

## Hocaya 3 dakikalık ek gösterim

1. V2'de **Yeni sentetik ağlarda sabit model deneyi** bölümünü açın: 500.000 kayıt, P=%93,00 / R=%87,71; V1 kıyasını ve yanlış alarm artışını gösterin.
2. İşlem inceleyicide **Yayıncı senaryosu → T2**, **Model sonucu → Doğru alarm** seçin. Kaydı açıp önceki benzer faturanın tarih/tutar/hesap/vadesini gösterin. “İlişki kanıtıdır; benzerlik kesin hile değildir” deyin.
3. **Kaçırılan pozitif → FN** seçin: görülen son dönemdeki 20 T2 kaçırmayı gizlemeyin. Yeni ağların T2 recall'unun %60,87 olduğunu ekleyin.
4. Canlı fatura formunda toplamı değiştirip basit kuralı gösterin. Bu formun model benchmarkından ve ölçümden ayrı olduğunu belirtin.

Güncel çalışma [hazır etiketli fatura/işlem deneyidir](ANA_CALISMA.md); uzman etiketleyici olmadan bu deney sürdürülebilir. Sonraki model turunda zayıf tekrar senaryosu eğitim/kalibrasyonda geliştirilir; başarı yeni, önceden sabitlenmiş değerlendirmede ölçülür. Artık görülen bu beş ağ üzerinde ayar yapıp aynı sonuçları kör test diye kullanmayın. İleride gerçek şirket başarısı iddiası için o kaynağa ait bağımsız doğrulama; kalem, belge ve bağlantı kapsamını genişletmek için yeni alanlar gerekir. System 2 açıklaması eksik tespiti veya veri etiketini tamamlamaz.
