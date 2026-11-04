# System 1 V2 · kaynak uzmanlaşması deneyi

21 Ekim 2026, eğitim öncesi plan. Kullanıcı System 1 geliştirmesine devam edilmesini, mobil çalışma yapılmamasını istedi. Kapsam yine muhasebe/finansta satıcı faturası ve ödeme mutabakatıdır. System 2/LLM ve mevzuat gerekçelendirmesi sonraki aşamadır; gerçek veri ve uzman erişimi sentetik deneyin önkoşulu değildir.

## Geliştirme bulgusu

V1'in bilinen kalibrasyon ağlarında kaynak başına ayrı eşik denendi. SynB2B için eşik ve recall değişmedi: CatBoost tohum 11'de P %90,28 / R %64,25, HGB'de P %90,18 / R %77,33. Dolayısıyla zayıflığı yalnız eşik seçimiyle çözmek mümkün görünmüyor. Bunlar geliştirme tanılarıdır; yeni test sonucu değildir.

V1'in kaynak dengeli ortak eğitiminde her kaynağa toplam eşit ağırlık verilir; kaynakların sınıf sıklıkları çok farklıdır. Bunun nadir SynB2B fatura tekrarlarının öğrenimini sınırlayabileceği bir **hipotezdir**, doğrulanmış neden değildir. V2 aynı kayıt ve girdilerde kaynak modellerini ve nadir sınıf ağırlığını ayrı karşılaştırır. Model kapasitesi de artırılır; ortak model aynı artırılmış bütçede tekrar eğitilir, böylece uzmanlaşma ile bütçe değişimi karıştırılmaz.

## Önceden sabitlenen deney

Eğitim yine 366.750 kayıttır: 360.000 SynB2B ve 6.750 FinRCA. V1 testleri eğitime eklenmez. Girdiler aynı 248 göstergedir; yeni üretilmiş özellik, ham kimlik, etiket, senaryo veya beklenen cevap yoktur. Normal ve kapsam dışı sınıflar ayrıdır.

| Profil | Öğrenim | Sabit bütçe |
|---|---|---|
| Ortak CatBoost | İki kaynak birlikte, kaynak/ağ dengeli | 600 ağaç, derinlik 6, öğrenme .06 |
| Kaynak CatBoost | Her kaynak kendi kayıtlarıyla, ağ dengeli | Kaynak başına aynı 600 ağaç |
| Sınıf ağırlıklı kaynak CatBoost | Yukarıdakine ek `SqrtBalanced` | Kaynak başına aynı 600 ağaç |
| Kaynak HGB | Aynı girdili güçlü karşılaştırma | Kaynak başına 200 iterasyon, 31 yaprak |

Her profil 11/22/33 eğitim tohumuyla çalışır: ortak 3, üç kaynak profili 6'şar; toplam **21 temel fit**. Uzman modeller SynB2B'de dört mevcut sınıfı, FinRCA'da altısını öğrenir; çıktılar ortak altı sınıf sırasına eşlenir. Kaynak, bilinen veri adaptöründen gelir; üçüncü bir üreticiye aktarım iddiası kurulmaz. CatBoost için kayıt başına kullanılan ağaç bütçesi eşittir; toplam eğitim süresi, model kapasitesi ve HGB ile hesap bütçesi eşitliği iddia edilmez. Erken durdurma veya teste göre deneme yoktur.

Eğitimler tohum başına ayrı dosyalarda eşzamanlı yürütülebilir; her fit yine dört işlemci iş parçacığı kullanır. Seçim bütün sabit modeller tamamlandıktan sonra tek sefer yapılır.

Kapasite açıklaması: ortak CatBoost toplam 600, iki uzman birlikte toplam 1.200 ağaç saklar; tek bir kaydı skorlamak için her iki stratejide de 600 ağaç kullanılır. Bu karşılaştırma kaynaklara ayırma stratejisini ek toplam model kapasitesiyle birlikte değerlendirir. Kazanç yalnız kaynak ayrımının bağımsız nedensel etkisi olarak yorumlanmaz.

Geliştirme kümesi V1'in **artık bilinen kalibrasyon ağlarıdır**. Bütün 21 model tamamlandıktan sonra tek profil seçilir: kaynaklar eşit ağırlıkla, desteklenen hedef ailelerin AP ortalaması en yüksek profil; her kaynakta iki ağ ve üç eğitim tohumu ortalaması. Eşitlikte en düşük kaynak aile AP'si, sonra önceden yazılı profil sırası kullanılır. HGB kazanırsa sonuç saklanmaz veya CatBoost lehine değiştirilmez.

## Ayrı kalibrasyon ve yeni test

Profil seçildikten sonra kaynak başına üç yeni kalibrasyon ağı oluşturulur: **306.750 farklı kayıt**. Her model/kaynak için tek eşik, her üç ağda hedef precision≥%92 ve en az 10 TP koşuluyla ortalama recall'u en yükseğe çıkarır. Mümkün değilse önceden belirlenen F1 yedeği kullanılır. Bu olasılık kalibrasyonu değildir; skorun gerçek hile olasılığı olduğu iddia edilmez. Eğitim ile eşik ayarının ayrılması [scikit-learn resmi eşik kılavuzundaki](https://scikit-learn.org/stable/modules/classification_threshold.html) veri ayrımı ilkesini izler.

Bütün modeller, seçim ve eşikler dondurulduktan sonra kaynak başına beş yeni test ağı oluşturulur: **511.250 farklı test kaydı**. Üç eğitim tohumu aynı kayıtları kullanır; örnek sayısı üçle çarpılmaz. V2'nin bütün profilleri ve V1'in sabit CatBoost/HGB modelleri aynı yeni testlerde çalıştırılır. Bütün olasılıklar kilitlenmeden test etiketleri değerlendirilmez. V1 kaynak kodu, ağırlıkları ve sonuçları korunur. Bu dış kurum tarafından körleme değil, dosya özetleriyle kayıt altına alınmış yerel süreç disiplinidir.

Hedef precision kapsam dışı vakalara verilen hedef alarmları da sayar. Aile precision/recall/AP, normal ve kapsam dışı alarm yükü, karar kapsamı, yanlış türler ve bütün kayıtlarda %1/%5 kapasite ayrıca raporlanır. FinRCA başlangıç kaydı verilmiş geriye dönük vaka görevidir; bütün şirket defterinde keşif değildir.

Belirsizlik: önce aynı test ağındaki üç eğitim tohumu ortalanır; V1 ile eşleşmiş beş ağ farkı üzerinde 10.000 tekrar örneklemeli yüzde 95 bootstrap aralığı verilir. Bu yalnız sabit üreticiye koşullu, beş ağla sınırlı bir aralıktır. Satırların veya eğitim tohumlarının bağımsız şirket örneği olduğu varsayılmaz; iki kaynak tek başarı yüzdesinde birleştirilmez.

Kabul koşullarının tümü gerekir: seçilen profilin her kaynakta ortalama hedef P/R≥%90; SynB2B doğru fatura tekrarı recall≥%80; her kaynakta hedef AP'nin V1 CatBoost'tan düşük olmaması; SynB2B doğru fatura tekrarı recall artışının eşleşmiş ağ bootstrap alt sınırının sıfırdan büyük olması. Bu koşullar geçse de otomatik üretim terfisi, genel algoritma üstünlüğü veya gerçek şirket doğrulaması değildir. Başarısızlıklar aynen yayımlanır; test sonuçlarına göre protokol değişmez.

## İnceleme çıktısı

Masaüstü sonuç ve hata incelemesi güncellenecek. Seçilen model, eski modele göre kazanılan/kaybedilen vakalar ve kanıt paketi gösterilecek. CatBoost seçilirse yerel çok sınıflı TreeSHAP; HGB seçilirse eğitim medyanından sabit özellik sırasıyla ham skor farkını yeniden oluşturan **sıraya bağlı yol katkısı** kullanılacak. İkinci yöntem SHAP diye adlandırılmayacak. İkisi de nedensel veya hukuki açıklama değildir; sınırlı operasyonel kanıtın tamam olduğuna dair iddia kurulmayacak. Yayıncı cevapları System 2 paketinden ayrılacak.

## Ön girişim ve teknik onarım

İlk girişimde beş önceden belirlenmiş CatBoost modeli tamamlandı; ilk HGB eğitimi kaynakta tamamen boş kalan sütunların binlenmesinde kütüphane hatasıyla durdu. Henüz profil seçilmemiş, yeni kalibrasyon veya test oluşturulmamıştı. Plan, eski çalıştırıcı kaynak kopyası ve bütün model/geliştirme çıktıları `outputs/payables_model_v2_attempt1_20261021/` altında saklandı.

HGB için yalnız eğitimde tümü boş olan sütunları sabit sıfır yapan bir ön işlem eklendi. Diğer eksikler olduğu gibi kalır; ham 248 girdi ve taşıdığı bilgi değişmez. Kaynakta hiç gözlenmemiş sütun daha sonra dolsa da bu model onu sabit sayar. Beş tamamlanan CatBoost'un ağırlıkları ve bütün geliştirme olasılıkları dosya özetleriyle doğrulanarak yeni kayda taşındı; model seçimi veya budama yapılmadı. Eski/yeni plan ve metadata bağları korunur. 21 sabit model, ayarlar, seçim ölçütü ve kullanılmamış kalibrasyon/test tohumları değişmez. Bu bir HGB çalıştırma onarımıdır; başarılı sayılmış yarım bir eğitim değildir.

Ağırlıkların yeni HGB ön işlem zincirine iletilmesi de küçük gerçek model ön kontrolünde düzeltildi (`classifier__sample_weight`). Bu ön kontrol için kayıtlı ama henüz yeni eğitim başlatılmamış ara kopya `outputs/payables_model_v2_repair_preflight_20261021/` altında korunur. Bu aşamada ek bir aday eğitilmedi veya yeni değerlendirme verisi açılmadı.
