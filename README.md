# ERP muhasebe fişlerinde anomali tespiti — System 1

İşletmenin **muhasebe bölümündeki fiş kayıtlarında** incelemeye değer işlemleri bulan, alarmı kaynak kayıt ve bağlantılı fişlerle birlikte gösteren araştırma prototipi. Hocanın kapsam önerisi doğrultusunda analiz birimi tek fiş ve bütün borç/alacak satırlarıdır. Tutar, hesap, zaman, kullanıcı ve fiş ilişkileri incelenir. **System 1 çalışır; System 2/LLM ve mevzuat gerekçelendirme sonraki aşamadır.** Araştırma sorusu ve sınırlar [KAPSAM.md](KAPSAM.md) içinde tanımlıdır.

Yayınlanan dengeli sürüm mevcut dönem değerlendirmesinde **%99,1 precision / %95,6 recall** elde etti: 229 anomaliden 219'u yakalandı, 2 yanlış alarm ve 10 kaçırılan kayıt var. İlişki modeline dayanan önceki sürüm aynı dönemde %97,8 / %96,1 (220 / 5 / 9) idi; bu dönemde 9 anomali ilkesel olarak ayırt edilemediği için recall zaten üst sınırdaydı ve fark yalnız yanlış alarmdadır. Seçimde kullanılmayan üç yeni rastgele koşuda yayınlanan sürüm **%99,0 / %94,7**, **%99,0 / %96,1** ve **%99,3 / %95,4**; önceki sürüm aynı koşularda %97,7 / %93,6, %97,5 / %95,6 ve %96,4 / %94,2 üretti (üç koşuda toplam hata 210 → 139). İki ölçütte %90 hedefi bu sentetik deneylerde karşılandı. Mevcut dönem daha önce geliştirmede görüldü; yeni koşular ise **aynı yayıncı üreticisinin, aynı kurgusal şirket profilinin** farklı rastgele gerçekleşmeleridir. Bunlar gerçek şirket hilesi veya Türk mevzuatı ihlali başarısı değildir.

Etiketli anomalilerin yaklaşık %3,5'i üretici tarafından hiçbir alanı değiştirilmeden işaretlenir ve normal kayıttan ayırt edilemez; recall için pratik üst sınır bu veri üreticisinde yaklaşık %96,5'tir (bkz. [Yapısal üst sınır ve tasarım notu](#yapısal-üst-sınır-ve-tasarım-notu)).

## Hızlı başlangıç

Özel depoya erişimi olan bir Windows makinede Python **3.13** ve [`uv`](https://docs.astral.sh/uv/) ile:

```powershell
git clone https://github.com/Wrindzler/erp-anomaly-detection-system1.git
cd erp-anomaly-detection-system1
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\run_demo.ps1
```

`run_demo.ps1` eksik muhasebe artefaktlarını üretir, aktif sürümü H1 doğrulama sonuçlarıyla seçer, Türkçe sunum raporunu yazar ve Streamlit'i başlatır. İlk çalıştırmada 31 MB kaynak CSV indirilir; model karşılaştırmaları CPU'da zaman alır. Tam deney süresi makineye bağlıdır. Sonraki çalıştırmalar tamamlanmış artefaktları kullanır. Linux/macOS'ta `.venv/bin/python` ile aşağıdaki tekil komutlar kullanılabilir; PowerShell betiği Windows içindir.

- Streamlit uygulaması: `http://127.0.0.1:8501/`
- **Web arayüzü (React + FastAPI):** modeller üretildikten sonra `.\run_web.ps1` → `http://127.0.0.1:8000/`. İlk çalıştırmada arayüzü derlemek için Node.js gerekir. Ayrıntı: [GELISTIRICI_NOTLARI.md](GELISTIRICI_NOTLARI.md).
- İşlem denetimi: `http://127.0.0.1:8501/?view=context`
- Hocaya sunum: yerel `outputs/HOCA_PROTOTIP_RAPORU.md`
- Yeniden üretim: `run_demo.ps1 -Rebuild`; mevcut eğitim önbellekleri yalnız parmak izleri eşleşirse kullanılabilir.
- Yeni seed doğrulaması: `run_demo.ps1 -WithReplication` (20261011, 20261012 ve 20261013 koşularını üretir; önceki, karşı fiş ve yayınlanan sürümü üçünde de ölçer).
- Yardımcı BPI/ERPsim deneyleri: `run_demo.ps1 -WithResearch`.
- Laya karşılaştırması: ek bağımlılıklarla `run_demo.ps1 -WithLaya`.

`data/`, `outputs/`, model ağırlıkları ve indirilen ham veriler Git'e dahil edilmez. Özel depoyu klonlamak tek başına yerel sonuç dosyalarını getirmez; komutlar bunları yeniden üretir. `-Rebuild`, seçilmiş modelin önceki yeni seed değerlendirmesinin üstüne farklı bir modeli sessizce yazamaz: hash uyuşmazlığı değerlendirmeyi durdurur. Yeni bir araştırma deneyi için önce önceki artefaktları ayrı bir yerde saklayın.

## Web arayüzü

Denetçiye yönelik arayüz `web/` altında React + TypeScript + Vite + Tailwind + shadcn/ui + Recharts ile yazılmıştır; veriyi `ledger_api/` altındaki FastAPI katmanından alır. API yalnız yayınlanmış artefaktları okur ve yüklenen CSV'leri sabit modelle puanlar; model eğitmez.

| Sayfa | İçerik |
|---|---|
| Genel bakış | Toplam, şüpheli, yüksek risk ve izleme sayıları; aylara, kullanıcıya ve alarm kanalına göre dağılım; en yüksek skorlu fişler |
| İşlemler | Bütün fişler (arama, filtre, sıralama) ve etiketsiz CSV analizi |
| İnceleme | Alarm kuyruğu; fiş detayında satırlar, bağlantılı fişler, alarmın nedeni, denetim göstergeleri ve denetçi kararı |
| Mevzuat | System 2'nin durumu ve devredilecek kanıt paketi; mevzuat gerekçesi üretilmez |
| Raporlar | Etiketli değerlendirme: çalışma noktaları, ulaşılabilir üst sınır, tür kırılımı, yeni koşular, hata analizi |

Risk seviyeleri yeni eşik icat etmez; H1'de dondurulmuş üç çalışma noktasını kullanır: **Yüksek** = az-yanlış-alarm eşiğinin üstü, **Orta** = dengeli eşiğin üstü, **İzleme** = kapsamlı inceleme eşiğinin üstü. "Şüpheli" Yüksek ve Orta'nın toplamıdır, yani dengeli modun alarmlarıdır. Yayıncı etiketleri yalnız Raporlar sayfasında kullanılır; inceleme ekranlarına ve API'nin operasyonel uçlarına hiç gönderilmez (testle denetlenir).

Streamlit arayüzü (`app.py`) çalışmaya devam eder; yardımcı BPI/ERPsim/satış ekranları yalnız oradadır.

## Ana veri ve kapsam

Ana kaynak **DIB General Ledger 2026**: [Zenodo v2](https://doi.org/10.5281/zenodo.22014653), [veri makalesi](https://doi.org/10.1016/j.dib.2026.113257), **CC BY 4.0**. Tek kurgusal şirketin 256.232 posting satırı, 102.429 fişi ve 850 üretilmiş anomalisi vardır. CSV boyutu 31.127.872 byte, yayıncı MD5'i `d7659d06a9bde1c4133ba7caeffe2a4c`; indirme sonrası ikisi de doğrulanır.

| Yayıncı türü | İncelenen örüntü | Dengeli H2 yakalama |
|---|---|---:|
| M1 | Yüksek tutar | 30 / 30 |
| M2 | Yüksek nakit çıkışı | 14 / 14 |
| M3 | Gecikmiş giriş | 30 / 32 |
| M4 | Çok gecikmiş giriş | 35 / 35 |
| M5 | Çalışma saati dışında giriş | 24 / 24 |
| M6 | Hafta sonu | 62 / 70 |
| M7 | Gölge banka hesabı senaryosu | 19 / 19 |
| M8 | Yanlış bağlantılı mahsuplaşma | 5 / 5 |

Yüksek tutar veya hafta sonu girişi tek başına hile değildir; hedef yayıncının işaretlediği anomali senaryolarıdır. Yayıncı, M1–M6 türlerini normal bir fişin **kullanıcısını** (M1'de ayrıca alacak hesabını) değiştirerek üretir; yani bu türlerde anomali "olağan dışı kullanıcı"dır. M8'in H2 paydası yalnız 5'tir; açık referans kontrolünün H1 desteği yalnız **2 alarm / 2 doğru tespit**. Küçük örnekten genel kontrol precision'ı çıkarılmaz. Tür başına destek ve Wilson aralıkları, sabit inceleme bütçesi raporlarında ayrıca bulunur.

## Ölçülen sonuçlar

10 Ekim 2026 yerel artefaktları. H2: **27.939 tam fiş / 229 anomali**. Normal kayıtların tamamı değerlendirmededir. H2 daha önce incelendiğinden sonuçlar geliştirme ölçümüdür.

| Sürüm / yaklaşım | Precision | Recall | TP | FP | FN |
|---|---:|---:|---:|---:|---:|
| Önceki LightGBM | %81,6 | %75,5 | 173 | 39 | 56 |
| Önceki bağlamlı CatBoost · dengeli | %96,6 | %85,6 | 196 | 7 | 33 |
| İlişki/benzer işlem CatBoost · dengeli | %97,7 | %94,3 | 216 | 5 | 13 |
| İlişki CatBoost + referans kontrolü · dengeli (önceki sürüm) | %97,8 | %96,1 | 220 | 5 | 9 |
| Önceki sürüm · kapsamlı inceleme | %63,1 | %98,7 | 226 | 132 | 3 |
| Önceki sürüm · az yanlış alarm | %98,6 | %89,5 | 205 | 3 | 24 |
| Karşı fiş CatBoost (tek yapılandırma, kontrolsüz) · dengeli | %98,6 | %93,0 | 213 | 3 | 16 |
| Karşı fiş CatBoost + referans ve mesai kontrolü · dengeli (karşı fiş sürümü) | %98,6 | %95,6 | 219 | 3 | 10 |
| Karşı fiş sürümü · kapsamlı inceleme | %70,6 | %98,7 | 226 | 94 | 3 |
| Karşı fiş sürümü · az yanlış alarm | %99,0 | %90,0 | 206 | 2 | 23 |
| Beş yapılandırmanın ortalaması (kontrolsüz) · dengeli | %99,1 | %93,4 | 214 | 2 | 15 |
| **Ortalama + referans ve mesai kontrolü · dengeli (yayınlanan sürüm)** | **%99,1** | **%95,6** | **219** | **2** | **10** |
| Yayınlanan sürüm · kapsamlı inceleme | %68,4 | %99,1 | 227 | 105 | 2 |
| Yayınlanan sürüm · az yanlış alarm | %99,1 | %93,9 | 215 | 2 | 14 |

Varsayılan **dengeli moddur**. Kapsamlı modun daha yüksek recall'ı belirgin yanlış alarm maliyeti taşır; tüm çalışma noktalarının birlikte yüksek precision/recall ürettiği iddia edilmez. Precision = TP/(TP+FP); recall = TP/(TP+FN). Yayınlanan dengeli F1 **0,973** (önceki 0,969); average precision 0,989 (önceki 0,985). %95 stratifiye fiş bootstrap aralığı precision **%97,8–%100,0**, recall **%92,6–%98,3**. Bu aralıklar model seçimi belirsizliğini ve şirketler arası aktarımı kapsamaz.

**H2'de dengeli noktada neden büyük fark yok?** H2'deki 229 anomalinin 9'u (M3 ve M6) üretici tarafından hiçbir alanı değiştirilmeden işaretlenmiştir; ulaşılabilir en iyi sonuç 220 doğru tespittir ve önceki sürüm buna zaten ulaşmıştı. Geriye yalnız 5 yanlış alarm kalıyordu; yayınlanan sürüm bunu 2'ye indirir ve ayırt edilebilir bir M6 kaydını kaçırır. 229 anomalilik bir dönemde bu büyüklükteki fark aralıkların içindedir. Fark, az-yanlış-alarm modunda (205 / 3 / 24 → 215 / 2 / 14) ve 850 anomalili yeni koşularda görünür hale gelir.

### Yeni rastgele veri koşuları

Aynı yayıncı notebook'u farklı seed ile çalıştırılır. Model, özellik normları ve üç eşik sabittir. Ham çıkarım CSV'sinde etiket/üretici bayrağı yoktur; tahminler diske yazıldıktan sonra ayrı etiket değerleri okunur. Eğitim ve yeni koşu fiş kimlikleri ayrı ad alanlarındadır; eski veriyle tesadüfi referans eşleşmesi engellenir.

| Sabit sürüm | Seed | Fiş / anomali | Precision | Recall | TP / FP / FN |
|---|---:|---:|---:|---:|---:|
| İlişki/benzer işlem CatBoost | 20261010 | 102.441 / 850 | %97,3 | %92,8 | 789 / 22 / 61 |
| CatBoost + referans kontrolü (önceki sürüm) | 20261011 | 102.436 / 850 | %97,7 | %93,6 | 796 / 19 / 54 |
| Karşı fiş sürümü | 20261011 | 102.436 / 850 | %98,3 | %94,8 | 806 / 14 / 44 |
| **Yayınlanan sürüm** | 20261011 | 102.436 / 850 | **%99,0** | **%94,7** | 805 / 8 / 45 |
| CatBoost + referans kontrolü (önceki sürüm) | 20261012 | 102.426 / 850 | %97,5 | %95,6 | 813 / 21 / 37 |
| Karşı fiş sürümü | 20261012 | 102.426 / 850 | %98,2 | %95,8 | 814 / 15 / 36 |
| **Yayınlanan sürüm** | 20261012 | 102.426 / 850 | **%99,0** | **%96,1** | 817 / 8 / 33 |
| CatBoost + referans kontrolü (önceki sürüm) | 20261013 | 102.411 / 850 | %96,4 | %94,2 | 801 / 30 / 49 |
| Karşı fiş sürümü | 20261013 | 102.411 / 850 | %98,3 | %95,1 | 808 / 14 / 42 |
| **Yayınlanan sürüm** | 20261013 | 102.411 / 850 | **%99,3** | **%95,4** | 811 / 6 / 39 |

Yayınlanan sürümün dengeli modunda %95 fiş bootstrap aralığı: 20261011'de precision %98,4–%99,6, recall %93,1–%96,2; 20261012'de precision %98,3–%99,6, recall %94,9–%97,4; 20261013'te precision %98,7–%99,8, recall %93,9–%96,7. Kazancın çoğu yanlış alarmdadır: üç koşuda toplam yanlış alarm 70'ten 22'ye, toplam kaçırma 140'tan 117'ye iner. 20261013'te precision aralıkları örtüşmez (önceki sürüm %95,2–%97,6); recall aralıkları üç koşuda da örtüşür. Tür kırılımında M5 önceki sürümde 87/100, 93/100 ve 88/100 iken yayınlanan sürümde üç koşuda da 100/100'dür. M3 (99/120, 110/120, 106/120) ve M6 (228/250, 228/250, 231/250) önceki sürümle aynı düzeydedir, çünkü kaçanların çoğu ayırt edilemeyen kayıtlardır. Toplam başarı, her türün %90 recall sağladığı anlamına gelmez.

Diğer çalışma noktaları: az-yanlış-alarm modunda recall üç koşuda %89,4 / %91,8 / %89,6'dan %93,8 / %94,6 / %94,2'ye çıkar, precision %98,8–%99,5 yerine %99,3–%99,8 olur. Kapsamlı modda precision %57–59'dan %61–64'e yükselir, recall yaklaşık yarım puan düşer (ör. 20261012'de 847 → 842 doğru tespit); bu modda net üstünlük iddia edilmez.

Koşuların seçimdeki yeri: hiçbiri model, eşik veya kontrol seçiminde kullanılmadı. **20261013**, yayınlanan sürüm dondurulduktan sonra üretildi ve daha önce hiç açılmadı. 20261011 ve 20261012 ise yayınlanan sürümden önce önceki iki sürüm için değerlendirilmişti; ortalama alma fikri bu sonuçlar görüldükten sonra geldiği için bu iki koşu yayınlanan sürüm açısından tam kör sayılmaz. Tasarım aşamasında ayrıca **geliştirme tohumu 20261020** kullanıldı (önceki sürüm 807 / 26 / 43, karşı fiş sürümü 810 / 15 / 40, yayınlanan sürüm 816 / 10 / 34); bu koşu hata analizi ve H1 eşitliğindeki yayınlama tercihi içindir, bağımsız test sayılmaz. Bunlar iki yıllık üretimlerdir, H2 altı aylık dönemdir; paydalar birleştirilmez. Yeni koşu **yeni şirket testi değildir**: hesap planı, kullanıcı rolleri ve veri üretim kuralları aynı kalır. Gerçek şirket etiketleri henüz yoktur.

## Deney düzeni ve model seçimi

Fiş, bütün satırları elde olduğunda değerlendirilebilir. Zaman bölümü fişin **en geç `entered_date`** değeriyle belirlenir; aynı fişin satırları farklı bölümlere ayrılmaz.

| Bölüm | Dönem | Tam fiş | Anomali |
|---|---|---:|---:|
| TRAIN | 2023 | 50.728 | 405 |
| H1 doğrulama | 2024 ilk yarı | 23.762 | 216 |
| H2 değerlendirme | 2024 ikinci yarı | 27.939 | 229 |

Model/eşik seçimi yalnız TRAIN/H1 ile yapılır: önce precision ve recall birlikte en az %90, sonra F1, eşitlikte average precision. `ledger_release.py`, tamamlanmış adayların **H1 metriklerini** karşılaştırır; H2/yeni seed skorlarını seçimde okumaz. Seçim ve hash'ler `outputs/ledger_release.json` içinde kaydedilir.

### Özellik grupları: 191 öğrenilen alan

| Grup | Alan | Kaynak / denetim |
|---|---:|---|
| Temel fiş | 85 | Tutar, borç/alacak, hesap/kullanıcı/tarih özetleri; eğitimden sıklık referansları |
| Bağlam | 21 | Eğitim tutar normları; referansla hesap, tutar, kullanıcı ve açıklama karşılaştırması |
| Benzer işlem | 33 | Hesap/yön imzası ve kullanıcı grubunda sağlam tutar/gecikme normları; gün/saat örüntüsü |
| Yönlü fiş ilişkileri | 22 | Gelen/giden bağlantılar, çeşitlilik, referans hesap çiftlerinin nadirliği ve uyuşmazlıklar |
| Karşı fiş | 30 | Bağlantının öbür ucundaki fişin kullanıcısı, giriş gecikmesi, hafta sonu/mesai dışı girişi, tutarı; eğitimdeki hesap imzası ve kullanıcı eşleşmesi sıklığı |

Karşı fiş özellikleri hedef fiş (giden) ve bu fişe bağlanan fişler (gelen) için ayrı hesaplanır. Bir kullanıcı uyuşmazlığı bağlantının iki ucundan da görünür; bu alanlar modelin olağan dışı örüntüyü hangi ucun taşıdığını ayırmasına yarar. Açık mesai kontrolü için ayrıca üç alan (`habit_*`) üretilir; bunlar öğrenilen modele girmez.

Normlar **yalnız TRAIN** kayıtlarından öğrenilir; bütün TRAIN kullanılır, normal/anomali etiketine göre seçilmez. Benzer gruplarda en az 30 fiş desteği gerekir; seyrek grupta genel eğitim normlarına dönülür. Ham `posting_id/ref_id` yalnız gruplama ve ilişki araması içindir. `label`, `marking`, `promptly`, `weekend`, `nwh`, `top_n`, `high_cash`, hesap adları ve açıklama kelimeleri modele kodlanmaz. İsteğe bağlı `text`, yalnız bağlantılı açıklamaların benzerliğine dönüştürülür.

Bu, **tamamlanmış logların geriye dönük denetimidir**. İlişki hedefi kaynak fişten sonra oluşabilir, ancak açık denetim zamanında mevcut olmalıdır. H2 için bilinen H1 geçmişi eklenir; ağırlıklar/normlar yeniden öğrenilmez. Gelecekteki referanslar, kendine bağlantılar ve belirsiz çelişkili sürümler dışlanır. Çözülemeyen referans tek başına hile alarmı değildir. Akışta işlem anı tespiti için ayrıca değerlendirme gerekir.

### Adaylar ve açık kontrol

Önceki temel deney LightGBM, XGBoost, Extra Trees ve tür bazlı adayları karşılaştırdı. Bağlamlı deneyde LightGBM, iki CatBoost ağırlığı, tür uzmanları ve birleşim değerlendirildi. Tür uzmanları yanlış alarm yükü nedeniyle seçilmedi; önceki sonuçlar korunur.

Yeni benzer işlem ve ilişki deneylerinin her birinde sabit beş yapılandırma karşılaştırılır: CatBoost depth 4/6/8, depth 6 için sınıf oranının karekökü ağırlık, LightGBM depth 5. Önceki seçili modeller de karşılaştırmadadır. Rastgele tohum `20261009`; adaylar test açılmadan `protocol.json` içinde yazılır. Seçilen öğrenilen aday `relation_peer_catboost_sqrt`: 1.100 iterasyon, depth 6, learning rate 0,035, L2 8. H1 **%98,1 precision / %93,5 recall**.

Açık `reference_consistency` kontrolü, çözülen referanslarda **ortak hesap bulunmaması ve tutar uyuşmazlığının birlikte** görülmesini işaretler. Kontrol skoru 0/1; birleşik skor öğrenilen skorla kontrol skorunun maksimumudur. H1'de eşiği değiştirmeden F1'i artırdığı ve precision'ı koruduğu için kabul edildi. Yalnız ortak hesap bulunmamasına dayanan alternatif 8 yanlış alarm üretti ve reddedildi. Önceki sürüm `reference_control_hybrid` H1 **%98,1 precision / %94,0 recall**, eşik **0,7511707011709241**. Kontrol tutarsızlık adayıdır; doğrulanmış hile veya mevzuat hükmü değildir.

### Karşı fiş aşaması ve mesai kontrolü

Karşı fiş aşamasında aynı beş sabit yapılandırma 191 alanla yeniden eğitilir. Bu aşamanın adayları yalnız bu beş yapılandırmadır; önceki sürümlerle karşılaştırma bir kez, yayınlama adımında, kontroller eklendikten sonraki H1 skoruyla yapılır. H1 kuralı `counterpart_peer_catboost_4` adayını seçti: 900 iterasyon, depth 4, learning rate 0,04, L2 8, sınıf oranı ağırlığı; H1 **%99,0 precision / %93,1 recall**, eşik **0,9621449634978209**. Beş adayın H1 F1 değerleri 0,948–0,959 arasındadır ve fark, yalnız eğitim tohumunu değiştirince görülen oynamayla (yaklaşık ±0,003) aynı büyüklüktedir; seçim bu anlamda gürültülüdür.

Açık `user_hours` kontrolü, **bağlantı-tutarlı** eğitim fişlerinde (bağlı olduğu fişlerle aynı kullanıcıyı taşıyan fişler) en az 1.000 kaydı olan ve mesai dışı (08:00–18:00 dışı) giriş oranı %0,2'nin altında kalan bir kullanıcının mesai dışı girişini işaretler. Alışkanlık yalnız bağlantı-tutarlı fişlerden öğrenildiği için, kullanıcısı değiştirilmiş kayıtlar normu bozmaz; etiket kullanılmaz. Gerekçe: öğrenilen model kullanıcı uyuşmazlığına yaslandığından, fatura ve ödemesi **birlikte** aynı kullanıcıya atandığında uyuşmazlık görünmez ve kayıt kaçar (geliştirme tohumunda M5'in 10/100'ü). Kabul kuralı önceden yazılıdır: TRAIN+H1'de en az 20 alarm, bunlarda en az %98 precision ve H1 precision/F1'inin düşmemesi. Destek: TRAIN 50 alarm / 50 doğru, H1 26 / 26. H1 bu kayıtların hepsini zaten yakaladığı için kontrol H1 metriğini değiştirmez; etkisi yeni koşularda görülür. Kontrol eğitimdeki kullanıcı kadrosuna bağlıdır: yeni kullanıcı veya değişen vardiya düzeninde alışkanlıklar yeniden öğrenilmelidir.

Karşı fiş sürümü `reference_hours_control_hybrid` H1 **%99,0 precision / %94,0 recall** (203 / 2 / 13); H1 F1 0,9644, önceki sürüm 0,9598.

### Yapılandırma ortalaması (yayınlanan sürüm)

Tek yapılandırma seçimi gürültülü olduğu için yayınlanan sürüm seçim yapmaz: öğrenilen skor, karşı fiş aşamasında eğitilmiş **beş yapılandırmanın log-odds ortalamasıdır** (`counterpart_ensemble`; dört CatBoost, bir LightGBM). Yeni model eğitilmez, yeni ayar eklenmez. Ortalama log-odds uzayında alındığı için üyelerin SHAP katkıları da aynı biçimde ortalanır ve skoru tam olarak yeniden kurar. Eşik yine H1'den gelir: **0,9401979267923912**; ortalamanın H1 sonucu %99,0 precision / %93,1 recall, iki açık kontrolle birlikte **%99,0 / %94,0** (203 / 2 / 13).

H1 bu sürümle karşı fiş sürümünü ayıramaz: ikisi de aynı 203 / 2 / 13 sonucunu verir (F1 0,9644; average precision 0,9666 ve 0,9667). `ledger_release.py` kuralı bu eşitlikte dördüncü ondalıktaki average precision farkıyla karşı fiş sürümünü seçerdi. Yayınlanan sürüm `ledger_release.py --prefer ledger2026_ensemble_controls` ile etkinleştirildi: tercih yalnız H1 TP/FP/FN değerleri **birebir eşitse** uygulanır, daha kötü bir H1 sonucunu etkinleştiremez ve `outputs/ledger_release.json` içinde `tie_break` olarak kaydedilir. Tercihin gerekçesi geliştirme tohumu 20261020'dir (810 / 15 / 40 yerine 816 / 10 / 34). Yani bu son adımda H1'e ek olarak geliştirme tohumu da karar verdi; test koşuları (20261011–20261013) kullanılmadı.

**Duyarlılık kontrolü.** Bütün hat, 33 eğitim fişinin (ters kayıtlar) bazı toplamları en çok 2·10⁻¹³ oynatılarak ayrı bir kopyada sıfırdan eğitildi (aşağıdaki satır sırası notuna bakın). Tek yapılandırmalı sürümlerin H2 sonucu 1–2 kayıt değişti (ilişki + referans kontrolü 220 / 5 / 9 → 219 / 4 / 10; karşı fiş sürümü 219 / 3 / 10 → 218 / 2 / 11) ve karşı fiş aşamasının H1 seçimi `catboost_4`'ten `catboost_sqrt`'a döndü. Ortalamanın dengeli H2 sonucu değişmedi (219 / 2 / 10); o kopyada H1 kuralı da tercih gerekmeden ortalamayı seçti (H1 203 / 1 / 13, F1 0,9667; karşı fiş sürümü 0,9644). Bu, tek yapılandırma seçiminin gürültüye bağlı olduğunu ve ortalamanın daha kararlı olduğunu destekler. Aynı kopyada az-yanlış-alarm ve kapsamlı modların sonuçları birkaç kayıt oynadı (215 / 2 / 14 → 218 / 2 / 11; 227 / 105 / 2 → 227 / 115 / 2); bu belgede raporlanan rakamlar özgün, birebir yeniden üretilebilen eğitime aittir.

Üç çalışma noktasının hedefleri H1 sonuçlarıyla sabitlenir. Dengeli eşik seçilen öğrenilen modelin H1 F1 noktasıdır; açık kontrol kabulünde bu eşik korunur. İki %90 hedefi mümkünse kapsamlı mod en az %95 recall, az yanlış alarm modu en az %98 precision hedefleyen sabit politika kullanır; seçili H1 sonucu daha yüksekse hedef artırılır. Gerçek hedef/eşikler `operating_points.json` içindedir. **H2/yeni koşu sonucuna göre eşik değiştirilmez.**

### Yapısal üst sınır ve tasarım notu

Yayıncının üretici not defterine göre M2–M6 türleri, kural popülasyonundan (ör. gecikmiş hafta içi girişler) rastgele seçilen normal fişlerin kullanıcısını sabit bir kullanıcıya çevirerek üretilir; ödeme fişi ise normalde faturasının kullanıcısını taşır. Bundan üç sonuç çıkar:

- **Ayırt edilemeyen anomaliler.** Seçilen fiş zaten o kullanıcıya aitse hiçbir alanı değişmez, yalnız etiketi 1 olur. TRAIN+H1'de M3'ün 8/88'i (%9) ve M6'nın 13/180'i (%7) böyledir: 621 anomalinin 21'i (%3,4). Geliştirme tohumunda oran 31/850 (%3,6). Bu kayıtlar normal kayıtlarla birebir aynı olduğundan hiçbir model ayıramaz; dengeli modda recall üst sınırı yaklaşık %96,5'tir. H1'deki 13 kaçırmanın 8'i bu türdendir.
- **H1'e özgü M8 kaçırmaları.** M8'de referans aynı mali yıldaki rastgele bir fişe çevrilir. H1'in 7 M8 kaydından 5'inde hedef fiş 30 Haziran kesim tarihinden sonra girilmiştir; geriye dönük denetim kuralı gereği çözülmez ve kaçar. Yıl sonu kesimli H2 ve tam yıllık yeni koşularda bu durum oluşmaz (M8 5/5 ve 20/20). Yani H1 recall'ının pratik üst sınırı %94,0'tır ve iki sürüm de buna ulaşır.
- **Karşı taraftaki normal fiş.** Kullanıcısı değiştirilen her fişin bağlı olduğu normal fiş de "kullanıcı uyuşmazlığı" gösterir. TRAIN+H1'de kullanıcı uyuşmazlığı taşıyan 522 normal fişin 517'si bir anomalinin karşı tarafıdır. Önceki sürümün yanlış alarmlarının yaklaşık yarısı bu türdendir; karşı fiş özellikleri bunu hedefler.

Aynı sınıflandırma H2'ye uygulandığında: 229 anomalinin 9'u ayırt edilemez (M3 2, M6 7). Yayınlanan sürümün 10 kaçırmasının 9'u bunlardır; onuncusu, karşı tarafı da anomali olan bir M6 kaydıdır (skor 0,931, eşiğin hemen altı). İki yanlış alarmın ikisi de faturası M4 ile başka kullanıcıya atanmış normal ödemelerdir. Geliştirme tohumunda da tablo aynıdır: 34 kaçırmanın 31'i ayırt edilemeyen kayıtlardır. Yani dengeli modda kalan iyileştirme payı birkaç kayıtla sınırlıdır.

Karşı fiş özellikleri ve mesai kontrolü bu bilgiyle ve geliştirme tohumu 20261020 üzerindeki hata analiziyle tasarlandı. Özellikler üretici kuralının kopyası değil, genel ilişki tanımlarıdır; yine de aynı üreticiye daha çok uyum sağlandığı, gerçek şirket aktarımının bu yüzden ayrıca sınanması gerektiği unutulmamalıdır. Denenip alınmayan seçenekler: bağlantı özelliklerini görmeyen ikinci bir model ve bağlantı özelliklerinin eğitimde maskelenmesi (ikisi de H1'de yanlış alarmı 13–15'e çıkardı), aynı yapılandırmanın farklı eğitim tohumlarıyla torbalanması (fayda göstermedi), modelin TRAIN+H1 ile yeniden eğitilmesi (geliştirme tohumunda ulaşılabilir en iyi F1 0,974 → 0,975; H1'i eşik kaynağı olmaktan çıkardığı için alınmadı) ve kullanıcısı uyuşmayan bir çiftte yalnız yüksek skorlu tarafın işaretlenmesi (geliştirme tohumunda 10 yanlış alarmla birlikte 11 doğru tespiti de siliyordu).

## Tekrar üretim ve denetim kayıtları

```powershell
# Kaynak ve eski karşılaştırmalar
.\.venv\Scripts\python.exe ledger2026.py
.\.venv\Scripts\python.exe ledger_advanced.py

# Benzer işlem adayları; yalnız TRAIN/H1 geliştirme
.\.venv\Scripts\python.exe ledger_robust.py --phase develop

# İlişki adaylarını geliştirme ve sabitlenmiş sürümü değerlendirme
.\.venv\Scripts\python.exe ledger_robust.py --relations --phase develop
.\.venv\Scripts\python.exe ledger_robust.py --relations --phase finalize

# Açık kontrolü H1'de kabul etme, sonra H2 değerlendirme
.\.venv\Scripts\python.exe ledger_controls.py --phase develop
.\.venv\Scripts\python.exe ledger_controls.py --phase finalize

# Karşı fiş adayları ve mesai kontrolü: önce H1'de dondurma, sonra H2 değerlendirme
.\.venv\Scripts\python.exe ledger_robust.py --counterparts --phase develop
.\.venv\Scripts\python.exe ledger_controls.py --counterparts --phase develop
.\.venv\Scripts\python.exe ledger_robust.py --counterparts --phase finalize
.\.venv\Scripts\python.exe ledger_controls.py --counterparts --phase finalize

# Beş yapılandırmanın ortalaması: eğitim yok; H1'de dondurma, sonra H2 değerlendirme
.\.venv\Scripts\python.exe ledger_robust.py --ensemble --phase develop
.\.venv\Scripts\python.exe ledger_controls.py --ensemble --phase develop
.\.venv\Scripts\python.exe ledger_robust.py --ensemble --phase finalize
.\.venv\Scripts\python.exe ledger_controls.py --ensemble --phase finalize
.\.venv\Scripts\python.exe ledger_release.py --prefer ledger2026_ensemble_controls

# Yayıncı üreticisinin yeni koşuları: sürüm sabit kaldıktan sonra
.\.venv\Scripts\python.exe prepare_ledger_replica.py --seed 20261011
.\.venv\Scripts\python.exe ledger_replication.py --artifact ledger2026_controls --replica-dir outputs/ledger_replica_20261011
.\.venv\Scripts\python.exe ledger_replication.py --artifact ledger2026_counterparts_controls --replica-dir outputs/ledger_replica_20261011 --tag 20261011
.\.venv\Scripts\python.exe prepare_ledger_replica.py --seed 20261012 --freeze-only
.\.venv\Scripts\python.exe prepare_ledger_replica.py --seed 20261012
.\.venv\Scripts\python.exe ledger_replication.py --artifact ledger2026_counterparts_controls --replica-dir outputs/ledger_replica_20261012
.\.venv\Scripts\python.exe ledger_replication.py --artifact ledger2026_controls --replica-dir outputs/ledger_replica_20261012 --tag 20261012
.\.venv\Scripts\python.exe prepare_ledger_replica.py --seed 20261013 --freeze-only
.\.venv\Scripts\python.exe prepare_ledger_replica.py --seed 20261013
.\.venv\Scripts\python.exe ledger_replication.py --artifact ledger2026_ensemble_controls --replica-dir outputs/ledger_replica_20261013
# Diğer sürüm/koşu çiftleri aynı komutla, --tag <seed> eklenerek ölçülür; run_demo.ps1 -WithReplication hepsini çalıştırır.

# Rapor ve uygulama
.\.venv\Scripts\python.exe project_report.py
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Üretici notebook SHA256: `d7dd44f2faa6e04a0c58ec8a518a812af8a4e6fc8f9c9e6dc1202987826b127c`. Yalnız gözden geçirilmiş 35 üretim hücresi çalıştırılır; PCA, grafik, clipboard ve genel dışa aktarım hücreleri kullanılmaz. Kaynak/kod/seed/konfigürasyon hash'leri üretimden önce kaydedilir. Etiket bayrakları ayrı CSV'ye çıkarılır. İlk koşu için `--seed 20261010` ve `--artifact ledger2026_relations` kullanılır. Her artefakt klasörü bir birincil koşu tutar (`replication.json`); `--tag` ile verilen ek koşu aynı klasöre `replication_<tag>.json` adıyla yazılır ve aynı dondurma denetiminden geçer.

Aktif klasör `outputs/ledger2026_ensemble_controls/`. Eski `ledger2026/`, `ledger2026_advanced/`, benzer işlem `ledger2026_robust/`, ilişki `ledger2026_relations/`, önceki sürüm `ledger2026_controls/`, karşı fiş modeli `ledger2026_counterparts/`, karşı fiş sürümü `ledger2026_counterparts_controls/` ve kontrolsüz ortalama `ledger2026_ensemble/` korunur.

| Artefakt | İçerik |
|---|---|
| `protocol.json`, `development.json` | Aday konfigürasyonları, H1 metrikleri, seçili model/eşik ve seçim gerekçesi |
| `operating_points.json` | H1 skor hash'i ve üç sabit politika |
| `models.joblib` | Model, eğitim normları ve bilinen ilişki geçmişi; kesintiye dayanıklı atomik kayıt |
| `benchmark.json`, `report.md` | H2 sonuçları, tür kırılımı, güven aralıkları ve sınırlar |
| `predictions.parquet` | Fiş skorları, kararlar, özellikler ve değerlendirme etiketleri |
| `etiketsiz_ornek.csv` | Daha önce değerlendirilmiş H1 örneği; kör doğruluk testi değildir |
| `replication_freeze.json`, `replication.json` | Yeni seed için sabit model/veri/politika hash'leri ve ölçümler |
| `replication_scores.parquet` | Etiket değerleri okunmadan kaydedilen tahminler |
| `replication_<tag>*.json/.parquet` | Aynı sürümün ek koşudaki dondurma kaydı, ölçümleri ve tahminleri |

İnceleme bütçeleri 100/250/500 fiş olarak sabittir. Precision/recall yanında tür kapsamı, tür başına recall, makro tür recall'ı, ilk tespit sırası ve nadir tür Wilson aralıkları raporlanır. Kayıt sırası puanı eşitleyen durumlarda fiş kimliğiyle deterministik hale getirilir. H1 geliştirme önbelleği ve aday checkpoint'leri kaynak/kod/özellik/parametre hash'leri eşleşirse yeniden kullanılır.

## Etiketsiz kayıtları analiz etme

Ana ekranda **CSV ile analiz** sekmesine bütün fiş satırlarını yükleyin. Virgül/noktalı virgül ve UTF-8 BOM kabul edilir. Gerekli alanlar:

```text
posting_id, document_date, posting_date, entered_date, gl_account,
amount, cd_flag, user, tax_rate, ref_id
```

`cd_flag` borç için `D`, alacak için `C`. Etiket gerekmez. `text` isteğe bağlıdır; yoksa açıklama karşılaştırması eksik kalır. Eksik referans geçmişi ilişkili riskleri kaçırabilir. Her fişin bütün satırlarını sağlamak kullanıcının sorumluluğudur; dış kaynağı olmadan düşmüş satırlar her durumda kanıtlanamaz. Başka şema/hesap planı için alan eşlemesi ve ayrı doğrulama gerekir.

```powershell
.\.venv\Scripts\python.exe analyze_ledger.py yeni_islemler.csv --mode balanced --as-of "2024-06-30 23:59:59" --output outputs/yeni_muhasebe
# İsteğe bağlı: --history gecmis_kayitlar.csv; yalnız ilişki geçmişine eklenir.
# İsteğe bağlı: --model outputs/ledger2026_relations/models.joblib
```

CLI aktif yayımlanmış sürümü kullanır; fiş sonuçları ve özet JSON yazar. Arayüz alarm kuyruğu, ham satırlar, ilişkisel göstergeler, yanlış alarmlar ve kaçırılan kayıtları gösterir. CatBoost kanalında SHAP katkısı; açık kontrol kanalında doğrudan tetikleyen koşullar sunulur. Bunlar skor açıklamasıdır; skorlar kalibre edilmiş hile olasılığı değildir.

## Yardımcı araştırma verileri

Yan menüde varsayılan olarak iki muhasebe ekranı vardır. **Yardımcı araştırma deneylerini göster** seçeneği diğer kaynakları açar. Sonuçlar ana muhasebe başarısına eklenmez. Ayrıntılı tarama [DATASET_RESEARCH.md](DATASET_RESEARCH.md) içindedir.

| Kaynak | Veri / rol | Ölçümün sınırı |
|---|---|---|
| [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), CC BY 4.0 | Gerçek anonim satın alma logu: 251.734 kalem, 76.349 belge, 1.595.923 olay | Hile etiketi yok; gerçek precision/recall hesaplanamaz |
| [SAP ERPsim](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/), [makale](https://arxiv.org/abs/2206.04460) | Beş simülasyon koşusu, 200.629 satır, senaryo etiketleri | Küçük pozitif belge sayısı; `fraud_3` yeniden kullanıldı |
| Satış demosu | Projede üretilmiş senaryolar; [SALES_DEMO.md](SALES_DEMO.md) | İlk kavram gösterimi; bağımsız başarı kanıtı değildir |

BPI'de süreç türü, geri alma/değiştirme, konsinye ve eşzamanlı olay istisnaları ele alınır. 79 süreç kontrolü adayı, istatistiksel adaylarla toplam 2.803 benzersiz inceleme adayı vardır; doğrulanmış hile sayısı değildir. Kontrollü iz bozma deneyi yalnız tanımlı değişiklikleri ölçer. İlk Laya denemesi 200 kaydın hepsini işaretledi; bu nedenle ana karar kuyruğuna alınmadı. Laya için `requirements-laya.txt`, PyTorch ve ağırlık indirmesi gerekir.

ERPsim gelişmiş CatBoost'un `fraud_3` satır sonucu %80,8 precision / %48,8 recall (TP42/FP10/FN44), belge sonucu %72,7 / %57,1 (TP8/FP3/FN6). Üç katlı geliştirme belge grupludur. Bu yardımcı sonuçlar küçük örnekli simülasyon aktarımıdır. Ham ERPsim verisi için açık yeniden dağıtım lisansı varsayılmaz.

```powershell
.\.venv\Scripts\python.exe bpi2019.py
.\.venv\Scripts\python.exe erpsim.py
.\.venv\Scripts\python.exe -m erp_benchmark.advanced
.\.venv\Scripts\python.exe analyze_erp.py yeni_kayitlar.csv --output outputs/yeni_analiz
```

## Proje yapısı

| Dosya / modül | Görev |
|---|---|
| `app.py`, `ledger_benchmark/ui.py` | Streamlit muhasebe inceleme ve değerlendirme ekranı |
| `ledger_api/` | FastAPI katmanı: artefakt okuma (`store.py`), uç noktalar (`main.py`), denetçi kararları (`reviews.py`) |
| `web/` | React arayüzü; `run_web.ps1` derler ve API ile birlikte sunar |
| `explain.py` | Arayüzden bağımsız alan adları ve skor açıklaması (Streamlit ve API ortak kullanır) |
| `core.py`, `ledger2026.py` | Kaynak, temel özellikler, zaman ayrımı ve ilk modeller |
| `context.py`, `advanced.py`, `ledger_advanced.py` | Zamanı belirtilmiş bağlam, modeller, skor ve çalışma noktaları |
| `peers.py`, `relations.py`, `robust.py`, `ledger_robust.py` | Benzer işlem normları, yönlü fiş grafı ve H1 aday karşılaştırması |
| `counterparts.py` | Bağlantının öbür ucundaki fişin özellikleri (`ledger_robust.py --counterparts`) |
| `habits.py` | Bağlantı-tutarlı eğitim fişlerinden kullanıcı mesai alışkanlığı |
| `ensemble.py` | Eğitilmiş beş yapılandırmanın log-odds ortalaması (`ledger_robust.py --ensemble`) |
| `controls.py`, `ledger_controls.py` | Açık referans tutarlılık ve mesai örüntüsü kontrolleri, H1 kabulü |
| `artifacts.py`, `ledger_release.py` | H1 ile seçilmiş aktif sürüm; birebir H1 eşitliğinde kayıtlı tercih (`--prefer`) |
| `prepare_ledger_replica.py`, `replication.py`, `ledger_replication.py` | Sabit üreticiyle yeni seed ve etiketsiz tahmin sonrası değerlendirme |
| `review_metrics.py` | Sabit inceleme bütçeleri ve tür kapsamı |
| `analyze_ledger.py` | Tam fiş CSV çıkarımı |
| `handoff.py`, `project_report.py` | Yerel ölçümlerden hocaya sunum raporu |
| `erp_benchmark/`, `procurement/`, `sales_audit/` | Yardımcı deneyler |
| `tests/` | Özellik, referans, sızıntı, çıkarım ve arayüz testleri |

Tablodaki kısa Python modül adları `ledger_benchmark/` altındadır. Çıktı dosyaları yereldir; GitHub'da kod, dokümantasyon ve tekrar üretim komutları bulunur.

## Testler ve kullanım sınırları

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Son yerel regresyonda (10 Ekim 2026, muhasebe artefaktları üretilmiş makine) **118 test geçti, 12 test atlandı**; atlananların 11'i bu makinede üretilmemiş yardımcı BPI/ERPsim/satış artefaktlarına bağlıdır, biri de yalnız tek CatBoost bileşenli sürümlere özgü SHAP testidir (yayınlanan ortalama için aynı denetimi `test_ledger_ensemble.py` yapar). Testler fiş bütünlüğü, bölümleme, etiket/metadata değişiminden skorun etkilenmemesi, satır sırası değişmezliği, gelecekteki/belirsiz referansların dışlanması, normların sabit kalması, ham H1 puanlarının yeniden üretimi, açıklama katkısı, üç çalışma noktası, aktif sürümün H1 ile seçimi, model kaydı kesintisi, karşı fiş özelliklerinin etiket/sıra/gelecek hedef değişmezliği, mesai alışkanlığının yalnız bağlantı-tutarlı fişlerden öğrenilmesi, ortalama skorun SHAP katkılarından yeniden kurulması, yayınlama tercihinin yalnız birebir H1 eşitliğinde uygulanması, puanlamanın satır sırasından bağımsızlığı ve API'nin operasyonel uçlarının etiket sızdırmamasını kapsar. Web arayüzü için ayrıca `web/` içinde `npm run smoke` gerçek tarayıcıda gezinme, karar kaydetme ve CSV yükleme akışını denetler. Model/veri olmayan bir makinede artefakt testleri atlanır; tüm ölçümlü kontroller için önce deneyler üretilmelidir.

**Satır sırası ve kayan nokta gürültüsü.** Temel özelliklerdeki borç/alacak dengesi kayan noktalı toplamdır; dengeli bir fiş satır sırasına göre 0 ya da 10⁻¹⁵ verebilir ve CatBoost modelleri bu gürültüye bölünme koymuştur. Puanlama girişi (`transform`) artık her fişin satırlarını sabit bir sıraya (önce borçlar, sonra büyük tutarlar) dizer; böylece skor yüklenen dosyanın satır sırasından bağımsızdır. Kaynak veride bu sıra yalnız 61 ters kayıt/dönem sonu fişinde dosya sırasından farklıdır; düzeltme H2'de hiçbir skoru değiştirmedi; yeni koşularda yaklaşık 50 normal fişin skoru en çok 0,02 oynadı, dengeli ve az-yanlış-alarm modlarında hiçbir karar değişmedi, kapsamlı modda yalnız bir koşuda tek bir yanlış alarm eksildi. Kayıtlı yeni koşu sonuçları düzeltilmiş puanlama ile yeniden üretilmiştir. Eğitim, yayınlanmış modeller birebir yeniden üretilebilsin diye özgün dosya sırasını kullanmaya devam eder. Kalıcı çözüm, dengeyi kuruş tamsayılarıyla hesaplayıp bütün hattı yeniden eğitmektir; bu, yayınlanmış bütün rakamları birkaç kayıt oynatacağı için ayrı bir sürüm kararı olarak bırakıldı.

Gerçek şirket etiketleri henüz yoktur. Veri üreticisindeki gecikme, hafta sonu, kullanıcı ve tutar tanımları model özellikleriyle örtüşür; gerçek şirket aktarımı ayrıca sınanmalıdır. Birleşik modelin M8 kontrolü az H1 örneğiyle seçildi. Mevzuat ihlaline karşı doğrulama yapılmadı; VUK/KDV/MASAK, daha sonra TTK/KGK/TMS/TFRS için kanıt alanları, hukuki kural eşlemesi ve uzman değerlendirmesi gerekir. Aşama 2'ye geçişte alarm kanıt paketi ve uzman inceleme kayıtları kullanılabilir; iyi sentetik tespit başarısı gerçek kullanım doğrulamasının yerine geçmez.

## Kaynak ve lisans

DIB General Ledger ve üretici notebook'un kaynak/lisans bilgisi manifestlerde korunur: DOI `10.5281/zenodo.22014653`, CC BY 4.0. BPI 2019 CC BY 4.0. ERPsim için açık yeniden dağıtım izni varsayılmamıştır. Ham veriler ve eğitilmiş model ağırlıkları yeniden dağıtılmaz. Kod için ayrıca bir lisans dosyası tanımlanmamıştır.
