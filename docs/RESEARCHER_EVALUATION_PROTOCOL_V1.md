# Araştırmacı kontrol protokolü v1

12 Kasım 2026. Amaç: uzman bulunmadığında, gerçek kaynak bağlarını ve sınırlı
metin tutarlılığını yeniden hesaplanabilir biçimde incelemek. İnsan/uzman,
anlam veya hukuk doğruluğu yüzdesi otomatik üretilmez.

## Değişmez tanı örneklemi

- Donmuş modelin ayrı etiketli, tamamlanmış taraması kullanılır. Model, eşik,
  veri veya etiketler yeniden öğrenilmez/değiştirilmez.
- Sonradan hata incelemesi için TP, FP, FN, TN gruplarından en fazla 10'ar kayıt
  seçilir. Yeterli destek varsa toplam 40 kayıt vardır. Eksik grup doldurulmaz
  ve aynı kayıt tekrarlanmaz; eksik destek açıkça raporlanır.
- Seed **20261112**. Her grupta sıralama anahtarı SHA-256:
  `researcher_diagnostic_v1|20261112|input_sha256|outcome|transaction_id`.
- Görünüm sırası, gruptan bağımsız ikinci SHA-256 ile karıştırılır:
  `researcher_order_v1|20261112|input_sha256|transaction_id`.
- Seçim tam taramanın girdi/model/eşik/etiket ve skor kimliklerine bağlanır,
  imzalı saklanır. İkinci hazırlama seçimi değiştirmez.
- Bu dengeli örneklem yeni test seti veya tüm verinin tarafsız başarı tahmini
  değildir. Genel model oranları tam taramadan okunur.
- Hedef etiketleri ilk arayüz ve indirmede gizlenir. Model skoru/kararı kontrol
  için görünür kalır. Kullanıcının etiketleri açması kaydedilir. Diğer ekranlara
  veya önceden incelenmiş verilere erişim engellenmediğinden bilimsel anlamda
  kör/bağımsız değerlendirme yapıldığı iddia edilmez.

## Otomatik kontroller

Paket, kaynak/model bağı, sabit eşik kararı ve daha eski referanslar bütün
hazırlanmış dosyalarda kontrol edilir. Gerçek model metni bulunmayan kayıtlar
"metin yok" olarak sayılır; başarılı gerekçe sayılmaz.

Mevcut model yanıtında istek/yanıt kimliği, kaynak başvuruları ve kapsam kapısı
kontrol edilir. Metindeki rakamla yazılmış sayılar, gerçek model isteğindeki
sayısal değerlere karşılaştırılır. Özgün kimlikler ve tarih dizgileri ayrı
tutulur. Yuvarlama, yüzde gösterimi ve Türkçe/İngilizce ondalık biçimleri
ayrıştırılır; `1.234` gibi tek ayraçlı üç haneli gösterimler belirsiz olarak
işaretlenir. Bir değer eşleşmesi o sayının doğru anlama/birime bağlandığını
kanıtlamaz. Yazıyla yazılan sayılar bu taramanın kapsamında değildir.

Dayanaksız mevzuat numarası, açık skor/eşik yönü ve kesin hüküm sözcükleri
için dar kalıp kontrolleri yapılır. Kalıp sonuçları araştırmacıya işarettir;
genel anlam/hukuk doğruluğu testi değildir. İkinci LLM hakem olarak kullanılmaz.

Gerekçeler mevcut donmuş istek protokolüyle üretilir. Kontrol sonuçlarına göre
metinler değiştirilmez, otomatik onay verilmez veya deneme tekrarlanarak oran
yükseltilmez. Başarısız/işaretlenen sonuçlar da saklanır.

## Araştırmacı formu

Kaynakla uyum, sayısal ifadeler, kapsam sınırı, belirsizlik/alternatif açıklama
ve kesin hükümden kaçınma ölçütleri kullanıcı tarafından doldurulur. Rol
`project_researcher`, rubrik `researcher_consistency_v1` olarak saklanır;
uzman kimliği doğrulanmış sayılmaz. Boş form bekliyor başlar. Form hangi model
metni/kanıt sürümünde doldurulduysa ona bağlanır; metin değişirse eski form
güncel tamamlanmış kontrol sayılmaz. Etiketlerin açılıp açılmadığı raporda yer alır.

Ölçüm sınırlarını ve kullanım koşullarını açık tutma yaklaşımı için:
[NIST AI RMF 1.0, MEASURE](https://nvlpubs.nist.gov/nistpubs/ai/nist.ai.100-1.pdf).
Bu protokol o çerçevenin bütün gerekliliklerini karşılama iddiası taşımaz.
