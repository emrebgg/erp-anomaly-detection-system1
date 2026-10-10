# ERP muhasebe fişlerinde anomali tespiti — System 1 prototipi

İşletmenin **muhasebe bölümündeki fiş kayıtlarında** incelemeye değer işlemleri bulan, sonuçlarını kaynak kayıtlarla birlikte gösteren **çalışan araştırma prototipi**. Hocanın kapsam önerisi doğrultusunda ilk aşama, mevcut veriyle uyumlu muhasebe fişlerine daraltıldı. Analiz birimi tek fiş ve ona ait bütün borç/alacak satırlarıdır. Tutar, hesap, tarih, kullanıcı ve fiş referansları incelenir. Streamlit arayüzü, makine öğrenmesi, inceleme kuyruğu ve etiketsiz CSV analizi içerir. System 2, LLM ve mevzuat gerekçelendirme sonraki aşamadır.

Başlık, araştırma sorusu, teslimatlar ve kapsam sınırları [KAPSAM.md](KAPSAM.md) içinde tanımlıdır. BPI satın alma analizi, ERPsim ve satış demosu yardımcı araştırma deneyleridir; ana muhasebe başarısına dahil edilmez. Satış, satın alma, üretim ve bütün ERP'ye genişleme sonraki aşamalarda ele alınır.

Projenin amacı yüksek precision ve recall elde etmektir. **İkisini birden %90'a çıkarma hedefi mevcut deneylerde karşılanmadı.** Yeni bağlamlı CatBoost'un dengeli çalışma noktası %96,6 precision / %85,6 recall; kapsamlı inceleme noktası %89,2 precision / %93,4 recall üretir. Aşağıdaki sayılar ölçülen sonuçlardır; doğrulanmış gerçek şirket hilesi veya Türk mevzuatı ihlali oranları değildir.

## Hızlı başlangıç

Python **3.13** ve [`uv`](https://docs.astral.sh/uv/) kurulu bir Windows makinede PowerShell ile:

```powershell
git clone https://github.com/Wrindzler/erp-anomaly-detection-system1.git
cd erp-anomaly-detection-system1
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\python.exe ledger2026.py
.\.venv\Scripts\python.exe ledger_advanced.py
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

`http://127.0.0.1:8501/?view=context` adresi yeni işlem denetimini açar. `ledger2026.py` [Zenodo'daki](https://doi.org/10.5281/zenodo.22014653) yaklaşık 31 MB veri dosyasını indirir, yayıncı MD5 değeri ve boyutuyla doğrular ve önceki benchmark'ı üretir. `ledger_advanced.py` bağlamlı modelleri, sabit çalışma noktalarını ve etiketsiz örnek dosyasını `outputs/ledger2026_advanced/` altında oluşturur. İlk çalıştırma internet, disk alanı ve model eğitimi için birkaç dakika gerektirir. `outputs/` ve indirilen veriler GitHub'a yüklenmez; her makinede yeniden üretilir.

Linux/macOS üzerinde sanal ortamın Python yolu `.venv/bin/python` olur. `run_demo.ps1` yalnız Windows içindir.

## Ana muhasebe verisi ve yardımcı araştırma kaynakları

İlk aşamanın ana verisi **DIB General Ledger 2026**, birimi muhasebe fişidir. Diğer kaynaklar karşılaştırma ve gelecekteki genişleme için saklanır.

| Çalışma alanı | Kaynak | Birim ve etiket | Prototipteki rol |
|---|---|---|---|
| **BPI Challenge 2019** | [4TU ResearchData DOI](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), CC BY 4.0 | 251.734 satın alma kalemi, 76.349 satın alma belgesi, 1.595.923 olay; **gerçek hile etiketi yok** | Gerçek anonim satın alma logunda süreç kanıtı ve inceleme adayları |
| **SAP ERPsim** | [Yayıncı veri sayfası](https://www.informatik.uni-wuerzburg.de/datascience/projects/machine-learning-for-cyber-security-fraud-detection/deepscan-concluded/erp-fraud-data/) ve [makale](https://arxiv.org/abs/2206.04460) | Beş simülasyon koşusunda 200.629 satır; yayıncının senaryo etiketleri | Satır ve belge düzeyinde etiketli, küçük pozitif sınıflı model deneyi |
| **DIB General Ledger 2026** | [Zenodo v2 DOI](https://doi.org/10.5281/zenodo.22014653), CC BY 4.0; [veri makalesi](https://doi.org/10.1016/j.dib.2026.113257) | Tek kurgusal şirketin 256.232 posting satırı, 102.429 muhasebe belgesi, 850 üretilmiş anomali | Daha büyük, sekiz anomali türünü içeren kronolojik belge benchmark'ı |
| **Satış demosu** | Projede üretilen sentetik kayıtlar | Kendi senaryo etiketlerimiz | İlk kavram gösterimi; bağımsız başarı kanıtı olarak kullanılmaz |

BPI gerçek logundaki inceleme adayları için uzman doğrulaması bulunmadığından **precision ve recall hesaplanamaz**. ERPsim ve muhasebe verileri simülasyon/sentetiktir; etiketleri gerçek şirket dolandırıcılığının ya da VUK, KDV, MASAK ihlalinin kesin kanıtı saymayız. Veri kaynaklarını veya sonuçlarını tek bir havuzda birleştirmiyoruz. Ayrıntılı kaynak taraması [DATASET_RESEARCH.md](DATASET_RESEARCH.md) dosyasındadır.

## Ölçülen sonuçlar

10 Ekim 2026'da yerel artefaktlardan okunan sonuçlar:

DIB satırları ana muhasebe değerlendirmesidir. ERPsim satırları ayrı yardımcı deneydir; iki kaynağın metrikleri birleştirilmez.

| Veri / değerlendirme birimi | Model | Testte pozitif / toplam | Doğru tespit | Yanlış alarm | Kaçırılan | Precision | Recall |
|---|---|---:|---:|---:|---:|---:|---:|
| DIB muhasebe · belge | LightGBM | 229 / 27.939 | 173 | 39 | 56 | **%81,6** | **%75,5** |
| DIB bağlam · dengeli | CatBoost | 229 / 27.939 | 196 | 7 | 33 | **%96,6** | **%85,6** |
| DIB bağlam · kapsamlı inceleme | CatBoost | 229 / 27.939 | 214 | 26 | 15 | **%89,2** | **%93,4** |
| DIB bağlam · az yanlış alarm | CatBoost | 229 / 27.939 | 175 | 1 | 54 | %99,4 | %76,4 |
| ERPsim `fraud_3` · satır | CatBoost | 86 / 37.407 | 42 | 10 | 44 | %80,8 | %48,8 |
| ERPsim `fraud_3` · belge | CatBoost | 14 / 10.207 | 8 | 3 | 6 | %72,7 | %57,1 |

Precision, işaretlenen kayıtların ne kadarının etiketli anomali olduğunu; recall, etiketli anomalilerin ne kadarının yakalandığını gösterir. **Paydadan normal kayıt çıkarmadık.** Önceki LightGBM modelinin belge bazında %95 bootstrap aralığı precision için %76,9–%86,6, recall için %70,3–%81,2'dir. Yeni modelin her çalışma noktasına ait aralıklar değerlendirme ekranında ve `benchmark.json` içinde gösterilir. Bu aralıklar farklı şirketlere aktarım belirsizliğini kapsamaz.

Tür kırılımı toplam skordan daha açıklayıcıdır: önceki LightGBM **M3 türünden 32 kaydın yalnız birini**, **M8 türünden beş kaydın hiçbirini** yakaladı. Yeni modelin kapsamlı modu sırasıyla 27 ve 1 kayıt yakalar. Normal eğitim kayıtlarının zaman sınırından türetilen ek kural, doğrulamada yanlış alarmları artırdığı için seçilmedi. Arayüz kaçırılan kayıtları ve yanlış alarmları ayrı gösterir.

## Deney düzeni ve sızıntı kontrolleri

### Yeni: işlem bağlamı ve referans ilişkileri

`http://127.0.0.1:8501/?view=context` yeni işlem inceleme ekranını açar. `ledger_advanced.py`, önceki muhasebe modellerini ve raporlarını koruyarak `outputs/ledger2026_advanced/` altında yeni bir deney üretir. Altı sabit aile karşılaştırılır: önceki LightGBM, bağlamlı LightGBM, iki sınıf ağırlığıyla CatBoost, sekiz tür sınıflandırıcısının maksimumu ve önceki model ile bu tür modellerinin birleşimi. Tür modelleri yüksek yanlış alarm nedeniyle seçilmedi; `context_catboost_balanced` H1 doğrulamada %88,8 precision / %84,7 recall ile seçildi.

Yeni 21 özellik hesap tutarının yalnız eğitimde öğrenilen medyan/üst yüzdelik referansından sapmasını ve referans verilen kayıtla tutar, kullanıcı, hesap ve açıklama uyuşmasını kapsar. Ham kimlikler ve açıklama kelimeleri modele kodlanmaz; isteğe bağlı `text` yalnız iki bağlantılı kaydın açıklama benzerliğine dönüştürülür. Yayıncı etiketleri ve üretici bayrakları hâlâ özellik değildir.

Bu sürüm **tamamlanmış logların geriye dönük denetimidir**. Eğitim ve doğrulama dönemleri kendi son giriş zamanlarında değerlendirilir. H2 denetiminde eğitim ve zaten gözlenmiş H1 kayıtları ilişki geçmişine eklenir; normlar veya model yeniden eğitilmez. Yalnız açık denetim zamanından önce girilmiş belgeler kullanılabilir. Bir kaynak işlemden sonra giren ama denetim tarihinde mevcut hedef belge kullanılabilir; bu, işlem anında çalışan akış modeli değildir. Geçmiş veya açıklama eksikse ilişkisel anomaliler kaçabilir; çözülemeyen referans tek başına hile kanıtı değildir.

Model seçimi/eşiği `development.json` içinde, üç çalışma noktası ayrıca `operating_points.json` içinde sabitlenir. Dengeli mod H1 F1; kapsamlı mod H1 recall en az %90 iken en yüksek precision; az yanlış alarm modu H1 precision en az %90 iken en yüksek recall kullanır. Son iki mod H2'nin daha önce görüldüğü geliştirme aşamasında eklenmiştir; eşikleri H2'den seçilmediği hâlde yeni kör test sayılmaz. İsteklenen %90/%90 hedefi hiçbir noktada birlikte sağlanmadı.

Kapsamlı mod M3 gecikmiş girişlerin 27/32'sini, M2 nakit çıkışlarının 14/14'ünü bulur; M8 bağlantılı mahsuplaşmada 1/5 ile kör nokta sürer. Tür adları [yayıncı benchmark çalışmasındaki](https://arxiv.org/abs/2610.06133) tanımlardır; modelin seçtiği kanal doğrulanmış tür/ihlal anlamına gelmez.

```powershell
.\.venv\Scripts\python.exe ledger_advanced.py --phase develop
.\.venv\Scripts\python.exe ledger_advanced.py --phase finalize
.\.venv\Scripts\python.exe ledger_advanced.py --phase operating
.\.venv\Scripts\python.exe analyze_ledger.py yeni_islemler.csv --mode coverage --as-of "2024-06-30 23:59:59" --output outputs/yeni_muhasebe
# İsteğe bağlı --history gecmis_kayitlar.csv, yalnız ilişki araması için geçmiş ekler.
```

### Muhasebe 2026

Bir belge, bütün posting satırları görüldüğünde değerlendirilebilir kabul edilir. Bölümleme her belgenin **en geç `entered_date`** zamanına göre yapılır:

| Bölüm | Dönem | Belge | Pozitif belge |
|---|---|---:|---:|
| Eğitim | 2023 | 50.728 | 405 |
| Doğrulama | 2024 ilk yarı | 23.762 | 216 |
| Değerlendirme | 2024 ikinci yarı | 27.939 | 229 |

LightGBM, XGBoost, Extra Trees ve iki tür bazlı LightGBM adayı denenir. Eşik ve model **doğrulama** bölümündeki precision ve recall birlikte %90 ölçütüne göre seçilir; uygun aday yoksa F1 kullanılır. `posting_id` ve `ref_id` yalnız kayıtları gruplamak/bağlamak içindir. `label`, `marking`, yayıncının ürettiği `promptly`, `weekend`, `nwh`, `top_n`, `high_cash` bayrakları, hesap adı ve serbest metin model girdisi değildir. Hesap/kullanıcı sıklıkları ve görülmeyen hesap göstergeleri yalnız eğitim referansından hesaplanır.

Gerçek tarihlerden hesaplanan gecikme, hafta sonu ve saat özellikleri, veri üreticisinin anomali senaryolarına benzeyebilir. Bu nedenle sonuç, **aynı sentetik üretim düzeni içindeki** algoritma testidir. Ayrıca son dönem önceki prototip geliştirmesinde incelendi. Şimdiki ayrım ve özellikler düzeltildiği hâlde bu sayı **yeni, hiç görülmemiş bir kör test sonucu değildir**. Kayıtlı kararlar `outputs/ledger2026/frozen_choices.json`, ayrıntılar `benchmark.json` ve `report.md` içinde bulunur.

### ERPsim

Geliştirilmiş deneyde `normal_2 + fraud_1 + fraud_2` geliştirme kümesindeki **74 pozitif satır / 18 pozitif belge** kullanılır. Üç katlı belge gruplu değerlendirme aynı belgenin satırlarını farklı katlara ayırmaz. Satır ve belge modelleri/eşikleri ayrı seçilir. Tutar ve miktar oranları, yalnız normal eğitim verisinden türetilen ekonomik referanslar ve belge içi alan özetleri kullanılır. `fraud_3` değerlendirmesi 86 pozitif satır / 14 pozitif belge içerir. Bu koşu da önceki model çalışmasında görüldüğü için **yeniden kullanılan değerlendirme koşusudur**. Küçük pozitif belge sayısı nedeniyle sonuçlar değişkendir.

Orijinal ERPsim karşılaştırması ayrı tutulmuştur: `normal_2 + fraud_1` eğitim, `fraud_2` doğrulama, `fraud_3` değerlendirme. Seçilen LightGBM'in satır sonucu precision %68,6 / recall %55,8 idi. Geliştirilmiş sürüm satır precision'ını artırırken recall'ı düşürdü; iki ölçütün birlikte iyileştiği iddia edilmez.

### BPI 2019

Tam gerçek XES logu süreç türüne göre okunur: invoice-after-GR, invoice-before-GR, 2-way ve konsinye. Geri alma/değiştirme işlemleri ve eşzamanlı olaylar değerlendirilirken istisnalar korunur. Gerçek logda **79 süreç kontrolü adayı** ve istatistiksel adaylarla birlikte **2.803 benzersiz inceleme adayı** bulundu; bunlar doğrulanmış hile sayısı değildir. Ayrı bir kontrollü deneyde 2.400 gerçek iz kökenli örneğin 600'ü bilerek değiştirildi. Süreç kontrollerinin bu tanımlı değişiklikleri yakalaması, bilinmeyen gerçek hileyi bulduğu anlamına gelmez. İlk Laya denemesi çok yanlış alarm ürettiği için ana karar kuyruğuna alınmadı.

## Arayüzde neler var?

`app.py` varsayılan olarak **muhasebe fişlerinin bağlamlı incelemesini** açar. Yan menüde yalnız bu ekran ve önceki muhasebe benchmark'ı gösterilir. **Yardımcı araştırma deneylerini göster** seçilince satın alma, ERPsim, veri araştırması ve satış demosu da erişilebilir olur:

1. **BPI 2019:** gerçek satın alma olay akışı, süreç kontrolleri, inceleme kuyruğu, insan inceleme kayıtları ve System 2 için dışa aktarılabilen kanıt paketi.
2. **Muhasebe 2026:** kronolojik belge sonuçları, anomali türleri, yanlış alarm/kaçırılan kayıtlar, model katkıları ve etiketsiz CSV analizi.
3. **ERPsim gelişmiş:** satır ve belge modelleri, PR eğrisi, model katkıları ve yeni ERPsim biçimli CSV analizi.
4. **ERPsim ilk benchmark:** önceki bağımsız yayıncı etiketi deneyi.
5. **Veri setleri:** veri seçimi ve lisans notları.
6. **Satış demosu:** [SALES_DEMO.md](SALES_DEMO.md) içindeki sentetik örnek.
7. **İşlem denetimi · Bağlam ve referanslar:** üç sabit inceleme yaklaşımı, kayıt ve ilişki kanıtları, model katkıları ve etiketsiz CSV analizi.

SHAP katkıları **model skorunu** açıklar; hukuki gerekçe veya nedensellik kanıtı değildir. Skorlar kalibre edilmiş hile olasılığı değildir. Arayüzdeki etiketler inceleme sırasında isteğe bağlı gösterilir; çıkarım girdisi değildir.

## Veri ve sonuçları yeniden üretme

Ana muhasebe prototipi için `ledger2026.py`, `ledger_advanced.py` ve `project_report.py` yeterlidir. `run_demo.ps1` de varsayılan olarak bu akışı hazırlar; `-WithResearch` yardımcı deneyleri ekler. Tek tek tekrar üretim:

```powershell
# Önce büyük sentetik muhasebe benchmark'ı
.\.venv\Scripts\python.exe ledger2026.py

# Bağlamlı işlem denetimi, üç çalışma noktası ve etiketsiz örnek
.\.venv\Scripts\python.exe ledger_advanced.py

# İsteğe bağlı yardımcı araştırma: ERPsim; yaklaşık 190 MiB arşiv indirilir
.\.venv\Scripts\python.exe erpsim.py

# Geliştirilmiş ERPsim; belge gruplu model seçimi CPU'da uzun sürebilir
.\.venv\Scripts\python.exe -m erp_benchmark.advanced

# İsteğe bağlı yardımcı araştırma: BPI 2019; yaklaşık 695 MiB dosya indirilir
.\.venv\Scripts\python.exe bpi2019.py

# Muhasebe ve ERPsim artefaktlarından, BPI kapsamını da anlatan Türkçe sunum özeti
.\.venv\Scripts\python.exe project_report.py

# Arayüz
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

`run_demo.ps1` eksik artefaktları üretip arayüzü başlatır. `run_demo.ps1 -Rebuild` beş deneyin tamamını yeniden çalıştırır; uzun sürebilir. İndirilen ham dosyalar yerel önbellekte tutulur. BPI yayıncı MD5 değeriyle; muhasebe CSV'si yayıncı MD5 ve boyutuyla; ERPsim arşivi yerelde sabitlenen SHA256 ve iç CSV eşleşmesiyle doğrulanır. ERPsim arşiv hash'i yayıncı tarafından verilmiş hash olarak sunulmaz. ERPsim kaynak README'sinde açık yeniden dağıtım lisansı bulunmadığından ham dosyalar depoda yoktur.

Geliştirilmiş ERPsim model seçimini `--phase develop` ile hazırlayıp `--phase finalize` ile dondurulmuş kararı değerlendirebilirsiniz. Son dönemin daha önce görüldüğü gerçeği bu ayrımdan sonra da geçerlidir.

```powershell
.\.venv\Scripts\python.exe -m erp_benchmark.advanced --phase develop
.\.venv\Scripts\python.exe -m erp_benchmark.advanced --phase finalize
```

İsteğe bağlı Laya karşılaştırması için `requirements-laya.txt` kurulur; PyTorch ve model ağırlıkları ayrıca indirilir. Ana benchmark'ları çalıştırmak için gerekmez.

## Yeni kayıtları analiz etme

**Muhasebe:** Arayüzde “Muhasebe 2026 → Yeni CSV analiz et” sekmesine tam belgelerin posting satırlarını yükleyin. Noktalı virgül veya virgül ayraçlı CSV kabul edilir. Gerekli alanlar:

```text
posting_id, document_date, posting_date, entered_date, gl_account,
amount, cd_flag, user, tax_rate, ref_id
```

`cd_flag` borç için `D`, alacak için `C` olmalıdır. Aynı `posting_id` altındaki **tüm satırlar** dosyada bulunmalıdır. Etiket gerekmez. Yerel `outputs/ledger2026/etiketsiz_ornek.csv` dosyası üç tam belge içeren yükleme örneğidir; daha önce değerlendirilmiş sentetik veriden alınmıştır, yeni kör test sayılmaz. Sonuç CSV'sinde belge skoru ve inceleme kararı vardır. Başka muhasebe şemaları için alan eşleştirmesi ve ayrı doğrulama gerekir.

**ERPsim:** Arayüzde boş şablon ve etiketsiz örnek indirilebilir. İngilizce 52 özellik alanı ve `Belegnummer`, ya da yayıncının Almanca şeması kullanılır. Tam belge satırları birlikte yüklenir. Aynı model CLI'dan da çalıştırılabilir:

```powershell
.\.venv\Scripts\python.exe analyze_erp.py yeni_kayitlar.csv --output outputs/yeni_analiz
```

Bu komut `rows.csv`, `documents.csv` ve `summary.json` üretir. ERPsim modeli genel muhasebe veya BPI şemasına doğrudan uygulanmaz.

## Proje yapısı

| Yol | Görev |
|---|---|
| `app.py`, `erp_benchmark/*_ui.py`, `procurement/ui.py` | Streamlit ekranları |
| `ledger_benchmark/core.py`, `ledger2026.py` | Muhasebe verisi, özellikler, zaman ayrımı, modeller ve rapor |
| `ledger_benchmark/context.py`, `ledger_benchmark/advanced.py`, `ledger_advanced.py` | Zamanı belirtilmiş ilişki denetimi, bağlamlı modeller ve çalışma noktaları |
| `ledger_benchmark/ui.py`, `analyze_ledger.py` | İşlem inceleme ekranı ve etiketsiz muhasebe CSV çıkarımı |
| `erp_benchmark/advanced.py`, `erp_benchmark/inference.py` | ERPsim gelişmiş model seçimi ve etiketsiz çıkarım |
| `erp_benchmark/pipeline.py`, `erpsim.py` | İlk ERPsim karşılaştırması |
| `procurement/`, `bpi2019.py` | BPI XES indirme, süreç analizi, deney ve insan incelemesi |
| `sales_audit/`, `sales_app.py` | Önceki sentetik satış demosu |
| `project_report.py` | Yerel metrik artefaktlarından hocaya sunum raporu |
| `tests/` | Özellik, sızıntı, model, CSV çıkarımı ve arayüz testleri |
| `data/`, `outputs/` | İndirilen veri ve üretilen sonuçlar; Git tarafından hariç tutulur |

`outputs/HOCA_PROTOTIP_RAPORU.md` bütün deneyler tamamlanınca üretilir. Ayrıntılı JSON, Parquet, model dosyaları, grafikler ve inceleme sonuçları da ilgili `outputs/` alt dizinlerindedir. Bu dosyalar **depoda mevcut değildir**; yeniden üretim komutları oluşturur.

## Testler ve sınırlar

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Son yerel çalıştırmada **79 test geçti**. Testler belge bütünlüğü, tarih ayrımı, etiket/metadata sızıntısı, geçersiz CSV alanlarının reddi, denetim zamanından sonraki referansların dışlanması, kayıtlı modelle ham satırların yeniden puanlanması, SHAP toplamsallığı ve üç çalışma noktasındaki arayüz kuyruklarını kapsar. İndirilen veri/model artefaktları yoksa bunlara dayanan testler atlanabilir; `79 passed` sonucu bu bilgisayardaki artefaktlarla alındı.

Bu prototipte gerçek şirket etiketleri yoktur. Yüksek sonuçlar sadece ilgili veri üreticisinin tanımladığı senaryolar için geçerlidir; mevzuata uygunluk kararı değildir. VUK, KDV, MASAK ve ileride TTK/KGK/TMS/TFRS için hukuki kural eşlemesi, belge kanıtı ve uzman onayı ayrıca geliştirilmelidir. System 2/LLM açıklaması ileriki aşamadır.

## Kaynak ve lisans notları

BPI 2019 verisi CC BY 4.0, DIB General Ledger 2026 verisi CC BY 4.0 lisanslıdır; kaynak bağlantıları yukarıdadır. ERPsim ham veri için açık lisans varsayılmamıştır. Bu depo indirilen ham verileri, eğitilmiş model ağırlıklarını ve çıktı dosyalarını yeniden dağıtmaz. Kod için ayrıca bir lisans dosyası tanımlanmamıştır.
