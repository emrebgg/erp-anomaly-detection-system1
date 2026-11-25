# Referans özelliği karşılaştırması V3

11 Kasım 2026. Yeni karşılaştırma sonuçları açılmadan sabitlenen plan.

Sorun adayı: `OperationalFeatures.fit(train).transform(train)` içinde
kaynak satırı kendi alıcı/tedarikçi/fatura referansına katılır. Grup dışında
aynı varlık görülmediğinde referans sıfır veya eksik olabilir. Bu bir hedef
etiketi sızıntısı iddiası değildir; öğrenme ve kullanım dağılımının uyumudur.

1. İlk tanı yalnız öğrenme gruplarını beş sabit SHA-256 kovasına ayırır.
   Her kovadaki satırlar diğer dört kovanın referansıyla dönüştürülür.
   Hedef etiketleri ve değerlendirme satırları tanıda kullanılmaz.
2. Yeni adayda öğrenme özellikleri bu grup dışı dönüşümden gelir. Doğrulama
   ve değerlendirme dönüşümü yalnız bütün öğrenme referansını kullanır.
   Ham referans sayısı yerine referans büyüklüğüne bölünmüş sıklık kullanılır.
   Kaynak içi retrospektif işlem bağlamları korunur; kimlik/etiket model
   sütunu yapılmaz.
3. Önce yalnız referans kullanan SynB2B ve Avrupa kaynakları karşılaştırılır.
   Dört mevcut model ve sabit ayarları değiştirilmez. V2 ve V3 aynı öğrenme,
   doğrulama ve değerlendirme gruplarını kullanır. Değerlendirme etiketleri
   model/eşik seçim işlevlerine verilmez.
4. Önce ayrı doğrulama sonucu açılır. Model/eşik kararı mevcut ortak yüzde
   seksen önceliği ve F1/AP kuralıyla verilir. Değerlendirme skoruna göre
   yeni aile, özellik veya eşik seçilmez; başarısız sonuç da korunur.
5. Eski değerlendirme sonuçları görülmüştür. Sonraki karşılaştırma keşif
   çalışmasıdır; yeni bağımsız kör test veya gerçek kurum başarısı değildir.
   Yüksek oran elde edilmezse elde edilmiş gibi sunulmaz.

Doğrulama açıldıktan sonra, değerlendirme açılmadan dondurulan dağıtım
kararı: mevcut dört modelin V2 ve grup dışı referanslı V3 sürümleri aynı
portföyde yarışır. Önce doğrulamadaki ortak yüzde seksen koşulu, sonra F1,
AP, precision ve sabit ad sırası kullanılır. Kaynak bazında test skoruna
bakarak eski/yeni yöntem seçilmez. SAP/ERPsim gibi bu varlık referanslarını
kullanmayan kaynaklarda yinelenen V3 adayı oluşturulmaz. Aynı veri üzerindeki
değerlendirme hâlâ bağımsız kör test sayılmaz.

Gerekçe geliştirmesi için model dondurulduktan sonra, yalnız işaretlenen
kayıtlarda model-girdi alanı eğitim referans değeriyle değiştirilip skor
farkı ölçülebilir. Bu duyarlılık model skoruyla ilgilidir; asıl ERP kaydı
değiştirilmez. Alanların bağımlılığı bozulabileceğinden gerçek dünyada
geçerli bir değişiklik önerisi, katkıların toplamı veya nedensel açıklama
iddiası yapılmaz. İlk üç en büyük mutlak fark, işaretin yönü ve kullanılan
referans birlikte gösterilir; sıfır farktan neden uydurulmaz.

Özellik dağılımı ve tek alan duyarlılığı, model kararının nedensel açıklaması
değildir. Bağımlı alanların değiştirilmesi gerçekçi olmayan örnek üretebilir.
[Resmî model inceleme belgesi](https://scikit-learn.org/stable/modules/permutation_importance.html)
ve [ayrı veride eşik seçimi](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TunedThresholdClassifierCV.html)
bu sınırların korunmasında dayanak alınır.
