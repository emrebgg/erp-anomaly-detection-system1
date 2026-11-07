# Ayrı insan görüşlerini toplama ve karşılaştırma protokolü

7 Kasım 2026. 1.19.0, iki değerlendirme dosyasını karşılaştırmaya hazırlanır. Bu belge gerçek uzman görüşü, bağımsız örneklem veya hukuk doğruluğu ölçümü değildir. Deneme dosyalarındaki TEST adları ve puanları sentetiktir.

## Önce ne değerlendirildiğini sabitleyin

Kurum, alım yöntemi, işlem tarihleri, kayıtların kapsamı ve asıl belgelere erişim koşulları birlikte kaydedilmelidir. Uygulamanın kapsam beyanı, bu bilgilerin bağımsız doğrulanması değildir. Kaynak kayıtları ve analizin aynı sürümünü iki incelemeciye verin; her değişiklik yeni bir inceleme konusu oluşturur.

İşlem işaretlerini önce otomatik sonuçları göstermeden toplamak için **Yalnız kayıtlar ve kaynaklar** dosyasını kullanın. Alarm bulunmayan dosyaları da dahil edin; yalnız alarmlardan örnek seçmek kaçırılan işaretleri ölçmeye yetmez. Vaka seçimini ve incelemecilere erişimi, sonuçları görmeden önce belirleyin. Aynı sürecin ML, bekleme ve kural bulguları bağımsız vakalar sayılmamalıdır.

LLM metnini değerlendirmek için daha sonra aynı kaydın **Otomatik sonuç dahil** dosyasını ayrı aşamada verin. İlk aşamanın indirilmiş görüşlerini koruyun; model metnini gördükten sonra ilk aşama görüşlerini geriye dönük değiştirmeyin. İki görünümün görüşleri ayrı karşılaştırılır. Uygulama körlük, uzman yeterliliği, kişi kimliği veya seçim bağımsızlığını doğrulamaz.

## Beş boyutu ayrı puanlayın

| Boyut | Değerlendirilen konu |
|---|---|
| İşlem işareti | Kaynak kayıtlar olağan dışı işlem incelemesini destekliyor mu? Bu, ihlal kararı değildir. İlgili kayıtları seçin; eksik bilgi varsa belirsiz kullanın. |
| Mevzuat ilişkisi | Getirilen hüküm ve bildirilen olay arasında kurum/işlem/tarih bakımından incelenebilir ilişki var mı? Seçili hükmün koşulları, asıl belgeler ve kapsam ayrıca ele alınır. Kaynak veya dış dayanak beyanını belirtin. |
| Otomatik gerekçe | Uygulamanın kaynaklı kontrol açıklaması, gözlem ve sınırları doğru yansıtıyor mu? Bu alan yazılı model metninden ayrıdır. |
| Modelin yaptığı seçim | Yalnız gerçekten model seçimi bulunan bölümde, seçilen dayanak veya belge önceliği görevi değerlendirilir. Şablon veya geri dönüş model seçimi sayılmaz. |
| Modelin yazdığı taslak | Metin verilen olguları, sayıları ve kayıt ilişkilerini koruyor mu; atıflar ifadeyi destekliyor mu; eksik bilgi ve koşullar korunuyor mu? Olgusal süreç açıklaması kendiliğinden hukuki hükme dönüştürülmemelidir. |

Gerekçe puanlarında **Doğru**, verilen kanıt ve açıklama göreviyle tutarlı görüşü; **Kısmen doğru**, gerekçede düzeltilmesi gereken sınırlı bölüm bulunduğunu; **Yanlış**, önemli olgu/atıf/koşul hatası görüldüğünü ifade eden incelemeci beyanlarıdır. Puanın nedenini kendi sözlerinizle yazın; ilgili kayıt/kaynakları ve eksik bilgiyi belirtin. **Değerlendirilmedi**, **Belirsiz** ve **Kapsam dışında** cevaplarını olumsuz/normal etikete çevirmeyin. Görünmeyen veya üretilmemiş çıktı puanlanmaz.

Asıl belgeye erişilememesi, belgenin fiziksel olarak bulunmadığını kanıtlamaz. Model metninin akıcı veya iki incelemecinin aynı fikirde olması, doğruluk için yeterli değildir. Dış dayanak beyanı, uygulamanın doğrulanmış mevzuat havuzuna otomatik eklenmez.

## İki dosyayı karşılaştırın

İncelemeciler görüşlerini ayrı doldurup indirdikten sonra **İnsan değerlendirmesi → İki görüşü karşılaştır** bölümünde açın. Her dosyada beyan edilen ad, görev ve geçerli tarih bulunmalıdır. Aynı adın büyük/küçük harf veya boşlukla değiştirilmesi ikinci kişi sayılmaz; farklı adlar da bağımsızlığı kanıtlamaz.

Karşılaştırma aynı kayıt, kanıt/sonuç sürümü ve görünümü gerektirir. Her iki dosya kendi bütünlük/atıf/alan kontrollerinden geçer. Farklı analizin, model çıktısının veya yalnız kayıtlar/tam görünümün puanları aynı metrikte birleştirilmez. Bu karşılaştırma, model sürümleri arasında performans deneyi değildir.

İşlem ve mevzuat alanında yalnız **Destekleniyor / Desteklenmiyor**; gerekçe ve model alanlarında yalnız **Doğru / Kısmen doğru / Yanlış** çiftleri net puan sayılır. `paired = agree + disagree`; `observed_agreement = agree / paired`. Payda sıfırsa değer `null` kalır. Ağırlık veya şans düzeltmesi uygulanmaz. Boş, belirsiz, kapsam dışı ve değerlendirilmedi cevapları ayrıca gösterilir. Sayılar puan çiftlerine aittir; form tamlığı ve kanıtların yeterliliği ayrı konudur.

Dosyanın genel görüşü, aynı bulguları yeniden saymamak için bulgu metriklerine eklenmez. Yalnız kayıtlar dosyasında bulgu listesi olmadığı için sadece genel görüş yan yana gösterilir; bulgu uyumu üretilmez. Kayıt/kaynak seçimleri küme olarak karşılaştırılır; seçimin sırası fark oluşturmaz. Farklı dayanak seçimi kendiliğinden puan çelişkisi değildir.

**Karşılaştırmayı indir** ile görüşleri, dayanakları, eksik bilgi beyanlarını ve iki özgün paketin içerik özetlerini koruyun. İçerik özeti, ayrıştırılmış tam JSON'un ECMAScript `JSON.stringify` UTF-8 değerine aittir; ham dosyanın boşluk düzeni veya imza değildir. Karşılaştırma özeti, kendi `comparison_sha256` alanı dışındaki raporu kapsar. Özgün iki dosyayı da saklayın; karşılaştırma dosyası onların bütün ERP kanıtlarını yeniden kopyalamaz.

Bu tek vaka karşılaştırmasından gerçek precision/recall, hukuk doğruluğu, kurum genelinde uyum veya uzman güvenilirliği sonucu çıkarılmaz. Uygulama otomatik uzlaşma, etiket düzeltme, model eğitimi veya yazılım iyileştirme kararı vermez. Ayrışmalar, asıl kanıtlar üzerinden ayrıca incelenecek konulardır.
