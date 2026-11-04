# System 1 · kapsama özel model deney planı

21 Ekim 2026. Kullanıcının son kararı: **System 1 tespit ve tür tahmini yapacak; ikinci aşamada System 2/LLM anomalileri anlamlandırıp mevzuat kaynaklarıyla gerekçelendirecek. Gerçek şirket verisi ve uzman erişimi mevcut çalışmanın önkoşulu değildir.**

Ana kapsam muhasebe/finans bölümünde satıcı faturası ve ödeme mutabakatıdır. Mevzuat kaynağı veya başka ERP bölümü bu deneyle genişletilmez. VUK/KDV/MASAK gerekçelendirmesi System 2 işidir. Kaynak etiketleri sentetik üreticinin hatalarıdır; gerçek hile, hukuki ihlal veya uzman değerlendirmesi değildir.

## Hedef ve önceden sabitlenen bütçe

Altı sınıf: normal/geçerli istisna; fatura tekrarı; ödeme geçerliliği/tekrarı; fatura–ödeme bakiyesi; satıcı hesabı/ödeme eşleşmesi; kapsam dışı anomali. Eşleme [önceki kapsam kataloğundan](../payables_pilot/core.py) gelir. Kapsam dışı sınıf eğitimde normal yapılmaz.

- Aynı 366.750 eğitim kaydı; eski sabit protokole bağlı özellik/etiket/kaynak hash'leri doğrulanır. Her kaynağın ve kaynak içi eğitim ağının etkisi önceki kaynak dengeli ağırlıklarla korunur.
- Her yönteme aynı 16 yerel kayıt alanı verilir. İlişkili yöntemler ayrıca önceki 232 bağlam göstergesini alır: toplam 248. Kimlikler yalnız kayıtları bağlamak içindir; modele ham kimlik, etiket, cevap metni veya senaryo adı verilmez.
- Sabit üç profil: yalnız yerel kayıtlarla CatBoost; yerel+ilişkili kayıtlarla CatBoost; aynı 248 girdili güçlü HGB. Her biri 11/22/33 eğitim tohumuyla eğitilir: **9 fit**.
- CatBoost 180 çok sınıflı ağaç, HGB 90 iterasyon. Eşit satır/bilgi ve sabit profil bütçesi vardır; eşit duvar saati veya model kapasitesi iddiası yoktur. Ana aday testten önce bağlamlı CatBoost'tur; iyi çıkan HGB testten sonra varsayılan seçilmez.
- İki yeni SynB2B ve iki yeni FinRCA kalibrasyon ağı: **204.500 farklı kayıt**. Dokuz model/eşik dondurulduktan sonra iki başka SynB2B ve iki başka FinRCA test ağı: **204.500 farklı kayıt**. Üç eğitim tohumu aynı test kayıtlarını kullanır; örnek sayısı üçle çarpılmaz.

Kod, özellik sırası, parametre, kaynak hash'leri ve kalibrasyon/test tohumları eğitim öncesi `outputs/payables_model_v1/plan.json` dosyasında kayıtlıdır. Modeller ve eşikler `freeze.json`, tüm test tahminleri etiket değerlendirmesinden önce `prediction_lock.json` ile bağlanır. Bu yerel süreç disiplini olup OS düzeyinde veya dış kurum tarafından körleme değildir. Eski testler geliştirme bağlamında görülmüştür; yeni testler aynı iki sentetik üretici içindeki doğrulamadır.

## Karar ve ölçüm

SynB2B yalnız fatura tekrarı ve hesap yönlendirmesi için hedef aile kanıtı sunar. Kaynak/adapter sözleşmesinin desteklemediği ödeme/bakiye ailesi modelin en yüksek sınıfı olursa **yetersiz kanıt** verilir. Bu kayıt normal yapılmaz; bütün kayıt/pozitif paydasında kalır ve kapsama ayrıca raporlanır. Desteklenen hedef sınıf olasılıklarının toplamı hedef skorudur; eksik sınıf olasılıkları yeniden ölçeklenmez.

Her model için tek hedef eşiği yalnız yeni kalibrasyonda seçilir. Her dört ağda hedef precision ≥%90 ve en az 5 TP koşuluyla eşit ağ ağırlıklı recall en yükseğe çıkarılır; mümkün değilse önceden belirlenmiş macro F1 yedeği kullanılır. Precision hem normal yanlış alarmları hem kapsam dışı vakalara verilen hedef alarmları içerir. Kapsam dışı alarmlar normal yanlış alarm olarak yeniden adlandırılmaz.

Ana değerlendirmeler:

1. Hedef precision/recall/AP, normal yanlış alarm ve kapsam dışı hedef alarm yükü.
2. Doğru aile precision/recall ve tür macro F1; hedefi bulmak ile türü doğru söylemek ayrı ölçülür.
3. Ağ ve eğitim tohumu kırılımı, karar kapsamı, çekimser kayıt ve çekimser pozitifler.
4. Bütün kayıtlar sıralanırken %1/%5 kapasitede hedef yakalama. Etiketle önceden daraltılmış kuyruk kullanılmaz.
5. Aynı yeni kayıtlarda eski sabit ikili model tanısal referansı. Bu eski model tüm özgün anomalilere göre eğitildiği için fark yalnız yeni algoritma üstünlüğü olarak yorumlanmaz.

Kabul hedefi: adayın bütün eğitim tohumu/test ağı çiftlerinde hedef precision ve recall ≥%90; ayrıca aynı girdili HGB'ye karşı eşit ağ ağırlıklı ortalama AP farkının olumlu olması. Olumsuz sonuçlar korunur. Geçse dahi istatistiksel üstünlük, gerçek işletmeye genelleme veya otomatik üretim terfisi iddiası kurulmaz.

## System 2'ye aktarım

System 1 paketi modelin tahmini, sınıf skorları, eşik/karar, kaynak kayıtlar, gözlenen ilişkiler ve gerçek model katkılarını içerir. Yayıncı etiketi, beklenen cevap, mutasyon günlüğü, neden grafı ve senaryo açıklamaları pakete girmez. Değerlendirme ekranındaki doğru etiket ayrı kalır.

Sayısal katkılar, seçilen sınıf ile alternatif sınıfın ham skor farkını yeniden oluşturur. Toplam hedef skorunun, kök nedenin veya hukuki gerekçenin açıklaması olarak sunulmaz. Operasyonel bağlantılardan getirilen sınırlı kaynak kayıtların eksiksiz doğru kanıt olduğu varsayılmaz; System 2 daha sonra eksik kanıtı belirtebilmelidir.

Gerçek veri/uzman yokluğunda bu deney sentetik üreticilerin bilinen sınıf ve geçerli istisna etiketleriyle tamamlanabilir. Gerçek şirket başarısı ve hukuki doğruluk ölçülmüş sayılmaz. System 2 aşamasında resmi kaynak doğruluğu, kaynakla desteklenmeyen iddia ve eksik kanıtta çekimserlik ayrıca değerlendirilecektir; başka bir LLM'nin onayı uzman doğrulaması olarak adlandırılmayacaktır.

## Ön kontrol kaydı

İlk girişim eğitim başlamadan önce durdu: eski SynB2B eğitim önbelleğinde normal senaryonun boş tür alanı Parquet'te `NaN` saklanıyordu. CSV kaynakta aynı değer boş metindir. Okuyucu yalnız bu gösterim farkını normalleştirdi; ikili etiket değişmedi. Hiçbir model eğitilmedi ve test verisi oluşturulmadı. Ön girişim `outputs/payables_model_v1_preflight_20261021/` altında korundu; nihai plan başka, kullanılmamış kalibrasyon tohumlarıyla yeniden kaydedildi. Tam eğitim matrisi daha sonra ön kontrolden geçirildi.
