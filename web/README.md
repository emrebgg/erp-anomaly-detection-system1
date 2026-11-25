# Cerno · Arayüz

React 19 + TypeScript + Vite + Tailwind CSS v4. Derleme çıktısı `web/dist` klasörüne yazılır ve yerel FastAPI sunucusu (`procurement_desktop/app.py`) tarafından sunulur.

`/veri-kutuphanesi`: 17 paket / 11 kaynak ailesi; canlı çoklu analiz,
kaynak × adım matrisi, grup ayrımlı model ölçümü, kayıt kanıtı, kapsamlı RAG,
gerçek yerel model çağrısı ve tam JSON dışa aktarım. BPI'nin bütün kaynağı
ayrı `/tam-veri-analizi` yolundadır. Kaynak türleri ve veri eksikleri görünür.

Gerçek tarayıcı kabulü: izole sunucu açıkken `BASE`, `TEST_STORAGE_PATH` ve
`OUTPUT` ortam değişkenlerini tanımlayıp `npm run e2e:library` çalıştırın.
Bu akış gerçek model çağırır; kurulu Ollama/Gemma gerekir. Kullanıcı sunucusu
8780/8786 üzerinde çalışmayı reddeder. [Yöntem ve sonuçlar](../docs/MULTI_DATASET_2026-11-10.md).

## Geliştirme

```bash
cd web
npm install
npm run dev                      # http://127.0.0.1:5173, /api → http://127.0.0.1:8780
API_TARGET=http://127.0.0.1:8781 npm run dev   # farklı porttaki sunucu için
```

Sunucu, yazma isteklerinde `Origin` ile `Host` başlıklarının eşleşmesini ister; bu yüzden Vite proxy `changeOrigin: false` ile çalışır. CORS yoktur.

Yalnız geliştirme sunucusunda `/_ui` adresinde bileşen vitrini açılır.

## Komutlar

| Komut | Açıklama |
|---|---|
| `npm run build` | Tip denetimi + üretim derlemesi (`web/dist`) |
| `npm run typecheck` | TypeScript denetimi |
| `npm run lint` | ESLint |
| `npm test` | Birim testleri (Vitest) |
| `npm run e2e` | Çalışan uygulamaya karşı uçtan uca duman testi (`BASE` ile adres verilebilir) |
| `npm run e2e:readiness` | Gerçek Excel aktarımı, kayıt/not, yedek, taslak, gecikmiş yanıt ve mobil kabul testi |
| `npm run e2e:layout` | 12 sayfayı 320/390/768/1440 piksel genişliklerde kontrol eder |
| `npm run e2e:contracts` | 19 örneğin tabloya alınıp yeniden gönderilmesinde sunucudaki girdi özetlerini karşılaştırır |
| `npm run e2e:scale` | Büyük kayıtları yeniden açar, beş alanda gerçek aktarım/inceleme ve 15 raporu sınar; `SCALE_DATA` kabul kanıt klasörüdür |
| `npm run e2e:evaluation` | Ayrı depoda iki bütçe kaydı oluşturur; görüş dosyası sınırlarını, taslak kurtarmayı ve doğru dosyaların karşılaştırılmasını sınar |
| `npm run e2e:meeting` | Ayrı toplantı deposunda gerçek Ollama seçimi/taslağı/RAG, kayıt, rapor ve süreç öğrenmesiyle sunum provasını çalıştırır |
| `npm run e2e:dataset` | Ayrı sunucuda gerçek BPI örneklemi, canlı analiz, sayısal gerekçe, kaynak olayları, indirme, hata ve mobil akışını sınar; Ollama istemez |
| `npm run e2e:dataset-full` | Tam özgün XES'te ilerleme, yeniden bağlanma, bütün adayların kanıtı, indirme, filtreler, iptal/hata/yeniden deneme ve mobil kabulünü sınar; tam kaynak ister |
| `npm run licenses` | `licenses/web` lisanslarını ve `manifest.json` içindeki `web/`, `licenses/web/` özetlerini yeniler |

Yeni derlemeden sonra `index.html` değiştiği için uygulamanın `build_id` değeri de değişir: önce `Durdur.cmd`, sonra `Baslat.cmd`.

Windows üzerinde uçtan uca test varsayılan olarak kurulu Microsoft Edge'i kullanır. Başka bir tarayıcı kanalı için `PLAYWRIGHT_CHANNEL` ayarlanabilir. Yazma işlemi yapan testleri ayrı kayıt klasöründe açılmış sunucuya karşı çalıştırın; `BASE` değerini bu sunucunun adresine ayarlayın.

Kabul ve sözleşme testleri ayrıca `TEST_STORAGE_PATH` ister; sunucunun gerçek kayıt klasörü bu değerle eşleşmezse testi durdurur. Sonuçlar ve ekran görüntüleri `OUTPUT` klasörüne yazılır. Örnek PowerShell kullanımı (önce belirtilen klasörle ayrı sunucu başlatılmış olmalı):

```powershell
$env:BASE = 'http://127.0.0.1:8783'
$env:TEST_STORAGE_PATH = 'C:\uygulama-test-kayitlari'
$env:OUTPUT = 'C:\uygulama-test-sonuclari'
npm run e2e:readiness
```

Görüş dosyası testi için aynı `BASE` ve `TEST_STORAGE_PATH` koruması kullanılır; `OUTPUT` zorunludur. `EVALUATION_CASES` verilmezse iki sentetik kayıt testte hazırlanır. Toplantı provası da `BASE`, `TEST_STORAGE_PATH`, `OUTPUT` ister ve gerçek Ollama gerektirir. İlk açılış ekranını, üç miktar/fiyat bulgusunu, modelin hesapları korumasını, kaynak ayrıntısını, açıklama üretimini, raporları ve ayrı öğrenme/kalibrasyon akışını kontrol eder. 8780 adresine yazma yapmaz. Örnekler sentetiktir; görüş puanları uzman doğruluğu ölçümü sayılmaz.

`e2e:meeting` için `RESUME_MODEL_CASE`, daha önce gerçek modelle kaydedilmiş `CaseFull` JSON dosyasını gösterirse model çağrıları tekrarlanmaz; raporda bu devam koşusu ayrıca belirtilir. `e2e:meeting-reopen`, `BACKUP` ile verilen üç sentetik toplantı kaydını boş ve ayrı bir kuruluma arayüzden geri yükler; PDF üretiminden sonra ekran/paket verisinin değişmediğini ve kayıttaki geçmişle süreç incelemesinin tekrar çalıştığını doğrular. Aynı `BASE`, `TEST_STORAGE_PATH`, `OUTPUT` zorunludur.

Büyük sentetik veri kabulünü depo kökünden çalıştırın. `research_tools/stress_local_release.py --base http://127.0.0.1:8784 --test-store C:\uygulama-test-kayitlari --output C:\uygulama-olcek-sonuclari` komutu 120 bağımsız dosyada 100 binin üzerinde kaydı, veri sınırlarını, eşzamanlı istekleri, 500 kayıtlık doğrulanmış yedek geri yüklemeyi ve gerçek Ollama toplu seçimini sınar. 500 kayıt saklama hacmi için aynı doğrulanmış sentetik incelemeyi farklı kayıt kimlikleriyle kullanır; 500 bağımsız anomali senaryosu değildir. Ardından `SCALE_DATA` değerini bu sonuç klasörüne ayarlayarak `npm run e2e:scale` çalıştırın. Bütün yazmalar ayrı test deposundadır; 8780 adresi reddedilir.

## Yapı

```
src/
  app/            yönlendirici, hata ekranı
  components/ui/  temel bileşenler (buton, kart, diyalog, menü…)
  components/shell/ kenar çubuğu, üst çubuk, komut paleti, tur
  features/       ekranlar (home, review, cases, evaluation, legislation, help, export)
  lib/            API istemcisi ve tipler, tablo şemaları, doğrulama, biçimlendirme, kısayollar
  stores/         zustand durumları (tercihler, çalışma alanı, eylemler)
  styles/         tasarım token'ları (Graphite & Brass), açık/koyu tema
```

- Tablo sütunları ve enum'lar `src/lib/schema.ts` içinde, sunucunun pydantic modelleriyle birebir tutulur.
- Statik dosyalar yalnız `/assets/` altından sunulur; kök dizine dosya koymayın.
- Fontlar ve kütüphaneler pakete gömülüdür; uygulama çevrimdışı çalışır, CDN kullanılmaz.
