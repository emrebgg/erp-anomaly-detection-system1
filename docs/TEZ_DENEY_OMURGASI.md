# Tezin deney omurgası · dar kapsamlı System 1

24 Ekim 2026. Çalışma muhasebe/finans bölümünde satıcı faturası ve ödeme mutabakatını ele alır. System 1 tespit, tür tahmini ve inceleme için kanıt aktarımı sağlar. System 2'nin LLM ile anlamlandırma ve VUK/KDV/MASAK kaynaklarıyla gerekçelendirmesi ayrı aşamadır. Mevcut sentetik araştırmayı tamamlamak için gerçek şirket veya uzman erişimi beklenmez.

## Araştırma soruları ve karşılaştırmalar

| Soru | Kontrollü karşılaştırma | Tezde çıkarılabilecek sonuç |
|---|---|---|
| İlişkili kayıtlar tek kayda ne ekliyor? | V1: aynı satırlar ve 180 ağaçla yerel 16 girdi / ilişkili 248 girdi | O deneyin sentetik kaynaklarında ek bilginin etkisi ve yanlış alarm bedeli |
| Kaynakların birlikte öğrenilmesi nadir aileyi zayıflatıyor mu? | V2: aynı 248 girdi ve 600 ağaçla ortak / kaynak CatBoost | Kaynak uzmanlaşmasının etkisi; ortak eğitimin sınırlılığı veya yararı |
| Nadir sınıfa ek ağırlık faydalı mı? | V2: kaynak CatBoost / aynı modelin `SqrtBalanced` sürümü | Sınıf ağırlığı ile sıralama, yakalama ve yanlış alarm değişimi |
| Güçlü başka öğrenici sonucu değiştiriyor mu? | V2: aynı girdili kaynak HGB; seçim yalnız geliştirmede | Bulguların tek bir öğreniciye bağımlılığı; sabit bütçelerde karşılaştırma |
| Kazanım yeni üretilen ağlarda korunuyor mu? | Dondurulmuş modeller/eşiklerle kaynak başına beş yeni test ağı | Aynı sentetik üretici içindeki tekrar üretim ve ağlar arası değişkenlik |
| Daha ayrıntılı geçmiş işlem ritmi tekrar ayrımını iyileştiriyor mu? | V3: aynı 360.000 SynB2B satırı, sıra, etiket, ağırlık, öğrenici ayarları ve üç tohum; mevcut 248 / ek grupla 264 girdi | İki öğrenicide tek ek özellik grubunun toplam katkısı; güçlü sabit V1 HGB karşılaştırması ve yanlış alarm bedeli |

V2 ile V1 arasındaki fark, model kapasitesi ve kaynaklara ayırma dahil sürüm değişikliğinin toplam etkisidir. Uzmanlaşmanın etkisi V2 içindeki aynı bütçeli CatBoost kollarından okunur. HGB'nin farklı kapasitesi ve eğitim maliyeti ayrıca açıklanır. Bir öğrenicinin her alanda üstün olduğu sonucu kurulmaz.

V2 CatBoost karşılaştırmasında kayıt başına 600 ağaç kullanılır; ortak model toplam 600, iki uzman toplam 1.200 ağaç saklar. Dolayısıyla burada ölçülen, kaynaklara ayırma stratejisi ve ek toplam kapasitenin birlikte etkisidir. Kaynak ayrımının tek başına nedensel katkısı veya eşit toplam eğitim maliyeti iddiası kurulmaz.

## Ana ölçümler

1. Hedef precision/recall ve AP: normal yanlış alarmlar ile kapsam dışı vakalara verilen hedef alarmları birlikte sayılır; iki yük ayrıca gösterilir.
2. Aile precision/recall/AP: bir hedefe alarm verilmesi ile doğru türün söylenmesi ayrılır. SynB2B'nin desteklemediği ödeme aileleri sıfır başarı diye sunulmaz.
3. Bütün kayıt evreninde %1/%5 kapasite: etiket kullanılarak kuyruk önceden daraltılmaz. FinRCA vaka listesinin yapısal üst sınırı verilir.
4. Önceki modele göre yeni bulunan/kaybedilen ve türü düzeltilen/bozulan vakalar: yalnız başarılı örnek seçme yerine değişimin iki yönü incelenir.
5. Eşleşmiş test ağları üzerinden belirsizlik: eğitim tohumları önce ortalanır; beş ağın bootstrap aralığı yalnız sabit üreticiye koşullu sunulur.

Başarı yüzdeleri kaynak bazında raporlanır. SynB2B tamamen sentetik işlem ağı; FinRCA operasyonel başlangıç kaydı verilmiş sentetik mutabakat vakalarıdır. İnceleme birimleri farklı olduğundan tek ERP başarı yüzdesi verilmez. Normal ve kapsam dışı sınıflar eğitimde de ayrıdır.

## Veri ayrımı ve denetlenebilirlik

Geliştirmede görülen sonuçlar model seçimi için kullanılabilir ve geliştirme sonucu olarak adlandırılır. V2 seçimi V1'in artık bilinen kalibrasyon ağlarında yapılır. Ayrı yeni V2 kalibrasyon ağları eşikleri belirler. Son testler model, seçim ve eşikler dondurulduktan sonra oluşturulur; bütün yöntemlerin olasılıkları kilitlendikten sonra değerlendirme etiketleri açılır. Test sonrası model veya eşik değişikliği yeni sürüm ve başka testler gerektirir.

Plan, kaynak kodu, eğitim verisi, model, eşik, tahmin kilidi ve rapor dosyalarının özetleri korunur. Teknik başarısız girişimler saklanır; tamamlanmayan eğitim başarılı sayılmaz. V2'nin tamamen boş kaynak sütunları ve örnek ağırlığı ile ilgili ön işlem onarımları deney planında kayıtlıdır. Bu yerel süreç disiplini dış kurum tarafından körleme olarak adlandırılmaz.

V3 yalnız altı yeni SynB2B eğitimi ekler; eş temel V2 modelleri doğrulanarak yeniden kullanılır. Eski ve yeni kolların sıra, 248 mevcut girdi, etiket ve normalize edilmiş ağırlıklarının bire bir eşitliği ayrıca doğrulanır. FinRCA modeli/eşiği korunur ve yeni test ağlarında tekrar ölçülür. V3'ün geliştirmesi bilinen V2 kalibrasyon ağlarıdır; eşikler üç başka yeni ağda seçilir, testler daha sonra üretilir. Windows'un tamamlanmış bir test klasörünü yeniden adlandırmayı reddetmesi, aynı verinin özetler doğrulanarak kurtarılması ve asıl günlüğün korunması plan ekinde kayıtlıdır; model/eşik değiştirilmez.

## Açıklanabilirlik ve System 2 sınırı

Kaynak kayıtlar, göstergeler, sınıf skorları ve gerçek modelin sayısal katkıları birlikte gösterilir. CatBoost'ta TreeSHAP; HGB'de eğitim medyanından sabit özellik sırasıyla yol katkıları kullanılır. Yol katkıları sıraya bağlıdır ve SHAP olarak sunulmaz. Sayısal yeniden oluşturma testi yöntemin hesap tutarlılığını sınar; gerçek kök neden veya hukuki doğruluk ölçmez.

System 2 paketine yayıncı gerçek sınıfı, beklenen cevap, neden grafı ve mutasyon günlüğü girmez. Operasyonel kayıt kimlikleri izlenebilirlik için korunur. Sınırlı ilişki taramasının gerekli bütün kanıtı bulduğu henüz iddia edilmez. Model tahmini bir hipotezdir; sonraki LLM bu hipotezi kaynak kayıtlarla değerlendirecek ve eksik bilgiyi belirtecektir.

## Tezde savunulabilir katkı

V3'te aynı kalibrasyon kuralındaki temel CatBoost'a göre doğru türle tekrar yakalama %40,84'ten %47,40'a çıktı; normal yanlış alarm 1.000 kayıtta 0,284'ten 0,366'ya yükseldi. Tekrar AP farkı +0,40 puan ve beş ağa koşullu %95 aralık [−0,56; +1,26] olduğundan, önceden belirlenen pozitif AP alt sınırı koşulu CatBoost için sağlanmadı. HGB'de tekrar AP farkı +1,92 puan [ +1,02; +2,83 ] ile bu koşulu sağladı; bu sonuç genel öğrenici üstünlüğü değildir.

Aynı yeni testlerde orijinal eşikli V2 tekrar recall %51,60, güçlü V1 HGB %53,73 ile seçilen V3'ten yüksek kaldı. Seçilen V3 hedef precision/recall %92,39/%73,70; toplam kabul koşulları sağlanmadı. Bu durum ek özellik katkısı ile eski sistem karşısında toplam kazanımın ayrı sorular olduğunu gösterir. Test sonrasında eşik veya profil değiştirilmedi. FinRCA modeli/eşiği korunarak yeni ağlarda %92,26/%99,89 verdi; farklı test örnekleri üzerindeki önceki rapor oranları doğrudan model değişikliği olarak yorumlanmaz.

Gösterim tohumu 11'in 3–7 gün grubunda V3, 833 tekrarın 203'ünü doğru türle buldu, 630'unu kaçırdı. Aynı grupta sabit V2 227, güçlü V1 HGB 270 doğru tür buldu. Dolayısıyla başlangıçtaki hata grubunun çözüldüğü iddia edilmez. Bu tablo açıklayıcıdır; üç eğitim tohumu ortalaması veya nedensel açıklama değildir.

Katkı; belirli bir muhasebe/finans sürecinde, ilişkili veri, kaynakların farklılığı, nadir hata ailesi ve inceleme yükünü birlikte değerlendiren tekrar üretilebilir deney ve prototiptir. Olumlu ve olumsuz kollar aynı raporda yer alır. Hazır öğrenici kullanıldığı açıkça belirtilir; yeni bir temel öğrenme algoritması önerildiği iddia edilmez.

Sonuçlar yayıncının kurduğu sentetik örüntüler ve istisnalar için geçerlidir. Gerçek hile, gerçek işletme genellemesi, eksiksiz kanıt getirme veya hukuki ihlal doğrulaması bu ölçümlerle tamamlanmış sayılmaz. Bu sınırlar mevcut deneyin tamamlanmasına engel değildir; sonuçların hangi soruya cevap verdiğini belirler.

Deney planları: [V1](PAYABLES_MODEL_PLAN_2026-10-21.md), [V2](PAYABLES_MODEL_V2_PLAN.md), [V3](PAYABLES_MODEL_V3_PLAN.md). [V3 sonuçları](PAYABLES_MODEL_V3.md) · [System 1–2 kanıt sözleşmesi](SYSTEM1_SYSTEM2_CONTRACT.md).

V3 doğrulaması: 44 Python kontrolü, başarılı masaüstü derleme ve mevcut üç Fast Refresh uyarısıyla lint, gerçek 1440 piksel Edge deneyi; 13 kalibrasyon/test ağının 96 kaynak dosyasının bütünlüğü, aynı eğitim girdileri ve önceki V1/V2 yayınları doğrulandı. Masaüstü deneyi filtreleri, finans modeli etiketini, eski V2 erişimini, cevap içermeyen paket indirmeyi ve sayısal model katkılarının yeniden oluşturulmasını kapsar. Mobil veya System 2 çalıştırılmadı. [Makine doğrulama kaydı](benchmarks/payables_model_v3_20261024_validation.json).
