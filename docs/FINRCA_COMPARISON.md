# FinRCA: fatura, sipariş ve ödeme mutabakatı

Bu deney bir şirketin satın alma–fatura–ödeme zincirindeki basit ve ilişkili hataları **etiketli, sentetik** vakalar üzerinde ölçer. Ana uygulamadaki SynB2B modelinin yerine geçmez. Yeni veri alanında, aynı girdileri kullanan güçlü bir temel modelin yeniden çalıştırılmasıyla karşılaştırmadır.

## Sonuç

Üç eğitim tohumu ortalaması; bütün modeller ve iki bölümün tahminleri, hedef etiketleriyle değerlendirmeden önce kilitlendi. Testten önceki yerel protokol kaydı: `99472cd`.

| Bölüm / yöntem | Precision | Recall | İkili F1 | 16 sınıf macro F1 |
|---|---:|---:|---:|---:|
| Ana test · yerel yayıncı ML | %96,64 | %97,63 | %97,13 | %96,59 |
| Ana test · CatBoost | %88,94 | %99,89 | %94,09 | %93,13 |
| Challenge · yerel yayıncı ML | %93,60 | %95,12 | %94,35 | %93,96 |
| Challenge · CatBoost | %85,79 | %99,73 | %92,23 | %92,08 |

**+1 puan hedefi geçilmedi:** ana macro F1 farkı **−3,46 yüzde puan**. CatBoost daha yüksek recall karşılığında daha fazla yanlış alarm üretiyor; precision ≥%90 koşulu da geçilmedi. Bu, toplu bir iyileşme veya yeni yönteme üstünlük iddiası değildir. Üretimdeki model değiştirilmedi.

Kuyrukta gösterilen tohum 11'in ana testinde temel model TP288/FP10/FN7/TN134; CatBoost TP294/FP33/FN1/TN111. Challenge'da CatBoost TP123/FP21/FN0/TN59. Dolayısıyla “bütün hataları her koşulda buluyoruz” sonucu çıkarılmaz. Geçerli istisnaların bir kısmı özellikle sipariş tutarı ve onay akışı hatası sanılmıştır. Onay akışında doğru hata türünü ayırmak da zayıf kalmıştır. Bu hata analizi test sonrası teşhistir; bu testte yeniden eşik/ayar seçilmedi.

Doğrudan satıcı ayrımı yapılan ek görünümde de kazanç yok: tohum 11 ana testinde temel model P%96,46/R%96,89; CatBoost P%88,19/R%99,56. Challenge görünümünde temel P%91,84/R%95,74; CatBoost P%82,46/R%100. Tam yardımcı ağ ayrımı ve dış şirket başarısı iddiası yoktur.

Sonraki geliştirme, geçerli istisnaları daha iyi ayıran bir yöntemi eğitim/doğrulamada kurmak ve **yeni, ayrıca kilitlenmiş** testte sınamak olmalıdır. Bu açılmış testi tekrar tekrar ayar seçmek için kullanmayacağız. Gerçek veri yönündeki öncelik, Avrupa satın alma kaynağında yayıncı filtre/gösterge/grup protokolünün yeniden kurulmasıdır.

Kaynak: [FinRCA-AI-Bench](https://github.com/PratikGhawate/FinRCA-AI-Bench), sabit sürüm `76c93ec32536e29826e2ab9e68b58e0351410bc7`. Depoda MIT lisansı bulunur. Yerel indirmede dosyalar Git blob SHA1 ve SHA256 ile doğrulanır. Ham veri ve ağırlıklar Git'e eklenmez. Yayıncının tüm CLI'si çalıştırılmaz: Windows'ta bulunmayan `resource` modülü yerine, incelenmiş veri/girdi/model modüllerini kullanan taşınabilir bir deney yürütücüsü vardır.

Paylaşılan girdi tanımları için yayıncının [telif ve izin bildirimi](third_party/FinRCA-LICENSE.txt) korunur. Kaynak deposunda Rules/SQL gibi başka yaklaşımlar da vardır; buradaki karşılaştırma yalnız klasik ML adaylarıyla sınırlıdır ve tüm yayıncı yöntemlerini geçtiğimiz anlamına gelmez.

## Hangi soruyu ölçüyoruz?

Veri seti incelenecek başlangıç kaydını verir. Model, bu kaydı operasyonel tablolara bağlayıp 15 hata türünden birini veya `NO_FAILURE` sonucunu tahmin eder. Bu, tüm şirket defterinde anomalinin kendiliğinden keşfedilmesinden farklı ve daha dar bir görevdir.

15 tür: mükerrer fatura; sipariş–fatura tutar/miktar farkı; yanlış satıcı; geçerli faturası olmayan veya iki kez yapılan ödeme; kalan bakiye; onay akışı; muhasebe tutarı/dönemi; satıcı hesap değişimi; ERP–banka kaydı, tutarı ve eşleşmesi hataları. Normal sınıf, geciken banka işlemi ve izin verilen kısmi ödeme gibi geçerli istisnaları da içerir. Bunlar Türk mevzuatı ihlali etiketleri değildir.

14 tam operasyonel tabloda 8.147 fatura, 6.200 ödeme, 5.000 sipariş, 6.263 banka işlemi bulunur. Toplam 2.250 vaka: 1.192 eğitim, 416 doğrulama, 439 test, 203 challenge. Bölüm oranları sınıf türüne göre değişir; SynB2B'deki düşük hata oranıyla precision/recall sayıları doğrudan karşılaştırılmaz.

## Adil karşılaştırma

- Yayıncının 147 kayıt göstergesi iki yöntem için aynıdır. Kimlikler bağlantı ve sıra doğrulaması içindir; tahmin girdisi olmaz.
- Yerel temel model: yayıncının 6 lojistik regresyon, 8 Random Forest, 8 HistGradientBoosting adayının tamamı. Sayısal doldurma/ölçekleme ve kategorik kodlama yalnız eğitimden öğrenilir.
- CatBoost: derinlik 4/6 × 400/800 ağaç; öğrenme oranı 0,05, L2=3, dengeli sınıf ağırlıkları, CPU dört iş parçacığı. Doğrulamada seçim tohumu 314159.
- Adaylar doğrulama macro F1, weighted F1, düşük yanlış alarm oranı ve aday kimliğiyle sıralanır. Zaman ölçümüne dayalı eşitlik çözümü yerine deterministik kimlik sırası kullanılır. Paket sürümleri de yayıncının ortamından farklıdır. Bu nedenle **yerel yeniden çalışma** denir, birebir ortam replikasyonu denmez.
- Her ailenin seçilen ayarları eğitim bölümünde 11/22/33 tohumlarıyla yeniden eğitilir. Teste bakıp aile/ayar seçilmez. Üç tohum aynı test vakalarını kullanır; bağımsız veri setleri değildir.
- Karar, 16 sınıfın en yüksek skorudur. Tahmin `NO_FAILURE` değilse alarmdır. Testte bir eşik aranmaz.
- Ana hedef: testte ortalama macro F1 farkı en az +1 yüzde puan; ikili precision ve recall en az %90. Başarısız hedef de raporda tutulur. Challenge sonucu ayrı gösterilir.

## Etiket sınırı ve gerçek bulgular

Yayıncının toplu başarı raporu deneyden önce görülmüştür; bu sonuç dışarıda tamamen kör bir yarışma değildir. Yerel bireysel test/challenge etiketleri, aday ve ayar seçiminde kullanılmaz. Modeller ve iki bölümün bütün tahminleri kilitlendikten sonra ölçüm için açılır. Soruların JSON dosyaları beklenen cevapları da içerir; rota yükleyicisi yalnız vaka kimliği, başlangıç kayıt türü ve kimliğini tutar. Metin, cevap, hata türü, zorluk, temiz veri, mutasyon günlüğü ve nedensel cevap anahtarları girdiye girmez. Anotasyondan seçilmiş `case_entity_records` paketleri yerine tam operasyonel tablolar kullanılır.

Operasyonel tablolar 30 Haziran 2026 geçmiş görünümüdür; bütün girdiler ödeme anındaki bilgiyle sınırlı değildir. Sonuç çevrimiçi veya ödeme öncesi tahmin başarısı olarak sunulmaz.

Vakalar arasında kimlik çakışması yok. Ancak **bozulmuş operasyonel kayıtlarda doğrudan bulunan satıcılar** bölümler arasında ortaktır: eğitim–test 12, eğitim–doğrulama 15 satıcı. Bu, yayıncının enjeksiyon öncesi grup tanımıyla aynı denetim değildir; kaynakta ileri sürülen gruplama garantisinden yeni şirkete genelleme sonucu çıkarılmaz. Ek olarak, test etiketleri açılmadan tanımlanan görünümde eğitim/doğrulamayla ortak doğrudan satıcılar ve satıcısı doğrudan çözülemeyen banka/muhasebe rotaları dışarıda bırakılır: test 349, challenge 158 vaka. Bu ek görünümde yalnız ikili metrikler verilir; bütün yardımcı ilişki ağının bağımsızlığı iddia edilmez.

## Açıklamalar

`/karsilastirmalar` → **Fatura–ödeme mutabakatı · FinRCA**. Bölüm, yanlış alarm/kaçırılan hata/türü yanlış vaka filtreleri ve kayıt açıklaması içerir. Vaka kuyruğu tohum 11'i, üstteki karşılaştırma üç tohum ortalamasını gösterir.

Yerel CatBoost'un çok sınıflı TreeSHAP katkıları hesaplanır. Alarmda tahmin edilen tür ile normal sınıf, normal kararda normal ile ikinci güçlü sınıf karşılaştırılır. **147 katkı + başlangıç değeri = iki sınıfın ham skor farkı**, tolerans `1e-7`. Softmax ile olasılıkların yeniden kurulması ve donmuş tahminle eşleşme ayrıca kontrol edilir. Bu, modelin sayısal gerekçesidir; nedensellik, hukuk veya mevzuat kanıtı değildir. LLM kullanılmaz. Model skoru kalibre edilmiş hile olasılığı olarak adlandırılmaz.

## Tekrarlama

Proje sanal ortamı ve ana gereksinimler yeterlidir. Ham indirme yaklaşık 38 MB; arşivlenmiş büyük yayıncı sonuçları indirilmez. Her faz ayrı yürütülür:

```powershell
.\.venv\Scripts\python.exe -m research_sources.finrca_download
.\.venv\Scripts\python.exe -m finrca_benchmark.pipeline prepare
.\.venv\Scripts\python.exe -m finrca_benchmark.pipeline train
.\.venv\Scripts\python.exe -m finrca_benchmark.pipeline predict
.\.venv\Scripts\python.exe -m finrca_benchmark.pipeline evaluate
.\.venv\Scripts\python.exe -m finrca_benchmark.pipeline verify
```

Kilitli çıktıların üzerine yazılmaz; farklı bir deney için yeni sürüm gerekir. `outputs/finrca_comparison_v1` yerel tam paket; `docs/benchmarks/finrca_comparison_v1` paylaşılabilen protokol, özet ve dosya özetleridir. API istekleri indirme veya eğitim başlatmaz.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_finrca.py -q
cd web
node e2e/smoke-finrca.cjs
```

CI'da ham veri/ağırlık gerektiren kontrol atlanır; protokol, etiket sırası, erişim sınırları, çok sınıflı açıklama matematiği ve API doğrulamaları çalışır. Son sayısal sonuçlar `docs/benchmarks/finrca_comparison_v1/report.json` içindedir. Bu rapor, yayıncının bir makale sonucunu geçtiğimiz veya bütün ERP anomalilerini bulduğumuz iddiası içermez.
