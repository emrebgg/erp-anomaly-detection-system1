# Web arayüzü

## Son kullanıcı uygulamasını açma

Depo kökündeki **Baslat.cmd** dosyasını açın. Satın alma inceleme masası tarayıcıda **http://127.0.0.1:8780/** adresinde açılır. Giriş hesabı veya şifre gerekmez; bu sürüm aynı bilgisayarda kullanılır. Kapatmak için **Durdur.cmd** dosyasını kullanın. Tarayıcıyı kapatmak uygulamayı durdurmaz.

İlk kullanımda **Örnekle dene** ile akışı görün veya **Dosyamı incele** ile Excel/JSON dosyanızı yükleyin. Sonuç ekranındaki **İncelemeyi kaydet** düğmesiyle dosyayı saklayın. Notlar ve raporlar **Kayıtlı dosyalar**, yedekleme ise **Yardım ve yedek** bölümündedir. Yazılı LLM açıklamaları ayrıca yerel Ollama modeli gerektirir; dosya kontrolü ve kayıt işlemleri modelsiz çalışır.

Kaynak koddan geliştirme yapıyorsanız arayüzü `web/` içinde `npm run build` ile derleyin, ardından uygulamayı yeniden başlatın. `Baslat.cmd`, Windows paketinde `runtime/python.exe`, bu depoda `.venv/Scripts/python.exe` kullanır.

## Araştırma arayüzü

Muhasebe fişleri, gerçek satın alma logu ve ayrı gerçek satış siparişi analizi için React arayüzü. Veriyi depo kökündeki `ledger_api/` FastAPI katmanından alır. Mimari, tasarım kararları ve açık işler: [../GELISTIRICI_NOTLARI.md](../GELISTIRICI_NOTLARI.md).

### Çalıştırma

Tek süreç (derlenmiş arayüz + API), depo kökünden:

```powershell
.\run_web.ps1            # http://127.0.0.1:8000/
.\run_web.ps1 -Rebuild   # arayüzü yeniden derler
```

Geliştirme için iki terminal kullanın:

```powershell
# 1) Depo kökünde API
.\.venv\Scripts\python.exe -m uvicorn ledger_api.main:app --reload --port 8000
# 2) web/ içinde arayüz; /api istekleri varsayılan olarak 8000'e yönlendirilir
npm install
npm run dev              # http://127.0.0.1:5173/
```

Canlı smoke gibi ayrı bir API'ye bağlanmak için Vite proxy hedefini ayarlayın:

```powershell
$env:VITE_API_PROXY_TARGET = 'http://127.0.0.1:8002'
npm run dev -- --host 127.0.0.1 --port 5174
```

## Veri davranışı

`useApi` önceki yanıtı yalnızca aynı URL kaynağı yenilenirken gösterir. URL değişince önceki kaynağın verisi ve hatası gizlenir; aynı kaynağın yenilemesi hata verirse mevcut veriyle birlikte hata da gösterilir.

İşlemler sayfasındaki CSV analizleri arka plan işi olarak gönderilir. İş kimliği tarayıcıda saklanır; sayfaya dönünce durum yeniden alınır. Analiz, yüklenen CSV ve isteğe bağlı sağlanan geçmiş CSV'si analiz kimliğiyle sunucunun yerel depolamasında kalıcı tutulur. Şirket kapsamı ve denetim kesim zamanı kaynak izinde görünür. Sağlanan geçmiş yalnız referans çözümlemesi içindir; öğrenilmiş normları değiştirmez. CSV'de `company_id` alanı yoksa şirket eşleşmesi kullanıcı tarafından beyan edilir.

Arayüz sayfaları: genel bakış, işlemler/CSV analizi, gerçek satın alma verisi adayları, inceleme kuyruğu ve fiş detayı, mevzuat, raporlar. Gerçek veri sayfası süreç adaylarını gösterir; hile etiketleri bulunmadığından gerçek hile precision/recall ölçümü sunmaz.

## Komutlar

| Komut | İş |
|---|---|
| `npm run dev` | Geliştirme sunucusu |
| `npm run build` | Tip denetimi (`tsc -b`) ve `dist/` derlemesi |
| `npm run lint` | oxlint |
| `npm run smoke` | Varsayılan, salt okunur tarayıcı smoke'u; API yanıtlarını mock'lar |
| `npm run smoke:safe` | `smoke` ile aynı salt okunur smoke |
| `npm run smoke:live` | Gerçek API ile gerçek veri kanıtı ve CSV/sağlanan-geçmiş yükleme smoke'u |
| `npm run smoke:legacy` | İnceleme kararı yazıp silen ve kalıcı analiz yükleyen eski uçtan uca smoke |
| `npm run smoke:teacher-demo` | Gerçek ERPsim v4 sonuçları, birleşim kanıtı, toplantı akışı ve mobil görünüm; yalnız GET |
| `npm run smoke:erpsim-learners` | Gerçek ERPsim v5 belge öğrenicileri, kaynak kanıtı, toplantı akışı ve mobil görünüm; yalnız GET |

Salt okunur smoke gerçek Microsoft Edge kullanır ancak API çağrılarını tarayıcı içinde mock'lar; sunucuya inceleme kararı veya yükleme göndermez:

```powershell
# run_web.ps1 ile uygulama zaten açıkken:
npm run smoke -- http://127.0.0.1:8000
```

UI sunucusu açık olmalıdır. URL verilmezse smoke `http://127.0.0.1:5174` bekler; yalnız arayüz testi için başka terminalde `npm run dev -- --host 127.0.0.1 --port 5174` başlatabilirsiniz.

`smoke:live` için API ve Vite'ı ayrı terminallerde başlatın. İnceleme veritabanını, analizleri ve iş kayıtlarını geçici klasörde tutmak için API'ye `LEDGER_REVIEWS_PATH` verin:

```powershell
# Depo kökü
$env:LEDGER_REVIEWS_PATH = Join-Path $env:TEMP 'ledger-smoke\reviews.sqlite'
.\.venv\Scripts\python.exe -m uvicorn ledger_api.main:app --port 8002

# web/
$env:VITE_API_PROXY_TARGET = 'http://127.0.0.1:8002'
npm run dev -- --host 127.0.0.1 --port 5174

# Başka bir web/ terminali
npm run smoke:live -- http://127.0.0.1:5174
```

Canlı smoke geçici analiz deposuna bir örnek CSV yükler; inceleme kararı yazmaz. API'nin `LEDGER_REVIEWS_PATH` değerini smoke için ayrı tutun. Kullanılan CSV, API'nin `/api/files/example.csv` uç noktasından alınır; belirli bir model klasörüne bağlı değildir.

`smoke:legacy` mevcut inceleme kuyruğunda karar oluşturup siler. Silme işlemi kararın denetim geçmişini bırakır; ayrıca kalıcı bir yükleme analizi oluşturur. Çalıştırmadan önce her iki yan etkiyi kabul ettiğinizden emin olun ve açıkça etkinleştirin:

```powershell
$env:LEDGER_SMOKE_ALLOW_MUTATIONS = '1'
npm run smoke:legacy
Remove-Item Env:LEDGER_SMOKE_ALLOW_MUTATIONS
```

## Yapı

| Yol | İçerik |
|---|---|
| `src/lib/api.ts` | API tipleri ve istek yardımcıları |
| `src/hooks/use-api.ts` | Kaynak URL'sine göre veriyi ve hata durumunu ayıran JSON okuma kancası |
| `src/context/` | Seçili veri kümesi, denetçi adı, tema |
| `src/components/ui/` | shadcn/ui bileşenleri |
| `src/components/` | Rozetler, tablolar, grafikler, sayfa iskeleti |
| `src/pages/` | Genel bakış, işlemler, gerçek veri, inceleme, mevzuat ve rapor sayfaları |
| `e2e/smoke-safe.cjs` | Mock API kullanan salt okunur varsayılan smoke |
| `e2e/smoke-live-api.cjs` | Geçici API deposuyla gerçek tarayıcı/API smoke'u |
| `e2e/smoke.cjs` | Açık izin gerektiren legacy mutasyon smoke'u |
| `src/index.css` | Tema ve grafik renk belirteçleri |

`/gercek-satis` SAP SALT'ın sabit modeli/kuvvetli kaynak bağlarıyla çalışır; muhasebe modelinin hazırlanması şart değildir. Önce kökte `python salt_real.py` çalıştırın. `/gercek-veri` sayfasındaki ek süreç paneli için `python -m procurement.sequence --root . --output outputs/bpi2019_sequence_v2` gerekir. Eksik modeller kendi panelinde hata/yeniden deneme gösterir.

## Toplantı ekranı

`/hoca-demo?version=v4` üç adımda muhasebe belgesi pilotunu sunar: deney kapsamı, OOF/stres ölçümleri ve TP/FP/FN/TN kaynak kanıtı. Sürüm düğmeleri v2/v3/v4 arasında geçer; `/etiketli-erpsim?version=v4` bütün adayların ayrıntılı raporudur. v4 bileşenlerinin kendi alarm kararları birleşik kararın yanında ayrı gösterilir. Yayıncı etiketi model kararı değildir; skor kalibre edilmiş hile olasılığı veya nedensel açıklama değildir. Veri SAP ERPsim oyun simülasyonudur, `fraud_3` daha önce görülmüştür.

Önce kökteki README'de verilen hazırlama → v2 → v3 → v4 sırasını tamamlayıp `run_web.ps1 -Rebuild` çalıştırın. Salt okunur gerçek Edge kontrolü:

```powershell
npm run smoke:teacher-demo -- http://127.0.0.1:8000 --screenshots
```

Kontrol bütün v4 adaylarının örnek/kanıt yanıtlarını, gerçek skor birleşimini, sürüm geçişini ve 390 px görünümü sınar. Tarayıcıda dar kapsamlı sahte 503 yanıtları, eski önbellek verisinin doğrulama hatasında gizlendiğini sınar; sunucu dosyalarını değiştirmez. Ekran görüntüleri kökteki `outputs/` dizinine yazılır. [Toplantı rehberi](../HOCA_TOPLANTI_REHBERI.md) ve [v4 yöntem raporu](../ERP_SIM_FUSION_V4.md).

`/hoca-demo?version=v5` beş belge öğrenicisi karşılaştırmasını açar. “Model katkıları (TreeSHAP)” bölümünde ham log-odds düzeyindeki pozitif/negatif katkılar, başlangıç değeri ve gösterilmeyen katkıların toplamı incelenir. Katkılar model skorunu yeniden oluşturur; nedensel/hukuki gerekçe değildir. `npm run smoke:erpsim-learners -- http://127.0.0.1:8000 --screenshots`, gerçek v5 paketindeki bütün adayları salt okunur sınar. v5 kurulumu ve sonuçlar [yöntem raporunda](../ERP_SIM_LEARNERS_V5.md).

Yeni salt okunur kontrol: `npm run smoke:real -- http://127.0.0.1:8000`. Gerçek satış başlık/kalemleri, 180 siparişlik kör örneklem ve yeni BPI adayının olay kanıtını kontrol eder; karar veya yükleme yazmaz. Bütünlük için servis kaynak/meta hash'lerini doğrular. Uzman arayüzü erişim rolleri sağlamaz; aday kuyruğu ile kör örnekleme aynı kullanıcı erişebilir.

Etiketli ERPsim karşılaştırması: `/etiketli-erpsim?version=v2` hesap/satır adaylarını, `?version=v3` geniş kaynak alanlarını açar. Parametre yoksa v1 açılır. Eksik/bozuk paket kendi sürümünde hata verir. Kökte `prepare_erpsim_account.py`, ardından `erpsim_context.pipeline_v2` ve `erpsim_context.pipeline_v3 --output outputs/erpsim_source_v3_complete` ile CPU paketleri hazırlanır; önceki v1 modelleri bu hazırlamayla kurulmaz. `npm run smoke:erpsim-account -- http://127.0.0.1:8000` üç yerel pakette tüm v2/v3 adaylarını, TP/FP/FN/TN örneklerini, satır skoru birleştirmelerini, sürüm seçiminde temizlenen kanıtı ve mobil görünümü yalnız GET istekleriyle kontrol eder.
# ERPsim V6 grup doğrulaması

`/grup-dogrulama`, iç katlarda seçilmiş model/eşiklerle üretilen dış kat kararlarını gösterir. Ana sonuç, adayların ayrı eşik kararları ve tüm geliştirmeden yapılan son model seçimi ayrıdır. Örnekler aynı belgenin dış kat modelinden TreeSHAP ve kaynak satır kanıtını açar; ana sonuç bir final modelin eğitim ölçümü değildir. Paket hazır değilse veya bütünlük kontrolü başarısızsa 503 gösterilir ve eski sonuç gizlenir.

Tam yerel paket ve çalışan API ile: `npm run smoke:erpsim-grouped -- http://127.0.0.1:8000 --screenshots`. Script 20 sonuç listesini, beş karar modunun kanıtını, mobil genişliği ve kontrollü GET 503 durumunu inceler. Ham veri/model dosyalarını değiştirmez.

## Gerçek kart işlemleri · ayrı karşılaştırma

`/kart-odemeleri`, ULB/Worldline verisinin sabit zaman testini açar. ERP ve mevzuat sonucu olarak sunulmaz. Model/eşik testten önce seçilir; seçilen XGBoost'un precision'ı %89,01, recall'ı %70,43'tür; birlikte %90 hedefi geçilmedi. Beş adayın sonuçları, bütün TP/FP/FN/TN kayıtları ve anonim model katkıları incelenebilir. Kökte `python -m payment_benchmark.pipeline` ile paket hazırlanır.

`npm run smoke:card-payments -- http://127.0.0.1:8000` gerçek Edge'de altı model modu × dört sonuç listesini, altı native TreeSHAP kanıtını, model değişiminde kanıt temizliğini, 390 px görünümü ve kontrollü 503 durumunda eski metriklerin gizlenmesini yalnız GET istekleriyle doğrular. Ayrıntı: [kart deneyi](../CARD_PAYMENTS_V1.md).

## IEEE-CIS recall deneyleri

`/ieee-cis?version=v1` ilk bağımsız zaman testini, `?version=v2` görülen dönem üzerinde bağlam geliştirmesini açar. Varsayılan v1. Üç politika, yedi aday, tam TP/FP/FN/TN örnekleri ve her bileşenin ayrı native TreeSHAP kanıtı vardır. Sürüm/mod/aday değişimi önceki kanıtı temizler. V2 bağımsız test diye sunulmaz; ekran ve API yanıtları kapsamı açıkça taşır. Kaynak, yöntem ve sınırlamalar [deney raporunda](../IEEE_RECALL_EXPERIMENTS.md).

```powershell
npm run smoke:ieee -- http://127.0.0.1:8000 --version=v1 --screenshots
npm run smoke:ieee -- http://127.0.0.1:8000 --version=v2 --screenshots
```

Her sürümde 40 sonuç listesi, yedi adayın kanıtı ve üç UI politika akışı; mobil genişlik, GET 503 sonrası gizleme/toparlanma kontrol edilir. Skor birleşimlerinde tek bir toplamsal SHAP uydurulmaz; bileşenlerin her biri kendi raw marjını yeniden üretir. Görseller `outputs/playwright/ieee-v1` ve `ieee-v2` altındadır.
