# Toplantı rehberi · ERP / hastane satın alma süreçleri

## 16 Aralık 2026 (gece) · ERP denetimi: anomali → motor teyidi → tarihli mevzuat → LLM gerekçesi

Kenar çubuğunda **ERP denetimi** (`g e`). Ollama'da `gemma4:12b-it-q4_K_M` açık olmalı.

**3 dakikalık sıra:**
1. *Örnek hastane defteri* (Hastane 1 · defter 901) → **Defteri tara**. ~2 sn'de 2.171 fatura, 2.300'ü aşkın ödeme taranır; uyarı sayısı ve isabet ekranda (etiketli örnek).
2. Tür kutucuklarından **Mükerrer fatura** → "Model adayı" rozetli bir uyarı açın: iki kaydın numarası yalnız yazım biçimiyle farklı (ör. `EJY2025000003440` / `EJY20253440`), ikisi de ödenmiş. Altında **VUK m.230** — işlem tarihinde yürürlükte, resmî metin alıntısı ve doğrulama tarihiyle.
3. **Gerekçe üret (yerel model)** (~60 sn): taslak olgu (D1…) ve kaynak (VUK m.230) kimliklerine bağlı, koşullu dille; "Denetimden geçti" satırı. Pakette olmayan sayı/kaynak ya da kesin hüküm içeren taslak reddedilir ve nedeni yazılır.
   - Kabul edilen taslağa ek metin kontrolü: tedarikçiye "alıcı" denmesi gibi rol karışıklığı veya çekincesiz "kamu zararı oluşmuş" gibi ifade sarı uyarı olarak görünür.
   - **Denetçi kararı** düğmeleri (İncelendi / Yanlış alarm / Devredildi + not): karar bu bilgisayarda kalır, yeniden taramada geri gelir, CSV'ye yazılır. **Tedarikçi bazlı risk** tablosunda bir tedarikçiye tıklayınca liste ona süzülür.
   - Listenin başındaki **Yazdır**: seçili uyarıların olgu, kayıt, tarihli mevzuat alıntısı, gerekçe ve karar içeren A4 raporu (PDF olarak kaydedilebilir).
4. Sayfa sonu, önce **Önceden kayıtlı kör test (v4)** kartı: altı tür, hiç görülmemiş 6 yeni defter (921–926), protokol koşudan önce git'e kaydedildi, tek koşu — **isabet %99,4, yakalama %98,7**. Altında bir önceki kör test (v3, 911–916): %99,5 / %97,0. Altındaki geliştirme testi (901–906, kör değil): v3 isabet %99,1, yakalama %97,9 (ilk koşu %99,3 / %94,5 ve v2 %99,5 / %95,4 aynı kartta). Bölünmüş alım ve 22/d limiti artık %100 / %100. Karşılaştırma: yalnız birebir numara kuralı mükerrerlerin %28,3'ünü bulur, eşleştirici %94,1'ini; motorun ham bölünme sezgisinin isabeti %28,4, tarihli limit süzgeciyle %100. Kartın altında yerel LLM gerekçesi: 903–906'da 108 taslağın 99'u V3 denetiminden geçti; ek metin denetimi 10 kabul edilmiş taslakta tedarikçiye "alıcı" denmesini yakaladı (hepsi bölünmüş alım, hepsi gerçek). İlk deneme (901–902): 36'da 35.

5. (İsteğe bağlı) Listede tarih aralığı ve en az risk tutarı girin; **Yazdır** raporu bu süzgeçleri izler (Ctrl+P ile PDF).

6. (İsteğe bağlı) Örnek defter listesinden **İşaretli hastane 1 · defter 921** → tarayın; altta **İnceleme işaretleri** kartı: siparişten önce tarihli fatura, siparişsiz faturaya ödeme, aynı banka referansı. Önceden kayıtlı kör testte (921–926) yakalama %100; siparişten önce fatura işaretinin isabeti %66,7 (yanlışların hepsi 1 Ocak hizmet faturaları). Bu tür için korpusta hüküm yok, ekranda mevzuat gösterilmez.
7. (İsteğe bağlı) **Doğrudan temin örneği 1 · defter 931** → tarayın; **Onaydan önce fiyat araştırması** kartına tıklayıp bir uyarı açın: onay ve araştırma tarihleri, sipariş ve Doğrudan Temin Tebliği m.4'ün tarihli metni görünür. Bu tür ve **Eksik 22/d belgesi** kural motoruyla teyitli, mevzuata bağlı uyarılardır; önceden kayıtlı kör testte (931–936) 72/0/0. Eksik aktarım ve aynı gün kayıtları uyarıya dönüşmez.
8. (İsteğe bağlı) **Tedarikçi örüntüsü 1 · defter 941** → tarayın; **İnceleme işaretleri** kartında *22/d limitinin hemen altında tekrarlayan alım*, *tek tedarikçiye yoğunlaşma* ve *hiç kabul kaydı olmadan ödeme alan tedarikçi* süzgeçleri. Bunlar hüküm değil, denetçiyi örüntüye yönlendiren işaretlerdir; önceden kayıtlı kör testte (941–946) 54/0/0.

**"LLM yanlış bir şey yazarsa?"** V3 reddetmezse taslak ayrıca ek metin denetiminden geçer: tedarikçiyi "alıcı" diye anma, "mevzuata aykırı olduğu açıktır" gibi kesin hüküm, "20.000 gün" gibi sayı hatası sarı uyarı olarak gösterilir; taslak silinmez. Kayıtlı 35 taslakta 1 uyarı çıktı (rol karışıklığı).

**"Bu sayılara neden güveneyim?"** Model, eşik, kod ve mevzuat ekinin özetleri ile beklentiler koşudan önce commit edildi (`aa1d244`); defterler daha önce hiç üretilmemişti; komut ikinci koşuyu reddeder; test bu özetleri ve sonucu yeniden üretir. Etiketler yine sentetik.

**"v3 neden var?"** Ocak 2025'te korpusta limit yoktu; 2024 limiti resmî KİK tablosundan (Tebliğ 2024/1, RG 24.01.2024/32439) yalnız ERP denetimine ek olarak eklendi; ana korpus ve mühürlü çalışmalar değişmedi. Üreteç de Ocak'ta yanlış limiti (800.366 TL) varsaymıştı; etiketler tarihteki limite bağlandı.

**"v2 neden var?"** Kod incelemesi, üretecin siparişi yalnız mükerrerlerde boş bıraktığını buldu; bu ipucu modelden çıkarılıp yeniden eğitildi, test ikinci kez koşuldu. Test etiketleri önceden görüldüğü için iki koşu da gösteriliyor. Benzer numaralı mükerrer uyarı motor bulgusu değil, ekranda "Model adayı" etiketli.

**Hocaya söylenecek cümle:** "Gerçek kart verisinde modelin doğruluğunu, ERP satın alma defterinde ise tespit + mevzuat bağının uçtan uca çalıştığını gösteriyorum. ERP defteri sentetik; etiketleri ben yazdım, bu yüzden asıl ölçüm kural dışı kalan mükerrer fatura eşleştiricisi. Mevzuat dayanağı her uyarıda işlem tarihinde yürürlükte olan resmî metinden geliyor; LLM yalnız o pakete bağlı yazabiliyor, hukuki karar vermiyor."

**"Ocak 2025 nasıl kapsandı?"** 2025 limit tebliği 1 Şubat'tan geçerli; 2024 limiti (622.756 TL) resmî kaynaktan özeti sabitlenmiş ek olarak eklendi. Ocak 2024 ve öncesi için hâlâ limit yok; motor orada doğrulanmış limit olmadan karşılaştırma yapmıyor.

## 16 Aralık 2026 (akşam) · Canlı işlem akışı demosu — önce bunu gösterin

Başlatma: `Baslat.cmd` → `http://127.0.0.1:8780/` (açılış sayfası **Anomali analizi**). Ollama'da `gemma4:12b-it-q4_K_M` açık olmalı; ilk gerekçe çağrısı modeli yüklediği için 30–60 sn sürebilir, sonrakiler birkaç saniyedir.

**4 dakikalık sıra:**
1. **Canlı işlem akışı** kartında *Test dönemini oynat* seçili, hız *1 saniyede 10 dakikalık işlem* → **Akışı başlat**. Modelin eğitimde hiç görmediği son 7,6 saatlik dönemdeki 56.962 gerçek kart işlemi zaman sırasıyla gelir; her işlem yalnız o ana kadarki işlemlerle puanlanır. Sayaçlar ve sahtecilik noktaları canlı dolar (~50 sn).
2. Akış bitince yeşil kutu: **"Canlı akış, kilitli test sonucunu birebir üretti"** — 56.962 skorun hiçbirinde fark yok. Sonuç: 67 uyarı, 75 sahteciliğin 58'i yakalandı, 9 yanlış alarm; yüksek güvenli uyarılarda kesinlik **%93,3** / yakalama **%74,7**, tüm uyarılarda **%86,6 / %77,3**; AP 0,808, ROC-AUC 0,990.
3. Sağdaki listeden bir uyarı açın: skor şelalesi (taban risk + etkenler = skor), geçmişteki 20 benzer işlem, tutar. **Yeniden yaz / Gerekçe yaz** ile yerel modelin gerekçesi ve "Kanıt denetiminden geçti: n/n iddia" etiketi.
4. *Kendi dosyamı yükle* → "ilk 5.000 test işlemi" örneğini indirip yükleyin: aynı motor yeni bir dosyayı işler. `Class` sütunu yoksa yalnız uyarılar üretilir; dosyada eğitim satırı varsa başarı sayacından çıkarıldığı söylenir.

**Hocaya cümle:** "Sonuçları ayrı bir betikte değil, sistemin gerçek çalışma yolunda ölçüyorum. İşlemler sırayla geliyor, model geleceği görmüyor, banka etiketi yalnız ölçüm sayacına gidiyor. Bu akış, kilitli testin sayılarını bit düzeyinde aynen üretiyor; bunu otomatik testler de denetliyor."

**Sorulursa — neden yakalama %77'de kaldı?** Kaçırılan 17 sahteciliğin 14'ünün skoru %0,6'nın altında; geçmiş sahteciliklere uzaklıkları meşru işlemlerinkiyle aynı aralıkta. Kart/müşteri kimliği olmadan bu işlemler ayrışmıyor. Aynı teste bakarak ayar yapmak sayıları şişirirdi; model bu yüzden dondurulmuş. Açık sınırlar: inceleme kuyruğu kuralı testten sonra değiştirildi; gerekçe denetleyicisi aynı test vakalarında geliştirildi (raporda ve ekranda yazılı).

Ayrıntı: [Odak raporu §6](docs/ANOMALY_FOCUS_2026-12-16.md) · akış kaydı [`stream_replay_2026-12-16.json`](docs/benchmarks/anomaly_focus_v1/stream_replay_2026-12-16.json).

---

## 16 Aralık 2026 · Güncel Hoca Sunumu Rehberi (`http://127.0.0.1:8780/`)

Güncel tez özeti: [16 Aralık Tez Özeti](docs/THESIS_SUMMARY_2026-12-16.md) · [Çoklu-LLM Koruma Ablasyon Raporu](docs/LLM_GUARDRAIL_ABLATION_2026-12-16.md).
Başlatma: [Baslat.cmd](Baslat.cmd) (varsayılan adres `http://127.0.0.1:8780/`, yerel model `gemma4:12b-it-q4_K_M`).

**5 dakikalık canlı demo sırası:**
1. **Model Başarımı (`/model-basarimi`)**: Ekran açılışında dondurulmuş **V5 7 kaynak karşılaştırma tablosu** doğrudan görünür (`card_payments_real` F1 `%85,11` / P `%100`, `synb2b` F1 `%85,04`, `sap_accounting` F1 `%82,35`, `erpsim` F1 `%70,00`, `eu_cartels` AP `%57,25` / R `%98,30`, `ieee_cis_real` P `%43,93` / F1 `%37,91`).
2. **Canlı Fatura Analizi (`/canli-fatura-analizi`)**: `100.000` işlemi canlı CatBoost ile skorla (`~29 sn`, Precision `%90,26`, Recall `%93,33`, F1 `%91,77`), bir adayı açıp önceki eş işlemleri ve 6 girdi duyarlılığını göster.
3. **Veri Kütüphanesi (`/veri-kutuphanesi`)**: Tek tıkla **"Gerçek kaynakları seç"** (`5` paket) / **"Etiketli kaynakları seç"** (`8` paket) düğmelerini göster; gerçek bir işlemde `gemma4:12b-it-q4_K_M` ile yabancı veride **kapsam dışı (`scope_abstention`)** açıklamasını göster.
4. **Satın Alma İnceleme + Toplu RAG (`/satin-alma-inceleme`)**: `Kamu hastanesi · dört kontrol işareti` örneğini (`≤ 03.11.2026` doğrulanmış mevzuat aralığı) çalıştırıp **"Tüm uygun bulguları açıkla (5)"** düğmesiyle tüm bulguların canlı RAG + LLM açıklamasını ve yazdırılabilir raporu göster.
5. **Uzmansız Akademik Çerçeve**: İnsan hukuk uzmanı değerlendirmesi yapılmadı (`legal_validation: false`). Buna karşın **Çoklu-LLM Ablasyon Deneyi**, Cerno koruma katmanının yabancı veride Türk mevzuatı halüsinasyonunu **3/4 → 0/4** seviyesine indirdiğini ve kanıt kimliği eksikliğini **8/8 → 0/8** sıfırladığını kanıtlar.

---

## En son ek: hesaplanan olgudan kanıta bağlı açıklama

Güncel dosyalar: [üç sayfalık toplantı PDF'si](output/pdf/tez-kanita-bagli-aciklama-2026-11-02.pdf), [tek indirme paketi](output/meeting/tez-kanita-bagli-aciklama-2026-11-02.zip). Önce bu eki kullanın; önceki PDF'ler kendi deney anlık görüntüleridir.

Son kaynak eki: [5018 m.33 denetimi](docs/5018_SOURCE_AUDIT.md). Seçili 2005 değişiklik bağlantısı ve HMB nüshası eşleşmesi kayda alındı; bu, 2026 güncellik zincirinin tamamlandığı anlamına gelmiyor. Madde yeni dayanak olarak etkinleştirilmedi. Ham resmî dosyalar ve dört denetim testi de pakette.

[Canlı incelemede](http://127.0.0.1:8775/satin-alma-inceleme) bir kayıt grubunu inceleyip sonuçlardaki “Kanıta bağlı açıklama” panelini açın. Varsayılan model çağırmadan ölçü ve belge referansı ayrımını gösterir. İstenirse model yalnız izinli sunumu seçer. Sonucu indirip hangi incelemeye ait olduğunu koruyabilirsiniz.

Yeni deney: 60 farklı sentetik girdi; 126 benzersiz gerçek çağrı; 24 aynı istek tekrar kullanımı. Mevcut serbest metin paketi 43/46, tipli alanlar ekli paket 37/46 sözleşme geçişi verdi. Bu olumsuz bulgu saklanır; anlam doğruluğu yüzdesi değildir. Sunum seçiminin 34/34 sonucu farklı ve daha dar görevdir; aynı olgu içeriği model olmadan da korunur. [Plan](docs/PROCUREMENT_GROUNDING_PLAN.md), [tam sonuçlar](docs/PROCUREMENT_GROUNDING_RESULTS.md), [literatür notu](docs/research/TYPED_EXPLANATION_NOTES_2026-11-02.md).

Hocaya vurgu: “Ek alanlar tek başına serbest metni düzeltmedi. Bu nedenle içeriği hesaplanan kanıtla sınırlandırdım ve modelin görevini sunum seçimiyle ayırdım. Bu sınırın maliyetini ve yararını ayrı raporluyorum; hukuk veya okunabilirlik başarısı uydurmuyorum.”

## Güncel başlangıç: uzman ve kurum erişimi yok

Kullanıcı erişim bulunmadığını bildirdi. Toplantıda esas alınacak güncel özet [yeni üç sayfalık PDF](output/pdf/tez-uzmansiz-deneyler-2026-11-02.pdf); çalışma yolu [bu belgede](docs/THESIS_NO_EXPERT_ROUTE.md). Aşağıdaki önceki deney ve ekran notları geçmiş sonuçları korur; uzman/kurum bulmayı mevcut geliştirmeyi durduran koşul olarak ele almayın.

Yeni sonuç: 48 farklı sentetik girdi / 32 ilişkili grup / 34 farklı olgu paketinde aynı model ve talimatla 72 yerel çağrı yapıldı. JSON kolunda 28/36, şema kolunda 34/36 metin sözleşmesi geçişi; tam kimlik atfı 29/36 ve 36/36. Her kolda bulgusuz 12 vaka çağrılmadı ve başarıya eklenmedi. Kabul edilen miktar/tutar ve belge anlatımı sorunları [tam raporda](docs/PROCUREMENT_LLM_RESULTS.md) korunur. Denetim geçişi, anlam/hukuk doğruluğu değildir.

Toplantı cümlesi: “Uzman ve kurum verisine erişimimiz olmadığı için mevcut çalışmayı sentetik tespit, kaynak izlenebilirliği ve açıklama denetimi olarak sınırlandırdım. Hedefe odaklanan model deneyinin olumsuz sonucunu da korudum. Aynı kanıtta şema, yapı hatalarını azaltıyor; fakat metnin anlamını garanti etmiyor. Tezin katkısını bu ayrımı ölçülebilir ve tekrar üretilebilir biçimde göstermek üzerine kuruyorum.”

Danışmanla alınacak karar, erişimi beklemek yerine bu kapsamın araştırma soruları ve tez başlığıyla uyumunu netleştirmektir. [Yöntem çerçevesi](docs/THESIS_METHOD_AND_EVALUATION.md), [yeni LLM ön planı](docs/PROCUREMENT_LLM_PLAN.md), [model sonuçları](docs/REPEAT_SPECIALIST_RESULTS.md). İnsan görüşü ekranları sonraki erişim ihtimali için korunuyor; boş formlar uzman değerlendirmesi sayılmıyor.

## Son ek: karşılaştırmalı öğrenme deneyi ve tez yöntemi

[Proje özetinde](http://127.0.0.1:8775/proje-ozeti) artık gerçek eğitim sonucu da var. Altı yeni ikili mükerrerlik modeli, dokuz korunan model ve eşikler sabitlendikten sonra üretilen 250.000 farklı sentetik değerlendirme kaydı kullanıldı. Aynı girdilerde CatBoost AP farkı **−0,70 puan**, HGB **+2,98 puan**. Birincil hipotez desteklenmedi ve hiçbir yeni model kalibrasyonda gerekli karar şartını sağlayamadı; başarısız sonuçlar korunuyor. Bu, model değişikliğini otomatik iyileşme diye sunmamak için güçlü bir kontrollü karşılaştırmadır.

İnsan incelemesi için farklı nokta: mevcut çok sınıflı CatBoost'ta en yüksek skorlu %1, tekrar hedeflerinin %99,73'ünü kapsıyor; seçilenlerde precision %29,92. Yüksek yakalama, yüksek kesinlikli otomatik karar demek değildir. Bu tablo aynı üreticide sentetik inceleme yüküdür; gerçek uzman veya Türk hastane hukuku başarısı değildir.

Hocaya götürülecek ekler: [tam sonuçlar](docs/REPEAT_SPECIALIST_RESULTS.md), [deney planı](docs/REPEAT_SPECIALIST_PLAN.md), [araştırma soruları, yöntem ve bağımsız uzman protokolü](docs/THESIS_METHOD_AND_EVALUATION.md), [kaynakça dosyası](docs/research/thesis_core_sources_2026-11-02.bib). Önceki dört sayfalık PDF, model deneyi eklenmeden önceki toplantı anlık görüntüsüdür; yeni sonuçlar için bu ek ve canlı sayfa esas alınır.

## 2 Kasım 2026 · toplantıda esas alınacak güncel durum

Gösterimi [proje özetinden](http://127.0.0.1:8775/proje-ozeti) başlatın. [Dört sayfalık PDF](output/pdf/satinalma-toplanti-2026-11-02.pdf) problem/yöntem, veri deneyi, LLM ve toplantı kararlarını içerir. [Deney yöntemi ve açık sınırlar](docs/PROCUREMENT_STUDY_2026-11-02.md), [toplantı paketi](output/meeting/satinalma-toplanti-2026-11-02.zip).

**Bir dakikalık açılış:** “Satın alma kayıtlarında önce inceleme işaretlerini buluyorum; kaynak belgeleri ve hesaplanan olguları görünür kılıyorum. Sonra işlem gününe ve kurum kapsamına göre ilgili mevzuat parçalarını seçip yerel LLM ile gerekçe taslağı hazırlıyorum. Bu aşama otomatik kesin ihlal kararı değil. Yeni 720 vakalık sentetik stres seti kontrol davranışını; gerçek yerel LLM koşusu ise açıklama üretimini ve sınırlarını gösteriyor. Hukuki gerekçe doğruluğu için bağımsız uzman değerlendirmesi gerekiyor.”

Bu turdaki kanıtlar:

- **720 sentetik vaka, 200 ilişkili grup, 10 kontrol ailesi.** 200 aday, 260 işaret yok, 260 değerlendirilemeyen. Son sayı 240 kanıt eksikliği ve 20 açık kapsam dışı limit vakasını içerir. Kontrol beklentileri, kaynak politikası ve tanımlı sıra/talimat sınırları ayrı ayrı 720/720 karşılandı. Bunlar geliştirme verisi; bağımsız başarı yüzdesi değildir.
- **12 seçili örnekte 11 gerçek yerel LLM çağrısı:** 10 taslak mekanik denetimi geçti, biri kesin hüküm/atıf denetiminden döndü; bulgusuz örnekte model çağrılmadı. Ortanca çağrı 10,796 saniye. **Geçen taslaklarda da anlamsal sorun görüldü:** miktar/tutar karışması ve tek eksik belgenin iki belge gibi anlatılması. Uzman puanı uydurulmadı; tam atıf eşleşmesi anlam doğruluğu diye sunulmuyor.
- **17 resmî dosya yeniden indirmede eşleşti; 26 seçili metin parçası korunuyor.** Kaynağın aynı olması tüm değişiklik zincirinin hukuki incelemesi değildir. 5018 m.33'ün güncel zinciri ve gerçek kurum kapsamı uzman doğrulaması bekliyor.
- **Toplu iş optimizasyonu:** aynı 36 girdinin bütün sonuçları eşit kaldı. Ortanca süre 616,786 ms'den 4,460 ms'ye düştü; ikinci süre ilk kaynak görüntüsü kurulumunu dışarıda bırakır. Bu web veya LLM hızlanması değildir. HTTP her incelemede kaynakları yeniden doğrular.
- **361 ilgili Python testi, 61 uzman paketi kontrolü, üç gerçek Edge akışı** geçti. Mevcut 67 senaryoda 136 kontrol ve 18 kaynak politikası beklentisi de korundu. Model ağırlıkları ve kilitli V1/V2/V3 test sonuçları bu tur yeniden eğitilmedi.

**Sekiz dakikalık sıra:** araştırma sorusu (1 dk), kaynaklı inceleme örneği (2 dk), tek koşullu karşılaştırma (1 dk), 720 vakalık tablo ve gerçek LLM sonucu (2 dk), kaynaklar ve danışman kararları (2 dk).

**Danışmandan üç karar:** hedef kurum/alım usulü ve ilk anomali aileleri; kimlikten arındırılmış gerçek belgeler ile iki bağımsız incelemeci; yanlış alarm, kaçırma, çekimserlik ve gerekçe doğruluğunun ayrı ölçütleri. LLM taslağını gösteren mevcut ekranı bağımsız kör uzman değerlendirmesi diye anlatmayın.

**Çalıştırma:** `powershell -ExecutionPolicy Bypass -File .\run_web.ps1 -Port 8775`. Yerel model seçeneği kullanılacaksa Ollama'da `qwen3.5:9b-q8_0` açık olmalı. Kaynak özeti ve önceden kaydedilmiş deney raporu model çağrısı olmadan da gösterilir.

---

## 1 Kasım 2026 · önceki anlatım ve ayrıntılı soru–cevap

**Önceki ana anlatım: 1 Kasım 2026.** [Proje özeti ve canlı karşılaştırmalar](http://127.0.0.1:8775/proje-ozeti). Bu bölüm önceki deney aşamasına aittir; toplantıda üstteki 2 Kasım bölümünü esas alın. Yerel gösterim portu **8775**.

## Önerilen proje başlığı

**ERP ve Hastane Satın Alma Süreçlerinde Anomali Tespiti ve Mevzuat Kaynaklarına Dayalı LLM Destekli İnceleme**

Araştırma sorusu: “Satın alma kayıtlarındaki inceleme işaretleri, kaynak kayıt ve işlem tarihindeki düzenleme ile izlenebilir biçimde ilişkilendirilebilir mi; LLM bu kanıt sınırları içinde anlaşılır ve denetlenebilir bir gerekçe taslağı hazırlayabilir mi?”

## İlk doksan saniyede anlatılacaklar

Satın alma sürecine odaklanıyorum: sipariş, fatura, ödeme ve teslim/kabul kayıtlarını birlikte inceliyorum. İki giriş yolu var: mevcut sentetik deneylerdeki kilitli anomali modelinden kayıt seçmek veya ERP aktarım dosyası yüklemek. Dosya yüklemesi hesaplanan kontrollerle inceleniyor; yüklenen her dosya için yeni bir makine öğrenmesi tahmini yapıldığını iddia etmiyorum.

Sistem, işaretin hangi kayda dayandığını ve hangi olgudan üretildiğini gösteriyor. Ardından düzenlemenin kaynağını, işlem tarihinde doğrulanmış sürümünü ve beyan edilen kurum kapsamını ayırıyor. Yerel LLM yalnız bu sınırlar içinde açıklama taslağı hazırlıyor. Asıl belge, alternatif açıklama ve uzman incelemesi gerekli; otomatik kesin ihlal kararı üretilmiyor.

Şu anda çalışan prototip, kilitli anomali deneyleri, gerçek açık satın alma süreç verisi, tarihli resmî kaynak deposu, sabit kontrol senaryoları ve boş uzman değerlendirme paketi var. Sonraki araştırma aşaması, bağımsız vakalar üzerinde uzmanların anomali ve hukuki gerekçe değerlendirmelerini ayrı ölçmek.

## Sekiz dakikalık gösterim

1. **0–1 dakika · [Proje özeti](http://127.0.0.1:8775/proje-ozeti):** problemi ve kayıt → kontrol → tarih/kapsam → açıklama → uzman zincirini anlat. Model ile hesaplanan kontrolün rollerini ayır.
2. **1–2 dakika · [Ana ekran](http://127.0.0.1:8775/):** SynB2B 500.000 sentetik fatura, FinRCA 11.250 sentetik vaka; BPI 2019 gerçek açık veri: 76.349 sipariş, 251.734 kalem, 1.595.923 olay. Bunlar farklı birimlerdir; toplam veri sayısı diye birleştirme. Mevcut kaynakların erişimi artırıldı; yeni gerçek hastane verisi toplanmış sayılmıyor.
3. **2–4 dakika · Canlı karşılaştırmalar:** proje özetindeki dört konudan ikisini seçip “Karşılaştırmayı çalıştır”. İlkinde kabul kaydı yokluğu aynı kalır; tamlık beyanı değişince inceleme adayı / eksik kanıt ayrımı görülür. İkincisinde aynı 900.000 TRY varsayımsal alım, 31 Ocak / 1 Şubat 2026 işlem gününe göre 800.366 / 1.021.827 TRY standart sınırla karşılaştırılır. KDV hariç tutar, standart kol ve büyükşehir durumu yalnız örnek beyanıdır.
4. **4–6 dakika · “Kayıtları ve dayanağı aç”:** örneği incelemeye al; bulgu → kayıtlar → mevzuat sekmelerini göster. Asıl kayıt ile aday/bağlantılı kayıt ayrımını ve eksik belgeleri anlat. Alternatif olarak [kamu hastanesi örneğini](http://127.0.0.1:8775/satin-alma-inceleme?example=public_signals) aç. Ekran örneği seçer; inceleme kullanıcı düğmesiyle başlar.
5. **6–7 dakika · LLM ve uzman:** yerel LLM seçeneği isteğe bağlıdır. Yanıt kontrolü veya yerel model başarısız olursa kaynak özeti gösterilir. “Uzman değerlendirmesi için paket hazırla” bölümünde model çıktısını gizleyen ve gerekçeyi ekleyen iki dosya seçeneğini göster. Boş alanları gerçek uzman değerlendirmesi gibi sunma.

   **Yeni insan görüşü akışı:** aynı bölümde “İnsan görüşü yaz / yükle” açılır. İşlem işareti, mevzuat ilişkisi ve varsa LLM gerekçesi ayrı puanlanır; kayıt/kaynak dayanağı seçilir. Dosyayı indirip aynı incelemede geri yükleyebilirsin. Gösterim notunu açıkça test notu diye belirt; dolu form uzman kimliğinin doğrulandığı anlamına gelmez. [Kullanım ve eşleştirme kuralları](docs/PROCUREMENT_HUMAN_REVIEW.md).
6. **7–8 dakika · Açık sorular:** bağımsız vaka seçimi, uzman erişimi, hedef kurum/usul ve başarı ölçütleri için danışmanın görüşünü al. “Proje özetini indir” düğmesi o anda doğrulanmış sayılardan not üretir; yazdır/PDF görünümü çevrimdışı toplantı için kullanılabilir.

Gösterimler geliştiricinin hazırladığı kontrollü sentetik örneklerdir. Her çiftte yalnız bir girdi alanı değişir. Gerçek inceleme motoru çalışır; LLM çağrılmaz. Bu dört çift bağımsız test başarısı değildir.

## Sonuçları doğru ifade et

| Çalışma | Mevcut sonuç | Bu sonuç neyi ölçmez? |
|---|---|---|
| V3 SynB2B | Precision %92,39 · recall %73,70 | Gerçek hastane / hukuki ihlal doğruluğu |
| V3 FinRCA | Precision %92,26 · recall %99,89 | Gerçek hastane / hukuki gerekçe doğruluğu |
| Satın alma kontrol regresyonu | 67 geliştirici senaryosu; 136/136 kontrol beklentisi | Bağımsız örneklemde gerçek precision/recall |
| Kaynak seçimi politikaları | 18/18 kaynak, tarih ve kapsam beklentisi | Mevzuat yorumunun uzman doğruluğu |
| Mevzuat deposu | 17 resmî dosya, 26 seçili metin parçası | Bütün Türk mevzuatının kapsanması |
| Uzman değerlendirmesi / LLM hukuki doğruluğu | Henüz ölçülmedi | Ölçüm yapılmış gibi yüzde verilemez |

V3 sayıları beş test grubu ve üç eğitim tohumu ortalamasıdır. FinRCA'da V2 modeli/eşiği korunup yeni V3 test grupları kullanıldı. V1/V2/V3 farklı test gruplarına aittir; ana ekrandaki sürümler arası tablo tek başına gelişim veya üstünlük kanıtı değildir. V3 üretime terfi ettirilmedi. [Ayrıntılı deney notları](docs/PAYABLES_MODEL_V3.md).

Mevzuat kaynağı için seçili hüküm, belge özeti ve tarih kontrolü gerekir. KİK’in [29 Haziran 2026 duyurusu](https://www.kik.gov.tr/Duyuru/826/dogrudan_temin_yontemiyle_yapilacak_alimlara_iliskin_teblig_ve_ekap_uygulamalari_hakkinda_paydas_goruslerinin_alinmasi.html), Doğrudan Temin Tebliğinin 1 Şubat 2024 tarihinde yürürlüğe girdiğini ayrıca belirtir. Duyuru bir değişiklik tebliği değildir; görüş toplama duyurusunu yeni hukuk kuralı saymıyoruz.

## Hocanın sorabileceği sorular

**“Model mi, kural mı?”** İkisi ayrı: kilitli tablosal anomali modelleri mevcut sentetik deneylerde aday seçiyor. Açıklanabilir satın alma kontrolleri miktar/ödeme/tekrar ve belge ilişkilerini hesaplıyor. LLM bu kararları öğrenilmiş hukuki doğruluk gibi yeniden adlandırmıyor.

**“Bu gerçekten RAG mi?”** Şu an serbest internet araması yapan genel bir hukuk asistanı yok. Yerel doğrulanmış resmî dosyalar, seçili metin parçaları, açık kontrol–kaynak eşlemeleri ve tarih/kapsam filtresi var. Bunu kaynak destekli sınırlı gerekçelendirme olarak anlat. Büyük ölçekli anlamsal mevzuat aramasının başarı ölçümü yapılmış sayılmaz.

**“LLM halüsinasyonu nasıl kontrol ediliyor?”** Serbest ham kayıtlar ve kullanıcı açıklamaları LLM'ye gönderilmiyor. Bulgu/olgu/kaynak atıfları tam eşleştiriliyor; desteklenmeyen atıflar ve kesin hüküm ifadeleri reddediliyor. Sayılar ayrı hesaplanan alanlarda gösteriliyor; LLM cümlesi rakam içerirse kaynak özetine dönülüyor. Bunlar mekanik kontrollerdir; sayıları yazıyla yanlış anlatma, yanlış yorum veya anlamsal hata hâlâ uzman incelemesi gerektirir.

**“Gerçek veri nerede?”** BPI 2019 gerçek açık satın alma süreç verisi; Türk hastanesi değil, ihlal etiketi yok. SynB2B/FinRCA sentetik. Yetkili, anonimleştirilmiş hastane verisi ve bağımsız uzman etiketi sonraki doğrulama aşamasıdır. Veri sayısının büyük olması bu boşluğu kapatmaz.

**“Güncel olmayan kanunu kullanabilir mi?”** İşlem tarihi için doğrulanmış sürüm yoksa güncel sürüm geçmişe taşınmıyor. Örneğin 5018 m.33'ün güncel değişiklik zinciri tamamlanmadı; bu madde LLM'ye tarihsel hukuki dayanak olarak sunulmuyor. Kaynak bütünlüğü ile somut olayda uygulanabilirliği farklıdır.

**“Özgün katkın ne?”** Savunulabilir katkı adayı: model hipotezini, ham kayıtları, hesaplanan olguları, zaman/kapsam kapılarını ve açıklama atıflarını aynı inceleme zincirinde ayırmak; eksik kanıtta çekimser kalmak; uzman değerlendirmesi için izlenebilir çıktı üretmek. Literatürde ilk olma iddiası yapılmıyor; kapsamlı literatür karşılaştırması gerekir.

## Bir sonraki deney için danışmanla karar ver

- Hedef kurum/usul ve birincil anomali aileleri önceden sabitlensin.
- Geliştirme kayıtlarından ayrı vaka seçimi ve varsa kurumsal izinler belirlensin. Model alarm listesinden seçim, bağımsız örneklem sayılmasın.
- Mümkünse iki yetkin incelemeci; asıl belge referansları, uyuşmazlık kaydı ve uzlaşma aşaması planlansın. Örneklem büyüklüğü veri/etiket erişimi ve belirsizlik hedefiyle belirlensin; rastgele bir başarı yüzdesi hedeflenmesin.
- Anomali sınıfı için yanlış alarm/kaçırma ve çekimserlik; açıklama için olgu desteği, doğru kaynak, tarih/kapsam ve eksik belge yönetimi ayrı ölçülsün.
- LLM açık/kapalı karşılaştırmasında aynı vakalar kullanılsın. İncelemeciye gösterilen içerik, model etkisi ve seçim yanlılığı kaydedilsin. Doldurulan uzman dosyası otomatik gerçek etiket veya başarı puanı sayılmasın.

---

## Tarihsel toplantı notları · önceki kapsam ve portlar

**24 Ekim · toplantıda gösterilecek güncel deney V3:** [Ana ekran](http://127.0.0.1:8768/) yeni özellik grubunu, eş temel modelleri ve güçlü eski HGB kontrolünü aynı yeni testlerde birlikte gösterir. Tekrar yakalama aynı kalibrasyon kuralındaki CatBoost temelinde %40,84 → %47,40; orijinal V2 %51,60 ve güçlü HGB %53,73. Dolayısıyla V3 genel başarı artışı diye sunulmaz. Altı yeni eğitim, 511.250 yeni test kaydı, 44 kontrol ve masaüstü tarayıcı doğrulaması tamamlandı. FinRCA modeli/eşiği korundu. [Sonuç ve sınırlar](docs/PAYABLES_MODEL_V3.md), [tez deney omurgası](docs/TEZ_DENEY_OMURGASI.md). Gerçek veri/uzman erişimi sentetik deneyin önkoşulu değildir; System 2 ve mobil çalışma yapılmadı.

**Güncel kapsam · 21 Ekim 2026:** muhasebe/finans bölümünde satıcı faturası ve ödeme mutabakatı. [Kapsam kararı ve hocaya sunulacak cümle](docs/TEZ_KAPSAMI_2026-10-21.md) bu rehberin esas aldığı belgedir.

**Çalışan ana gösterim:** [Fatura ve ödeme kontrolü](http://127.0.0.1:8768/). V2'de 21 sabit model ve 511.250 farklı yeni sentetik test kaydı var. Aynı yeni kayıtlarda SynB2B P/R **%90,87/%65,91 → %92,11/%75,70**; doğru fatura tekrarı recall **%31,98 → %51,40**. FinRCA P/R **%97,00/%98,36 → %93,20/%99,85**: yanlış alarm bedeliyle yakalama artıyor. Kaynaklar tek yüzdeye birleştirilmez. **Kabul hedefi geçilmedi; eski HGB bazı yakalama ölçütlerinde daha iyi kalıyor.** [V2 sonuç ve sınırlar](docs/PAYABLES_MODEL_V2.md), [hata tablosu](docs/PAYABLES_MODEL_V2_ERRORS.md). Önceki modeller ana sayfanın açılır tarihsel bölümlerinde korunur; mobil çalışma yapılmadı.

## Yeni ana anlatım · 5 dakika

1. **Kapsam:** bir bölüm ve bir süreç; kayda alınmış satıcı faturası ve ilgili ödeme. İlk hedefler tekrarlar, ödeme geçerliliği, bakiye farkları ve hesap/eşleşme tutarsızlıklarıdır.
2. **Veri:** SynB2B işlem geçmişi deneyini ve FinRCA mutabakat deneyini ayrı tanıtın. İkisi sentetiktir. BPI 2019 yalnız yardımcı gerçek süreç örneğidir; farklı görevlerin başarı yüzdeleri birleştirilmez.
3. **Model ve kanıt:** SynB2B'de önce “V1'e göre türü düzeltilenler”, sonra “V1'e göre türü bozulanlar” veya kaçırılanlar filtresini açın. FinRCA'ya geçip bir kanıt paketi gösterin. Modelin tahmini, eski modelin tahmini ve yayıncı değerlendirme etiketi ayrı sütunlardadır; doğru cevap pakete verilmez. Bir normal yanlış alarmı da inceleyin. Sayısal katkılar kök neden veya hukuki gerekçe değildir.
4. **Sınır:** FinRCA'da başlangıç kaydı verilmiş vaka sınıflandırmasını tam kayıt taramasından ayırın. %5 kapasitede 113/2.250 vaka incelenebilir; 700 hedefin en fazla %16,14'ü bulunabilir. Sentetik sonuçları gerçek işletme başarısı veya hukuki ihlal olarak sunmayın. Gerçek veri ve uzman erişimi ilk sentetik deneyin önkoşulu değildir.
5. **System 2 ve devam:** LLM anlamlandırması, eksik kanıtı belirtme ve resmi VUK/KDV/MASAK kaynaklarıyla gerekçelendirme ikinci aşamadır; henüz çalıştırılmadı. [Aktarım sözleşmesi](docs/SYSTEM1_SYSTEM2_CONTRACT.md) hazırdır. Kaynak doğruluğu ile hukuki geçerlilik ayrı değerlendirilir. Sonraki genişleme TTK/KGK/TMS-TFRS, ardından gerekirse KVKK ve diğer süreçlerdir.

Ana anlatımda satış, kart, üretim ve ihale deneylerinin tamamını açmayın. Hoca sorarsa bunları ayrı yardımcı araştırma olarak gösterin.

## Önceki toplantı akışları · tarihsel kayıt

Aşağıdaki “güncel ana gösterim”, “önce bu iki ekran” ve benzeri öncelikler eski toplantılara aittir; yukarıdaki yeni akışın yerine geçmez.

Yeni karşılaştırma: [V3 fiyat modelleri ve uzman değerlendirme akışı](SALES_PRICE_CONTEXT_V3.md). %1 bütçede iki kat fiyat ailesi 0/80 kaldı; bu başarısızlığı ve bütçe/inceleme yükü farkını açıkça gösterin. V2 ana gösterim korunur.

**Güncel ana gösterim:** [Satış faturaları](http://127.0.0.1:8000/satis-faturalari). [Satış pilotu yöntem ve toplantı akışını](SALES_INVOICE_PILOT.md) izleyin: gerçek şirket fatura satırları → bir inceleme bulgusu → geçmiş ürün referansı ve kaynak kalemi → ayrı kontrollü değişiklik deneyi → kaçırılan iki kat fiyat değişimi → gerçek uzman etiketi ihtiyacı. Kaynak perakendecidir; fabrika, mali fiş görüntüsü veya Türk KDV verisi değildir.

Aşağıdaki ERPsim ve ödeme gösterimleri önceki karşılaştırmalardır; satış faturası başarısına eklenmez.

## Son eklenen gerçek işlem karşılaştırması · IEEE-CIS

[IEEE v1](http://127.0.0.1:8000/ieee-cis?version=v1) ve [bağlam geliştirmesi v2](http://127.0.0.1:8000/ieee-cis?version=v2): 590.540 gerçek Vesta e-ticaret işlemi, 20.663 yayıncı sahtecilik etiketi. İlk 120 gün eğitim, sonraki 30 gün doğrulama, kalan 92.427 işlem değerlendirme. Ödeme sahteciliğidir; ERP veya Türk mevzuatı başarısı değildir.

V1 ana politika %74,97 precision / %39,62 recall verdi. Eğitimden öğrenilmiş işlem bağlamı ve daha güçlü modellerle v2 %71,38 precision / %53,87 recall verdi: **458 ek pozitif**, **269 ek yanlış alarm**. V2 görülen dönem üzerinde geliştirmedir; bağımsız kör test denmez. Yüksek recall modunda %85,56 yakalama, %15,55 precision ve 14.931 yanlış alarm vardır; yalnız recall'ı gösterip bedeli gizlemeyin. Her iki %90 hedefi henüz birlikte karşılanmadı.

Akış: önce sürüm kapsamını okuyun, üç politika kartını karşılaştırın, bir TP/FP/FN işlem açın, bileşen katkılarını inceleyin. Ortalama/maksimum için tek bir SHAP toplamı olmadığına dikkat edin. [Yöntem/sonuç](IEEE_RECALL_EXPERIMENTS.md).

## 15 Ekim 2026 güncellemesi · önce bu iki ekran

1. [ERP grup doğrulaması](http://127.0.0.1:8000/grup-dogrulama): benzer belgelerin karşı tarafa sızmasını engelleyen üç dış/iki iç katlı yöntem. 40 model tamamlandı. Ana sonuç **9 TP / 21 FP / 9 FN**, precision **%30**, recall **%50**. Yalnız 18 pozitif belge bulunduğunu ve bunun daha fazla bağımsız etiket ihtiyacını gösterdiğini söyleyin. Sonra bir TP, bir FP ve bir FN belgesini kaynak ve model katkılarıyla açın.
2. [Gerçek kart işlemleri](http://127.0.0.1:8000/kart-odemeleri): 284.807 gerçek işlem ve 492 yayıncı sahtecilik etiketi. İlk 24 saat eğitim, sonraki 12 saat doğrulama, kalan dönem test. Doğrulamada seçilmiş XGBoost testte **81 TP / 10 FP / 34 FN**, precision **%89,01**, recall **%70,43** verdi. Bu ayrı ödeme sahteciliği karşılaştırmasıdır; ERP/mevzuat başarısı diye sunmayın. Bir yanlış alarm ve kaçırılan işlemi gösterin.

Her iki %90 hedefinin henüz birlikte karşılanmadığını açıkça belirtin. Kart testinden sonra eşik/model değiştirilmedi; test artık yeni araştırmalar için kör değildir. System 2 bu gösterimde yoktur. Toplantıdaki somut talep: ERP muhasebe kapsamını koruyarak yeni dönemden bağımsız pozitif belge ve uzman etiketi sağlanması. [Doğrulama kaydı](VALIDATION_2026-10-15_GROUPED_PAYMENT.md).

Aşağıdaki akış önceki V4 çalışmasının tarihsel gösterimidir; yeni sıkı grup değerlendirmesiyle aynı protokol değildir.

## Açılış

Toplantı ekranı: <http://127.0.0.1:8000/hoca-demo?version=v4>

Tam rapor: <http://127.0.0.1:8000/etiketli-erpsim?version=v4>

Sunucu çalışmıyorsa depo kök dizininde `.\run_web.ps1` komutunu çalıştırın. Arayüzün yeniden derlenmesi gerekiyorsa `.\run_web.ps1 -Rebuild` kullanın. Bu komut modeli eğitmez; v4 çıktılarının ve bağımlılıkların önceden hazır olması gerekir.

## Akış

### 0:00–1:15 · Kapsamı sabitleyin

Şöyle başlayın: “Bu gösterim, SAP ERPsim GAME simülasyonunda tamamlanmış muhasebe belgelerine bakıyor. Yayıncının senaryo etiketlerini referans alıyoruz. Gerçek bir şirketin hile durumunu veya Türk mevzuatına uyumu ölçmüyoruz.”

Toplam 200.629 kaynak satırı üç bölümden geliyor: geliştirme OOF için 108.545 satır, daha önce görülmüş `fraud_3` stres koşusu için 37.407 satır ve negatif `normal_1` stres koşusu için 54.677 satır. Geliştirme bölümü belge bazında üç fold ile değerlendirilir. Fold'lar aynı simülasyon koşularındaki belgeleri böler; üç ayrı şirket veya dönem anlamına gelmez.

### 1:15–2:45 · OOF ölçümünü stres koşusundan ayırın

Seçili model `four_max`; v2 ve v3'teki dört sabit model skorunun maksimum birleşimidir. OOF geliştirmede sonucu **13 TP, 12 FP, 5 FN**, precision **%52,0**, recall **%72,22** ve average precision (AP) **0,47024** oldu.

`promotion_eligible=true` rapordaki geliştirme kapısına ilişkindir: seçilen modelin OOF F1, AP ve TP sayısının önceki `oldadvanced` OOF seçimini geçmesi. Bu sonuç, precision ve recall'ın ikisinin de %90 eşiğine ulaştığı anlamına gelmez; bu hedef karşılanmadı. Ayrıca üretime uygunluk ya da gerçek şirket başarısı göstermez.

`fraud_3`, önceki çalışmada görülmüş bir koşudur ve burada yeniden kullanılmış stres karşılaştırmasıdır; kör test değildir. `four_max` bu koşuda **7 TP, 2 FP, 7 FN**, precision **%77,78**, recall **%50** ve AP **0,71235** verdi. Bu sayılar OOF geliştirme sonuçlarının yerine geçmez.

Negatif `normal_1` koşusunda seçili model 17.087 negatif simülasyon belgesinde 3 FP üretti. Pozitif belge olmadığı için bu koşuda recall ölçülmez. Bu sayı da başka şirketlerdeki yanlış alarm sıklığını tahmin etmez.

### 2:45–4:15 · Bir TP belgesini kaynağına kadar izleyin

TP filtresini seçip ilk örneklerden birini açın. Önce üstteki birleşik model kararını ve yayıncı etiketini ayrı gösterin. Skor, eşik ve alarm; simülasyon referans etiketinden farklı şeylerdir.

“Birleşimi oluşturan model skorları” bölümünde dört bileşenin skoruna, maksimumda katkı verip vermediğine ve kendi v2/v3 eşiğiyle verdiği alarma bakın. Bileşenin kendi eşiği ve bayrağı, birleşik `four_max` kararından ayrıdır. Ardından katkı veren kaynak satırlarını ve gerçek sütunları açın. Girdi ve skor izlenebilirliği nedensel açıklama veya hukuki gerekçe değildir. Belge alarmı belgedeki bütün satırların şüpheli olduğu anlamına da gelmez.

### 4:15–5:15 · FP ile inceleme yükünü konuşun

FP filtresinden bir belge açın. Söyleyin: “Bu, model alarmının yayıncı simülasyon etiketindeki negatif belgeyle uyuşmadığı bir örnek. Gerçek bir denetimde bunun nasıl ele alınacağını bu simülasyon tek başına söylemez.” Normal koşusundaki üç FP'yi de hatırlatın; sınırlı bir negatif stres ölçümüdür.

### 5:15–6:15 · FN ile sınırı gösterin

FN filtresinde seçili bir örneği açın. `fraud_3` içindeki yedi pozitif belge kaçırıldı. Bu, tek başına belirli bir hile türünü tanımama veya gerçek vakayı kaçırma iddiası değildir; burada yalnızca bu yeniden kullanılan simülasyon koşusundaki belge sonuçlarını gösterir.

### 6:15–7:15 · v3 karşılaştırmasını dar tutun

Sürüm düğmelerinden v3'e geçin. v3'ün seçili modeli `doc_source_cb`; `fraud_3` sayımları yine 7 TP, 2 FP, 7 FN'dir. Precision %77,78 ve recall %50 olarak aynı kalırken AP **0,55324**'ten v4'te **0,71235**'e çıktı.

Şöyle çerçeveleyin: “Aynı yeniden kullanılan stres koşusunda, bu iki seçilmiş sürümün AP değerleri farklı. Bu tek farkı genel veya her ölçütte bir iyileşme diye sunmuyoruz; bağımsız kör doğrulama da değil.” Sonra v4'e dönüp toplantıyı yeni, bağımsız şirket verisi veya kör uzman değerlendirmesinin sonraki doğrulama adımı olduğunu söyleyerek kapatın.

## İsteğe bağlı ek · v5 skor açıklaması ve yöntem denetimi

Ana sunumdan sonra <http://127.0.0.1:8000/hoca-demo?version=v5> adresini açabilirsiniz. Beş sabit CatBoost/LightGBM/XGBoost adayı toplam 20 sınıflandırıcıyla karşılaştırıldı. Geliştirmede seçilen v5'in stres sonucu **7 TP / 4 FP / 7 FN**, precision **%63,64**, recall **%50** oldu. Geliştirme kapısı geçilmedi; v4 ana gösterim olarak korundu. Bu bölüm yeni bir doğruluk iyileşmesi iddiası değildir.

Bir belge açıp “Model katkıları (TreeSHAP)” bölümünü gösterin. Başlangıç değeri ve özellik katkıları modelin ham skorunu yeniden oluşturur; ham skorun sigmoid dönüşümü ekrandaki model skoruyla doğrulanır. Katkılar neden sonuç ilişkisi, mevzuat ihlali veya kalibre edilmiş hile olasılığı değildir. Kaynak satırları ve 412 girdi alanı ayrıca incelenebilir.

Yöntem denetiminde, nihai v3 referansına göre eşit girdili **2.724 grubun** katlar arasında dağıldığı görüldü; bu gruplarda **11.940 belge**, biri iki pozitif belge içeren bir pozitif grup var. Katlara özgü referanslar farklı olduğundan bu, her katın girdilerinin birebir aynı olduğunun kanıtı değildir. Mevcut OOF sonuçlarına olası benzerlik etkisini gösteren bir tanıdır. Sonraki deneyde etiketlerden bağımsız ham işlem imzalarıyla grupları ayırmak ve referansları yalnız eğitim tarafında kurmak gerekir.

Yöntem ve tüm adaylar: [ERP_SIM_LEARNERS_V5.md](ERP_SIM_LEARNERS_V5.md). Tam doğrulama kaydı: [VALIDATION_2026-10-15_V5.md](VALIDATION_2026-10-15_V5.md).

## Muhtemel sorular

**Etiket hileyi doğruluyor mu?** Hayır. SAP ERPsim yayıncısının simülasyon senaryosu etiketidir; gerçek şirket, uzman veya hukuki doğrulama değildir.

**`fraud_3` test seti mi?** Önceden görülmüş ve yeniden kullanılmış stres koşusu. Kör veya bağımsız test değildir.

**Skor hile olasılığı mı?** Hayır. Kalibre edilmiş olasılık değildir. Fusion skorları sabit ortalama veya maksimum kuralıyla birleştirilir; öğrenilmiş ağırlık yoktur.

**Bileşenin eşiği neden üstteki alarmdan farklı?** Her bileşen kendi v2/v3 model eşiği ve kararını taşır. Üstteki alarm, birleşik modelin skorunun kendi eşiğiyle karşılaştırılmasıdır.

**Model neden `four_max` oldu?** Seçim geliştirme OOF sonuçlarına ve önceden tanımlı sabit aday ailesine dayanır. `fraud_3` ve `normal_1` stres sonuçları model seçimi için kullanılmaz.

**LLM veya uzman kararı var mı?** Hayır. Bu raporda System 2 kullanılmadı; gösterilen karar dondurulmuş model skorları ve eşiklerinden gelir. Uzman incelemesi ya da mevzuat yorumu içermez.

**Sonraki güvenilir adım ne?** Model seçimi dışında tutulmuş yeni ve bağımsız etiketli veri ya da önceden belirlenmiş protokolle kör uzman değerlendirmesi.
