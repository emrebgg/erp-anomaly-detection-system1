# IEEE-CIS gerçek işlem verisinde recall geliştirmesi

Bu çalışma gerçek Vesta e-ticaret işlemlerinde System 1 değerlendirmesidir. ERP muhasebe veya Türk mevzuatı başarısı değildir. System 2/LLM kullanılmaz. [Ekran](http://127.0.0.1:8000/ieee-cis), [v2 geliştirme ekranı](http://127.0.0.1:8000/ieee-cis?version=v2).

## Kaynak ve kimlik

[IEEE-CIS yarışma açıklaması](https://www.kaggle.com/c/ieee-fraud-detection/) gerçek Vesta işlemlerini tanımlar. Kullanılan dosya [OpenML 46858, sürüm 2](https://www.openml.org/api/v1/json/data/46858) kaydının [resmî Parquet kopyasıdır](https://data.openml.org/datasets/0004/46858/dataset_46858.pq): **590.540 işlem, 20.663 pozitif, 456 sütun, 78.250.805 byte**. Yerel SHA-256 `c313ad335223589693e26d5808267ed6ff03d871be5d9bb63deb3b847fa4b891`.

Bu SHA ilk yerel alımı sabitler; yayıncı tarafından bağımsız yayımlanmış Parquet checksum'u değildir. OpenML'nin `c61486155714ac7b9975dcdb96a060b9` MD5'i **ARFF** dosyasına aittir, Parquet için kullanılmaz. Boyut, kaynak kimliği, şema, satır/pozitif sayısı ve zaman alanı ayrıca denetlendi. Yayıncı etiketi kategorik `0.0/1.0` biçiminden kesin denetimle 0/1'e çevrildi; başka değer kabul edilmez.

Bu aynada `TransactionID` yoktur. `row_id` özgün dosya sırası, gerçek işlem/müşteri kimliği değildir. 23 tamamen boş tireli `id-XX` alanı ham kaynakta korunur; model özellikleri yalnız eğitimden öğrenilen boş alan kararıyla elenir. Alt çizgili `id_XX` alanları farklıdır.

Lisans metadata'sı `Kaggle and IEEE CIS` der; ayrıntılı izin veya yeniden dağıtım hakkı çıkarılmaz. Ham kaynak, ağırlıklar ve satır tahminleri Git dışında tutulur. OpenML yükleme/collection tarihi, gerçek işlemlerin takvim tarihi diye sunulmaz.

## Önceden sabitlenen zaman ayrımı

Başlangıç `TransactionDT=86.400`; ilk 120 gün eğitim, sonraki 30 gün doğrulama, kalan yaklaşık 32 gün değerlendirme.

| Bölüm | Sınır | İşlem | Pozitif |
|---|---|---:|---:|
| Eğitim | DT < 10.454.400 | 414.394 | 14.599 |
| Doğrulama | 10.454.400 ≤ DT < 13.046.400 | 83.534 | 2.850 |
| Son dönem | DT ≥ 13.046.400 | 92.427 | 3.213 |
| Önceki tekrarlar çıkarıldı | Eğitim/doğrulama | 185 | 1 |

Ham girdi grupları zaman/etiket/kimlik dışındaki tüm alanlarla oluşturulur. Pandas 64-bit satır hash'i eşleşirse tam ham değer eşitliği kontrol edilir; hash çakışması sessiz birleştirme yerine hata verir. Sonraki dönemde aynı girdi varsa önceki kopya çıkarılır. Bölümler arasında grup kesişimi sıfır; **89.214 son dönem negatifi ve bütün son dönem işlemleri korunur**. Sonraki etiketsiz X değerlerini kullanan bu çevrimdışı tekrar temizliği gerçek zamanlı protokol değildir. Gerçek müşteri bağımsızlığı kanıtlanmaz.

## Üç politika

Model ve eşik yalnız doğrulamada seçilir; her politika en az 10 TP ister:

- `precision90`: precision ≥%90 altında en yüksek recall.
- `balanced80`: precision ≥%80 altında en yüksek recall; **ana politika**.
- `recall90`: recall ≥%90 altında en yüksek precision.

Uygun nokta yoksa maksimum F2 yedeği kullanılır ve `feasible=false` açıkça gösterilir. Kararlar `score >= threshold`. Bütün negatifler paydada kalır; FP/10.000 negatif ve %95 Wilson aralıkları raporlanır. Doğrulama hedefi, sonraki zamanda sağlanacağı anlamına gelmez. Ortalama/maksimum skorlar dahil skorlar kalibre edilmiş olasılık değildir.

Her modelin her politikadaki eşiği, seçilen üç model/eşik, özellik dönüştürücüsü, model parametreleri, kaynak/kod SHA'ları ve ortam sürümleri **ilk ilgili son dönem tahmininden önce** dondurulur. Erken durdurma, SMOTE, negatif azaltma, eğitim+doğrulama refit'i veya test sonucuna göre eşik ayarı yoktur.

## V1 · ilk bağımsız zaman testi

Eğitimden öğrenilmiş kategori frekansları ve boş alan elemesi; küçük CatBoost tabanı, iki daha güçlü GPU CatBoost, iki CPU LightGBM. Aynı beş skorun sabit eşit ortalaması ve maksimumu eklenir: **beş fit, yedi aday**. Kategorik roller yalnız dtype'a bırakılmaz; kart/adres/id kodları da sabit şemayla kategoriktir. Bilinmeyen LightGBM kategorileri eksik kategoriye gider; sözlük doğrulama/testten öğrenilmez.

| Politika | Doğrulamada seçilen | TP / FP / FN | Precision | Recall |
|---|---|---|---:|---:|
| Precision ≥%90 | LightGBM Balanced | 941 / 143 / 2.272 | %86,81 | %29,29 |
| **Dengeli ≥%80** | **LightGBM Balanced** | **1.273 / 425 / 1.940** | **%74,97** | **%39,62** |
| Recall ≥%90 | Beş model ortalaması | 2.780 / 18.685 / 433 | %12,95 | %86,52 |

Her iki %90 hedefi birlikte karşılanmadı. Ana adayın AP'si **0,5163**. Aynı özelliklerde küçük CatBoost tabanı dengeli politikada **1.084 TP / 370 FP / 2.129 FN**, precision **%74,55**, recall **%33,74** verdi. Seçilen güçlü aday **189 ek pozitif**, **55 ek yanlış alarm**, yaklaşık **5,88 yüzde puan ek recall** sağladı. Bu sonuç ULB'nin %70,43 recall'ıyla doğrudan model sıralaması değildir; farklı veri/etiket ve protokol vardır.

Analiz: `e782fc20996d3c3d5cfe64360e8ff37412efbf5af4669edd21b670a75034c31e`. [Aggregate rapor](docs/benchmarks/ieee_real_recall_v1/report.json).

## V2 · görülen dönemde bağlam geliştirmesi

V1 son dönem sonuçları görüldükten sonra başlatıldı. `prior_test_seen=true`, `independent_test=false`. **Bağımsız kör test değildir.** V1 korunur; v2 eski raporu değiştirmez ve sonuçtan sonra yeni kazanan seçmez.

Yeni özellikler, [NVIDIA'nın IEEE-CIS çözüm incelemesindeki](https://developer.nvidia.com/blog/leveraging-machine-learning-to-detect-fraud-tips-to-developing-a-winning-kaggle-solution/) birleşik alanlar ve grup istatistikleri yaklaşımından yararlanır. Burada değerlendirme nüfusundan referans öğrenilmez:

- Gözlenen saatin/göreli haftanın döngüsü; gerçek takvim günü iddiası yok.
- `DT/86400-Dk` matematiksel farkları ve D1 farkının tabanı. Bunlar hesap açılış tarihi diye yorumlanmaz.
- Kart/adres/e-posta birleşimleri; gerçek müşteri kimliği değildir. Türlü JSON kodlaması ayraç ve eksik değer çakışmasını önler.
- Yalnız eğitimden kategori/birleşim frekansları.
- Üç birleşim için tutar sayısı/ortalaması/popülasyon standart sapması. Eğitim satırında kendi tutarı referanstan çıkarılır; doğrulama/son dönem yalnız sabit eğitim referansına bakar. Yeni grup sayısı 0, bilinmeyen ortalama/sapma NaN.

Küçük taban korunur; güçlü adaylarda ağaç kapasitesi artırılır. Bu nedenle güçlü v1/v2 karşılaştırması yalnız özellik etkisini izole etmez. Aynı küçük tabanın v1/v2 karşılaştırması ayrıca gösterilir. Beş fit/yedi aday ve üç politika korunur. Tamamlanan v2: **516 girdi, 53 kategorik alan**, beş fit; hedefler ve parametreler görülen dönemin yeni tahmininden önce sabitlendi.

| Politika | Doğrulamada seçilen | TP / FP / FN | Precision | Recall |
|---|---|---|---:|---:|
| Precision ≥%90 | Beş model maksimumu | 1.397 / 266 / 1.816 | %84,00 | %43,48 |
| **Dengeli ≥%80** | **Beş model ortalaması** | **1.731 / 694 / 1.482** | **%71,38** | **%53,87** |
| Recall ≥%90 | CatBoost SqrtBalanced | 2.749 / 14.931 / 464 | %15,55 | %85,56 |

Ana politikada v1'e göre **458 ek pozitif** yakalandı, **269 ek yanlış alarm** oluştu: recall **%39,62 → %53,87**, precision **%74,97 → %71,38**. AP **0,5163 → 0,6261**. Bu noktalar her sürümün doğrulamada seçilmiş model/eşiğine aittir; eşit test precision'ında kontrollü karşılaştırma değildir. **Birlikte %90 hedefi karşılanmadı.** Yüksek recall modunda yanlış alarm 18.685'ten 14.931'e azaldı; aynı anda 31 ek pozitif kaçırıldı. Recall yükselmiş gibi sunulmaz.

Aynı küçük CatBoost tabanında yalnız bağlam özellikleri eklendiğinde ana politika **1.084 → 1.669 TP**, recall **%33,74 → %51,95**, precision **%74,55 → %69,28**, FP **370 → 740** oldu. GPU eğitiminin bit düzeyindeki rastlantısallığı ve eşiklerin ayrı doğrulamada seçilmesi nedeniyle bu tek koşu bir nedensel etki veya istatistiksel anlamlılık kanıtı değildir.

V2 analiz: `bb9a7cbc5b4ff532e689272cdd86bbc1ea7573bb0511cb989ce147606a0d33cf`. [Aggregate rapor](docs/benchmarks/ieee_context_recall_v2/report.json). Geliştirme sonucu; bağımsız yeni dönem/şirket verisinde tekrar sınanmalıdır.

## Çalıştırma ve kanıt

```powershell
.\.venv\Scripts\python.exe -X utf8 -m ieee_benchmark.pipeline
.\.venv\Scripts\python.exe -X utf8 -m ieee_benchmark.pipeline_v2
```

V1 `outputs/ieee_real_recall_v1`, v2 `outputs/ieee_context_recall_v2` altına yazar. Tam paket varsa komut yeniden eğitim yerine doğrular. Farklı kod/kaynak/planla kısmi koşu sürdürülmez; kayıtsız dosya üzerine yazılmaz. GPU CatBoost bit düzeyinde deterministik değildir; tamamlanan modeller hash'le sabitlenir.

`/api/ieee/report`, `/examples`, `/evidence/{row_id}` için `version=v1|v2`, `mode=balanced80|precision90|recall90`, `model=selected|aday` kullanılır. Her public çağrı kaynak/kod/model/çıktı byte'larını doğrular. Servis bütün model/politika metriklerini ilk yüklemede yeniden hesaplar; kanıt gerçek modeli çalıştırıp skoru yeniden üretir. Birleşimde her bileşenin native TreeSHAP katkısı ayrı doğrulanır; ortalama/maksimum için tek bir toplamsal SHAP uydurulmaz. Hatalı paket 503, bulunmayan satır 404, geçersiz sorgu 422 verir; UI eski sonuçları gizler.

## LLM ve donanım kararı

Yerelde RTX 5070 Ti, 16 GB VRAM ve CUDA çalışan PyTorch doğrulandı; CatBoost GPU deneme eğitimi geçti. LLM API anahtarı okunmadı, kullanılmadı veya kaydedilmedi. Anahtar sohbete yazılmamalıdır.

LLM, maskelenmiş sayısal bileşenlerin veya yetersiz ERP etiketlerinin yerini tutmuş sayılmaz. [TabLLM](https://proceedings.mlr.press/v206/hegselmann23a.html) anlamlı alan metinleriyle farklı bir yaklaşım araştırır; buradaki recall artışını ölçmeden garanti etmez. Yerel [Qwen3-8B GGUF](https://huggingface.co/Qwen/Qwen3-8B-GGUF) açıklama katmanında ayrıca denenebilir; bu tur tespit ölçümüne karıştırılmadı. Sonraki System 2 çıktısı yalnız doğrulanmış kanıta dayanmalı; eksik iş/mevzuat anlamını uydurmamalıdır.
