# Geliştirici notları

Bu belge, 10 Ekim 2026'da `develop` dalında yapılan işleri bir sonraki geliştiriciye aktarır: neyin değiştiği, nedeni, nasıl çalıştırılacağı ve neyin açık kaldığı. Ölçülen sonuçların ayrıntısı ve deney protokolü [README.md](README.md) içindedir; burada tekrarlanmaz.

**Durum:** Değişikliklerin hiçbiri commit edilmedi; hepsi çalışma klasöründedir (`git status` ile görülür). `outputs/`, `.venv/`, `web/node_modules/` ve `web/dist/` Git dışındadır ve her makinede yeniden üretilir.

## 1. Kurulum ve çalıştırma

Windows, Python 3.13 ve [`uv`](https://docs.astral.sh/uv/); arayüzü derlemek için Node.js (24 ile denendi).

```powershell
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\run_demo.ps1 -WithReplication   # veriyi indirir, bütün aşamaları eğitir, yeni koşuları ölçer, Streamlit'i açar
.\run_web.ps1                     # React arayüzünü derler, API ile birlikte http://127.0.0.1:8000/ adresinde sunar
```

- `run_demo.ps1` modelleri üretir; `run_web.ps1` hiçbir şey eğitmez, yalnız üretilmiş dosyaları okur. Önce birincisi çalışmalıdır. Model dosyaları yoksa arayüz bunu ekranda söyler (API 503 döner).
- Eğitim CPU'da yaklaşık 10 dakika, her yeni koşu üretimi yaklaşık 3 dakika sürer.
- Testler: `.\.venv\Scripts\python.exe -m pytest -q` (118 geçti, 12 atlandı; atlananlar yardımcı BPI/ERPsim/satış verisine bağlı). Arayüz için `web/` içinde `npm run build`, `npm run lint`, `npm run smoke`.
- Arayüzü geliştirirken iki terminal kullanın; komutlar [web/README.md](web/README.md) içinde.

## 2. Model hattında yapılanlar

Önceki yayın `ledger2026_controls` idi (ilişki CatBoost + referans kontrolü). Üzerine üç şey eklendi; her biri önceki artefaktları koruyan ayrı bir klasöre yazar.

| Aşama | Komut | Klasör | Ne yapar |
|---|---|---|---|
| Karşı fiş özellikleri | `ledger_robust.py --counterparts` | `ledger2026_counterparts` | Bağlantının öbür ucundaki fişin kullanıcısı, giriş zamanı, gecikmesi (30 alan) ile beş yapılandırmayı yeniden eğitir |
| Mesai kontrolü | `ledger_controls.py --counterparts` | `ledger2026_counterparts_controls` | Referans kontrolüne ek olarak açık `user_hours` kontrolünü H1'de sınar ve kabul eder |
| Yapılandırma ortalaması | `ledger_robust.py --ensemble`, `ledger_controls.py --ensemble` | `ledger2026_ensemble`, `ledger2026_ensemble_controls` | Eğitilmiş beş yapılandırmanın log-odds ortalaması; yeni eğitim yok. **Yayınlanan sürüm budur** |

Yeni ve değişen dosyalar:

- [ledger_benchmark/counterparts.py](ledger_benchmark/counterparts.py): karşı fiş özellikleri. Görünürlük kuralları `relations.py` ile aynıdır (denetim kesim zamanı, belirsiz ve gelecekteki hedefler dışlanır).
- [ledger_benchmark/habits.py](ledger_benchmark/habits.py): kullanıcının mesai alışkanlığı; yalnız bağlı fişleriyle aynı kullanıcıyı taşıyan eğitim fişlerinden öğrenilir, etiket kullanmaz.
- [ledger_benchmark/controls.py](ledger_benchmark/controls.py): `UserHoursControl` ve `develop(parent=..., hours=...)`. Kabul kuralı kodda ve `development.json` içinde yazılıdır.
- [ledger_benchmark/ensemble.py](ledger_benchmark/ensemble.py), [advanced.py](ledger_benchmark/advanced.py): `LogitMeanModel` ve `raw_contributions`. Ortalama log-odds uzayında alındığı için üyelerin SHAP katkıları da ortalanır ve skoru tam olarak yeniden kurar.
- [ledger_release.py](ledger_release.py): `--prefer <klasör>`. Yalnız H1 TP/FP/FN birebir eşitse uygulanır ve `ledger_release.json` içine `tie_break` olarak yazılır.
- [ledger_benchmark/replication.py](ledger_benchmark/replication.py): `--tag` ile bir artefakt klasöründe birden fazla koşu tutulabilir (`replication_<tag>.json`).
- [ledger_benchmark/core.py](ledger_benchmark/core.py): `canonical_lines`; puanlama girişinde satır sırasını sabitler (aşağıda 5. bölüm).
- [ledger_benchmark/explain.py](ledger_benchmark/explain.py): alan adları ve skor açıklaması Streamlit modülünden buraya taşındı; 194 model girdisinin hepsinin okunur Türkçe adı var (`feature_label`).

Dengeli modda sonuç (doğru tespit / yanlış alarm / kaçırılan):

| Veri | Önceki yayın | Karşı fiş sürümü | Yayınlanan sürüm |
|---|---|---|---|
| H2 (229 anomali, daha önce görülmüş dönem) | 220 / 5 / 9 | 219 / 3 / 10 | 219 / 2 / 10 |
| Seed 20261011 (850 anomali) | 796 / 19 / 54 | 806 / 14 / 44 | 805 / 8 / 45 |
| Seed 20261012 | 813 / 21 / 37 | 814 / 15 / 36 | 817 / 8 / 33 |
| Seed 20261013 | 801 / 30 / 49 | 808 / 14 / 42 | 811 / 6 / 39 |

Bilinmesi gerekenler:

- **Recall tavana yakındır.** Yayıncı M2–M6 türlerini normal bir fişin kullanıcısını değiştirerek üretir; fiş zaten o kullanıcıya aitse hiçbir alanı değişmez. Anomalilerin yaklaşık %3,5'i böyledir ve ayırt edilemez. H2'deki 10 kaçırmanın 9'u bunlardır. Bu yüzden kazanç yanlış alarmdadır, recall'da değil.
- **Koşuların rolü.** 20261020 yalnız geliştirme içindir (hata analizi ve yayınlama tercihi). 20261013 yayınlanan sürüm dondurulduktan sonra üretildi, tam kördür. 20261011 ve 20261012 seçimde kullanılmadı ama önceki iki sürüm için sonuçları görülmüştü; ortalama fikri ondan sonra geldi.
- **Yayınlama tercihi.** H1, yayınlanan sürümle karşı fiş sürümünü ayıramaz (ikisi de 203 / 2 / 13). `run_demo.ps1` bu yüzden `ledger_release.py --prefer ledger2026_ensemble_controls` çağırır; gerekçe geliştirme tohumudur (810 / 15 / 40 yerine 816 / 10 / 34).
- **Tasarımda üretici bilgisi kullanıldı.** Karşı fiş özellikleri ve mesai kontrolü, yayıncının not defterindeki tanımlar okunarak tasarlandı. Özellikler üretici kuralının kopyası değildir, ama aynı üreticiye uyum arttı; gerçek şirket aktarımı ayrıca sınanmalıdır.

## 3. Web arayüzü

Streamlit ekranının yanına, denetçiye yönelik ayrı bir arayüz eklendi. Streamlit (`app.py`) çalışmaya devam eder; yardımcı BPI/ERPsim/satış ekranları yalnız oradadır.

```text
tarayıcı ──► web/ (React)  ──/api──►  ledger_api/ (FastAPI)  ──►  ledger_benchmark/ + outputs/
```

**Arka uç** ([ledger_api/](ledger_api/)):

- [store.py](ledger_api/store.py): `Workspace` yayınlanmış artefaktları bir kez okur (aktif klasör `ledger_release.json` ile belirlenir). İki tür veri kümesi vardır: `evaluation` (H2 tahminleri) ve yüklenen dosyalar (`u-<içerik özeti>`, bellekte en fazla üç tane, sunucu yeniden başlayınca silinir).
- [main.py](ledger_api/main.py): uç noktalar. `web/dist` varsa aynı süreç arayüzü de sunar; etkileşimli API belgesi `/api/docs` adresindedir.
- [reviews.py](ledger_api/reviews.py): denetçi kararları `outputs/ledger_reviews.sqlite` dosyasında tutulur.

| Uç nokta | İş |
|---|---|
| `GET /api/meta` | Yayınlanan model, risk eşikleri, veri kümeleri |
| `GET /api/datasets/{k}/summary` | Pano sayıları ve dağılımlar |
| `GET /api/datasets/{k}/entries` | Kuyruk: `tier`, `review`, `q`, `sort`, `page`, `page_size` |
| `GET /api/datasets/{k}/entries/{id}` | Fiş detayı: satırlar, bağlantılı fişler, göstergeler, açıklama |
| `GET /api/datasets/{k}/entries/{id}/evidence` | System 2'ye devredilecek kanıt paketi (JSON) |
| `PUT`, `DELETE /api/datasets/{k}/entries/{id}/review` | Denetçi kararı |
| `GET /api/datasets/{k}/export.csv` | Kuyruğun CSV dökümü |
| `POST /api/uploads` | Etiketsiz CSV'yi puanlar ve yeni veri kümesi olarak ekler |
| `GET /api/evaluation?tier=` | Etiketli değerlendirme raporu (yalnız Raporlar sayfası) |
| `GET /api/files/{ad}` | Şablon, örnek dosya, deney ve sunum raporları |

**Ön yüz** ([web/](web/)): React + TypeScript + Vite + Tailwind 4 + shadcn/ui + Recharts. Sayfalar `web/src/pages/` altındadır: Genel bakış, İşlemler, İnceleme (ve fiş detayı), Mevzuat, Raporlar. Dosya haritası [web/README.md](web/README.md) içinde.

Tasarım kararları ve nedenleri:

- **Risk seviyeleri yeni eşik icat etmez.** Yüksek = az-yanlış-alarm eşiği, Orta = dengeli eşik, İzleme = kapsamlı eşik; hepsi H1'de dondurulmuş değerlerdir. Skor kalibre edilmiş olasılık olmadığı için "0,9 üstü yüksek" gibi keyfi bir kesim konmadı.
- **Etiket ayrımı.** Yayıncı etiketi ve türü yalnız `GET /api/evaluation` yanıtında bulunur. Diğer uçlarda `label` anahtarı hiç yoktur; görünen adlar için `name` kullanılır. `tests/test_api.py` bunu denetler; yeni uç eklerken bu kuralı koruyun.
- **Mevzuat sayfası gerekçe üretmez.** System 2 yoktur; sayfa neyin eksik olduğunu ve kanıt paketini gösterir. Paket `legal_violation_confirmed: false` taşır.
- **Giriş ve yetki yok.** Denetçi adı tarayıcıda tutulur ve kararla birlikte kaydedilir; kimlik doğrulaması değildir.
- **Grafikler.** Tek seri tek renk, sıfır tabanlı çubuklar, her grafiğin tablo karşılığı var. Üç serili palet renk körlüğü denetiminden geçirildi; renkler `web/src/index.css` içindeki belirteçlerdedir. Risk rengi yalnız ikondadır, metin her zaman mürekkep rengindedir.

## 4. Sık yapılacak işler

- **Yeni model yayınlandığında:** arayüz aktif klasörü kendisi bulur; sunucuyu yeniden başlatmak yeter.
- **Yeni sayfa:** `web/src/pages/` altına bileşen, `web/src/App.tsx` içine rota, `web/src/components/layout/app-shell.tsx` içindeki `NAVIGATION` listesine satır.
- **Yeni uç nokta:** veriyi `store.py` içinde hazırlayın, `main.py` içinde yayınlayın, tipini `web/src/lib/api.ts` içine ekleyin, `tests/test_api.py` içine test yazın.
- **Yeni shadcn bileşeni:** `web/` içinde `npx shadcn@latest add <ad>`. `src/components/ui/` altını elle düzenlemeyin.
- **Yeni model girdisi:** `explain.py` içindeki adlandırmaya ekleyin; aksi halde açıklamada ham sütun adı görünür.

## 5. Bilinen sorunlar ve açık işler

Model tarafı:

- **Kayan nokta gürültüsü (ilk sürümden beri var).** Fişin borç/alacak dengesi kayan noktalı toplamdır; satır sırasına göre 0 ya da 10⁻¹⁵ çıkar ve CatBoost modelleri bu gürültüye bölünme koymuştur. Puanlama artık satırları sabit sıraya dizer, eğitim ise yayınlanmış rakamlar birebir üretilebilsin diye özgün sırayı kullanır. Kalıcı çözüm dengeyi kuruş tamsayılarıyla hesaplayıp bütün hattı yeniden eğitmektir; bu, yayınlanmış bütün rakamları birkaç kayıt oynatır. Karar verilmedi.
- **Tek yapılandırma seçimi gürültülüdür.** 33 eğitim fişini 2·10⁻¹³ oynatmak karşı fiş aşamasının H1 seçimini değiştirdi. Ortalama bu yüzden eklendi; önceki aşamaların seçimleri aynı duyarlılığı taşır.
- **Mesai kontrolü eğitimdeki kullanıcı kadrosuna bağlıdır.** Yeni kullanıcı ya da değişen vardiya düzeninde alışkanlıklar yeniden öğrenilmelidir.
- **Gerçek şirket verisi yok.** Bütün sonuçlar tek kurgusal şirketin sentetik verisine aittir.

Arayüz tarafı:

- **Yükleme eşzamanlıdır.** Büyük dosyada istek dakikalarca sürer (yaklaşık 100 bin fiş için bir dakika) ve o sırada bir iş parçacığını tutar; ilerleme göstergesi yoktur. Yüklenen veri yalnız bellektedir.
- **Tek kullanıcı varsayımı.** Kimlik doğrulama, rol ve işlem günlüğü yoktur; kararlar yerel bir SQLite dosyasındadır.
- **Deney sınırları İngilizce.** Raporlar sayfasındaki "deney kaydındaki sınırlar" artefakttan olduğu gibi gelir.
- **Paket boyutu.** Arayüz tek parça halinde yaklaşık 830 kB (gzip 250 kB); sayfa bazında bölme yapılmadı.
- **`npm audit` yedi yüksek bulgu verir.** Hepsi shadcn komut satırı aracının derleme zamanı bağımlılığından (`braces`) gelir, tarayıcıya giden pakette yoktur. Kırıcı olmayan bir düzeltme yok; zorlanmadı.
- **Doğrulanmayanlar.** Arayüz masaüstü genişliğinde Edge ile ekran görüntüsü ve tıklama denetimiyle sınandı. Telefon genişliği, diğer tarayıcılar ve çok büyük dosya yükleme denenmedi. Streamlit ekranı kod taşımasından sonra yalnız kendi testleriyle sınandı, gözle bakılmadı.
- **Streamlit'teki yardımcı ekranlar taşınmadı.** BPI 2019, ERPsim ve satış demosu yalnız `app.py` altındadır.

Sonraki aşama için: System 2 (mevzuat gerekçelendirme) başlandığında girdi, `GET .../evidence` uç noktasının verdiği pakettir.
