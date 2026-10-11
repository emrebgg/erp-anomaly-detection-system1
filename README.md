# ERP işlem günlüklerinde anomali tespiti — System 1

Muhasebe fişlerini bütün satırları ve bağlantılı kayıtlarıyla inceleyip denetçiye alarm ve kaynak kanıt sunan araştırma prototipi. İlk kapsam **muhasebe fişleri**; gerçek şirket verisiyle ayrıca **satın alma süreç günlükleri** gösterilir. System 2/LLM ve Türk mevzuatı gerekçelendirmesi sonraki aşamadır. Ayrıntı: [KAPSAM.md](KAPSAM.md).

11 Ekim 2026 sürümünde `cents_v1`, daha önce incelenmiş H2 muhasebe döneminde **%99,10 precision / %96,07 recall** elde etti: **220 doğru tespit, 2 yanlış alarm, 9 kaçırılan kayıt**. Bu sonuç **etiketli sentetik veri** içindir. Gerçek BPI Challenge 2019 ayrı ekrandadır; bağımsız anomali etiketleri olmadığı için gerçek precision/recall hesaplanmaz. Ölçümler, yapılan düzeltmeler ve test kapsamı: [11 Ekim doğrulama kaydı](VALIDATION_2026-10-11.md).

## Çalışan özellikler

- Tam fiş CSV yükleme; alan, para hassasiyeti, şirket, tarih ve boyut doğrulaması.
- Öğrenilmiş model, referans tutarlılığı ve mesai örüntüsü kontrolleri.
- H1'de seçilmiş üç inceleme eşiği; kuyruk, filtre ve bütün sayfalarda aynı filtreyle CSV dökümü.
- Kaynak satırlar, bütün kullanıcı/referanslar, bağlantılı fişler ve model katkıları.
- Şirket ve denetim tarihiyle yalıtılmış kanıt; gelecekteki/belirsiz hedefler gösterilmez.
- Arka planda yükleme, ilerleme ve en fazla iki kabul edilmiş yükleme; yoğunlukta 429.
- Diskte kalıcı analizler; yeniden başlatmada korunur. RAM önbelleği üç analizle sınırlıdır.
- Analiz sürümüne bağlı denetçi kararı; silmeler dahil eklemeli karar geçmişi.
- Gerçek BPI satın alma adayları, kaynak doğrulama, süreç türü ve olay dizisi.
- Alarm ve alarm olmayan 240 gerçek kayıt için ayrı uzman örneklemi ve skor/gerekçe içermeyen kanıt paketleri.
- Operasyonel ekrandan ayrı etiketli değerlendirme ve System 2 için JSON kanıt paketi.

## Kurulum ve çalıştırma

Windows üzerinde Python **3.13**, Node.js **24** ve [uv](https://docs.astral.sh/uv/) ile denenmiştir. Özel depoya erişim gerekir.

```powershell
git clone https://github.com/Wrindzler/erp-anomaly-detection-system1.git
cd erp-anomaly-detection-system1
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-lock.txt
.\run_demo.ps1
# Eğitim tamamlanınca ayrı terminalde:
.\run_web.ps1
# http://127.0.0.1:8000/
```

`run_demo.ps1` eksik kaynak/model çıktıları, H1 ile aktif sürüm seçimi ve hocaya raporu üretip Streamlit'i açar. İlk muhasebe indirmesi yaklaşık 31 MB; beş modelin CPU eğitimi ve önceki karşılaştırmalar zaman alır. Tamamlanan çıktılar tekrar kullanılır. `run_web.ps1` model eğitmez; React arayüzünü derleyip FastAPI ile sunar. İlk model açılışı sıcak isteklerden daha yavaştır. API belgeleri `/api/docs`, canlılık `/api/health`, model bütünlüğü/hazır olma `/api/readiness`.

Linux/macOS için `.venv/bin/python` ile aşağıdaki Python komutlarını, web altında `npm ci`, `npm run build` kullanın. `data/`, `outputs/`, ağırlıklar, karar veritabanları ve yüklenen şirket verileri Git dışındadır. Klonlama sonuç dosyalarını getirmez. `requirements-tested.txt` denenmiş üst düzey Python sürümleri; `requirements-lock.txt` platform koşullarıyla bütün geçişli Python bağımlılıkları; `web/package-lock.json` arayüz kilididir. Laya/Torch isteğe bağlı ek bağımlılıklardır ve temel kilide dahil değildir.

## Hocaya gösterilecek demo

1. **Raporlar:** dönem, sentetik kaynak, bütün normal kayıtları içeren payda, TP/FP/FN ve çalışma noktaları.
2. **İnceleme:** bir alarmın ham satırları, bütün referansları, model katkıları ve kesim zamanı.
3. **İşlemler → CSV analizi:** şirket kimliği ve kesim tarihiyle etiketsiz dosya; gerekiyorsa aynı şirketin ayrı geçmiş CSV'si. İlerleme ve analiz kimliği.
4. **Karar:** anomali/normal/belirsiz görüşü ve not; değiştirilince önceki karar geçmişte kalır.
5. **Gerçek Veri:** BPI kaynağı, süreç türüne uygun kontrol ve adayın olay dizisi.
6. Kanıt JSON'u ve filtreli CSV'yi indirin; sunucu yeniden açılınca analizin kaldığını gösterin.
7. Gerçek Veri sayfasındaki uzman örnekleminden bir kör kanıt paketi açın; bağımsız değerlendirme protokolünü gösterin.

Hazır muhasebe örneği daha önce değerlendirilmiş H1'den gelir; yeni kör test değildir. Otomatik rapor: `python project_report.py` → `outputs/HOCA_PROTOTIP_RAPORU.md`.

## Kaynaklar ve doğru yorum

| Veri | Gerçeklik ve etiket | Kullanım |
|---|---|---|
| [DIB General Ledger 2026](https://doi.org/10.5281/zenodo.22014653), CC BY 4.0 | Tek kurgusal şirket; 256.232 satır, 102.429 fiş, 850 üretilmiş anomali | Muhasebe geliştirme ve etiketli precision/recall |
| [BPI Challenge 2019](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/), [4TU veri kaydı](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), CC BY 4.0 | Gerçek anonimleştirilmiş şirket logu; 251.734 satın alma kalemi, 1.595.923 olay, 76.349 satın alma belgesi; bağımsız hile etiketi yok | Süreç sapması ve istatistiksel adayların olaylarla incelenmesi |
| ERPsim | Simülasyon ve senaryo etiketleri | Yardımcı kontrollü deney |

Muhasebe CSV'si 31.127.872 byte; yayıncı MD5 `d7659d06a9bde1c4133ba7caeffe2a4c` indirmede ve API açılışında doğrulanır. Etiket/üretici bayrakları model girdisi değildir.

```powershell
.\.venv\Scripts\python.exe bpi2019.py
.\.venv\Scripts\python.exe real_data_review.py --detail-limit 50
```

Ham BPI XES yaklaşık 728 MB; normalize edilmiş veri/model çıktıları da alan gerektirir. Web `/gercek-veri` bütün **2.803** birleşik adayı listeler: 79 süreç kontrolü adayı, 2.725 istatistiksel aday; kümeler örtüşür. Bütün adayların ayrıntısı istek üzerine üretilir; detail-limit yalnız hazır dışa aktarılan örnek sayısıdır. Bunlar inceleme yüküdür, doğrulanmış hile sayısı değildir. Üçlü eşleştirme türlerinde izin verilen fatura/mal kabul sırası, iki yönlü ve konsinye akışları ayrı ele alınır. Aynı zaman damgası olay sırasını kanıtlamaz. Anonim tutarlar gerçek parasal risk değildir. Protokol: [REAL_DATA_VALIDATION.md](REAL_DATA_VALIDATION.md).

Uzman örneklemi, alarm durumu × dört süreç kategorisi boyunca sekiz tabakadan 30'ar kayıt içerir: **240 kayıt, 120 alarm + 120 alarm olmayan**. Araştırmacı CSV'sinde seçim olasılığı ve ağırlık vardır; karar alanları boştur. Uzmanlara ayrı paketten yalnız olay/akış kanıtı verilir; model skoru, aday gerekçesi ve örnekleme tabakası gösterilmez. Aynı uygulamada aday kuyruğuna da erişilebildiği için bu rol/erişim düzeyinde körlük değildir. Bağımsız inceleme ve uzlaşma tamamlanmadan gerçek precision/recall yayımlanmaz.

## Muhasebe modeli ve deney düzeni

Birim tek fiş ve bütün borç/alacak satırlarıdır. Bölümleme fişin **en geç entered_date** değeriyle yapılır; satırlar ayrı bölümlere düşmez.

| Bölüm | Dönem | Tam fiş | Anomali |
|---|---|---:|---:|
| TRAIN | 2023 | 50.728 | 405 |
| H1 doğrulama | 2024 ilk yarı | 23.762 | 216 |
| H2 değerlendirme | 2024 ikinci yarı | 27.939 | 229 |

Normlar TRAIN'den; model/eşik seçimi TRAIN/H1 ile yapılır. Önceden belirlenen beş yapılandırmanın log-odds ortalaması ve H1'de kabul edilen referans/mesai kontrolleri birlikte kullanılır: CatBoost depth 4/6/8, karekök sınıf ağırlıklı depth 6, LightGBM depth 5. `ledger_release.py` önce H1 precision ve recall ≥%90, sonra F1/average precision ile seçer; H2/yeni koşu sonuçlarını seçimde okumaz.

191 öğrenilmiş alan: 85 temel fiş, 21 bağlam, 33 benzer işlem, 22 yönlü ilişki, 30 karşı fiş. Mesai kontrolünün üç alanı öğrenilen modele girmez. Ham kimlikler ilişki araması içindir; açıklama kelimeleri, etiketler ve üretici bayrakları kodlanmaz. Seyrek gruplarda eğitim normlarına dönülür.

`cents_v1` para toplamlarını kuruş tamsayılarıyla yapar; eğitim/çıkarımda aynı sıralamayı uygular. Eski kayan nokta modeli ayrı klasörde korunur. H1 sonucu **203 TP / 1 FP / 13 FN**; önceki ortalama model **203 / 2 / 13**.

| H2 çalışma noktası — cents_v1 | Precision | Recall | TP | FP | FN |
|---|---:|---:|---:|---:|---:|
| Dengeli, varsayılan | %99,10 | %96,07 | 220 | 2 | 9 |
| Kapsamlı inceleme | %69,88 | %98,25 | 225 | 97 | 4 |
| Az yanlış alarm | %100,00 | %93,89 | 215 | 0 | 14 |

Önceki ortalamanın dengeli H2 sonucu 219/2/10 (%99,10/%95,63). Precision = TP/(TP+FP); recall = TP/(TP+FN). Sıfır gözlenen yanlış alarm gelecekte sıfır yanlış alarm garantisi değildir. Kapsamlı mod daha fazla inceleme maliyeti taşır.

**H2 daha önce geliştirmede görüldü; kör test değildir.** Aynı üreticinin 20261011/12/13 seed koşuları model/eşik değiştirilmeden değerlendirilebilir. Aynı hesap planı/şirket profilinin farklı gerçekleşmeleridir; yeni şirket testi değildir. Önceki sürümlerde sonuçları görüldüğünden yeni sürüm açısından bütünüyle kör sayılmaz. Tasarımda üretici tanımları ve geliştirme tohumu 20261020 kullanılmıştır. Tür kırılımı, inceleme bütçeleri, fiş bootstrap ve referans bileşeni cluster bootstrap ayrı raporlanır; şirket aktarımı veya model seçimi belirsizliğini kapsamaz.

Sabit `cents_v1` modeliyle üç tamamlanmış koşunun dengeli sonuçları:

| Seed | Precision | Recall | TP | FP | FN |
|---:|---:|---:|---:|---:|---:|
| 20261011 | %99,14 | %94,59 | 804 | 7 | 46 |
| 20261012 | %99,27 | %96,00 | 816 | 6 | 34 |
| 20261013 | %99,26 | %95,29 | 810 | 6 | 40 |

Her koşuda 850 üretilmiş anomali vardır; iki yıllık tam kayıtlar puanlanır. Sonuçlar H2 ile birleştirilmez. Tahminler etiketler açılmadan kaydedildi; model/eşik yeniden ayarlanmadı.

**Profil müdahalesi yüksek başarının sınırını gösterdi.** Seed 20261011'de hesap/kullanıcı kimlikleri bire bir yeniden adlandırılınca dengeli sonuç **%56,11 precision / %37,29 recall (317 TP / 248 FP / 533 FN)** oldu. Yeni kimliklerin giriş saatine ayrıca +8 saat uygulanınca alarm sayısı 565'ten 8.374'e çıktı; bu zaman müdahalesinde etiket anlamı korunmadığı için precision/recall hesaplanmadı. Model/eşik değişmedi. Mevcut normlar eğitim şirketine bağlıdır; yeni şirket için ayrı geçmiş, profil uyarlaması ve uzman doğrulaması gerekir. Bu deney bağımsız şirket testi değildir. Ayrıntı: [doğrulama kaydı](VALIDATION_2026-10-11.md).

M1 yüksek tutar, M2 nakit çıkışı, M3/M4 gecikmiş giriş, M5/M6 mesai dışı/hafta sonu, M7 gölge banka, M8 yanlış mahsuplaşma etiketleridir. Yüksek tutar/hafta sonu tek başına hile değildir. M8 desteği küçük olduğundan birkaç örnekten genel başarı çıkarılmaz.

**Recall üst sınırı iddiası kaldırıldı.** Bağlı fişte aynı kullanıcı bulunması bütün alanların/özelliklerin değişmediğini kanıtlamaz. Bu yalnız yapısal tanıdır; hiçbir pozitif değerlendirmeden çıkarılmaz. Üretici bazı kayıtları değişiklik olmadan etiketleyebilse de bu ilişki sezgisinden sayısal recall tavanı çıkarılmaz.

## Sürüm ve tekrar üretim

```powershell
python ledger_cents_v1.py --phase develop
python ledger_cents_v1.py --phase evaluate
python ledger_release.py
python prepare_ledger_replica.py --seed 20261011
python ledger_replication.py --artifact ledger2026_cents_v1_ensemble_controls --replica-dir outputs/ledger_replica_20261011 --tag 20261011
python ledger_profile_stress.py --replica-dir outputs/ledger_replica_20261011 --tag 20261011
python project_report.py
```

Yeni model `outputs/ledger2026_cents_v1_ensemble_controls/`; eski `outputs/ledger2026_ensemble_controls/`. Geliştirme, politika, doğrulama skorları, freeze, değerlendirme ve tahmin dosyaları deney izidir. `ledger_release.json` model/geliştirme/politika/tahmin/rapor SHA'larını bağlar. Değerlendirilmiş cents sürümü yeniden eğitilmez; yeni deney yeni sürüm gerektirir. `run_demo.ps1 -Rebuild` eski karşılaştırmaları yenileyebilir, değerlendirilmiş cents sürümünü sessizce değiştirmez. `-WithReplication` üç seed; `-WithResearch` yardımcı gerçek veri/ERPsim; `-WithLaya` isteğe bağlı Laya karşılaştırması.

İlk cents H2 değerlendirmesinde çalışma noktası yazıcısı aynı eşikleri modele gereksiz yere yeniden serileştirdi. SHA değişti; **bu koşuda dosya baytlarının değişmezliği sağlanmadı**. İlk freeze korunur; olay ve doğrulanan kapsam `evaluation_integrity.json` içinde kayıtlıdır. Aynı eşikte dosyayı yeniden yazma davranışı düzeltildi. Dosya bütünlüğü ve eşiklerin sabitliği ayrı iddialardır.

## CSV ve denetim kapsamı

Zorunlu alanlar: `posting_id, entered_date, document_date, posting_date, gl_account, amount, cd_flag, user, tax_rate, ref_id`. İsteğe bağlı `text, gl_account_name, company_id`. D/C yön; sonlu ve en fazla iki ondalıklı tutar. Tarihler şirketin yerel saatinde, saat dilimi eklenmeden. Her dosya tek şirket; company_id sütunu varsa formdaki kimlikle eşleşmeli. Bütün fiş satırları sağlanır; düzeltme sürümleri ayrı analiz girdileriyle incelenir.

Dosya başına **40 MiB / 300.000 satır**, kalıcı yüklemeler için **200 analiz / 2 GiB** kota. Kota dolunca yeni kayıt reddedilir; eski sonuçlar sessizce silinmez. Gerekli dosyaları yedekleyip eski analizleri yönetici olarak arşivleyin. Etiket/üretici alanları çıkarılır. Varsayılan `isolated` yalnız yüklenen kayıtların ilişkileri; `supplied` aynı şirketin ayrıca sağlanan geçmişi; `published` yalnız açıkça `company_id=ledger2026` seçilince. CSV'de company_id yoksa şirket aidiyeti yükleyenin beyanıdır; sütunun eşleşmesi de bağımsız kimlik doğrulaması değildir. Öğrenilmiş normlar sentetik eğitim şirketinden gelir; yalıtım yeni şirket başarısı sağlamaz.

Kesim tarihinde tamamlanmamış fişler ve gelecekteki/belirsiz hedefler ilişki ve bağlantılı kanıttan dışlanır. Çözülemeyen referans tek başına hile değildir. Bu **geriye dönük denetimdir**; işlem anı başarısı ölçülmedi.

Analiz kimliği şirket + girdi/geçmiş SHA + kesim tarihi + model/geliştirme/politika SHA + ön işleme sürümünden üretilir. Analizler `outputs/ledger_analyses`, işler `outputs/ledger_jobs`, kararlar `outputs/ledger_reviews.sqlite` içinde. Kanıt kayıtlı analizin modeli/eşikleriyle açılır. Görüş, yayıncı etiketi veya mevzuat hükmü değildir.

## Mimari ve geliştirme

```text
React web/ ── /api ── FastAPI ledger_api/
                         ├── ledger_benchmark/ : sabit model, özellikler, açıklama
                         ├── procurement/      : gerçek BPI adayları ve olay kanıtı
                         ├── ledger_analyses/  : kalıcı analiz + checksum
                         └── SQLite            : karar + eklemeli geçmiş
```

React 19 + TypeScript + Vite + Tailwind + shadcn/ui + Recharts. Sayfalar/grafikler ayrı yüklenir. Kaynak değişirken eski yanıt yeni kayda taşınmaz; hatalı/yenilenen veride karar yazımı kapatılır. Kuyruk CSV'si bütün sayfalarda aynı filtreyi kullanır. Sağlık isteği model puanlamasını beklemez.

```powershell
python -m pytest -q -rs
cd web
npm ci
npm run lint
npm run build
# run_web.ps1 ile uygulama açıkken:
npm run smoke:safe -- http://127.0.0.1:8000
```

Mock salt okunur ve izole gerçek API smoke dosyaları `web/e2e/` altında. Test sunucusunda `LEDGER_REVIEWS_PATH` geçici SQLite dosyası olmalı; canlı kararlar üzerinde test yazmayın. Temiz klonda model/veri gerektiren testler atlanabilir; CI bu nedenle tam yerel veri doğrulamasına eşit değildir. GitHub Actions Python testleri + web build/lint çalıştırır. Ayrıntılar: [GELISTIRICI_NOTLARI.md](GELISTIRICI_NOTLARI.md), [web/README.md](web/README.md).

## Sınırlar ve aşama 2 kabulü

Yerel araştırma prototipinde kimlik doğrulama/rol, şirketler arası yeniden eğitim, üretim dağıtımı veya mevzuat kararı yoktur. Denetçi adı kimlik doğrulaması değildir; model skoru kalibre edilmiş hile olasılığı değildir. Gerçek muhasebe kayıtlarında bağımsız etiket olmadan sentetik başarı genellenmez.

Aşama 2 öncesinde alarm ve alarm olmayan örnekleri uzmanlar bağımsız incelemeli; kanıt yeterliliği, yanlış alarm maliyeti ve kaçırılan türler ölçülmelidir. Gerçek recall için kuyruk dışından örnekleme gerekir. Mevzuat metnini indekse eklemek yeterli olmaz: uygulanabilirlik, alanlar, istisnalar ve uzman test vakaları ayrıca hazırlanır. System 2'nin girdisi mevcut kanıt paketidir.
