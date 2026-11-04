# Ana çalışma · satıcı faturası ve ödeme kontrolü

**28 Ekim · kontrollü System 2 çalışması:** Güçlendirilmiş sistem komutu ve ilişkili kanıt katkısını ortak kayıtlar/ortak doğrulayıcıyla ayıran yeni deney eklendi. Yerel model ve ücretsiz EVREN için üç koşul; başarısız yanıtlar ölçümde kalır. Mevcut alarmlar korunur ve araştırma sonuçları temel modele otomatik uygulanmaz. [Deney yöntemi](system2_controlled/YONTEM_20261028.md). Anomali açıklamalarının insan açısından doğruluğu ayrı değerlendirme gerektirir.

**24 Ekim · güncel System 1 deneyi V3:** Aynı 360.000 SynB2B eğitim kaydı, sıra, etiket, ağırlık ve model ayarları doğrulandı; 16 ek geçmiş göstergesi iki öğrenici/üç tohumla sınandı. Yeni 511.250 test kaydında CatBoost tekrar recall aynı kalibrasyon temelinde %40,84 → %47,40 oldu; orijinal V2 %51,60 ve güçlü V1 HGB %53,73 ile daha yüksek kaldı. CatBoost tekrar AP farkı belirsiz; HGB farkı koşullu +1,92 puan. Genel kabul sağlanmadı; bütün kollar korunur. FinRCA modeli/eşiği aynıdır. [V3 raporu](PAYABLES_MODEL_V3.md), [plan](PAYABLES_MODEL_V3_PLAN.md), [deney omurgası](TEZ_DENEY_OMURGASI.md). System 2 sonraki aşama, mobil kapsam dışıdır.

**Güncel System 1 V2:** 21 sabit model ve 511.250 farklı yeni sentetik test kaydı. Aynı testlerde SynB2B P/R **%90,87/%65,91 → %92,11/%75,70**, doğru fatura tekrarı recall **%31,98 → %51,40**. FinRCA **%97,00/%98,36 → %93,20/%99,85**. Kabul hedefi geçilmedi; eski HGB bazı yakalama ölçütlerinde daha iyi. Masaüstünde kazanım/kayıp ve tür düzeltme filtreleri, kanıt paketi, hata tablosu ve tez şekilleri hazır; mobil çalışma yapılmadı. [V2 sonuçlar](PAYABLES_MODEL_V2.md), [hata analizi](PAYABLES_MODEL_V2_ERRORS.md), [deney omurgası](TEZ_DENEY_OMURGASI.md).

**Uygulama durumu · 21 Ekim, yeni model:** dokuz sabit eğitim ve 204.500 farklı yeni sentetik test kaydında System 1 tespit/tür tahmini tamamlandı. İlişkili CatBoost SynB2B **P %90,68 / R %66,50**, FinRCA **P %96,48 / R %98,31** verdi. Fatura tekrarı zayıflığı ve HGB'ye karşı **−1,43 puan AP farkı** nedeniyle kabul hedefi geçilmedi. Yeni sonuçlar ve yayıncı cevabı içermeyen System 2 paketi ana ekrandadır; LLM anlamlandırması ikinci aşamadadır. Gerçek veri veya uzman erişimi ilk sentetik deneyin önkoşulu değildir. [Yeni model raporu](PAYABLES_MODEL_V1.md), [System 1–2 sözleşmesi](SYSTEM1_SYSTEM2_CONTRACT.md). Önceki [V1 kapsam ayrımı](PAYABLES_PILOT_V1.md) açılır tarihsel bölümde korunur.

**21 Ekim 2026 kapsam kararı:** ana araştırma muhasebe/finans bölümünde satıcı faturası ve ödeme mutabakatına odaklanır. SynB2B ve FinRCA bu dar süreçte ayrı etiketli deneyler olarak kullanılır; satış, ihale ve genel benchmark sonuçları yardımcı araştırmadır. VUK/KDV/MASAK ilk mevzuat kaynaklarıdır; eksik alanlar veya uygulanabilirlik doğrulanmadan hukuki uygunluk sonucu üretilmez.

[Güncel tez kapsamı ve sıradaki iş paketleri](TEZ_KAPSAMI_2026-10-21.md), [toplantı rehberi](../HOCA_TOPLANTI_REHBERI.md). Önceki teknik araştırmalar [ortak finans V3](JOINT_FINANCE_V3.md), [tam kayıt taraması](FINRCA_DISCOVERY_V1.md) ve [ikinci geliştirme turunda](RESEARCH_PHASE2_2026-10-21.md) kayıtlıdır; bunlar yeni modelden ayrı deneylerdir. Eski ağırlıklar korunur.

## Önceki öncelikler ve deney sonuçları

Aşağıdaki “güncel”, “öncelik” ve “ana çalışma” ifadeleri kendi deney tarihlerine aittir. Yeni araştırma kapsamı için yukarıdaki 21 Ekim kararı esas alınır.

**18 Ekim · satış denetimi V2:** miktara bağlı birim tutar bağlamı, seyrek ürün dağılımları ve eğitim içinde temsilci ayrımlı model seçimi eklendi. Ana aile Ağırlıklı dağılım CatBoost: aynı2.442 raporda üç tohum ortalama **precision %84,61 / recall %88,54 / F1 %86,49 / AP %92,75**. Birlikte%90 hedefi sağlanmadı. **Bu V1’de görülmüş test üzerinde geliştirme karşılaştırmasıdır; yeni kör test değildir.** Yeni yakalanan/kaçırılanlar ve ek/giderilen yanlış alarmlar ayrı gösterilir; ilk koşunun gerçek model katkıları doğrulanır. [V2 raporu](SALES_AUDIT_V2.md), [V2 ekranı](http://127.0.0.1:8000/satis-denetimi?version=v2). V1 ağırlıkları ve sonucu korunur.

**Terfi kararı:** V1 varsayılan kaldı. V2’de recall yükseldi, precision ve AP düştü; bu genel üstünlük olarak sunulmaz.

**Güncel öncelik · 18 Ekim:** kullanıcının satış departmanında ölçüm isteği için yayıncı denetim etiketli DMwR2 sales deneyi tamamlandı. Ayrı temsilcilerden 2.442 rapor / 253 pozitif testte ana precision/recall **%86,68/%85,64**; yüksek recall noktası **%67,93/%94,60**. Birlikte %90 hedefi sağlanmadı. Şirket/kaynak ve denetim yöntemi açıklanmıyor; bütün şirket geneline veya bilinmeyen etiketlere sonuç taşınmaz. [Güncel satış raporu](SALES_AUDIT_V1.md), [gösterim ekranı](http://127.0.0.1:8000/satis-denetimi). Önceki SynB2B fatura deneyi ve genel benchmark çalışmaları aşağıda ayrı korunur; başarı oranları birleştirilmez.

## Önceki satıcı fatura profili

**Karar:** uzman etiketleyici bulunmadığı için ana başarı ölçümü hazır etiketli SynB2B verisindedir. Güncel model V3'tür; BPI 2019 ek süreç demosudur. Ana arayüz yalnız Sonuçlar, İşlem inceleme ve Fatura denemesi sayfalarından oluşur.

**Araştırma sorusu:** satıcı fatura/işlem kayıtlarında tutar, vade, hesap ve önceki işlem ilişkileri kullanılarak yayıncının enjekte ettiği anomaliler, yanlış alarm yüküyle birlikte ne kadar iyi bulunabiliyor?

## Veri ve kapsam

[SynB2B-Fraud · yayıncı kaydı](https://zenodo.org/records/21668281), tamamen sentetik B2B ödeme ağıdır. Orijinal yayımlanan dosyada 100.000 işlem, 1.500 pozitif ve beş senaryo bulunur. `fraud_injected` normal/enjekte ayrımını, `fraud_topology` senaryo türünü verir. Kendi modelimizin alarmını doğru etiket kabul etmeyiz. Etiketler tahmin girdisi değildir.

İşlem tarihi, alıcı, satıcı, fatura kimliği, tutar, vade ve hesap alanları vardır. Değerlendirme birimi **işlem kaydıdır**; tam fatura belgesi veya bağımsız hile vakası değildir. Fatura kalemleri, PDF/OCR, sipariş, mal kabul, sevkiyat, Türk mevzuatı ve uçtan uca P2P kontrolü bu model deneyinde ölçülmez.

Ana senaryolar: yeni satıcı işlem patlaması, yakın tutarlı tekrar faturalar, vade değişikliği, ortak hesaplı satıcı ağı ve hesap yönlendirmesi. Bunlar üreticinin senaryo etiketleridir; gerçek hile/ihlal doğrulaması değildir.

## Tek ana sonuç

V3, orijinal ilk 60.000 eğitim kaydına üç ayrı üretilmiş ağı ekledi: 360.000 eğitim kaydı / 4.995 pozitif. İki başka ağda 200.000 kayıt / 3.000 pozitif ile kalibrasyon yapıldı. Model ve eşik seçilip dondurulduktan sonra beş farklı test tohumunda 100.000'er kayıt ve etiket oluşturuldu. Bütün ağlar aynı yayıncının sabit üreticisindendir; gerçek şirket veya farklı üretici değildir.

**500.000 yeni sentetik işlem / 7.500 pozitif**, bütün normal kayıtlar dahil ve her ağda boş geçmişten başlanarak:

- Precision **%90,37**, recall **%93,48**.
- **7.011 TP / 747 FP / 489 FN / 491.753 TN**.
- Aynı kayıtlarda V2'ye göre **net 487 ek pozitif ve 238 ek yanlış alarm**. V2 P/R=%92,76/%86,99.
- Yakın tutarlı tekrar recall'u **%58,80 → %78,27**; 1.500 pozitifin 326'sı hâlâ kaçırıldı.

Birleşik sonuçta her iki %90 hedefi sağlandı; **iki test ağında precision %90'ın altında** (%89,99 ve %89,51). Bu üretime veya gerçek şirkete genelleme kanıtı değildir. Önceki V2'nin farklı beş ağdaki %93/%87,71 sonucu ve görülmüş 20.000 kaydı bu karşılaştırmanın paydası değildir. Yeni beş ağ artık görülmüştür; sonraki ayarlarda kör test diye yeniden kullanılamaz.

## Toplantı sonrası ek araştırma · 17 Ekim

**Sonraki doğrulama · 18 Ekim:** daha önce kullanılmayan Ionosphere, optdigits, pendigits ve SpamBase kaynaklarında plan eğitimden önce sabitlendi. Ana politika yalnız eğitimde seçilen tek üyedir. SpamBase precision/recall %96,53/%90,01; pendigits %100/%94,33; optdigits %100/%86,67; Ionosphere %83,53/%96,49. Genel üstünlük eşiği sağlanmadı: en güçlü yeniden çalıştırılan varsayılanlara karşı eşit ağırlıklı AP farkı −0,94 puan, koşullu %95 aralık −2,32…−0,10. Aynı test kayıtları üç model tohumu arasında tekrar kullanılır; kayıtlar toplanmaz. [Bütün sonuçlar ve sınırlamalar](PROSPECTIVE_BENCHMARK_V1.md). Bu testler ilk değerlendirmeden sonra artık görülmüştür.

**18 Ekim güncellemesi:** güçlü model/ablation kontrolü tamamlandı. Ayrı eşik doğrulamasıyla PageBlocks precision/recall %83,42/%94,12, Wilt %85,55/%93,07; fault %61,69/%88,61. fault'ta stacking AP %82,56, eğitimde seçilen ExtraTrees %82,71: daha güçlü tek üyeye karşı üstünlük yok. Bu yeni eğitim-doğrulama düzeninde, önceden görülmüş testlerle yapılan geliştirme kontrolüdür; aşağıdaki V1 sayılarıyla doğrudan kıyaslanmaz. [Bütün yöntemler, maliyet ve belirsizlik](BENCHMARK_CONTROLS_V1.md). fault'un etiketi Other_Faults sınıfıdır; negatifler de başka kusur türleridir. [Kaynak denetimi](FAULT_LABEL_AUDIT.md).

**Öncelik artık genel benchmark'ta literatürle aynı rejimde karşılaştırma.** Hastane çalışması ek pilot olarak korunur. Yeni ADBench tam etiketli deneyinde birincil hedef fault, diğer iki veri keşifsel kontrol olarak testten önce sabitlendi. Aynı ayrımlarda beş temel model yeniden eğitildi. CatBoost AP %83,70 ile en güçlü temel yöntem oldu; sabit grup cross-fit stacking **%87,11** verdi. Artış **+3,41 puan**, koşullu grup bootstrap %95 aralığı **+1,96…+4,54**; üç tohum farkı da olumlu. Tekrar grupları ayrılan kontrolde de AP %81,00→%83,90. PageBlocks kazanç sağlamadı; Wilt artışı belirsiz. AP, recall veya accuracy değildir. Model etiketleri kullanır, daha çok hesap yapar ve standart stacking kullanır; yeni algoritma/evrensel üstünlük iddiası yoktur. [Protokol ve ayrıntılar](LITERATURE_BENCHMARK_V1.md).

[Veri karşılaştırmaları](http://127.0.0.1:8000/karsilastirmalar) ayrı araştırma sayfasıdır. Gerçek BidCorpus uzman etiketli ihale risk metinlerinde aynı 182 test belgesinde micro F1 %84,71→%88,89, micro recall %87,80→%93,66 elde edildi. Bu, aynı deneydeki kelime temel modeline göre iyileşmedir; makaledeki beş kat sonucunu geçtiğimiz veya kesinleşmiş hile bulduğumuz anlamına gelmez. Beş genel veri setindeki etiketsiz eğitim birleşimi başarısız oldu ve değiştirilmeden raporlandı. Gerçek NHS duyurularında334 aktif award'dan123'ü puanlandı;3 aday için doğruluk etiketi yoktur. [Araştırma kaynakları ve kararlar](../DATASET_RESEARCH_2026-10-17.md).

## Mevcut diğer ekranların yeri

- **BPI 2019 / Gerçek veri:** gerçek satın alma logunda kaynak olay ve süreç sapması gösterimi. Etiket yok; ana başarı ölçümü değil.
- **Etiketli SAP deneyi:** dış yayıncı etiketli SAP IDES satın alma simülasyonu. Alan yakınlığı için karşılaştırma; önceki ayrılmış testte muhasebe P/R %27,75/%41,41, değişiklik %46,24/%56,58. Yüksek başarı iddiası yok. [Kaynak ve etiket tanımı](https://github.com/JSch25/SAP-ERP-Fraud-Data/wiki/SAP-ERP-Data-Sets).
- **50 faturalık kural uygunluğu / canlı form:** temel aritmetik, mükerrerlik ve sağlanan sipariş/mal kabul alanlarında iş kuralı gösterimi. 50 örnek üzerinde geliştirilmiş sonuç bağımsız model testi değildir; canlı formdan P/R üretilmez.
- Önceki kart, ERPsim ve gerçek satış çalışmaları araştırma kaydıdır; ana fatura başarısına eklenmez.

## Hocaya tek gösterim

[Sonuçlar](http://127.0.0.1:8000/) açılır. Önce 500.000 kayıt sonucu, sonra [İşlem inceleme](http://127.0.0.1:8000/synb2b-inceleme) sayfasında T2 filtresiyle yakalanan ve kaçırılan kayıtlar ile önceki benzer fatura gösterilir. Liste bu beş yeni test ağının bütün 500.000 kaydını içerir; kimlik başındaki tohum ağları ayırır. [Fatura denemesi](http://127.0.0.1:8000/fatura-denemesi) temel toplam hatasını gösteren ayrı öğretici formdur.

> “İlk aşamayı satıcı fatura/işlem anomalileriyle sınırlandırdık. Uzman etiketleyicimiz olmadığı için yayıncı etiketli sentetik veride çalışıyoruz. Ayrı eğitim ve kalibrasyondan sonra modeli dondurup oluşturduğumuz 500 bin yeni kayıtta %90,37 precision ve %93,48 recall elde ettik. Aynı kayıtlarda önceki modele göre net 487 ek pozitif bulduk, 238 ek yanlış alarm oluştu. Yanlış alarmlar ve kaçırmalar kaynak kayıtlarıyla incelenebilir. Bu sonuç gerçek şirket veya bütün satın alma zinciri başarısı değildir.”

## Sonraki geliştirme

Öncelik yeni ekran veya LLM eklemek değil, en zayıf tekrar senaryosunun doğru ayrımıdır. Eğitim/kalibrasyon içinde grup ve zaman ayrımlarını koruyarak aday geliştirilir; seçilen model/eşik dondurulduktan sonra önceki sonuçlarda kullanılmamış değerlendirme hazırlanır. Yüksek recall, precision ve yanlış alarm sayısı birlikte raporlanır. BPI adayları, model tahminleri veya LLM yanıtları doğruluk etiketi olarak kullanılmaz.

Tam protokol, kaynak/kod özetleri ve tekrar üretim komutları: [SynB2B V3](SYNB2B_AUGMENTATION_V3.md). Toplantıda bu sayfa ve sade ana ekran yeterlidir; eski deneylerin tamamını anlatmak gerekmez.
