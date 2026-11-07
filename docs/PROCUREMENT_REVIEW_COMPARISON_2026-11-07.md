# İki insan görüşünü karşılaştırma — 1.19.0

7 Kasım 2026. Son işlevsel kabulün ardından en belirgin ölçüm açığı seçildi: uygulama insan görüşünü topluyordu, iki görüşün hangi noktalarda ayrıştığını göstermiyordu. Yeni karşılaştırma bunu tamamlar. Gerçek uzman etiketi veya hukuk doğruluğu ölçülmüş sayılmaz.

## Davranış

**İnsan değerlendirmesi → İki görüşü karşılaştır** ile iki yerel JSON dosyası açılır. İki dosyanın da alan, kayıt/kaynak atfı, model makbuzu ve bütünlük kontrolleri geçmelidir. Aynı kayıtlı incelemenin aynı korunan kanıt/sonuç sürümü ve aynı görünümü gerekir. Farklı sonuçlar, yalnız kayıtlar/tam görünüm karışımı veya aynı incelemeci adı reddedilir. Ad karşılaştırmasında Unicode normalleştirme, Türkçe harfler ve gereksiz boşluklar dikkate alınır. Her iki beyanın adı, görevi ve tarihi bulunmalıdır; bu kontrol gerçek kişi kimliği veya bağımsızlığı kanıtlamaz.

İşlem işareti, mevzuat ilişkisi, otomatik gerekçe, gerçek model seçimi ve yazılı model taslağı ayrı boyutlardır. Yalnız iki net puan karşılaştırılır. Boş, belirsiz, kapsam dışı ve değerlendirilmedi yanıtları uyum paydasına alınmaz. Bulunmayan çıktı ayrı gösterilir. Form tamlığı metrikten ayrıdır; net puan verilmiş olması gerekçe/atıf yeterliliğini doğrulamaz.

Dosyanın geneli, bulgu metriklerine ikinci kez eklenmez. Yalnız kayıtlar paketinde otomatik bulgu listesi bulunmadığından yalnız genel görüş karşılaştırılır. Aynı sürecin farklı bulguları bağımsız vaka sayılmaz. Rapor ağırlıksız gözlenen eşleşmeyi verir; payda sıfırsa oran `null` kalır. Şans düzeltmesi, kappa, uzman güvenilirliği, gerçek precision/recall veya hukuki doğruluk üretilmez.

Ayrışan puanlar, eksik/belirsiz görüşler ve farklı dayanak seçimleri filtrelenebilir. Kayıt/kaynak listelerinin sırası fark sayılmaz. Her iki gerekçe, kayıt/kaynak atıfları, dış dayanak ve eksik bilgi beyanları okunur. Farklı dayanak seçimi kendiliğinden çelişki sayılmaz. Uzlaşma otomatik yapılmaz.

**Karşılaştırmayı indir**, iki görüşün alanlarını, özgün paketlerin tam ayrıştırılmış içerik özetlerini ve karşılaştırmanın kendi özetini taşır. Hesap yöntemi ve özet serileştirmesi raporda açıktır. Özgün iki paketi saklamak gerekir; ERP kanıtları rapora tekrar kopyalanmaz. Özetler imza veya kaynak/kişi kimliğini doğrulamaz.

Her dosya ve karşılaştırma çıktısı en fazla 8 MiB'dir. İşlem bu tarayıcı penceresinde yürür; sunucuya kayıt, model çağrısı veya model güncellemesi yapılmaz. Karşılaştırma, açık insan değerlendirme taslağını değiştirmez. Hatalı dosyada önceki geçerli dosyalar ve rapor korunur; geçerli yeni dosya seçilince eski rapor gizlenir. Sayfadan ayrılınca dosyalar yeniden seçilir. Liste onarlı sayfalanır; görünüm ayrı yüklenir.

## Doğrulama

- Gerçek TypeScript kitaplığıyla sentetik iki görüş: yedi bulguda iki net işlem puanı, bir aynı/bir farklı, beş eksik/belirsiz; gözlenen eşleşme 1/2. Dosyanın genelindeki aynı görüş sayıya eklenmedi. Model seçimi bulunmayan yedi bölüm puanlanmadı. Yazılı model taslağı ayrı kaldı.
- Aynı adın harf/boşluk varyantı, eksik incelemeci bilgisi, farklı kayıt kimliği yeniden özetlense bile, bozuk model çıktısı ve yabancı atıf reddedildi. Kayıt seçimi sırası fark oluşturmadı. Giriş sırası değişince metrikler aynı kaldı. İki yalnız-kayıt paketinde bulgu metriği üretilmedi.
- Rapor iki özgün paketten yeniden kuruldu; giriş ve rapor özetleri doğrulandı. Yanlış metrikle yeniden özetlenmiş rapor, özgün dosyalarla karşılaştırılınca reddedildi.
- Son temiz Windows paketinde gerçek Edge: iki dosya yükleme, beş boyut, filtreler, indirme, yanlış vaka/görünüm/adın reddi, bozuk dosyada raporu koruma, iki yalnız-kayıt görüşü, mevcut insan taslağının korunması ve 390 pikselde taşmasız metrik görünümü geçti. Sıfır POST/model isteği vardır.
- 18 yerel uygulama/yeniden inceleme Python testi geçti. Önceki insan paketi 61 ve süreç RAG 28 arayüz kontrolü geçti. Önceki yedi gerçek taslaklı snapshot kurallar, ML/süreç ve RAG makbuzlarıyla yeniden doğrulandı; yeni model çağrılmadı.
- Derleme ve lint başarılı; önceki üç ortak bileşenin Fast Refresh uyarıları sürer.

İlk tarayıcı koşusu filtre alanının erişilebilir adını yakaladı; açık etiket eklenip son koşular geçirildi. İlk paket tarayıcı komutu, paket ön kontrolü bitip sunucu hazır olmadan başlatılmıştı; bağlantı reddi başarı sayılmadı. Teste koşullu yerel hazır olma kontrolü eklendi ve yeni çıktı klasöründe son kabul geçti.

Ücretsiz DeepSeek mevcut tek-paket açığını doğruladı. Aynı kaynak/sonuç eşleşmesini gevşetme önerisi uygulanmadı: bu karşılaştırma aynı değerlendirme konusunu gerektirir, farklı model sürümleri ayrı deney tasarımı ister. İkinci işçi son incelemede 150 saniyede zaman aşımına uğradı; başarılı bağımsız inceleme sayılmadı. Ücretli modele geçilmedi.

## Kanıt ve devam adımı

[Sentetik iki görüş, son rapor ve paket kanıtları](benchmarks/procurement_review_comparison_v1/README.md). [İncelemeciler için ayrı görüş toplama protokolü](PROCUREMENT_REVIEW_PROTOCOL_2026-11-07.md), işlem/mevzuat/LLM görevlerini ve iki aşamalı görünümü açıklar. Bağımsızlık uygulama tarafından sağlanmış sayılmaz.

Sonraki veri toplama adımı, sonuç görülmeden belirlenen kurum örneklemi üzerinde iki uygun incelemecinin ayrı görüşlerini toplamaktır. Yeni araç bu görüşleri incelemeye hazırlar; deneme puanları araştırma etiketi yerine kullanılamaz. Cümle/olgu/atıf düzeyinde daha ayrıntılı rubrik ve gerçek getirim başarımı ayrı çalışma gerektirir.
