# Mükerrer fatura uzman modeli - önceden belirlenmiş deney

2 Kasım 2026. Bu plan yeni modeller eğitilmeden yazıldı. Deney kimliği `repeat_specialist_v1`. Satın alma tezinin anomali tespiti alt sorusunu ele alır; mevzuat gerekçesinin hukuki doğruluğunu ölçmez.

## Soru ve hipotez

Mevcut çok sınıflı modelin mükerrer faturaları ayırt etme başarısı, aynı operasyonel girdilerle doğrudan mükerrerlik/hedef dışı ayrımı öğrenildiğinde değişiyor mu? Hipotez, görev ayrıştırmasının tekrar sınıfının sıralama başarısını artırabileceğidir. Önceki hata katmanlarında 3-7 günlük benzer kayıtlarda kaçırma görülmesi bu hipotezi motive eder; nedensel açıklama veya yeni deney sonucu değildir.

## Veri ve sabit bütçe

- V3'ün aynen korunmuş 360.000 SynB2B eğitim satırı, sırası, 264 sayısal sütunu ve kohort ağırlıkları kullanılır. Yeni özellik, sınıf ağırlığı, tekrar örnekleme veya hiperparametre araması eklenmez.
- İkili hedef: özgün sınıf `invoice_repeat` ise bir, diğer bütün sınıflarda sıfır. Normal kayıtların yanında hesap değişimi ve kapsam dışı anomali aileleri de negatif olarak kalır; kolaylaştırmak için çıkarılmaz.
- CatBoost: 600 ağaç, derinlik 6, öğrenme hızı 0,06, Logloss. HGB: 200 iterasyon, 31 yaprak, öğrenme hızı 0,08, L2=1, erken durdurma yok. Her öğrenicide 11/22/33 eğitim tohumları: **altı yeni model**.
- Aynı V3 girdileriyle eğitilmiş üç CatBoost ve üç HGB çok sınıflı modeli yeniden kullanılır. Her modelin tekrar sınıfı olasılığı ikili sıralama skoru olarak alınır; bütün karşılaştırmalarda aynı eşik kuralı kullanılır.
- Eski güçlü V1 HGB ayrıca referanstır; farklı girdileri/eğitim kapsamı vardır, saf amaç fonksiyonu karşılaştırması sayılmaz. Altı yeni ve dokuz korunan model vardır. İkili/çok sınıflı amaçların hesap yükü ve kapasitesi eşit varsayılmaz.

## Sıra ve erişim sınırı

1. Kod, eğitim anlık görüntüsü, korunan modeller, parametreler ve veri rolleri içerik özetleriyle sabitlenir.
2. Altı yeni eğitim tamamlanır. Bütün 15 model kalibrasyon üretiminden önce kilitlenir.
3. Üç yeni 50.000 satırlık kalibrasyon ağı üretilir: 2026110211-13. Her model için her ağda mükerrerlik precision en az %90 ve en az on doğru aday şartıyla ortalama recall en yüksek eşik seçilir. Eşitlikte precision ve daha yüksek eşik seçilir. Uygun eşik yoksa karar noktası yoktur; precision şartı gevşetilmez.
4. Eşikler sabitlendikten sonra beş yeni 50.000 satırlık değerlendirme ağı üretilir: 2026110231-35. Önce bütün modellerin skorları kilitlenir, sonra etiketler değerlendirmeye açılır.
5. Aynı kayıtları puanlayan üç eğitim tohumu üç ayrı vaka sayılmaz: **250.000 farklı yeni değerlendirme kaydı** vardır. Bu ağlar önceki 100.000 satırlık ağlardan daha küçüktür; eski rapor yüzdeleriyle doğrudan sürüm sıralaması yapılmaz.

Bu süreç yerel protokol disiplinidir; işletim sistemi veya dış kurum körlemesi değildir. Kaynak anlık görüntüsü ve kod özeti kriptografik kimlik sağlar, bağımsız akademik değerlendirme sağlamaz. Yeni satın alma kontrol V2 verisi bu ML görevine karıştırılmaz; veri şeması ve etiket anlamı farklıdır.

## Ölçüm, belirsizlik ve kabul

Birincil karşılaştırma: ikili CatBoost eksi aynı girdili çok sınıflı CatBoost için mükerrerlik AP farkı. HGB aynı amaç karşılaştırmasının ikinci kontrolüdür. Ek ölçüler: precision, recall, bin normal kayıtta yanlış mükerrerlik alarmı, diğer anomali ailelerinde yanlış mükerrerlik, %1/%5 inceleme kapasitesinde yakalama, eğitim süresi. Bütün 15 model ve başarısız karar noktaları raporlanır.

Önce her ağda üç eğitim tohumu ortalanır; sonra beş eşleşmiş ağın farkları 10.000 örneklemli yüzdebirlik bootstrap ile değerlendirilir. %95 aralıklar aynı sentetik üreticiye koşulludur; bağımsız şirket veya gerçek hastane belirsizliğini ölçmez. Beş ağ ve çoklu karşılaştırma düzeltmesi yapılmamış ikincil ölçüler sınırlılık olarak korunur.

Birincil model için bütün kabul koşulları: AP farkının aralık alt sınırı pozitif; recall farkının alt sınırı pozitif; ortalama tekrar recall en az %80; her değerlendirme ağında üç tohum ortalama precision en az %90. Başarısız koşullar sonradan değiştirilmez. **Otomatik üretim terfisi yapılmaz.** Olumsuz sonuç da görev ayrıştırmasına ilişkin tez kanıtıdır.

Gerçek kurum, yeni üreticiye aktarım, Türk hastane mevzuatına aykırılık, uzman gerekçesi veya gerçek sahadaki başarı bu deneyden çıkarılmaz. Hukuki dayanak araştırması ve uzman incelemesi ayrı değerlendirmedir.

Yöntem kaynakları: [scikit-learn eşik seçimi](https://scikit-learn.org/1.9/modules/classification_threshold.html), [veri sızıntısı ve ön işleme](https://scikit-learn.org/stable/common_pitfalls.html), [CatBoost amaç fonksiyonları](https://catboost.ai/docs/en/concepts/loss-functions-classification). Bunlar yöntemi destekler, deney başarısını veya hukuki doğruluğu kanıtlamaz.

Ücretsiz OpenCode denetim işi `745640b67cfb4cf19310627dd1d0579a` sağlayıcı kullanım sınırı nedeniyle başarısız oldu. Çıktı tamamlanmış inceleme sayılmadı; ücretli yedeğe geçilmedi. Kod ve yöntem doğrulaması ana oturumda yürütülür.

## İlk plan sonrasında eklenen uygulama kaydı

Altı ikili eğitim tamamlandı ve üç kalibrasyon ağı üretildi. Korunan V1 HGB referansının eski kayıt biçiminde `classes` alanı bulunmadığı için son üç referans kalibrasyonu `KeyError: classes` ile durdu. Henüz eşik dondurma veya değerlendirme ağı üretimi yoktu. İlk deneme ve kaynak kodları `outputs/repeat_specialist_v1_attempt1/` altında korundu.

Yalnız eski referansın yerel modelinden tam altı sınıf sırası denetlenerek açık kayıt eklendi. Düzeltme betiği önceki kaynağı mevcut kaynakla karşılaştırır; bundan başka kod değişikliğini reddeder. Altı model, model özetleri, üç ham kalibrasyon ağı ve özellik matrisleri aynen taşındı. Parametre, eşik kuralı, tohum veya veri boyutu değiştirilmedi; eğitim/kalibrasyon verisi yeniden üretilmedi. İlk kalibrasyon sonuçlarının bu teknik düzeltmeden önce görüldüğü makine planında ayrıca yazılıdır. Sonrasında bütün eşikler tamamlanıp beş yeni değerlendirme ağına geçildi. Başarısız/uygun olmayan karar noktaları korunur.
