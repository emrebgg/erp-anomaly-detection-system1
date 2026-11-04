# System 1 V3 · geçmiş işlem ritmi özellikleri deneyi

24 Ekim 2026. Amaç, satıcı faturalarında düzenli işlemler ile tekrarların ayrımına ek geçmiş bağlamının katkısını sınamaktır. V2 hata analizi bir hipotez üretmiştir; 3–7 gün grubunun hataların nedeni olduğu varsayılmaz. Muhasebe/finans kapsamı, System 2'nin sonraki aşama olması ve mobil çalışmanın kapsam dışında kalması korunur.

## Sabit karşılaştırma

SynB2B'nin aynı 360.000 eğitim kaydı, sırası, normalize edilmiş kaynak içi kohort ağırlıkları ve 11/22/33 tohumları kullanılır. V2'nin kaynak CatBoost (600 ağaç) ve HGB (200 iterasyon) modelleri doğrulanarak yeniden kullanılır. Aynı ayarlarla 16 ek sayısal girdi alan iki model, üçer tohumla eğitilir: **yalnız altı yeni eğitim**. Yeni temel öğrenici veya hiperparametre araması yoktur. Tek özellik grubunun toplu katkısı ölçülür; tek tek sütunlara nedensel katkı atfedilmez.

Ek özellikler geçmiş işlem aralıklarının değişkenliği ve medyan mutlak sapması, son aralığın tipik düzenden uzaklığı, haftanın günü sıklığı, ardışık tutar değişimlerinin düzenliliği, ikinci benzer adayın uzaklığı ve en yakın adayın kendi geçmiş bağlamını kapsar. 90 günlük geçmiş, son 21 ayrı zaman ve 7 günlük aynı banka/vade adayları sabittir. Eski özelliklerdeki temel ritim alanlarının tekrar sunulması amaçlanmaz.

Her fatura yalnız kendisinden **kesin olarak önceki zamanlara** erişir. Aynı zaman damgasındaki kayıtlar birbirini görmez. Kimlikler yalnız gruplama/hizalama içindir; etiketler, beklenen cevaplar ve üretici değişiklik günlükleri özellik değildir. Daha eski tarihli sonradan gelen kayıt, yeniden hesaplama gerektirir; bu deney olay zamanına göre analizdir, üretimde geliş sırası doğrulaması değildir.

FinRCA'nın seçilmiş V2 CatBoost modelleri ve eşikleri aynen korunur. Yeni özellikler bu kaynağa uygulanmaz ve yeni finans modeli eğitilmez. Kaynağın mevcut geriye dönük vaka/birincil kayıt yaklaşımı, SynB2B'nin geçmişe dönük özellik kısıtıyla aynı bilgi erişimi olarak sunulmaz.

## Seçim, eşik ve test ayrımı

1. Bilinen üç V2 SynB2B kalibrasyon ağı V3 geliştirme verisidir. Dört profil arasından tekrar sınıfı AP ortalaması en yüksek olan seçilir; eşitlikte hedef AP, ardından sabit profil sırası kullanılır. Temel modeller de seçilebilir. V1 HGB ayrıca güçlü sabit karşılaştırmadır.
2. Altı eğitim tamamlanıp seçim yazıldıktan sonra üç yeni SynB2B kalibrasyon ağı üretilir: 2026103611–13. Dört profil de aynı kuralla kalibre edilir: her ağda hedef precision ≥ %92 ve en az 10 doğru alarm şartıyla ortalama hedef recall en yüksek eşik; koşul sağlanmazsa önceden belirlenen macro F1 seçeneği. Bu işlem olasılık kalibrasyonu değildir.
3. Modeller, seçilen profil ve bütün eşikler dondurulur. SynB2B 2026103731–35 ve FinRCA 2026103741–45 testleri bundan sonra üretilir. **511.250 benzersiz test kaydı** vardır; üç eğitim tohumu bu sayıyı üçe katlamaz.
4. Bütün yöntemlerin test olasılıkları kaydedilip özetleri kilitlenmeden değerlendirme etiketleri ayrıştırılmaz. Hash almak içerik bütünlüğü kontrolüdür. Yerel süreç disiplini, dış kurum körlemesi değildir. Bilinen eski testler yeniden yeni diye sunulmaz.

## Sonuçlar ve kabul

Her iki öğrenicide ek grup / aynı ayarlı temel karşılaştırması, orijinal eşiği korunmuş V2 CatBoost ve güçlü V1 HGB birlikte raporlanır. Precision, recall, AP, doğru aileyle tekrar yakalama, normal işlem başına 1.000 kayıtta yanlış alarm ve tam evrende %1/%5 inceleme kapasitesi verilir. Normal ve kapsam dışı hedef alarmları precision paydasına girer.

Eğitim tohumları önce her test ağında ortalanır. Farklar beş eşleşmiş ağ üzerinden 10.000 örneklemli bootstrap ile sunulur. Aralık yalnız sabit sentetik üreticiye koşulludur; gerçek şirket belirsizliğini ölçmez.

Bir öğrenicide ek özellik grubu için destek: tekrar AP farkının %95 aralık alt sınırının sıfırdan büyük olmasıdır. V3 toplam kabulü için bütün koşullar gerekir: ek gruplu profil seçilmesi, iki kaynakta ortalama hedef precision/recall ≥ %90, SynB2B doğru türle tekrar recall ≥ %80, seçilen modelin eş temel modele göre tekrar AP alt sınırı > 0 ve hedef AP farkı ≥ 0, güçlü sabit V1 HGB'ye göre doğru türle tekrar recall farkının alt sınırı > 0. Başarısız koşullar korunur; otomatik üretim terfisi yapılmaz.

Hata katmanları önceden sabittir: aynı bağlamlı geçmiş adayın yaşı bilinmiyor / 0–1 / 1–3 / 3–7 gün. Bu açıklayıcı tablo yalnız gösterim tohumu 11 içindir; üç tohum ortalaması gibi sunulmaz. Test sonucuna göre özellik/eşik değişikliği bu sürüme dahil edilmez.

## Doğrulama ve sınırlar

Gerçek küçük CatBoost/HGB uyum kontrolü; geleceği ekleme/değiştirme, aynı zaman ve satır sırasını değiştirme, kimlikleri bire bir yeniden adlandırma, etiket sütunları ekleme ve ilgisiz grup ekleme kontrolleri yapılır. System 2 paketinde cevap anahtarlarının bulunmadığı ayrıca sınanır.

Ücretsiz OpenCode DeepSeek'e yalnız herkese açık yöntem denetimi verildi; yerel proje dosyası/verisi veya localhost erişimi verilmedi. İş: `e7f4c3716b534830995e841382df8086`, tamamlandı, raporlanan ücret 0 USD. Öneriler ana ajan tarafından değerlendirildi; kategori kodlaması bu tümü sayısal deneyle ilgili değildir, ek kontrol eğitimleri sabit altı eğitim bütçesine dahil edilmedi.

Yöntem kaynakları: [scikit-learn veri sızıntısı ve ön işleme](https://scikit-learn.org/stable/common_pitfalls.html), [ayrı doğrulamada karar eşiği seçimi](https://scikit-learn.org/stable/modules/classification_threshold.html). Bunlar deney tasarımının dayanaklarıdır; sentetik sonuçların hukuki/uzman/gerçek şirket doğrulaması değildir. Gerçek veri veya uzman erişimi bu dar sentetik çalışmanın tamamlanmasının önkoşulu değildir.

Yayımlanan makine kaydı: [plan](benchmarks/payables_model_v3/plan.json), [sonuç raporu](PAYABLES_MODEL_V3.md), [doğrulama](benchmarks/payables_model_v3_20261024_validation.json).

## Uygulama sırasında teknik kesinti kaydı

`synb2b_2026103732` test ağı üretildi ve dosya özetleri yazıldıktan sonra Windows geçici klasörü son adına taşırken `PermissionError: [WinError 5]` verdi. Tamamlanmış geçici klasörün kayıtlı planı, dondurma özeti, rolü, tohumu ve bütün veri dosyası özetleri doğrulandı. Değerlendirme etiketleri ayrıştırılmadan aynı klasör yeniden adlandırıldı; veri yeniden üretilmedi. Başarısız üretim günlüğü ve `outputs/payables_model_v3/world_recovery_synb2b_2026103732.json` korundu. Kayıtlı kaynak kodu, modeller, özellikler, seçim ve eşikler değiştirilmedi. Ardından kalan önceden belirlenen test tohumlarıyla devam edildi.
