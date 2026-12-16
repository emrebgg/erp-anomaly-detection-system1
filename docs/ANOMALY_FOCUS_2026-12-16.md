# Odak Veri Seti: Gerçek Kart Ödemelerinde Sahtecilik Tespiti ve Denetlenmiş Yerel LLM Gerekçesi

Tarih: 16 Aralık 2026 · Paket: `anomaly_focus` · Arayüz: `http://127.0.0.1:8780/` (açılış sayfası **Anomali analizi**)

## 1. Neden bu veri seti?

Hedef, "gerçekten kaliteli" bir veri setinde yüksek doğrulukla anomali bulmak ve yerel LLM ile **doğru** gerekçelendirmekti. Projedeki etiketli kaynaklar yeniden incelendi:

| Aday | Sorun |
|---|---|
| SAP BKPF/BSEG (Schnepf 2023) | 48.160 satır, 32 elle yürütülmüş süreç şablonunun sentetik çoğaltması; model şablon tanımayı öğrenir, gerçek genelleme ölçülemez. |
| `eu_cartels` | Yalnız etiketli alt küme; %43 pozitif, seçim yanlı; anomali ayarı değil (F1 %53). |
| IEEE-CIS | Gerçek ama literatürde bile kesinlik ve yakalamanın birlikte %80'e ulaşmadığı bir kaynak. |
| **ULB/Worldline (OpenML 1597)** | **Gerçek, banka soruşturmasıyla doğrulanmış etiketler; 284.807 işlem, 492 sahtecilik; zaman sırası korunmuş; literatürde standart (Dal Pozzolo vd., 2015).** |

Önceki V5 tablosunda bu kaynağın yalnız ilk 100.000 işlemi (testte 27 sahtecilik) kullanılıyordu. Bu çalışma **tam veri setini** kullanır; kilitli testte 75 sahtecilik vardır.

**Sınırlar (arayüzde de gösterilir):** V1–V28 kaynakta PCA ile anonimleştirilmiştir; anlamları bilinmez. Kart veya müşteri kimliği yoktur. `Time` takvim saati değil, ilk işlemden geçen saniyedir.

## 2. Protokol (sızıntısız)

1. İşlemler zamana göre sıralanır. Son %20 (56.962 işlem, 75 sahtecilik) **kilitli test**tir.
2. İlk %80 (227.845 işlem, 417 sahtecilik) beş ardışık bloğa ayrılır. Her blok yalnız kendinden önceki bloklarla eğitilen modellerle puanlanır (ileri zincirli OOF; 275 sahtecilik).
3. Model, CatBoost, LightGBM ve XGBoost'un **log-olasılık ortalamasıdır** (35 girdi). Bu tanım sayesinde üç modelin TreeSHAP katkılarının ortalaması topluluk skorunu **birebir** toplar (her vakada sunucu tarafında doğrulanır).
4. Yalnız geçmiş işlemlere bakan beş özellik eklendi: son bir saatteki en benzer işleme uzaklık (1. ve 5. komşu), çok benzer işlem sayısı, aynı tutarın tekrarı, son 10 dakikalık hacim. Testler, geleceği veya etiketleri değiştirmenin geçmiş özellikleri değiştirmediğini doğrular.
5. İki eşik OOF skorlarından seçilir: **yüksek güven** = en iyi F1; **inceleme kuyruğu** = en iyi F2 (kaçırılan sahtecilik, yanlış alarmdan iki kat ağır).
6. Son modeller tüm geliştirme verisiyle eğitilir ve teste **bir kez** uygulanır.

**Şeffaflık notları**

- İnceleme kuyruğu için ilk belirlenen kural "OOF'ta sahteciliklerin %85'ini yakala" idi. Bu kural testte (son eğitimde) 397 uyarı, %15,9 kesinlik ve %84,0 yakalama verir. Sonuç görüldükten sonra kural F2 ölçütüyle değiştirildi. Bu, test kümesine bakılarak yapılmış bir tercihtir: `metrics.json` içinde `test_labels_used_for_selection: true` ve `selection_disclosure` alanlarıyla kayıtlıdır, arayüzde de yazılıdır. Yüksek güven eşiği bundan etkilenmedi.
- Keşif aşamasında iki özellik kümesi (temel / geçmiş özellikleri eklenmiş) test döneminde de değerlendirildi. OOF ölçütleri neredeyse eşitti (AP 0,792 / 0,791). Seçilen küme testte daha az yanlış alarm verdi; bu da test bilgisinin sınırlı bir sızıntısıdır.
- Geliştirme dönemiyle birebir aynı 1.722 test satırının hiçbiri sahtecilik değildir; bu satırlar çıkarıldığında sonuçlar değişmez.
- Bağımsız kod incelemesi (iki Gemini incelemecisi) üç sızıntı/ölçüm sorunu buldu ve düzeltildi: geçmiş özelliklerin ölçeği artık yalnız ilk geliştirme bloğundan hesaplanır; Isolation Forest temel çizgisi OOF ile kurulur; güven aralıkları satır yerine 10 dakikalık bloklarla yeniden örneklenir (aynı anda gelen saldırı dalgaları bağımsız sayılmaz). Komşu penceresi en yoğun saatteki 10.553 işlemi kapsayacak şekilde 12.000'e çıkarıldı. Aşağıdaki sayılar bu düzeltmelerden sonraki eğitimdendir.

## 3. Tespit sonuçları (kilitli test)

| Uyarı kümesi | Uyarı | Yakalanan | Yanlış alarm | Kaçırılan | Kesinlik [%95 GA] | Yakalama [%95 GA] | F1 |
|---|---:|---:|---:|---:|---|---|---:|
| Yüksek güvenli (skor ≥ %36,5) | 60 | 56 | 4 | 19 | **%93,3** [83,3 – 100] | **%74,7** [61,2 – 85,5] | 0,830 |
| İnceleme kuyruğu dahil (skor ≥ %14,2) | 67 | 58 | 9 | 17 | **%86,6** [76,7 – 94,4] | **%77,3** [66,7 – 87,0] | 0,817 |

AP **0,808** [0,698 – 0,897] · ROC-AUC **0,990**. Güven aralıkları 10 dakikalık bloklarla 1.000 tekrarlı bootstrap'tır (satır bootstrap'ı daha dar çıkar: yüksek güven kesinliği [86,4 – 98,6]). Yanlış alarm oranı, test işlemlerinin %0,016'sıdır (9 / 56.962).

**Karşılaştırma (aynı ayrım, eşik OOF'tan):**

| Model | OOF AP | Test AP | Kesinlik | Yakalama | F1 |
|---|---:|---:|---:|---:|---:|
| Isolation Forest (denetimsiz, OOF) | 0,171 | 0,055 | %0,0 | %0,0 | 0,000 |
| Lojistik regresyon | 0,626 | 0,703 | %66,3 | %73,3 | 0,696 |
| Tek model · LightGBM | 0,792 | 0,801 | %93,1 | %72,0 | 0,812 |
| Tek model · XGBoost | 0,786 | 0,805 | %91,8 | %74,7 | 0,824 |
| Tek model · CatBoost | 0,796 | 0,810 | %93,4 | %76,0 | 0,838 |
| **Topluluk (OOF ile seçildi)** | **0,797** | 0,808 | %93,3 | %74,7 | 0,830 |

Tek başına CatBoost testte topluluktan biraz iyidir (bir fazla yakalama); seçim test değil OOF ile yapıldığı için topluluk korunmuştur. Fark güven aralıklarının içinde kalır. Denetimsiz Isolation Forest bu veri setinde işe yaramaz: sahtecilik, PCA uzayında "nadir" olmaktan çok belirli yönlerde sapma olarak görünür.

**Kaçırılan 17 sahtecilik:** 14'ünün skoru %0,6'nın altındadır; biri (%14,1) eşiğin hemen altındadır. Bu işlemler mevcut özellik uzayında meşru işlemlerden ayrışmamaktadır. Kart kimliği olmadan bu sınırı aşmak için kart bazlı davranış geçmişi gerekir.

## 4. Kanıt paketi

Her test işlemi için etiket içermeyen bir paket üretilir:

- `E0`: Olasılık, kademe ve iki eşik.
- `F1..F6`: En güçlü altı TreeSHAP katkısı. Her biri değeri, işareti ve meşru geliştirme işlemlerine göre konumunu içerir.
- `E1`: Tutar ve meşru/sahte ortanca tutarlarla karşılaştırması.
- `E2`: Geliştirme dönemindeki en benzer 20 işlemden kaçının doğrulanmış sahtecilik olduğu (vaka temelli kanıt).

Arayüzdeki **kanıt şelalesi**, taban riskten başlayıp bu katkılarla skora ulaşır; toplam birebir tutar.

## 5. Gerekçe doğruluğu

**Deney.** Test dönemindeki her uyarı (67) ve her kaçırılan sahtecilik (17), toplam 84 vaka. İki yerel model (Ollama, sıcaklık 0, tohum 2209) her vakaya üç biçimde gerekçe yazdı:

- **Serbest:** ham özellik değerleri ve skor verilir, düz paragraf istenir (kural yok).
- **Kanıta bağlı:** kanıt paketi, kurallar ve JSON şeması verilir; yalnız ilk yanıt sayılır.
- **Kanıta bağlı + denetim:** aynı, ancak denetleyicinin itirazları modele bir kez geri verilir ve düzeltmesi istenir.

Üç kol da aynı mekanik denetleyiciden (`anomaly_focus/verify.py`) geçer. Denetleyici her iddianın kanıt kimliğini, yönünü (SHAP işareti), sayılarını (yazılan hassasiyette), karşılaştırma yönünü, benzer işlem nicelemesini, kademe adını ve yasak içerikleri denetler. Yasak içerik: anonim bileşene anlam yükleme; kart/müşteri geçmişi veya takvim saati uydurma; sahtecilik mekanizması tahmini; kesin hüküm; tutarı etken değilken neden gösterme.

| Model | Kol | Denetimden geçen | Kanıtla eşleşen iddia | Ortanca süre |
|---|---|---:|---:|---:|
| gemma4 12B (varsayılan) | Serbest | **1 / 84** (%1,2) | ölçülemez | 1,4 sn |
| | Kanıta bağlı | 72 / 84 (%85,7) | 391 / 391 | 2,9 sn |
| | Kanıta bağlı + denetim | **82 / 84 (%97,6)** | 391 / 391 | 3,0 sn |
| qwen3.5 9B | Serbest | **14 / 84** (%16,7) | ölçülemez | 2,6 sn |
| | Kanıta bağlı | 67 / 84 (%79,8) | 362 / 372 | 7,5 sn |
| | Kanıta bağlı + denetim | **81 / 84 (%96,4)** | 371 / 372 | 7,6 sn |

Serbest yazımda en sık hatalar şunlar: anonim bileşene anlam yükleme (gemma 70/84 taslak), "carding/bot saldırısı" gibi mekanizma uydurma (44/84), kanıtta olmayan bileşen adı (35/84) ve en güçlü etkeni atlama (33/84). Kanıt paketi ve şema bu hataları büyük ölçüde ortadan kaldırır. Bir düzeltme turu kalan sorunların çoğunu giderir. Denetimden geçemeyen 5 taslakta kalan sorunlar şunlardır: gemma'da tutarın skorun nedeni gösterilmesi (2); qwen'de 20 benzerden 4'ü sahteyken "benzerlerin çoğu meşru, risk düşer" denmesi (taban oranın 100 katı) (1), 20'de 10 için "büyük çoğunluğu" denmesi (1) ve anonim bileşenlere "davranışsal desen" denmesi (1). Sistem bu durumlarda gerekçeyi göstermez; arayüz "denetimden geçemedi" uyarısıyla itirazları listeler.

**Denetleyicinin geliştirilmesi (şeffaflık).** Denetleyicinin kuralları ve sözcük listeleri, aynı test vakalarındaki gerçek taslaklar elle incelenerek geliştirildi. Üç ara koşu arşivlendi (`data/anomaly_focus/verifier_dev_run*`). Her değişiklik bir yanlış alarmı düzeltir. Örnekler: "yaratmıştır" içindeki "atm" alt dizgisinin konum iddiası sayılması; "alışverişten kaynaklanıyor olabilir" kalıbının tutar atfı sayılması; "hiçbiri sahtecilik değildir" olumsuzlamasının ters okunması. Her düzeltmenin birim testi vardır (`tests/test_anomaly_focus_verify.py`, 42 test). Yukarıdaki tablo, denetleyici dondurulduktan sonra baştan yapılan son koşudur. Denetleyici ayrı bir veri üzerinde ayarlanmadığı için oranlar iyimser olabilir. Bu nedenle aşağıdaki elle denetim yapıldı.

**Elle denetim (denetimden geçenlerde kaçan hatalar).** Her modelden denetimden geçmiş 12 taslak rastgele seçildi (tohum 2026). Her ifade kanıt paketiyle tek tek karşılaştırıldı.

| | gemma4 12B | qwen3.5 9B |
|---|---|---|
| Hiç hata olmayan taslak | 8 / 12 | 5 / 12 |
| Gerekçe iddialarında (F/E) olgusal hata | **0** iddia | 2 taslakta 6 iddia: karşılaştırma kendi sözleriyle yanlış aktarılmış ("%3,43'ten fazla") |
| Özette olgusal hata | 0 | 1 (kanıtta olmayan "%99") |
| Alternatif açıklamada olgusal hata | 1 (39,98 € için "düşük tutarlı") | 1 (0,77 € için "yüksek hacimli") |
| Alternatif açıklamada kanıtsız varsayım (kanal, cihaz, bölge) | 3 | 5 |
| Kesin hükme yakın ifade | 0 | 1 ("gerçek müşteri olduğuna dair güçlü işaret", aslında sahte) |

Sonuç:

- Varsayılan model (gemma4) kanıt cümlelerini olduğu gibi aktarır. Örneklemde gerekçe iddialarında **hiç olgusal hata bulunmadı**. Kalan zayıflık, varsayımsal "alternatif açıklama" alanındaki kanıtsız senaryolardır. Bu alan arayüzde ayrı ve varsayım olarak gösterilir.
- qwen3.5 karşılaştırmaları yeniden ifade ederken anlamı bozabilir; denetleyici bunu her zaman yakalayamaz. Bu yüzden arayüzde gemma4 varsayılandır.
- Denetleyicinin bilinen kör noktası serbest ifade edilmiş yüzdelik karşılaştırmalardır. Bir sonraki sürümde karşılaştırma cümlesinin aynen aktarılması zorunlu tutulmalıdır.

Bu denetim tek kişinin elle incelemesidir (24 taslak); bağımsız ikinci bir değerlendirici henüz yapılmamıştır.

**Etiketle ilişki.** Gerekçe, etiket görmeden yazılır. Denetim başarısı gerçek sahte ve meşru vakalarda benzerdir: gemma4 için sahte vakalarda 73/75, uyarılan meşru vakalarda 9/9. Yani denetim "doğru tahmini" değil, "kanıta sadakati" ölçer. Yanlış alarm olan 9 işlem için de gerekçe, modelin neden uyardığını doğru anlatır; işlemin sahte olduğunu iddia etmez.

## 6. Canlı işlem akışı (gerçek çalışma yolu)

Yukarıdaki ölçümler toplu bir değerlendirme betiğinden gelir. Sistemin gerçekte de böyle çalıştığını göstermek için ayrı bir **canlı akış** yolu eklendi (`anomaly_focus/stream.py`, arayüzde açılış sayfasının ilk bölümü).

- İşlemler zaman sırasıyla küçük gruplar halinde gelir. Her işlemin beş geçmiş özelliği, bellekteki son 12.000 işlem ve son bir saatlik pencereden **çevrimiçi** hesaplanır; sonraki işlemler hiç görülmez.
- Dondurulmuş üç model işlemi puanlar, dondurulmuş eşikler kademeyi belirler. Uyarı geldiği anda kuyruğa düşer; kanıt paketi ve denetlenmiş yerel LLM gerekçesi aynı akış oturumundan istenir.
- Kaynak iki türlüdür: **kilitli test dönemini oynatma** (geliştirme dönemi geçmiş olarak yüklenir) ve **CSV yükleme** (`Time, V1…V28, Amount`, isteğe bağlı `Class`, `tx_id`). Yüklenen dosyanın ilk işleminden önceki geliştirme verisi geçmiş olarak kullanılır. Dosyada modelin eğitim satırlarının kendisi varsa bu satırlar puanlanır ama başarı sayaçlarına katılmaz.
- Banka etiketi yalnız ekrandaki sayaçlar içindir; özellik, skor, eşik ve LLM etiketi görmez. Etiketin işlemle birlikte gelmesi iyimserdir: gerçek bankada doğrulama günler sonra gelir. Bu not arayüzde de yazılıdır.

**Sonuç.** Tarayıcıdan başlatılan tekrar oynatma (1 saniyede 10 dakikalık işlem, 49 saniye) kilitli testi **birebir** üretti: 56.962 işlemin hiçbirinde skor farkı yok (en büyük fark 0), kademe uyuşmazlığı 0; 67 uyarı, 58/75 sahtecilik yakalandı, 9 yanlış alarm; yüksek güvenli uyarılarda kesinlik %93,3 / yakalama %74,7, tüm uyarılarda %86,6 / %77,3, AP 0,808. İşlem başına hesaplama süresi 0,2–0,8 ms'dir (geçmiş özellikleri + üç model). Kayıt: [`stream_replay_2026-12-16.json`](benchmarks/anomaly_focus_v1/stream_replay_2026-12-16.json). Akıştan açılan bir uyarıda (TX-279863) gemma4 gerekçesi denetimden geçti (2/2 iddia kanıtla eşleşti).

`tests/test_anomaly_focus_stream.py` (8 test) şunları denetler: çevrimiçi özellikler toplu özelliklerle her gruplama biçiminde bit düzeyinde aynıdır; zaman sırası bozuk girdi reddedilir; tekrar oynatma kilitli testin TP/FP/FN/TN ve AP değerlerini verir; CSV doğrulaması ve akış API'si (yükleme, vaka paketi, hatalı istekler) çalışır.

**Doğruluk neden daha fazla artırılmadı?** Kaçırılan 17 sahteciliğin 14'ünün skoru %0,6'nın altındadır. Bu işlemlerin daha önceki sahteciliklere uzaklığı, meşru işlemlerinkiyle aynı aralıktadır (meşru test işlemlerinin ortanca uzaklığı 4,2; kaçırılanlarınki 1,6 ile 14,0 arasında, çoğu 2,5–5,5). Yani mevcut özellik uzayında meşru işlemlerden ayrışmazlar; kart kimliği olmadan bu sınır aşılamaz. Aynı test dönemine bakarak model veya eşik ayarlamak ise sayıları güvenilmez yapacağından model bu turda **dondurulmuş** tutuldu.

## 7. Yeniden üretim

```powershell
.venv\Scripts\python.exe -m anomaly_focus.model --threads 12      # ~3 dk, data/anomaly_focus/ altına model ve skorlar
.venv\Scripts\python.exe -m anomaly_focus.bench --model gemma4:12b-it-q4_K_M   # ~10 dk, 84 vaka × 3 kol
.venv\Scripts\python.exe -m anomaly_focus.bench --model qwen3.5:9b-q8_0
.venv\Scripts\python.exe -m pytest tests/test_anomaly_focus_model.py tests/test_anomaly_focus_verify.py tests/test_anomaly_focus_api.py tests/test_anomaly_focus_stream.py -q
```

Odak testleri (`test_anomaly_focus_*`, 59 test) geçer. Depodaki tam test setinde (16 Aralık): 3.641 test geçti, 13 test başarısız oldu, 64 test hata verdi. Başarısız ve hata veren testlerin tümü bu çalışmanın dokunmadığı eski dondurulmuş paketlerin bütünlük denetimleridir. Bu paketler bu bilgisayarda bulunmayan `D:/tez_data` yollarına ve 13 Ekim'den beri değişmemiş kodun kayıtlı özetlerine bağlıdır.

Ham dosya SHA-256: `fdaf12730dc1fc426f318b71349f24f5c5fd00aa1152940be7e7509ae3d89d2a`. Ölçümler: [`docs/benchmarks/anomaly_focus_v1/`](benchmarks/anomaly_focus_v1/).
