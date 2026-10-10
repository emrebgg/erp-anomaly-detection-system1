# ERP muhasebe fişlerinde anomali tespiti — System 1

İşletmenin **muhasebe bölümündeki fiş kayıtlarında** incelemeye değer işlemleri bulan, alarmı kaynak kayıt ve bağlantılı fişlerle birlikte gösteren araştırma prototipi. Hocanın kapsam önerisi doğrultusunda analiz birimi tek fiş ve bütün borç/alacak satırlarıdır. Tutar, hesap, zaman, kullanıcı ve fiş ilişkileri incelenir. **System 1 çalışır; System 2/LLM ve mevzuat gerekçelendirme sonraki aşamadır.** Araştırma sorusu ve sınırlar [KAPSAM.md](KAPSAM.md) içinde tanımlıdır.

Yeni dengeli sürüm mevcut dönem değerlendirmesinde **%97,8 precision / %96,1 recall** elde etti: 229 anomaliden 220'si yakalandı, 5 yanlış alarm ve 9 kaçırılan kayıt var. İlk ilişki modeli ayrı yeni rastgele koşuda **%97,3 / %92,8**, yayınlanan birleşik sürüm ikinci yeni koşuda **%97,7 / %93,6** üretti. İki ölçütte %90 hedefi bu sentetik deneylerde karşılandı. Mevcut dönem daha önce geliştirmede görüldü; yeni koşu ise **aynı yayıncı üreticisinin, aynı kurgusal şirket profilinin** farklı rastgele gerçekleşmesidir. Bunlar gerçek şirket hilesi veya Türk mevzuatı ihlali başarısı değildir.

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

- Uygulama: `http://127.0.0.1:8501/`
- İşlem denetimi: `http://127.0.0.1:8501/?view=context`
- Hocaya sunum: yerel `outputs/HOCA_PROTOTIP_RAPORU.md`
- Yeniden üretim: `run_demo.ps1 -Rebuild`; mevcut eğitim önbellekleri yalnız parmak izleri eşleşirse kullanılabilir.
- Yeni seed doğrulaması: `run_demo.ps1 -WithReplication`.
- Yardımcı BPI/ERPsim deneyleri: `run_demo.ps1 -WithResearch`.
- Laya karşılaştırması: ek bağımlılıklarla `run_demo.ps1 -WithLaya`.

`data/`, `outputs/`, model ağırlıkları ve indirilen ham veriler Git'e dahil edilmez. Özel depoyu klonlamak tek başına yerel sonuç dosyalarını getirmez; komutlar bunları yeniden üretir. `-Rebuild`, seçilmiş modelin önceki yeni seed değerlendirmesinin üstüne farklı bir modeli sessizce yazamaz: hash uyuşmazlığı değerlendirmeyi durdurur. Yeni bir araştırma deneyi için önce önceki artefaktları ayrı bir yerde saklayın.

## Ana veri ve kapsam

Ana kaynak **DIB General Ledger 2026**: [Zenodo v2](https://doi.org/10.5281/zenodo.22014653), [veri makalesi](https://doi.org/10.1016/j.dib.2026.113257), **CC BY 4.0**. Tek kurgusal şirketin 256.232 posting satırı, 102.429 fişi ve 850 üretilmiş anomalisi vardır. CSV boyutu 31.127.872 byte, yayıncı MD5'i `d7659d06a9bde1c4133ba7caeffe2a4c`; indirme sonrası ikisi de doğrulanır.

| Yayıncı türü | İncelenen örüntü | Dengeli H2 yakalama |
|---|---|---:|
| M1 | Yüksek tutar | 30 / 30 |
| M2 | Yüksek nakit çıkışı | 14 / 14 |
| M3 | Gecikmiş giriş | 30 / 32 |
| M4 | Çok gecikmiş giriş | 35 / 35 |
| M5 | Çalışma saati dışında giriş | 23 / 24 |
| M6 | Hafta sonu | 64 / 70 |
| M7 | Gölge banka hesabı senaryosu | 19 / 19 |
| M8 | Yanlış bağlantılı mahsuplaşma | 5 / 5 |

Yüksek tutar veya hafta sonu girişi tek başına hile değildir; hedef yayıncının işaretlediği anomali senaryolarıdır. M8'in H2 paydası yalnız 5'tir; açık referans kontrolünün H1 desteği yalnız **2 alarm / 2 doğru tespit**. Küçük örnekten genel kontrol precision'ı çıkarılmaz. Tür başına destek ve Wilson aralıkları, sabit inceleme bütçesi raporlarında ayrıca bulunur.

## Ölçülen sonuçlar

10 Ekim 2026 yerel artefaktları. H2: **27.939 tam fiş / 229 anomali**. Normal kayıtların tamamı değerlendirmededir. H2 daha önce incelendiğinden sonuçlar geliştirme ölçümüdür.

| Sürüm / yaklaşım | Precision | Recall | TP | FP | FN |
|---|---:|---:|---:|---:|---:|
| Önceki LightGBM | %81,6 | %75,5 | 173 | 39 | 56 |
| Önceki bağlamlı CatBoost · dengeli | %96,6 | %85,6 | 196 | 7 | 33 |
| Yeni ilişki/benzer işlem CatBoost · dengeli | %97,7 | %94,3 | 216 | 5 | 13 |
| **Yeni CatBoost + referans kontrolü · dengeli** | **%97,8** | **%96,1** | **220** | **5** | **9** |
| Yeni birleşik sürüm · kapsamlı inceleme | %63,1 | %98,7 | 226 | 132 | 3 |
| Yeni birleşik sürüm · az yanlış alarm | %98,6 | %89,5 | 205 | 3 | 24 |

Varsayılan **dengeli moddur**. Kapsamlı modun daha yüksek recall'ı belirgin yanlış alarm maliyeti taşır; tüm çalışma noktalarının birlikte yüksek precision/recall ürettiği iddia edilmez. Precision = TP/(TP+FP); recall = TP/(TP+FN). Yeni dengeli F1 **0,969**. %95 stratifiye fiş bootstrap aralığı precision **%95,7–%99,5**, recall **%93,4–%98,3**. Bu aralıklar model seçimi belirsizliğini ve şirketler arası aktarımı kapsamaz.

### Yeni rastgele veri koşuları

Aynı yayıncı notebook'u farklı seed ile çalıştırılır. Model, özellik normları ve üç eşik sabittir. Ham çıkarım CSV'sinde etiket/üretici bayrağı yoktur; tahminler diske yazıldıktan sonra ayrı etiket değerleri okunur. Eğitim ve yeni koşu fiş kimlikleri ayrı ad alanlarındadır; eski veriyle tesadüfi referans eşleşmesi engellenir.

| Sabit sürüm | Seed | Fiş / anomali | Precision | Recall | TP / FP / FN |
|---|---:|---:|---:|---:|---:|
| İlişki/benzer işlem CatBoost | 20261010 | 102.441 / 850 | %97,3 | %92,8 | 789 / 22 / 61 |
| CatBoost + referans kontrolü | 20261011 | 102.436 / 850 | **%97,7** | **%93,6** | 796 / 19 / 54 |

İkinci koşu 256.246 satır içerir; dengeli modun %95 fiş bootstrap aralığı precision %96,7–%98,6, recall %92,1–%95,2. M3 101/120 (%84,2), M5 87/100 (%87,0), M6 230/250 (%92,0); M8 20/20 yakalandı. Toplam başarı, her türün %90 recall sağladığı anlamına gelmez.

İlk koşunun sonucu okunduktan sonra birleşik sürüm için ikinci seed seçildi; ikinci koşu model/eşik seçiminde kullanılmaz. Bunlar iki yıllık üretimlerdir, H2 altı aylık dönemdir; paydalar birleştirilmez. Yeni koşu **yeni şirket testi değildir**: hesap planı, kullanıcı rolleri ve veri üretim kuralları aynı kalır. Gerçek şirket etiketleri henüz yoktur.

## Deney düzeni ve model seçimi

Fiş, bütün satırları elde olduğunda değerlendirilebilir. Zaman bölümü fişin **en geç `entered_date`** değeriyle belirlenir; aynı fişin satırları farklı bölümlere ayrılmaz.

| Bölüm | Dönem | Tam fiş | Anomali |
|---|---|---:|---:|
| TRAIN | 2023 | 50.728 | 405 |
| H1 doğrulama | 2024 ilk yarı | 23.762 | 216 |
| H2 değerlendirme | 2024 ikinci yarı | 27.939 | 229 |

Model/eşik seçimi yalnız TRAIN/H1 ile yapılır: önce precision ve recall birlikte en az %90, sonra F1, eşitlikte average precision. `ledger_release.py`, tamamlanmış adayların **H1 metriklerini** karşılaştırır; H2/yeni seed skorlarını seçimde okumaz. Seçim ve hash'ler `outputs/ledger_release.json` içinde kaydedilir.

### Özellik grupları: 161 alan

| Grup | Alan | Kaynak / denetim |
|---|---:|---|
| Temel fiş | 85 | Tutar, borç/alacak, hesap/kullanıcı/tarih özetleri; eğitimden sıklık referansları |
| Bağlam | 21 | Eğitim tutar normları; referansla hesap, tutar, kullanıcı ve açıklama karşılaştırması |
| Benzer işlem | 33 | Hesap/yön imzası ve kullanıcı grubunda sağlam tutar/gecikme normları; gün/saat örüntüsü |
| Yönlü fiş ilişkileri | 22 | Gelen/giden bağlantılar, çeşitlilik, referans hesap çiftlerinin nadirliği ve uyuşmazlıklar |

Normlar **yalnız TRAIN** kayıtlarından öğrenilir; bütün TRAIN kullanılır, normal/anomali etiketine göre seçilmez. Benzer gruplarda en az 30 fiş desteği gerekir; seyrek grupta genel eğitim normlarına dönülür. Ham `posting_id/ref_id` yalnız gruplama ve ilişki araması içindir. `label`, `marking`, `promptly`, `weekend`, `nwh`, `top_n`, `high_cash`, hesap adları ve açıklama kelimeleri modele kodlanmaz. İsteğe bağlı `text`, yalnız bağlantılı açıklamaların benzerliğine dönüştürülür.

Bu, **tamamlanmış logların geriye dönük denetimidir**. İlişki hedefi kaynak fişten sonra oluşabilir, ancak açık denetim zamanında mevcut olmalıdır. H2 için bilinen H1 geçmişi eklenir; ağırlıklar/normlar yeniden öğrenilmez. Gelecekteki referanslar, kendine bağlantılar ve belirsiz çelişkili sürümler dışlanır. Çözülemeyen referans tek başına hile alarmı değildir. Akışta işlem anı tespiti için ayrıca değerlendirme gerekir.

### Adaylar ve açık kontrol

Önceki temel deney LightGBM, XGBoost, Extra Trees ve tür bazlı adayları karşılaştırdı. Bağlamlı deneyde LightGBM, iki CatBoost ağırlığı, tür uzmanları ve birleşim değerlendirildi. Tür uzmanları yanlış alarm yükü nedeniyle seçilmedi; önceki sonuçlar korunur.

Yeni benzer işlem ve ilişki deneylerinin her birinde sabit beş yapılandırma karşılaştırılır: CatBoost depth 4/6/8, depth 6 için sınıf oranının karekökü ağırlık, LightGBM depth 5. Önceki seçili modeller de karşılaştırmadadır. Rastgele tohum `20261009`; adaylar test açılmadan `protocol.json` içinde yazılır. Seçilen öğrenilen aday `relation_peer_catboost_sqrt`: 1.100 iterasyon, depth 6, learning rate 0,035, L2 8. H1 **%98,1 precision / %93,5 recall**.

Açık `reference_consistency` kontrolü, çözülen referanslarda **ortak hesap bulunmaması ve tutar uyuşmazlığının birlikte** görülmesini işaretler. Kontrol skoru 0/1; birleşik skor öğrenilen skorla kontrol skorunun maksimumudur. H1'de eşiği değiştirmeden F1'i artırdığı ve precision'ı koruduğu için kabul edildi. Yalnız ortak hesap bulunmamasına dayanan alternatif 8 yanlış alarm üretti ve reddedildi. Seçilen `reference_control_hybrid` H1 **%98,1 precision / %94,0 recall**, eşik **0,7511707011709241**. Kontrol tutarsızlık adayıdır; doğrulanmış hile veya mevzuat hükmü değildir.

Üç çalışma noktasının hedefleri H1 sonuçlarıyla sabitlenir. Dengeli eşik seçilen öğrenilen modelin H1 F1 noktasıdır; açık kontrol kabulünde bu eşik korunur. İki %90 hedefi mümkünse kapsamlı mod en az %95 recall, az yanlış alarm modu en az %98 precision hedefleyen sabit politika kullanır; seçili H1 sonucu daha yüksekse hedef artırılır. Gerçek hedef/eşikler `operating_points.json` içindedir. **H2/yeni koşu sonucuna göre eşik değiştirilmez.**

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
.\.venv\Scripts\python.exe ledger_release.py

# Yayıncı üreticisinin yeni koşusu: birleşik sürüm sabit kaldıktan sonra
.\.venv\Scripts\python.exe prepare_ledger_replica.py --seed 20261011 --freeze-only
.\.venv\Scripts\python.exe prepare_ledger_replica.py --seed 20261011
.\.venv\Scripts\python.exe ledger_replication.py --artifact ledger2026_controls --replica-dir outputs/ledger_replica_20261011

# Rapor ve uygulama
.\.venv\Scripts\python.exe project_report.py
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Üretici notebook SHA256: `d7dd44f2faa6e04a0c58ec8a518a812af8a4e6fc8f9c9e6dc1202987826b127c`. Yalnız gözden geçirilmiş 35 üretim hücresi çalıştırılır; PCA, grafik, clipboard ve genel dışa aktarım hücreleri kullanılmaz. Kaynak/kod/seed/konfigürasyon hash'leri üretimden önce kaydedilir. Etiket bayrakları ayrı CSV'ye çıkarılır. İlk koşu için `--seed 20261010` ve `--artifact ledger2026_relations` kullanılır.

Aktif klasör `outputs/ledger2026_controls/`. Eski `ledger2026/`, `ledger2026_advanced/`, benzer işlem `ledger2026_robust/` ve ilişki `ledger2026_relations/` korunur.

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
| `app.py`, `ledger_benchmark/ui.py` | Ana muhasebe inceleme ve değerlendirme ekranı |
| `core.py`, `ledger2026.py` | Kaynak, temel özellikler, zaman ayrımı ve ilk modeller |
| `context.py`, `advanced.py`, `ledger_advanced.py` | Zamanı belirtilmiş bağlam, modeller, skor ve çalışma noktaları |
| `peers.py`, `relations.py`, `robust.py`, `ledger_robust.py` | Benzer işlem normları, yönlü fiş grafı ve H1 aday karşılaştırması |
| `controls.py`, `ledger_controls.py` | Açık referans tutarlılık kontrolü ve H1 kabulü |
| `artifacts.py`, `ledger_release.py` | H1 ile seçilmiş aktif sürüm |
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

Son tam yerel regresyonda **107 test geçti**; artefakt testleri dahil atlanan test yoktu. Testler fiş bütünlüğü, bölümleme, etiket/metadata değişiminden skorun etkilenmemesi, satır sırası değişmezliği, gelecekteki/belirsiz referansların dışlanması, normların sabit kalması, ham H1 puanlarının yeniden üretimi, açıklama katkısı, üç çalışma noktası, aktif sürümün H1 ile seçimi ve model kaydı kesintisini kapsar. Model/veri olmayan bir makinede artefakt testleri atlanır; tüm ölçümlü kontroller için önce deneyler üretilmelidir.

Gerçek şirket etiketleri henüz yoktur. Veri üreticisindeki gecikme, hafta sonu, kullanıcı ve tutar tanımları model özellikleriyle örtüşür; gerçek şirket aktarımı ayrıca sınanmalıdır. Birleşik modelin M8 kontrolü az H1 örneğiyle seçildi. Mevzuat ihlaline karşı doğrulama yapılmadı; VUK/KDV/MASAK, daha sonra TTK/KGK/TMS/TFRS için kanıt alanları, hukuki kural eşlemesi ve uzman değerlendirmesi gerekir. Aşama 2'ye geçişte alarm kanıt paketi ve uzman inceleme kayıtları kullanılabilir; iyi sentetik tespit başarısı gerçek kullanım doğrulamasının yerine geçmez.

## Kaynak ve lisans

DIB General Ledger ve üretici notebook'un kaynak/lisans bilgisi manifestlerde korunur: DOI `10.5281/zenodo.22014653`, CC BY 4.0. BPI 2019 CC BY 4.0. ERPsim için açık yeniden dağıtım izni varsayılmamıştır. Ham veriler ve eğitilmiş model ağırlıkları yeniden dağıtılmaz. Kod için ayrıca bir lisans dosyası tanımlanmamıştır.
