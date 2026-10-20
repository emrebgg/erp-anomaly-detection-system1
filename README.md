# System 1 · etiketli satıcı fatura/işlem anomalileri

**20 Ekim · yeni ortak model V2:** aynı eğitim koşullarında banka/benzer fatura geçmişini ekledik. **306.750 yeni sentetik kaydın altı grubunda precision ve recall ≥%90 hedefi sağlandı.** SynB2B ortalaması **P %90,25 / R %92,16**; aynı yeni kayıtlardaki V1 recall **%84,27**. Kaçırmalar **708 → 353**, yanlış alarmlar **405 → 448**. FinRCA satın alma/ödeme vakaları **P %96,67 / R %98,71**. Aynı girdili güçlü HGB, SynB2B'de **R %93,29** ile hâlâ daha iyi; genel AP üstünlüğü sağlanmadı. LLM'siz 232 model katkısı, kaynak kayıtlar, geçmiş fatura referansları ve hem kazanım hem kayıp filtreleri eklendi. **İki kaynak sentetik; FinRCA başlangıç kaydı verilen vaka görevi. Gerçek şirket veya bütün ERP başarısı değil.** [Sonuçlar ve toplantı akışı](docs/JOINT_FINANCE_V2.md), [çalışan karşılaştırma](http://127.0.0.1:8000/karsilastirmalar). Önceki üretim modeli korunur.

**20 Ekim · ilişkilerle ortak finans modeli:** tek CatBoost adayı, aynı 159 girdi ve bütün kaynaklarda tek eşikle yeni test edildi. Eğitim: 360.000 SynB2B işlemi + 6.750 FinRCA vakası. **6.750 yeni FinRCA vakasında ortalama precision %96,37 / recall %98,42; 4.429 TP,167 FP,71 FN.** Sipariş/fatura/ödeme/onay/muhasebe/banka ilişkileriyle bütün15 etiketli hata ailesi skorlanır. Model yalnız alarm verir; tür adları yayıncı etiketidir. **SynB2B'de P %91,17 / R %82,89; altı grupta birlikte %90 hedefi geçilmedi.** Aynı girdili güçlü HGB'ye karşı AP farkı −0,56 puan; üstünlük hedefi de sağlanmadı, mevcut V3 korunuyor. Kaynak başlangıç kaydı, para birimi,159 gerçek TreeSHAP katkısı ve yanlış alarm/kaçırılan filtreleri LLM olmadan görülebilir. **İki kaynak da sentetik; koşullu vaka görevi, gerçek şirket veya sıfırdan aktarım başarısı değil.** [Bütün sonuçlar, modeller, sınırlar ve üç dakikalık toplantı akışı](docs/JOINT_FINANCE_V1.md), [yeni gösterim](http://127.0.0.1:8000/karsilastirmalar).

**20 Ekim · bir kez eğitilen tek modelle kaynaklar arası test:** ortak fatura sözleşmesi ve aynı 41 göstergeyle, yalnız SynB2B'de eğitilmiş bir CatBoost dosyası/tek eşik altı yeni sentetik grupta değişmeden çalıştırıldı. **300.000 yeni SynB2B işleminde P %90,27–91,27 / R %86,60–88,53**; farklı üretici FinRCA'nın **6.750 vakasında**, skorlanabilen faturalarda **P %54,64–69,23 / R %8,83–16,50**. Ödeme/onay/muhasebe/banka başlangıçlı vakalara karar verilmedi; bunlar normal sayılmadı. Bütün pozitiflerde tespit yalnız **%3,53–6,60**. **Aktarım koşulu başarısız; mevcut V3 korunuyor.** İki kaynağın etiket anlamı farklıdır; gerçek şirket genellemesi veya SOTA iddiası yoktur. Aynı ağırlıklarla yeniden eğitimsiz JSON çıkarımı ve 41 gerçek TreeSHAP katkılı işlem açıklaması eklendi. Projedeki önceki veri setlerine özel modeller korunur. [Yöntem, bütün sonuçlar, sınırlamalar ve sonraki adım](docs/PORTABLE_INVOICE_TRANSFER.md), [aynı modelin altı grubu ve işlem kuyruğu](http://127.0.0.1:8000/karsilastirmalar).

**20 Ekim · yeni veri setiyle gerçek deney:** FinRCA'nın 14 tablosu ve 2.250 **sentetik, etiketli mutabakat vakası** üzerinde, aynı 147 girdide 22 adaylı yayıncı ML araması ve dört CatBoost adayı karşılaştırıldı. Üç tohum ortalaması ana testte temel model **precision %96,64 / recall %97,63**, CatBoost **%88,94 / %99,89** verdi. **Recall artarken yanlış alarmlar arttı; macro F1 farkı −3,46 puan, +1 puan hedefi geçilmedi.** Ayrı challenge da raporlandı; ana üretim modeli korunuyor. Vakayı açınca LLM olmadan 147 katkının hesap doğrulaması ve kayıt göstergeleri görülür. Ayrıca gerçek Avrupa satın alma dosyası bağımsız sayıldı: **3.861.477 ham kayıt / 18.807 etiketli satır**; bu kaynakta henüz model eğitilmedi. [Deney ve sınırlar](docs/FINRCA_COMPARISON.md), [yeni veri kaynaklarının kullanılabilirliği](DATASET_RESEARCH_2026-10-20.md), [çalışan ekran](http://127.0.0.1:8000/karsilastirmalar).

**18 Ekim · bağımsız eşik ayarlı üç öğrenici:** aynı 74 geçmiş girdisinde CatBoost/LGBM/XGB karşılaştırıldı; aile 200.000 geliştirme işleminde seçildi, eşikler 200.000 **ayrı yeni işlemde** donduruldu, ardından 300.000 başka yeni sentetik işlemle test edildi. Önceden seçilen **CatBoost ana profilde precision %93,47 / recall %91,42 / AP %98,21** verdi; üç ağın her birinde ortalama P/R %90 üzerinde. Yüksek recall profilinde **precision %88,29 / recall %95,08**; T2 recall sırasıyla %69,11 ve %83,96. **LGBM/XGB bu kayıtlı ayarlarda kontrolü aşmadı; yeni öğrenici üstünlüğü hipotezi başarısız.** Araştırma profilleri ana V3 eşiğini değiştirmez. Aynı üreticiden sentetik veridir; gerçek satış departmanı başarısı değildir. [Protokol ve bütün aileler](docs/LEARNER_BENCHMARK.md), [iki profile bağlı işlem kuyruğu ve üç modelin LLM'siz açıklaması](http://127.0.0.1:8000/karsilastirmalar). Önceki tekrar deneyleri ekranda açılır arşive alındı.

**18 Ekim · eşit eğitim bütçeli yeni test:** iki yöntem de aynı **360.000 eğitim kaydı / 1.000 ağaç / GPU / üç model tohumu** ve aynı 200.000 kayıtlık doğrulama politikasıyla sınandı. Altı model ve eşikler dondurulduktan sonra üretilen **300.000 yeni sentetik işlemde** 74 özellikli kontrol **precision %90,38 / recall %93,36 / AP %98,08 / T2 recall %79,00**; 90 özellikli ana aday **%89,99 / %93,18 / %98,00 / %78,41** verdi. **Yeni 16 özellik kazanç sağlamadı; önceden ilan edilen hipotez geçilmedi, çalışan V3 korunuyor.** T2 farkı −0,59 puan, koşullu %95 aralık −2,07…+0,82; bir test ağında iki yöntemin de precision'ı %90 altında. Bu, aynı sentetik üreticiyle eşleşmiş özellik karşılaştırmasıdır; gerçek şirket başarısı veya SOTA iddiası değildir. [Protokol ve bütün sonuçlar](docs/MATCHED_REPEAT.md), [işlem farkları ve iki modelin LLM'siz açıklaması](http://127.0.0.1:8000/karsilastirmalar).

**18 Ekim · mevcut V3'ün aynı yeni300.000 işlemde ölçümü:** daha önce dondurulmuş tek genel model ve0,352085 eşiği, üç yeni sentetik ağda **ortalama precision%90,67 / recall%92,87 / AP%98,01 / T2recall%76,67** verdi. **4179TP /430FP /321FN**;4500 pozitif. Bu, aşağıdaki yeni adayın sonucu görüldükten sonra eklenen **tanısal referanstır**; yeniden eğitim/seçim yok. V3'ün360.000 eğitim kaydı ve1000 ağacı, yeni adayın50.000/400 bütçesiyle eşleşmez. Yeni adayın başarısız kapısı değişmedi, mevcut V3 korundu. Yeni ağlar aynı üreticinin sentetik verisidir, gerçek şirket genellemesi değildir. [Yöntem ve sonuçlar](docs/REPEAT_BENCHMARK.md).

**18 Ekim · yakın tekrarlar için yeni ağ testi:** ilk50.000 eğitim/sonraki20.000 doğrulamayla15 model eğitildi; aile ve eşikler dondurulduktan sonra üç yeni100.000'lik sentetik ağ üretildi. Seçilen ağırlıklı90 özellikli profil ana eşikte **precision%94,90 / recall%78,75 / T2recall%33,41**; doğrulamada seçilmiş yüksek-recall eşiğinde **precision%72,81 / recall%96,13 / T2recall%87,89** verdi. Aynı eğitimdeki kontrole ana eşikte T2 farkı yalnız+1,85 puan, koşullu%95 aralık−0,65…+4,42. **Önceden belirlenen hedef geçilmedi; önceki varsayılan model korunuyor.** Yeni ağlar aynı yayıncı üreticisindendir, gerçek şirket/OOD değildir. [Bütün sonuçlar ve kayıtlı protokol](docs/REPEAT_BENCHMARK.md), [ekran ve90 girdili işlem açıklaması](http://127.0.0.1:8000/karsilastirmalar).

**18 Ekim · hocanın üç hedefi:** [alan içi karşılaştırma](docs/DOMAIN_BENCHMARK.md) tamamlandı. SynB2B'nin yayımlanan kronolojik%70/%30 ayrımında üç tohum ortalaması **precision%96,97 / recall%93,84 / AP%99,57**; yeniden eğitilen ham HGB AP%59,90. Aynı geçmiş bilgisindeki güçlü HGB AP%99,35: fark yalnız+0,22 puan ve aralık sıfırı içeriyor; yeni algoritma/SOTA üstünlüğü iddia edilmiyor. **Veri tamamen sentetik, test proje içinde kısmen görülmüş.** Yakın tekrar senaryosu recall%62,77–67,02 ile açık geliştirme hedefi. İkinci kaynak UCI Shill Bidding: P%99,33 / R%99,83; davranış temelli etiket ve ortak teklif veren sınırları korunur. Her kaynakta ayrı ağırlıklar eğitildi; kaynaklar arası aktarım değildir. [Karşılaştırma ekranı](http://127.0.0.1:8000/karsilastirmalar).

**LLM'siz işlem açıklaması:** [satış V2](http://127.0.0.1:8000/satis-denetimi?version=v2) kaydındaki **Model katkıları** düğmesi ham miktar/tutarı, eğitimden gelen ürün referansını, gerçek TreeSHAP katkılarını ve yalnız tutarın değiştirildiği duyarlılık denemesini açar. [Satın alma işlem inceleyicisinde](http://127.0.0.1:8000/synb2b-inceleme?version=v3) kaydı açıp **LLM olmadan model açıklaması** düğmesine basın: kayıtlı V3'ün seçtiği tek genel CatBoost modeli doğrudan açıklanır. Etiket/topoloji açıklama gerekçesi üretemez; skor gerçek model çıktısıyla yeniden doğrulanır. [Kanıt yöntemi ve toplantı akışı](docs/EXPLANATIONS_SYSTEM1.md). System2 kullanılmadı.

**18 Ekim · satış denetimi V2:** miktara bağlı birim tutar bağlamı, seyrek ürün dağılımları ve eğitim içinde temsilci ayrımlı model seçimi eklendi. Ana aile Ağırlıklı dağılım CatBoost: aynı2.442 raporda üç tohum ortalama **precision %84,61 / recall %88,54 / F1 %86,49 / AP %92,75**. Birlikte%90 hedefi sağlanmadı. **Bu V1’de görülmüş test üzerinde geliştirme karşılaştırmasıdır; yeni kör test değildir.** Yeni yakalanan/kaçırılanlar ve ek/giderilen yanlış alarmlar ayrı gösterilir; ilk koşunun gerçek model katkıları doğrulanır. [V2 raporu](docs/SALES_AUDIT_V2.md), [V2 ekranı](http://127.0.0.1:8000/satis-denetimi?version=v2). V1 ağırlıkları ve sonucu korunur.

**Terfi kararı:** V1 varsayılan kaldı. V2’de recall yükseldi, precision ve AP düştü; bu genel üstünlük olarak sunulmaz.

**18 Ekim · etiketli satış departmanı deneyi:** DMwR2 `sales` kaynağında yayıncı denetim etiketleriyle yeni alan testi tamamlandı. 13.248 kanonik denetlenmiş rapor, 1.267 pozitif; satış temsilcileri eğitim/doğrulama/testte ayrıldı. **2.442 test raporu / 253 pozitif** üzerinde üç eğitim tohumu ortalaması: **precision %86,68 / recall %85,64 / F1 %86,15 / AP %93,34**. Yüksek recall eşiğinde **%67,93 precision / %94,60 recall**. Birlikte %90 hedefi sağlanmadı. Aynı kapasiteli bağlamsız CatBoost AP %88,34; +5,00 puan farkın koşullu %95 aralığı −0,13…+12,18 olduğundan kesin üstünlük kanıtı yok. Kaynak şirketi ve denetim yöntemi açıklanmıyor; bilinmeyen etiketler negatif sayılmadı, bu sonuç bütün 401 bin kayda veya gerçek şirket geneline taşınmaz. [Yeni satış ekranı](http://127.0.0.1:8000/satis-denetimi), [yöntem, kaynak, bütün sonuçlar ve tekrar üretim](docs/SALES_AUDIT_V1.md). Mevcut fatura ağırlıkları aktarılmadı; satışa uygun ayrı System1 profili eğitildi.

**18 Ekim · önceden kullanılmayan dört kaynakta doğrulama:** yöntem politikası yeni testlerden önce `31c3c8f` commitinde sabitlendi. Ionosphere, optdigits, pendigits ve SpamBase üzerinde aynı sabit test kayıtlarında üç eğitim tohumu çalıştırıldı. Eğitimde seçilen ana modelin ortalama precision/recall'u: **SpamBase %96,53/%90,01**, **pendigits %100/%94,33**, **optdigits %100/%86,67**, **Ionosphere %83,53/%96,49**. Bununla birlikte genel üstünlük hedefi **sağlanmadı**: dört görev eşit ağırlıklı AP farkı, aynı kayıtlarda yeniden çalıştırılan en güçlü varsayılanlara karşı **−0,94 puan**; koşullu %95 aralık **−2,32…−0,10**. Testte iyi çıkan birleşim sonradan ana model yapılmadı. Model tohumları aynı test kayıtlarını kullanır; kayıt sayıları üçle çarpılmaz. [Bütün sonuçlar, tek tohumdaki kaçırmalar ve protokol](docs/PROSPECTIVE_BENCHMARK_V1.md), [eğitim öncesi plan](docs/PROSPECTIVE_PLAN_2026-10-18.md), [güncel ekran](http://127.0.0.1:8000/karsilastirmalar). Bu genel etiketli benchmark değerlendirmesidir; şirket hilesi veya evrensel SOTA kanıtı değildir.

**18 Ekim · güçlü model kontrolü ve yüksek recall:** [Karşılaştırma ekranı](http://127.0.0.1:8000/karsilastirmalar) artık aynı dört alt modelin tek üye, ortalama ve stacking sonuçlarını; eğitimde ayarlanmış CatBoost/LightGBM modellerini ve yanlış alarm yükünü birlikte gösterir. Üç kaynak / üç tekrar / dokuz bölüm; eşikler ayrı doğrulamada seçildi. Stacking test precision/recall ortalamaları: **PageBlocks %83,42 / %94,12**, **Wilt %85,55 / %93,07**, **fault %61,69 / %88,61**. fault'ta eğitimde seçilen ExtraTrees AP **%82,71**, stacking **%82,56**: güçlü tek üyeye karşı üstünlük yok. Testler önceden görülmüştür; yeni kör test veya önceki makale tablosuyla doğrudan yarış değildir. Bütçe model fit sayısıyla sınırlıdır; eşit CPU süresi iddia edilmez. [Bütün sonuçlar, maliyet ve yeniden üretim](docs/BENCHMARK_CONTROLS_V1.md). [Kaynak denetimi](docs/FAULT_LABEL_AUDIT.md): fault etiketi Other_Faults kusur sınıfıdır; sağlam/kusurlu levha ayrımı değildir.

**Önceki literatür karşılaştırması:** [Veri karşılaştırmaları](http://127.0.0.1:8000/karsilastirmalar) sayfasının literatür bölümünde, ADBench2022 TabloD19 ile **aynı tam etiket rejimi ve ayırma prosedürü** kullanılır. Önceden birincil seçilen **fault** kaynağında üç tohum ortalama AP: makaledeki/en güçlü yeniden çalıştırılan CatBoost **%83,70 → sabit stacking %87,11**; fark **+3,41 puan**, koşullu grup-bootstrap %95 aralık **+1,96…+4,54**. Sabit0,5 eşiğinde precision **%79,79→%81,74**, recall **%64,52→%70,79**. Tekrar grupları ayrılan kontrolde AP **%81,00→%83,90**. PageBlocks'ta kazanç yok; Wilt'in küçük artışı belirsiz. Bu etiketli öğrenmedir; etiketsiz/ERP hilesi veya bütün literatüre üstünlük sonucu değildir. Standart stacking tek temel modele göre daha çok hesap kullanır; yeni algoritma icadı iddia edilmez. [Tam protokol, bütün modeller ve olumsuz sonuçlar](docs/LITERATURE_BENCHMARK_V1.md).

**17 Ekim · toplantı sonrası karşılaştırmalar:** [Yeni araştırma ekranı](http://127.0.0.1:8000/karsilastirmalar), “Diğer çalışmalar → Veri karşılaştırmaları” altında. Uzman etiketli gerçek **BidCorpus ihale metinlerinde**, aynı 182 test belgesinde kelime temel modeli → kelime+karakter: **micro F1 %84,71 → %88,89; precision %81,82 → %84,58; recall %87,80 → %93,66**. Etiketler risk işaretidir, kesinleşmiş hile değildir. Makalenin beş kat sonucu ile doğrudan üstünlük iddiası yoktur. Beş ADBench kaynağındaki etiketsiz öğrenme denemesi genel iyileşme sağlamadı; tüm negatif sonuçlar raporlandı. Gerçek NHS duyurularında **334 geçerli award / 123 puanlanabilir / 3 inceleme adayı**; anomali etiketi ve gerçek P/R yok. [Araştırma kararı ve sonraki adımlar](DATASET_RESEARCH_2026-10-17.md), [BidCorpus protokolü](docs/BIDCORPUS_V1.md), [etiketsiz karşılaştırma](docs/GENERAL_BENCHMARKS_V1.md), [NHS kapsamı](docs/HOSPITAL_PROCUREMENT_V1.md). Ana SynB2B deneyi ve üç ana menü korunur.

**Güncel ana ekran sadeleştirildi:** [Sonuçlar](http://127.0.0.1:8000/) → [İşlem inceleme](http://127.0.0.1:8000/synb2b-inceleme) → [Fatura denemesi](http://127.0.0.1:8000/fatura-denemesi). Diğer deneyler açılır arşivde; eski muhasebe ana ekranı `/arastirma/genel-bakis` yolundadır. V3, 360.000 eğitim / 200.000 kalibrasyon kaydıyla, aynı 74 geçmiş özelliği kullandı. Model/eşik dondurulduktan sonra üretilen **500.000 yeni sentetik işlemde %90,37 precision / %93,48 recall**: 7.011 TP / 747 FP / 489 FN. V2 aynı kayıtlarda %92,76 / %86,99 verdi: **net 487 ek pozitif, 238 ek yanlış alarm**. Yakın tekrar recall'u %58,80 → %78,27; iki test ağında precision %90 altında kalır. [V3 protokolü, bütün sonuçlar ve hazırlama](docs/SYNB2B_AUGMENTATION_V3.md). Aşağıdaki V1/V2 ve diğer çalışmalar tarihsel sonuçlardır.

**Ana çalışma:** uzman etiketleyici bulunmadığı için başarı ölçümü hazır etiketli **SynB2B** verisinde yürütülür. Kapsam, satıcı fatura/işlem kayıtlarında tutar, vade, banka hesabı ve tekrar örüntüleridir. Orijinal 100.000 işlemin etiketleri dış yayıncıdan; V3'ün ek eğitim/kalibrasyon/test kayıt ve etiketleri aynı yayıncının sabitlenmiş üreticisinden gelir. Veri bütünüyle sentetiktir. BPI 2019 etiketsiz ek süreç demosudur; onun adayları doğruluk etiketi veya ana precision/recall kaynağı değildir. **[Tek sayfalık çalışma kararı ve hoca anlatımı](docs/ANA_CALISMA.md)** · **[Ana demo](http://127.0.0.1:8000/)**.

**Fatura modeli V2 · 500.000 yeni sentetik işlem:** yalnız geçmiş fatura ilişkilerini kullanan yeni model, önceden belirlenen beş ağda **%93,00 precision / %87,71 recall** verdi. V1 aynı kayıtlarda %94,57 / %80,56 idi: **536 ek pozitif, 148 ek yanlış alarm**. Yakın tutarlı tekrarların recall'u **%28,27 → %60,87**; %90 recall hedefi henüz sağlanmadı. Ağlar sabit yayıncı üreticisiyle model/eşik dondurulduktan sonra oluşturuldu; gerçek şirket başarısı değildir. [V2 demo ve önceki benzer fatura kanıtı](http://127.0.0.1:8000/etiketli-faturalar?version=v2#etiketli-sonuclar), [protokol, bütün senaryolar ve çalıştırma](docs/INVOICE_PAIR_CONTEXT_V2.md). Önceki 20.000 kayıttaki %98,78 / %95,29 sonucu ayrı, görülmüş dönem geliştirme karşılaştırmasıdır.

**Hocaya canlı gösterim:** [Fatura kontrolü](http://127.0.0.1:8000/etiketli-faturalar#canli-fatura-kontrolu) artık düzenlenebilir fatura alanlarını analiz eder. Toplam, kalem hesabı ve sağlanan geçmişte mükerrerlik denetlenir; ayrı satın alma kapsamı sipariş fiyatı/miktarı ve mal kabulü ekler. Girdi kaydedilmez, etiket kabul edilmez, LLM kullanılmaz; canlı denemeden precision/recall üretilmez. Altı öğretici örnek ölçüm kümesinden ayrıdır. [5–7 dakikalık hoca akışı ve soru/yanıtlar](docs/HOCA_FATURA_DEMO.md).

**16 Ekim · etiketli fatura deneyi:** [Yeni demo](http://127.0.0.1:8000/etiketli-faturalar), temel fatura kontrollerini ve ayrı bir zaman sıralı model deneyini gösterir. Yayıncı etiketli **100.000 sentetik SynB2B işleminde** eğitim/kalibrasyon/test ayrımı 60/20/20'dir. Kalibrasyonda seçilip dondurulan CatBoost, son 20.000 işlemde **%98,59 precision / %91,24 recall** verdi: **698 TP, 10 FP, 67 FN, 19.225 TN**. Yakın tutarlı tekrar faturalarda recall yalnız **%30,65**; yüksek genel skor her türde yüksek başarı değildir. Gerçek şirket hilesi başarısı ölçülmedi.

**Basit anomali kontrolleri:** dış kaynağın 50 sentetik fatura örneğinde toplam/kalem aritmetiği, mükerrerlik, sipariş, miktar/fiyat ve mal kabul uyumu sınanır. V2 sonucu **19 TP / 0 FP / 1 FN**, **%100 precision / %95 recall**, **49/50 doğru karar**. V2 aynı örneklerdeki hatalar görüldükten sonra geliştirilmiştir; bu bir **uygunluk testi**, bağımsız model başarısı değildir. Girdi doğru yapılandırılmış fatura JSON'udur; OCR ölçülmez. [Kaynaklar, sınırlar, hazırlama komutları ve toplantı akışı](docs/LABELED_INVOICE_BENCHMARK.md), [dondurulmuş toplu sonuçlar](docs/benchmarks/synb2b_v1/report.json).

**Güncel öncelik: satış departmanının fatura/iptal kalemleri.** Gerçek UCI Online Retail II kaynağı indirildi: 1.067.371 yayıncı satırı; sayfalar arasındaki birebir aynı tam faturalar birleştirildikten sonra **1.044.848 satır, 53.628 belge**. Ürün geçmişiyle fiyat/miktar incelemesi, IsolationForest ve belge tutarlılık kontrolleri birlikte çalışır. Kaynakta doğrulanmış anomali etiketi yoktur: gerçek precision/recall bilinmiyor. Ayrı kontrollü değişiklik deneyi gerçek hile başarısı diye sunulmaz. [Satış faturaları ekranı](http://127.0.0.1:8000/satis-faturalari), [yöntem, iki hazırlama komutu ve toplantı akışı](SALES_INVOICE_PILOT.md), [güncel kapsam](KAPSAM.md). Önce v1 ve v2 çıktıları hazırlanır; arayüz `run_web.ps1 -Rebuild` ile açılır.

**Satış v2:** ürün geçmişi yetersizken şirket geneli miktar/tutar kontrolleri eklendi; aynı gün içindeki küçük zaman farkları yumuşatıldı. Son dönemde **1.074 inceleme adayı**, v1'e göre **68 yeni / 3 kaldırılan aday** var. `581483` numaralı 80.995 adetlik kayıt artık incelemeye alınır; olası iptal karşılığı ayrıca gösterilir. Aynı 9 kontrollü ailede sonuç **640/720** olarak kaldı; ayrı eklenen yeni ürün/uç miktar ailesi **80/80**, iki kat fiyat ailesi hâlâ **0/80**. V2 görülen dönem üstünde geliştirmedir; gerçek precision/recall değildir. Hazırlama: `python -m sales_invoices.pipeline`, ardından `python -m sales_invoices.pipeline_v2`.

**Yeni satış v3 araştırması:** ürün/miktar fiyat seviyeleri ve iki CatBoost Quantile modeli tam kaynakta karşılaştırıldı. %1 ek inceleme bütçesinde eski iki kat fiyat açığı **0/80** kaldı; daha çok aday üretmeyi recall artışı saymadık, varsayılan **v2** korundu. V3'te 132 ek doğrulanmamış aday, dört bütçe ve 80 kaynak faturadaki 800 ayrı fiyat değişiminin sonuçları görülebilir. İki bağımsız uzman + üçüncü hakem için CSV değerlendirme aracı eklendi; tabakalı örneklem ağırlıkları kullanılır, belirsiz etiket varsa nüfus geneli precision/recall verilmez. Henüz uzman etiketi yok. [Yöntem, tüm sonuçlar, çalıştırma ve uzman akışı](SALES_PRICE_CONTEXT_V3.md), [deneysel ekran](http://127.0.0.1:8000/satis-faturalari?version=v3). Hazırlama: `python -m sales_invoices.pipeline_v3 --task-type GPU` (CPU seçeneği mevcut).

Aşağıdaki ERP/muhasebe ve ödeme deneyleri karşılaştırma arşividir. Bu deneylerin metrikleri satış faturası pilotunun başarısı değildir.

**Toplantı için puansız kaynak paketi:** `python -m sales_invoices.review_packet --version v2 --output outputs/sales_review_v2_meeting.zip`. 120 gerçek faturanın 4.869 ham satırı, CSV etiket şablonu ve Türkçe inceleme kılavuzu içerir; skor/adaylık alanları paylaşılmaz. [Etiket toplama ve değerlendirme adımları](SALES_PRICE_CONTEXT_V3.md#gerçek-ölçüm-için-hazır-uzman-akışı).

**Yeni gerçek veri: IEEE-CIS/Vesta.** 590.540 işlem ve 20.663 sahtecilik etiketiyle ayrı ileri zaman deneyi kuruldu. İlk bağımsız testte ana politika **%74,97 precision / %39,62 recall** verdi. Eğitimden öğrenilen işlem bağlamı ve daha güçlü modellerle v2 ana recall'ı **%53,87'ye** çıkardı: **458 ek pozitif**, **269 ek yanlış alarm**, precision **%71,38**. V1 dönemi görüldüğü için v2 **geliştirme karşılaştırmasıdır, yeni kör test değildir**. Birlikte %90 hedefi henüz sağlanmadı; yüksek recall modu ve yanlış alarm bedeli ayrıca gösterilir. [Yöntem, kaynak, sonuç ve donanım kararı](IEEE_RECALL_EXPERIMENTS.md), [v1 ekranı](http://127.0.0.1:8000/ieee-cis), [v2 ekranı](http://127.0.0.1:8000/ieee-cis?version=v2). Ödeme sonuçları ERP/mevzuat başarısı olarak sunulmaz.

**15 Ekim 2026 · iki ayrı doğrulama tamamlandı.** ERPsim V6'nın grup ayrımlı iç içe değerlendirmesi **9 TP / 21 FP / 9 FN**, precision **%30**, recall **%50** verdi; 40 modelin girdileri ve skorları yeniden doğrulandı. Gerçek ULB/Worldline kart verisinde doğrulamada seçilen XGBoost, 92.576 zaman testi işleminde **81 TP / 10 FP / 34 FN**, precision **%89,01**, recall **%70,43**, AP **0,7808** verdi. İki deney de birlikte %90 hedefini geçmedi. Kart sonucu ERP veya mevzuat başarısı değildir. [Kart protokolü ve bütün adaylar](CARD_PAYMENTS_V1.md), [doğrulama kaydı](VALIDATION_2026-10-15_GROUPED_PAYMENT.md), [kart test ekranı](http://127.0.0.1:8000/kart-odemeleri).

**V6: grup ayrımlı iç içe doğrulama.** Aynı ham belge özetine sahip kayıtlar aynı tarafta tutulur; her dış kattaki model ve eşik yalnız iç eğitim OOF'sinde seçilir. Yeni muhasebe ilişkileri, kaynak özellikleriyle aynı katlarda karşılaştırılır. Ana nested sonuç ile son kullanım için seçilen modelin iyimser olabilen OOF ölçümü ayrıdır. [Yöntem ve çalıştırma](ERP_SIM_GROUPED_V6.md), [grup doğrulaması ekranı](http://127.0.0.1:8000/grup-dogrulama). Gerçek şirket/kör test iddiası veya varsayılan V4 gösteriminin değişmesi anlamına gelmez.

**Yeni v5 karşılaştırması:** aynı ERPsim muhasebe belgesi girdilerinde CatBoost, LightGBM ve XGBoost ile beş sabit aday araştırıldı. OOF seçimi **12 TP / 10 FP / 6 FN**, precision **%54,55**, recall **%66,67**, AP **0,3881** verdi; önceki geliştirme kapısı geçilmedi. Bu sonuç başarı artışı olarak sunulmaz. v5 kanıtına ayrıca skoru artıran/azaltan yerel TreeSHAP katkıları eklenmiştir: başlangıç değeri ve bütün katkıların toplamı ham model çıktısıyla doğrulanır. [v5 yöntem/sonuç raporu](ERP_SIM_LEARNERS_V5.md), [yeni veri araştırması](DATASET_RESEARCH_2026-10-14_V5.md). Varsayılan toplantı gösterimi v4 olarak korunur.

Muhasebe fişlerini, satın alma olay günlüklerini ve satış siparişlerini kendi veri şemalarıyla inceleyen araştırma prototipi. Etiketli muhasebe deneyi, gerçek BPI satın alma logu ve gerçek SAP satış analizi ayrı modeller/sonuçlardır. System 2/LLM ve Türk mevzuatı gerekçelendirmesi sonraki aşamadır. Ayrıntı: [KAPSAM.md](KAPSAM.md).

**Toplantı için yeni gösterim:** [Toplantı demosu](http://127.0.0.1:8000/hoca-demo?version=v4), kapsam → model ölçümü → kaynak belge akışını tek ekranda sunar. SAP ERPsim muhasebe pilotundaki v4, hesap ve kaynak modellerinin önceden belirlenmiş 12 skor birleşimini karşılaştırır. OOF geliştirmede seçilen `four_max`, **13 TP / 12 FP / 5 FN**; **%52 precision / %72,22 recall** verdi. Önceden görülmüş `fraud_3` koşusunda **7 TP / 2 FP / 7 FN**, **%77,78 precision / %50 recall** elde edildi. Seçilen v3 ile stres tespit sayıları aynı; sıralama AP'si **0,5532 → 0,7124** oldu. Bu, eşikte daha fazla anomali bulunduğu veya %90 hedefinin sağlandığı anlamına gelmez. Veri yayıncı etiketli oyun simülasyonudur. [5–8 dakikalık toplantı rehberi](HOCA_TOPLANTI_REHBERI.md), [v4 yöntem ve tüm sonuçlar](ERP_SIM_FUSION_V4.md), [doğrulama kaydı](VALIDATION_2026-10-14_FUSION.md).

Bileşen skorları, kendi eşikleri, birleşime katkı veren satırlar ve ham kaynak alanları belgede birlikte gösterilir. API her yanıttan önce dosya bütünlüğünü doğrular; doğrulama hatasında toplantı ekranı eski sonuçları göstermez. v4 ayrı bir araştırma sürümüdür; varsayılan `/etiketli-erpsim` v1 olarak kalır. Geliştirme kapısının geçmesi üretim uygunluğu değildir; gerçek şirket başarısı için bağımsız etiket veya kör uzman incelemesi gerekir.

**Yeni etiketli SAP deneyi:** yayıncının SAP IDES muhasebe ve değişiklik tabloları indirildi (48.160 + 50.320 satır). Satın alma şablonları birlikte ayrılarak üç model karşılaştırıldı. Ayrılmış testte seçili modeller muhasebe için **%27,75 precision / %41,41 recall**, değişiklik için **%46,24 / %56,58** verdi; yüksek başarı hedefi sağlanmadı. Kaynak **etiketli simülasyondur**; gerçek şirket precision/recall ölçümü değildir. Bütün yanlış alarm ve kaçırılan satırlar yeni **Etiketli SAP deneyi** (`/etiketli-erp`) ekranında incelenir. Protokol, tüm model sonuçları ve sınırlamalar: [LABELED_SAP_VALIDATION.md](LABELED_SAP_VALIDATION.md). Hazırlama: `python -m labeled_erp.pipeline`.

**SAP bağlam karşılaştırması:** muhasebe belgesi ve değişiklik belgesi özellikleriyle CatBoost, LightGBM, ExtraTrees ve eşit ağırlıklı topluluk karşılaştırıldı. Önceki test sonuçlarının görüldüğü bu geliştirme deneyinde doğrulamada seçilen modelin başarısı artmadı; **v1 varsayılan olarak korunuyor**. `/etiketli-erp` ekranındaki sürüm seçimi, v2'nin bütün FP/FN kayıtlarını ve beş katlı şablon değerlendirmesini açar. Testte daha iyi görünen bir aday sonuçtan sonra seçilmiş değildir. Yöntem, kötü genelleşen katlar ve tam sonuçlar: [LABELED_SAP_CONTEXT_V2.md](LABELED_SAP_CONTEXT_V2.md).

**ERPsim belge deneyi:** beş SAP simülasyon koşusundaki toplam **200.629 kaynak satırı** belge bazında ele alındı. 32.558 geliştirme belgesinin yalnız 18'i pozitif etiketliydi. CatBoost, LightGBM, ExtraTrees ve yerel GPU'da TabICL karşılaştırıldı. OOF geliştirmede seçilen LightGBM, önceden görülmüş `fraud_3` koşusunda **7 TP / 2 FP / 7 FN** verdi: **%77,78 precision / %50 recall**. Eski modelin belge F1'i 0,64; bu adayın F1'i 0,609 olduğundan bunu başarı artışı veya yeni kör test olarak sunmuyoruz. TabICL'nin AP'si 0,749 olsa da aynı eşikte recall %50 kaldı.

Yeni **Etiketli ERPsim** (`/etiketli-erpsim`) ekranında bütün adaylar, senaryo bazlı kaçırmalar, güven aralıkları, 17.087 negatif belgedeki yanlış alarmlar ve kaynak belge satırları incelenir. Model seçimi yalnız araştırma filtresidir; deneyde doğrulamayla seçilen model ve eşikler değişmez. Windows metin kodlaması hatası için ayrı UTF-8 paketi oluşturuldu; model/tahmin/etiket dosyaları aynı byte'larla korunur. Ayrıntı ve tekrar üretim: [ERP_SIM_CONTEXT_VALIDATION.md](ERP_SIM_CONTEXT_VALIDATION.md).

**14 Ekim ERPsim geliştirmesi:** muhasebe belgesi pilotunda hesap bağlamı ve satır öğrenicileri eklendi. v2'de altı öğrenici/dokuz aday karşılaştırıldı; OOF seçiminin F1'i **0,5143**, önceki güçlü modelin **0,5405** değerini geçmedi. [Hesap ve satır modeli raporu](ERP_SIM_ACCOUNT_V2.md) tüm adayları ve kaçırılan senaryoları içerir. Geniş kaynak/hesap alanlı v3'ün OOF seçimi **12 TP / 9 FP / 6 FN**, F1 **0,6154** verdi; AP düştüğü için önceden belirlenen kabul kapısı yine geçilmedi. Önceden görülmüş stres koşusunda seçilen model **7 TP / 2 FP / 7 FN**, **%77,78 precision / %50 recall** verdi. Bunlar simülasyon sonuçlarıdır; başarılı üretim yükseltmesi veya yeni kör test olarak sunulmaz. Tam sonuçlar ve tekrar üretim [v3 raporunda](ERP_SIM_SOURCE_V3.md); varsayılan v1 ve önceki bütün deneyler korunur.

Sürüm seçimiyle belge/satır modelleri ayrı incelenir. Satır adayında belge skoruna katkı veren bir veya iki kaynak kayıt ve odak satırın gerçek model girdileri gösterilir. Rapor sayıları kaynak etiketleri ve tahminlerden tekrar hesaplanır; dosya özetleriyle birlikte dondurulmuş protokol de doğrulanır. Bu alanlar nedensel/LLM açıklaması değildir. Yüksek precision ve recall hedefi, bağımsız şirket verisinde doğrulanmış bir iddia değildir.

v3'ün üç katındaki **12 sınıflandırıcı bağımsız yeniden eğitildi**; bütün kat skorları, altı belge OOF adayı ve iki ham satır OOF sütunu kayıtlı değerlerle sıfır farkla eşleşti. Bu, ölçümlerin tekrar üretimini doğrular; kabul kapısının geçildiği veya gerçek şirket başarısı anlamına gelmez. Kaynak/model kontrolleri, gerçek tarayıcı testi ve CI kapsamı: [14 Ekim doğrulama kaydı](VALIDATION_2026-10-14.md).

**13 Ekim 2026:** BPI 2019'un tamamında girdi yeterliliği, yerel olay geçişleri ve koşullu süre dağılımları eklendi. Yeni katman **10.939**, önceki modellerle birleşim **14.975 inceleme adayı** üretti; gerçek anomali doğrulaması değildir. 520 kontrollü pakette 80 sıra hatası ve 80 eksik geçmiş bulgusu doğru ayrıldı; 160 kapsam sorunu tanındı. Uzun aralık ailesinde 26/40 aday vardır; kısa aralık ailesi **0/40** ile açık kalır. Bağımsız kaynak etiketleri olmadığı için **gerçek precision/recall hâlâ hesaplanmaz**. Yeni analize bağlı 240 kalemlik uzman örneklemi, uzlaşma ve ağırlıklı değerlendirme ekranı hazırdır. Ayrıntı ve başarısız senaryolar: [13 Ekim doğrulaması](VALIDATION_2026-10-13.md).

Yeni ekranlar: **Anomali kapsamı** (`/kapsam`), **Gerçek Veri → Geniş kapsamlı inceleme** (`/gercek-veri`), **Uzman doğrulaması** (`/uzman-incelemesi`). Kaynak alanları eksik olan mükerrer fatura, onay limiti bölme, satıcı yaptırımı ve Türk mevzuatı kontrolleri uygulanmış gibi gösterilmez.

**12 Ekim 2026:** gerçek SAP SALT verisinde **500.908 sipariş / 2.319.540 kalem** işlendi. Üç satış dedektörü **9.555 inceleme adayı** üretti. BPI 2019'a eklenen iki süreç dedektörü önceki kuyruk dışında **1.678 ek aday** buldu. Gerçek anomali etiketleri yoktur; bu sayılar doğrulanmış hata veya yüksek precision/recall anlamına gelmez. Ayrıntı: [gerçek satış doğrulaması](REAL_SALES_VALIDATION.md), [12 Ekim test kaydı](VALIDATION_2026-10-12.md).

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
- Gerçek SAP satış siparişleri; bağımsız eğitim, benzer sipariş sapması ve seyrek alan birliktelikleri.
- BPI için eşzamanlı olayları sıraya zorlamayan ayrı süreç-sırası ve benzer grup dedektörleri.
- İstatistiksel skordan bağımsız türlendirilmiş kayıt/süreç kontrolleri; bulgu türü, gözlenen/beklenen koşul ve kaynak kimlikleri.
- Tam kaynak sipariş/vaka sorgusu; kontrollü hata örnekleri ile geçerli veya belirsiz akışların ayrı gösterimi.
- Alarm ve alarm olmayan 240 gerçek kayıt için ayrı uzman örneklemi ve skor/gerekçe içermeyen kanıt paketleri.
- Operasyonel ekrandan ayrı etiketli değerlendirme ve System 2 için JSON kanıt paketi.

## Kurulum ve çalıştırma

Windows üzerinde Python **3.13**, Node.js **24** ve [uv](https://docs.astral.sh/uv/) ile denenmiştir. Özel depoya erişim gerekir.

```powershell
git clone https://github.com/emrebgg/erp-anomaly-detection-system1.git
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

Güncel fatura toplantısı için önce [canlı fatura akışını](docs/HOCA_FATURA_DEMO.md), sonra [V2 modelinin beş yeni sentetik ağını](docs/INVOICE_PAIR_CONTEXT_V2.md#hocaya-3-dakikalık-ek-gösterim) gösterin. Önceki muhasebe çalışmasını ayrıca göstermek isterseniz `/hoca-demo?version=v4` ve [muhasebe toplantı rehberi](HOCA_TOPLANTI_REHBERI.md) korunur. Bir TP, FP ve FN belgesini ham satırlarıyla karşılaştırın. Farklı veri kümelerinin başarılarını tek bir modelin başarısı gibi birleştirmeyin.

1. **Raporlar:** dönem, sentetik kaynak, bütün normal kayıtları içeren payda, TP/FP/FN ve çalışma noktaları.
2. **İnceleme:** bir alarmın ham satırları, bütün referansları, model katkıları ve kesim zamanı.
3. **İşlemler → CSV analizi:** şirket kimliği ve kesim tarihiyle etiketsiz dosya; gerekiyorsa aynı şirketin ayrı geçmiş CSV'si. İlerleme ve analiz kimliği.
4. **Karar:** anomali/normal/belirsiz görüşü ve not; değiştirilince önceki karar geçmişte kalır.
5. **Gerçek Veri:** BPI kaynağı, süreç türüne uygun kontrol ve adayın olay dizisi.
6. Kanıt JSON'u ve filtreli CSV'yi indirin; sunucu yeniden açılınca analizin kaldığını gösterin.
7. Gerçek Veri sayfasındaki uzman örnekleminden bir kör kanıt paketi açın; bağımsız değerlendirme protokolünü gösterin.
8. **Gerçek satış:** SAP kaynağı, sipariş/kalem sayısı, 2018/2019/2020 grupları, adayın orijinal başlık/kalem/müşteri satırları ve 180 siparişlik kör uzman örneklemi.
9. **Türlendirilmiş bulgular:** gerçek kaynak kaydını sorgulayın; sonra kontrollü örneklerden tekrarlanan kalem/çözülemeyen referans veya yanlış olay sırasını seçin. Aynı üründen farklı kalemler ve izin verilen fatura sırası gibi zor kontrollerin kesin hata üretmediğini gösterin. Kontrollü demo gerçek hile doğrulaması değildir.

Hazır muhasebe örneği daha önce değerlendirilmiş H1'den gelir; yeni kör test değildir. Otomatik rapor: `python project_report.py` → `outputs/HOCA_PROTOTIP_RAPORU.md`.

## Etiketli ERPsim muhasebe pilotunu ayrı kurma

Bu yol CPU'da çalışır; LLM, Laya, Torch ve TabICL kurulumu gerektirmez. Temiz klonda Python bağımlılıklarını kurduktan sonra:

```powershell
.\.venv\Scripts\python.exe -X utf8 prepare_erpsim_account.py
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v2
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v3 --output outputs/erpsim_source_v3_complete
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_fusion_v4
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.pipeline_v5
.\run_web.ps1 -Rebuild
# v2: http://127.0.0.1:8000/etiketli-erpsim?version=v2
# v3: http://127.0.0.1:8000/etiketli-erpsim?version=v3
# v4: http://127.0.0.1:8000/etiketli-erpsim?version=v4
# toplantı: http://127.0.0.1:8000/hoca-demo?version=v4
# v5 inceleme: http://127.0.0.1:8000/hoca-demo?version=v5
```

Hazırlama yalnız yayıncı verisini ve önceki kıyasın üç metadata dosyasını getirir; eski v1 ağırlıklarını kurmaz. v3, yeni v2'nin geliştirme çıktısını da bağladığı için komut sırası önemlidir. Git'teki rapor özetleri çalıştırılabilir model paketi değildir. Ham veri, kaynak etiket satırları, tahminler ve ağırlıklar yerelde tutulur. Tamamlanan çıktılar değişmez; tekrar çağrı bütünlüğü doğrular. Eğitim uzun sürebilir; yarım deneyi yeni bir çıktı sürümüyle tamamlayın. Bu çalışma alanındaki kesilmiş v3 devamı ve bağımsız yeniden fit denetimi [v3 raporunda](ERP_SIM_SOURCE_V3.md) açıklanır.

v4 yeni sınıflandırıcı eğitmez; v2/v3'ün sabit modellerini yeniden çalıştırıp skorlarını birleştirir. Beş ebeveyn sınıflandırıcının üç kattaki 15 uygulaması OOF kayıtlarıyla sıfır fark verdi. Yeni geliştirme çıktıları, seçilen birleşim ve eşikler stres verisi değerlendirilmeden önce dondurulur. Sonuç metadata'sı [docs/benchmarks/erpsim_fusion_v4](docs/benchmarks/erpsim_fusion_v4) altındadır; klondaki yeni eğitim farklı analiz kimliği üretebilir. Yereldeki DEV ön tarama dosyası isteğe bağlı bir kaynak izidir; formüller değiştirilmemiştir.

Hocaya `Etiketli ERPsim` ekranında OOF geliştirme kıyasını, TP/FP/FN belgelerini ve kaynak satırlarını gösterin. Model filtresi yalnız inceleme içindir; önceden seçilmiş model/eşik değişmez. Gerçek şirketlerde aynı başarının elde edildiği veya tüm anomali türlerinin tanındığı sonucu çıkarılamaz. Daha ileri aşamanın ölçülebilir şartı yeni bağımsız etiketli veri veya kör uzman değerlendirmesidir.

Tamamlanmış yerel paketlerde ek doğrulama:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m erpsim_context.audit_v3
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests/test_erpsim_source_artifacts_v3.py tests/test_erpsim_account_artifacts.py
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests/test_erpsim_fusion_v4.py tests/test_erpsim_fusion_service_v4.py tests/test_erpsim_fusion_artifacts_v4.py tests/test_erpsim_verification_requests.py
cd web
npm run smoke:erpsim-account -- http://127.0.0.1:8000
npm run smoke:teacher-demo -- http://127.0.0.1:8000 --screenshots
npm run smoke:erpsim-learners -- http://127.0.0.1:8000 --screenshots
```

Bağımsız denetim üç katın normal referanslarını ve bütün sınıflandırıcılarını yeniden fit eder; OOF olasılıklarını kayıtlı sonuçlarla karşılaştırır ve ayrı rapor yazar. Tarayıcı kontrolü bütün v2/v3 adaylarının rapor, örnek, satır birleştirme ve belge kanıtını; sürüm değiştirmeyi ve mobil yerleşimi yalnız GET istekleriyle sınar.

Toplantı tarayıcı kontrolü v4'ün 12 adayını, TP/FP/FN/TN örneklerini, ebeveyn skorlarından birleşimi, kaynak alanlarını ve 390 px mobil yerleşimi sınar. Bütünlük hatası davranışı yalnız tarayıcıda sahte 503 GET yanıtlarıyla kontrol edilir; kaynak dosyaları değiştirilmez. `--screenshots` ile `outputs/teacher-demo-desktop.png` ve `outputs/teacher-demo-mobile.png` oluşur. Temiz CI klonu veri ve ağırlık içermediğinden gerçek paket testleri atlanır; bu yerel kontrolün yerine geçmez.

## Kaynaklar ve doğru yorum

| Veri | Gerçeklik ve etiket | Kullanım |
|---|---|---|
| [DIB General Ledger 2026](https://doi.org/10.5281/zenodo.22014653), CC BY 4.0 | Tek kurgusal şirket; 256.232 satır, 102.429 fiş, 850 üretilmiş anomali | Muhasebe geliştirme ve etiketli precision/recall |
| [BPI Challenge 2019](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/), [4TU veri kaydı](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), CC BY 4.0 | Gerçek anonimleştirilmiş şirket logu; 251.734 satın alma kalemi, 1.595.923 olay, 76.349 satın alma belgesi; bağımsız hile etiketi yok | Süreç sapması ve istatistiksel adayların olaylarla incelenmesi |
| ERPsim | Simülasyon ve senaryo etiketleri | Yardımcı kontrollü deney |
| [SAP IDES / Schnepf et al.](https://github.com/JSch25/SAP-ERP-Fraud-Data), CC BY-NC 4.0 | SAP'ta yürütülüp çoğaltılan sentetik senaryolar; yayıncının satır etiketleri | Ayrı satın alma şablonu testi; üç model, bütün FP/FN ve örtüşme denetimi |
| [SAP SALT](https://github.com/SAP-samples/salt), yayıncının duyurduğu RelBench dağıtımı | Gerçek, anonim, tamamlanmış satış siparişi tabloları; 500.908 başlık, 2.319.540 kalem, 139.607 müşteri, 1.788.887 adres; anomali etiketi yok | Satışta istatistiksel/ilişkisel inceleme; ayrı model, gerçek precision/recall hesaplanmaz |

Muhasebe CSV'si 31.127.872 byte; yayıncı MD5 `d7659d06a9bde1c4133ba7caeffe2a4c` indirmede ve API açılışında doğrulanır. Etiket/üretici bayrakları model girdisi değildir.

```powershell
.\.venv\Scripts\python.exe bpi2019.py
.\.venv\Scripts\python.exe real_data_review.py --detail-limit 50
```

Ham BPI XES yaklaşık 728 MB; normalize edilmiş veri/model çıktıları da alan gerektirir. Web `/gercek-veri` bütün **2.803** birleşik adayı listeler: 79 süreç kontrolü adayı, 2.725 istatistiksel aday; kümeler örtüşür. Bütün adayların ayrıntısı istek üzerine üretilir; detail-limit yalnız hazır dışa aktarılan örnek sayısıdır. Bunlar inceleme yüküdür, doğrulanmış hile sayısı değildir. Üçlü eşleştirme türlerinde izin verilen fatura/mal kabul sırası, iki yönlü ve konsinye akışları ayrı ele alınır. Aynı zaman damgası olay sırasını kanıtlamaz. Anonim tutarlar gerçek parasal risk değildir. Protokol: [REAL_DATA_VALIDATION.md](REAL_DATA_VALIDATION.md).

Uzman örneklemi, alarm durumu × dört süreç kategorisi boyunca sekiz tabakadan 30'ar kayıt içerir: **240 kayıt, 120 alarm + 120 alarm olmayan**. Araştırmacı CSV'sinde seçim olasılığı ve ağırlık vardır; karar alanları boştur. Uzmanlara ayrı paketten yalnız olay/akış kanıtı verilir; model skoru, aday gerekçesi ve örnekleme tabakası gösterilmez. Aynı uygulamada aday kuyruğuna da erişilebildiği için bu rol/erişim düzeyinde körlük değildir. Bağımsız inceleme ve uzlaşma tamamlanmadan gerçek precision/recall yayımlanmaz.

## Daha büyük gerçek satış verisi

```powershell
.\.venv\Scripts\python.exe salt_real.py
.\run_web.ps1 -Rebuild
# http://127.0.0.1:8000/gercek-satis
```

Bu yol muhasebe modelini eğitmeyi gerektirmez. SAP'ın resmi deposunda duyurduğu RelBench dağıtımı indirilir; 35.303.376 byte ZIP, sabit SHA-256 `fca91ab7d9e37646dcf1cb0007cc4229e9b23ef3c85f3c9e578d0f3fcb167001` ile doğrulanır. Dört ayrı tabloda **4.748.942 satır** vardır; bunların tamamı işlem veya olay değildir. Adres/müşteri satırlarını satış işlemi sayısına eklemeyin. Veri ve ağırlıklar Git'e alınmaz. Kullanım bu projede akademik/ticari olmayan araştırmadır; veri kartının **CC BY-NC-SA 4.0** koşulları esas alınır. Kaynak lisans metinleri arasındaki farklılık manifestte kayıtlıdır.

Aktif `salt_sales_profiles_v2` için 2018 oluşturulma yılına ait 162.157 siparişle normlar öğrenilir; Isolation Forest en fazla 100.000 eğitim siparişinde fit edilir. 2019'daki 163.309 sipariş yalnız her dedektörün en fazla %0,5 inceleme bütçesine göre eşik seçimi içindir. 2020'deki 175.442 sipariş model/eşik seçimine girmez. Bunlar tamamlanmış sipariş görüntüsünün **oluşturulma yılı gruplarıdır**; gerçek tarihsel canlılık veya yeni kör doğruluk testi değildir. Eşikler 2020 sonucu ile ayarlanmaz.

Üç sinyal: çok değişkenli **Isolation Forest**, eğitimdeki benzer siparişlerin büyüklük/çeşitlilik normlarından sapma ve ödeme/teslimat koşulu gibi kategorik alanların eğitimde seyrek birlikteliği. Müşteri anahtarları bağlam aramasıdır; anonim kimlik/sayısal kategori kodları tutar gibi modele verilmez. Seyrek/yeni grupta küresel normlara dönülür. İlişki/anahtar tutarlılığı ayrıca kontrol edilir; bu yayımlanmış dağıtımda kopuk FK bulunmadı.

Siparişler 25.000'lik bloklarla puanlanır; kuyruk SQLite indeksleriyle sayfalanır. Kaynak kalem ayrıntısı istek üzerine okunur; JSON/ekran ilk 200 kalemi ve gerçek toplamı gösterir. **180 siparişlik**, aday ve aday olmayan gruplardan ağırlıklı uzman örneklemi vardır. Araştırmacı CSV'si adaylık bilgisi içerir; uzmanlara verilen ayrı kaynak paketi içermez. Erişim rolleri/körlük yönetimi araştırma protokolünün sorumluluğundadır.

**SALT olay logu değildir.** Kalem tarihleri başlıktan kopyalanır; bağımsız kalem süresi yoktur. İki süre özelliği v2 modelinden çıkarıldı; v1 raporu/modeli ve kodu arşivde korunur. Fatura tutarı/vergi, iskonto, onay veya ödeme olayları mevcut değildir; bu ihlaller SALT üzerinde doğrulanamaz. İlk v1 iş yükü görülmüş olduğundan v2 için yeni kör deney iddiası yoktur.

Tekrar çalıştırma mevcut sürümün kaynak, kod, model, eşik ve çıktı bütünlüğünü doğrular; sessizce yeniden eğitmez. Kaynak: `outputs/salt_audit/source_manifest.json`; aktif koşu `outputs/salt_audit/v2/`. [REAL_SALES_VALIDATION.md](REAL_SALES_VALIDATION.md) kapsamı ve ölçülen iş yükünü açıklar.

## BPI'de ek süreç kapsamı

```powershell
python -m procurement.sequence --root . --output outputs/bpi2019_sequence_v2
```

Eşzamanlı aktiviteler atomik gruplar olarak ele alınır; kaynak satır sırası nedensellik olarak kullanılmaz. TRAIN'den olay geçiş olasılıkları ve benzer grup medyan/MAD normları öğrenilir. Doğrulamada %0,5 inceleme bütçesi sabitlenir; ayrı 2020 satış gruplarıyla karıştırılmaz.

251.734 kalemdeki ek süreç kuyruğu **2.300** aday içerir; eski **2.803** kuyruğuyla **622** aday ortaktır. Yeni-only **1.678**, eski-only **2.181**; birleşik kapsam **4.481** kalemdir, doğrulanmış anomali sayısı değildir. Ayrı zaman penceresindeki 34.360 kalemde süreç 143, benzer grup 96, birleşim 239 aday üretir. Eğitim/zaman penceresi dışındaki kayıtlar ayrıca gösterilir. Eski 240 kayıtlık uzman örneklemi yeni kuyruğun precision/recall ölçümü olarak kullanılamaz.

İlk ek süreç koşusunun v1 dosyaları ve kod özeti korunur; v2 yeniden girişte dosyaları doğrulamadan fit/yazım yapmaz. Deney kayıtları `outputs/bpi2019_sequence_v2/`; web Gerçek Veri sayfasında ayrı panel ve kaynak olay kanıtı bulunur.

## Türlendirilmiş anomali kontrolleri

Türlendirilmiş satış kontrolleri ayrıca `python -m salt_audit.recognition_benchmark` ile hazırlanır. Bu deneyde 500.908 sipariş / 2.319.540 kalem anahtar/FK bakımından tarandı: bu kısıtlarda 0 gerçek kaynak bulgusu. Ayrı 3.520 kontrollü pakette 1.120 eklenmiş kısıt hatası tanındı ve 2.400 kontrol yanlış alarm üretmedi; bütün türler doğru eşleşti. **Bu sonuç doğrudan kısıt kontrolünün spesifikasyon testidir; gerçek hilede %100 precision/recall değildir.** Etiketler, müdahaleler ve tahminler ayrı dosyalardadır; kaynak/kod/plan hash'i sonuçtan önce sabitlenir. Ayrıntı ve kaynak alanlarının izin verdiği kapsam: [ANOMALY_RECOGNITION.md](ANOMALY_RECOGNITION.md).

Aktif BPI türlendirme sürümü v3, 251.734 gerçek kalemin bütün kayıtlı olaylarını taradı: **16 gözlenen sıra sapması / 663 inceleme sinyali**, toplam 679 kalem. Kaynakta eksik fatura/mal kabul yalnız inceleme sinyalidir; dış ERP geçmişinin tamlığı bilinmez. Ayrı 530 kayıtlık kontrollü testte 60 müdahale tanındı, 470 kontrol kesin bulgu üretmedi; türler doğru eşleşti. Bu sonuç da gerçek precision/recall değildir; bazı türlerin paydaları çok küçüktür. Kaynak kuyruğu, tür/durum filtreleri ve olay kanıtı Gerçek Veri sayfasındadır. İlk hazırlama `python -m procurement.recognition_benchmark_v3 --root .`, planı değerlendirme `... --evaluate`; tamamlanmış koşu tekrar çağrıldığında hash'leri doğrulanır. V1 araştırma geçmişidir, v2 değerlendirilmemiş protokol taslağıdır; aktif web v3 kullanır.

## Yerel süreç ve uzman doğrulaması — 13 Ekim

Önce BPI kaynağı/temel analiz, sıra-grup sürümü ve türlendirilmiş v3 hazırlanmalıdır. Ardından:

```powershell
.\.venv\Scripts\python.exe -m procurement.broad_runner
.\.venv\Scripts\python.exe -m procurement.broad_pipeline_v3
.\run_web.ps1 -Rebuild
# Bağımsız inceleyiciler için ayrı, araştırmacı API'leri kapalı süreç:
.\run_web.ps1 -ExpertOnly -Port 8001
```

İlk komut önceki süre yönteminin tamamlanmış `bpi_broad_v2` deneyini, ikincisi koşullu süre dağılımlarını kullanan `bpi_broad_v3` geliştirme deneyini üretir. V3 önceki kontrollü örneklerin bütün satın alma belgelerini yeni kontrollü değerlendirmeden çıkarır. Öğrenme/eşik seçimi değiştirilmemiş TRAIN/VALIDATION'dadır; önceki sonuçlar görüldüğü için yeni sürüm kör doğruluk testi değildir. Tamamlanmış çıktı yeniden çağrılırsa yalnız doğrulanır. Kısmi/bozuk yeni sürüm varsa sessizce önceki modele dönülmez. Aktif çıktı dizini v3, mevcut değilse v2'dir; modeller ve örneklemler Git dışındadır.

`/kapsam` alan yeterliliğini; `/gercek-veri` yerel geçiş, süre ve kaynak kanıtını; `/uzman-incelemesi` aktif dedektöre bağlı örneklem ve insan kararlarını gösterir. Olaylar ekranda sayfalanır; tam kaynak izinin CSV'si ayrı indirilir. İnceleme sinyali, gözlenen sıra sapması ve yetersiz veri farklı sonuçlardır. En yüksek geçiş ve kuyruk ortalaması aynı sinyal ailesinde sayılır; yüzdelik, olasılık değildir.

Uzman kayıtları `outputs/expert_annotations.sqlite` içindedir. Kaynak/dedektör/protokol/örneklem özetine bağlı, eklemeli görüş ve uzlaşma geçmişi tutulur. İki farklı beyan edilen değerlendirici adı gerekir; uygulama kimlik veya bağımsızlığı doğrulamaz. Belirsiz/etiketsiz kayıtlar normal sayılmaz. Ağırlıklı tanımlanmış-etiket ölçümleri ile eksik etiket sınırları ayrılır; tam kapsam olmadan bootstrap aralığı yayımlanmaz. Kör inceleme modunda model kuyrukları ve adaylık içeren araştırmacı CSV'leri API'de kapalıdır; bu kimlik/rol doğrulaması değildir. Araştırmacı sunucusuna ve diğer görüşlere erişim protokolle yönetilmelidir.

Yeni uç noktalar: `/api/anomaly-coverage`, `/api/real-data/broad-report`, `broad-candidates`, `broad-cases/{id}`, `broad-cases/{id}/events.csv`; uzman uç noktaları `/api/expert-review/{domain}/sample` altında kaynak kanıtı, görüş, uzlaşma, geçmiş ve ölçümler sunar. Kararlar gerçek hile veya hukuki etiket değildir. [Bütün aile sonuçları, süre duyarlılığındaki açık ve araştırma kaynakları](VALIDATION_2026-10-13.md).

```powershell
.\.venv\Scripts\python.exe -m pytest -q -rs
cd web
npm run lint
npm run build
npm run smoke:broad
```

Tarayıcı kontrolü gerçek kaynakları yalnız okur; insan kararı oluşturmaz. Yeni testler eksik/bozuk giriş, bilinmeyen gruplar, eşik eşitliği, eğitimden ayrı süre normları, tüm izin değerlendirilmesi, eski serileştirme uyumu, eski kontrollü belgelerden ayrım, sabit model özeti, örneklem ağırlıkları ve eskiyen uzlaşma kararını kapsar.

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
